"""Keep explicit paragraph coverage distinct from factual support."""

import json
from dataclasses import replace

import pytest
from publication_fixtures import Composer, candidates
from review_fixtures import SchemaReviewer

from research_radar.analysis.experimental_results import ExperimentalObservation, ExperimentalResult
from research_radar.analysis.model_cache import CachedLLMProvider
from research_radar.analysis.paper_reading import (
    ClaimUnit,
    EvaluationContext,
    PaperReading,
    ReaderExplanation,
    ReaderExplanationParagraph,
    reading_to_claims,
)
from research_radar.analysis.providers import Message, ModelResponse
from research_radar.analysis.reading_review import paragraph_is_public, prose_scope
from research_radar.analysis.review import (
    ModelReviewResult,
    PublicationReviewError,
    model_review_publishable_claims,
    review_publication_facts,
)
from research_radar.analysis.review_targets import ReviewContractError, ReviewTargets
from research_radar.exceptions import AnalysisError
from research_radar.models import (
    Artifact,
    Claim,
    ClaimStatus,
    EvidenceAnchor,
    SourceCandidate,
    SourceType,
)

METHOD_START = (
    "数据集构建先从 SGD 采样任务目标，用 GPT-4 为每个目标合成三个按时间排序的会话，"
    "每个会话以前一会话的槽位填充状态为条件；流程先生成这些多会话对话，再进入记忆构建。"
)
MEMORY_DETAILS = "对每个已完成会话，GPT-4 生成意图描述和记录槽位特定事实的 QA 对。"
STAGES = ("multi-session dialogue generation; (2) confirmation-type response annotation; "
          "(3) QA-style memory bank construction")
GENERATION = (
    "For every task, we synthesize three temporally ordered sessions using GPT-4, "
    "each conditioned on the slot-filling status of the previous session."
)
MEMORY = (
    "For each completed session, we use GPT-4 to generate an intent description "
    "along with a set of QA pairs, each capturing a slot-specific fact for retrieval."
)


class CoverageReviewer(SchemaReviewer):
    """Return explicit offline decisions, reproducing the saved c22 omission when requested."""

    def __init__(self, status: str, coverage: list[str]) -> None:
        super().__init__()
        self.status = status
        self.coverage = coverage

    def complete_with_schema(
        self, messages: list[Message], *, model: str, response_schema: dict,
    ) -> ModelResponse:
        response = super().complete_with_schema(
            messages, model=model, response_schema=response_schema)
        payload = json.loads(response.content)
        for key, target in self.requests[-1][2].items():
            if target.get("paragraph_id") in {"p1.solution_walkthrough.1", "p1.core_thesis.1"}:
                payload["decisions"][key].update(
                    status=self.status, covered_claim_ids=self.coverage)
            elif target.get("paragraph_id") == "p1.experiment_interpretation.1":
                payload["decisions"][key].update(status="needs_review", covered_claim_ids=[])
        return ModelResponse(json.dumps(payload), model)


def run_review(
    provider: CoverageReviewer, *, complete: bool = False,
) -> tuple[PaperReading, ModelReviewResult]:
    """Exercise the shared final path with unchanged prose or a synthetic full-scope control."""
    reading, _ = candidates()
    url = reading.source_url
    claims = [
        Claim(text, ClaimStatus.SUPPORTED,
              evidence=[EvidenceAnchor(source_url=url, quote=quote) for quote in quotes],
              metadata={"paper_reading": {"claim_id": identity, "section": "solution",
                  **({"source": "reading_context", "context_field": "problem_solution.mechanism"}
                     if identity in {"c3", "c22"} else {})}})
        for identity, text, quotes in (
            ("c3", GENERATION, [GENERATION]),
            ("c22", "The dataset pipeline generates multi-session dialogues before constructing "
             "intent descriptions and QA memory from completed sessions.", [STAGES, MEMORY]),
            ("c5", MEMORY, [MEMORY]),
        )
    ]
    artifact = Artifact(SourceCandidate("MemGuide", url, SourceType.PAPER, "offline"),
                        "\n".join([STAGES, GENERATION, MEMORY]))
    facts = review_publication_facts(claims, Composer({"decisions": [
        {"claim_index": i, "status": "supported", "reason": "Offline fixture approval."}
        for i in range(1, 4)]}), model="offline", readings=[reading], artifacts=[artifact]).claims
    first = METHOD_START if not complete else (
        METHOD_START + "构建时从已完成的会话生成意图描述和 QA 记忆。")
    reading = replace(reading, reader_explanation=ReaderExplanation(solution_walkthrough=[
        ReaderExplanationParagraph(text=first, supporting_claim_ids=["c3", "c22"]),
        ReaderExplanationParagraph(text=MEMORY_DETAILS, supporting_claim_ids=["c5"]),
    ]))
    result = model_review_publishable_claims(
        facts, provider, model="offline", readings=[reading], artifacts=[artifact],
        analysis_claims=facts)
    return reading, result


def test_supported_receipt_missing_required_c22_cannot_complete_the_report() -> None:
    provider = CoverageReviewer("supported", ["c3"])
    with pytest.raises(AnalysisError, match="omitted reviewed context coverage.*c22"):
        run_review(provider)
    assert len(provider.requests) == 1


def test_uncertain_c22_still_blocks_full_report_despite_adjacent_details() -> None:
    provider = CoverageReviewer("needs_review", ["c3"])
    with pytest.raises(AnalysisError, match="Final report omitted reviewed context coverage"):
        run_review(provider)
    assert len(provider.requests) == 1


def test_explicit_full_coverage_passes_without_rewriting_prose() -> None:
    provider = CoverageReviewer("supported", ["c3", "c22"])
    reading, result = run_review(provider, complete=True)
    paragraphs = result.readings[0].reader_explanation.solution_walkthrough
    assert [p.text for p in paragraphs] == [
        p.text for p in reading.reader_explanation.solution_walkthrough]
    assert all(paragraph_is_public(p, result.claims, source_url=reading.source_url)
               for p in paragraphs)
    targets = {t["paragraph_id"]: t for t in provider.requests[0][2].values()
               if t["kind"] == "paragraph"}
    assert set(targets["p1.solution_walkthrough.1"]["required_covered_claim_ids"]) == {"c3", "c22"}
    assert "required_covered_claim_ids" not in targets["p1.solution_walkthrough.2"]


@pytest.mark.parametrize("preexisting", [False, True])
def test_cache_rejects_incomplete_coverage_and_only_reuses_valid_reply(
    tmp_path, preexisting: bool,
) -> None:
    provider = CoverageReviewer("supported", ["c3"])
    cache = CachedLLMProvider(provider, cache_dir=tmp_path, task_name="verifier")
    # Keep the request and candidate identical; only the explicit decision changes.
    with pytest.raises(AnalysisError, match="omitted reviewed context coverage.*c22"):
        run_review(cache, complete=True)
    assert not list(tmp_path.rglob("*.json"))
    assert len(provider.requests) == 1
    if preexisting:
        # The generic schema cache can still contain an older shape-valid reply.
        messages, schema, _ = provider.requests[0]
        cache.complete_with_schema(messages, model="offline", response_schema=schema)
        assert len(list(tmp_path.rglob("*.json"))) == 1
    provider.coverage = ["c3", "c22"]
    run_review(cache, complete=True)
    run_review(cache, complete=True)
    assert len(provider.requests) == (3 if preexisting else 2)
    assert cache.hit_count == 1


@pytest.mark.parametrize("ids", [["c3", "c3"], ["c5"], ["foreign"]])
def test_coverage_ids_must_still_belong_to_the_exact_paragraph(ids: list[str]) -> None:
    with pytest.raises(ReviewContractError, match="review_invalid_coverage"):
        run_review(CoverageReviewer("supported", ids))


@pytest.mark.parametrize(("kind", "binding"), [
    ("figure", "text_bound"), ("figure", "unresolved"), ("table", "text_bound"),
])
def test_review_includes_setup_and_complete_table(kind: str, binding: str) -> None:
    reading, _ = candidates()
    ids = ["setup", "score", "rank"]
    result = ExperimentalResult("r1", "Accuracy?", [], "accuracy", [], [], [], ids,
        [EvidenceAnchor(reading.source_url, "With full context, accuracy exceeded 80%.")],
        kind, "Results", 1, binding)
    reading = replace(reading, experimental_results=[result],
        evaluation_context=EvaluationContext(claim_references={
            "available_inputs": ["setup"], "outcome_measurement": ["score", "rank"]}),
        reader_explanation=ReaderExplanation(experiment_interpretation=[
            ReaderExplanationParagraph("With full context, accuracy exceeded 80%.", ["score"])]))
    catalog = {"experiment_interpretation": ids}
    if binding == "unresolved":
        with pytest.raises(AnalysisError, match="Missing experimental result coverage"):
            prose_scope(reading, catalog)
        return
    scoped, required = prose_scope(reading, catalog)
    expected = ids if kind == "table" else ["setup", "score"]
    assert required == {"experiment_interpretation": expected}
    paragraph = scoped.reader_explanation.experiment_interpretation[0]
    assert set(paragraph.supporting_claim_ids) == set(expected)
    assert paragraph.review is None
    if kind == "table":
        with pytest.raises(AnalysisError, match="Missing experimental result coverage"):
            prose_scope(reading, {"experiment_interpretation": ["setup", "score"]})


@pytest.mark.parametrize("status", ["supported", "needs_review"])
def test_verified_caption_can_be_reviewed_without_an_unresolved_grid(status: str) -> None:
    reading, _ = candidates()
    url = reading.source_url
    caption = "Table 1. Audio latency assumes one second per clip."
    row = "Baseline 7 12"
    units = [ClaimUnit("experiment", "fact", text, [EvidenceAnchor(url, text)], cid)
             for cid, text in [("timing", caption), ("baseline", row)]]
    artifact = Artifact(SourceCandidate("Paper", url, SourceType.PAPER, "offline"),
                        caption + "\n" + row)
    ids = ["timing", "baseline"]
    table = ExperimentalResult("r1", "Latency?", [], "time", [], [], [], ids,
        [u.evidence[0] for u in units], "table", "Table 1", 1, "unresolved")
    reading = replace(reading, claim_units=units, experimental_results=[table],
        evaluation_context=EvaluationContext(claim_references={
            "data_construction": [], "available_inputs": [], "outcome_measurement": ids}),
        reader_explanation=ReaderExplanation(core_thesis=[
            ReaderExplanationParagraph("Audio latency is assumed.", ["timing"])]))
    reviewed = review_publication_facts(reading_to_claims(reading), SchemaReviewer(),
                                        model="offline", readings=[reading], artifacts=[artifact])
    reviewer = CoverageReviewer(status, ["timing"] if status == "supported" else [])

    def review() -> ModelReviewResult:
        return model_review_publishable_claims(
            reviewed.claims, reviewer, model="offline", readings=[reading], artifacts=[artifact],
            analysis_claims=reviewed.claims, fact_review=reviewed, allow_partial_prose=True)

    if status == "needs_review":
        with pytest.raises(PublicationReviewError):
            review()
        assert len(reviewer.requests) == 1
        return
    final = review()
    paragraph, = final.readings[0].reader_explanation.core_thesis
    assert paragraph.supporting_claim_ids == ["timing"]
    assert paragraph_is_public(paragraph, final.claims, source_url=url)
    assert not final.readings[0].experimental_results

    # Neither an unbound row nor a conflicting source is independent caption evidence.
    catalog = {"experiment_interpretation": ids}
    with pytest.raises(AnalysisError, match="Missing experimental result coverage"):
        prose_scope(replace(reading, reader_explanation=ReaderExplanation(core_thesis=[
            ReaderExplanationParagraph("Baseline takes 7 seconds.", ["baseline"])])), catalog)
    for invalid in (
        replace(table, binding_status="source_conflict"),
        replace(table, observations=[ExperimentalObservation("Baseline", "7")]),
        replace(table, evidence=[EvidenceAnchor(url, caption, location="another page")]),
        replace(table, source_label="Table 2"),
    ):
        with pytest.raises(AnalysisError, match="Missing experimental result coverage"):
            prose_scope(replace(reading, experimental_results=[invalid]), catalog)
    with pytest.raises(AnalysisError, match="Missing experimental result coverage"):
        prose_scope(reading, {"experiment_interpretation": ["baseline"]})
    with pytest.raises(AnalysisError, match="Missing experimental result coverage"):
        prose_scope(replace(reading, evaluation_context=EvaluationContext(claim_references={
            "available_inputs": ["baseline"], "outcome_measurement": ["timing"]})), catalog)
    for text in ("Table 1. Latency in 2 of 3 trials\nassuming $0.003 per minute.",
                 "Table 1. Measured latency\nwas 264 ms\nper image.",
                 "Table 1: Error\nwhen averaged\nover 25 draws\nof the labels.",
                 "Table 1. Prices\nas of Sept. 11,\n2026, per minute.",
                 "Table 1: Results averaged\nover 25 draws\nof the labels.",
                 "Table 1: Results averaged\nover 25\ndraws of the labels."):
        wrapped = EvidenceAnchor(url, text)
        assert replace(table, evidence=[wrapped]).is_caption_only(
            replace(units[0], evidence=[wrapped]))
    grid = "\nsystem price time\nalpha $10.35 242 min\nbeta $20.50 342 min"
    for quote in (caption + "\n" + row, caption + "\nSystem Price Time\nBase $10.35 242 min",
                  caption + grid + "\nLower is better.",
                  "Table 1: Latency" + grid + "\nLower is better.",
                  caption + "\nBaseline 242 ms\nLower is better.",
                  caption + "\nBaseline 7\nmeasured locally.",
                  "Table 1: Latency\nalpha 7 ms\nbeta 8 ms\nmeasured locally.",
                  "Table 1: Latency\nBaseline 7 12\nmeasured locally.",
                  caption + "\nSystem Latency\nBaseline 242 ms\nLower is better.",
                  "Table 1: Latency\nSystem Latency\nBaseline 242 ms\nLower is better.",
                  "Table 1: Latency\nBase 7 12\nLower is better.",
                  "Table 1.2: Latency.",
                  "Table 1 shows the baseline is fastest."):
        mixed = EvidenceAnchor(url, quote)
        assert not replace(table, evidence=[mixed]).is_caption_only(
            replace(units[0], evidence=[mixed]))


def test_complete_comparison_can_supply_only_verified_missing_setup() -> None:
    reading, _ = candidates()
    ids = ["setup", "mixed", "finding"]
    result = ExperimentalResult("r1", "Accuracy?", [], "accuracy", [], [], [], ids,
        [EvidenceAnchor(reading.source_url, "With full context, accuracy exceeded 80%.")],
        "text", "Results", 1, "text_bound")
    reading = replace(reading, experimental_results=[result],
        evaluation_context=EvaluationContext(claim_references={
            "available_inputs": ["setup", "mixed"], "outcome_measurement": ["mixed"]}),
        reader_explanation=ReaderExplanation(
            core_thesis=[ReaderExplanationParagraph("Accuracy exceeded 80%.", ["finding"])],
            experiment_interpretation=[ReaderExplanationParagraph("Labels came from logs.",
                                                                  ["mixed"])]))
    catalog = {"experiment_interpretation": ids}
    scoped, required = prose_scope(reading, catalog)
    paragraph, = scoped.reader_explanation.core_thesis
    assert paragraph.supporting_claim_ids == ["finding", "setup"]
    assert scoped.reader_explanation.experiment_interpretation == (
        reading.reader_explanation.experiment_interpretation
    )
    assert required == catalog and paragraph.review is None
    with pytest.raises(AnalysisError, match="Missing experimental result coverage"):
        prose_scope(reading, {"experiment_interpretation": ["mixed", "finding"]})


@pytest.mark.parametrize(("status", "covered"), [
    ("supported", ["setup", "gain"]), ("supported", ["gain"]), ("supported", ["setup"]),
    ("needs_review", ["setup", "gain"]),
])
def test_table_context_does_not_require_every_control(status: str, covered: list[str]) -> None:
    reading, _ = candidates()
    url = reading.source_url
    facts = {"setup": "Only past sessions are available.",
             "gain": "Filtering improves recall from 0.7 to 0.8.",
             "other": "A lexical baseline scores 0.6."}
    claims = [Claim(text, ClaimStatus.SUPPORTED, evidence=[EvidenceAnchor(url, text)],
                    metadata={"paper_reading": {"claim_id": cid, "section": "experiment"}})
              for cid, text in facts.items()]
    artifact = Artifact(SourceCandidate("Paper", url, SourceType.PAPER, "offline"),
                        "\n".join(facts.values()))
    result = ExperimentalResult("r1", "Recall?", [], "recall", [], [], [], list(facts),
                                claims[1].evidence, "table", "Table 1", 1, "text_bound")
    paragraph = ReaderExplanationParagraph("仅用历史会话，筛选使召回率从 0.7 升至 0.8。", ["gain"])
    reading = replace(reading, experimental_results=[result],
        evaluation_context=EvaluationContext(claim_references={
            "data_construction": [], "available_inputs": ["setup"],
            "outcome_measurement": ["gain", "other"]}),
        reader_explanation=ReaderExplanation(core_thesis=[paragraph]))
    reviewed = review_publication_facts(claims, SchemaReviewer(), model="offline",
                                        readings=[reading], artifacts=[artifact])
    provider = CoverageReviewer(status, covered)

    def review() -> ModelReviewResult:
        return model_review_publishable_claims(
            reviewed.claims, provider, model="offline", readings=[reading], artifacts=[artifact],
            analysis_claims=reviewed.claims, fact_review=reviewed, allow_partial_prose=True)

    if status != "supported" or len(covered) == 1:
        with pytest.raises(PublicationReviewError):
            review()
        return
    final = review()
    thesis, = final.readings[0].reader_explanation.core_thesis
    assert paragraph_is_public(thesis, final.claims, source_url=url)
    assert thesis.supporting_claim_ids == ["gain", "setup"]
    assert not final.readings[0].experimental_results
    assert not final.missing_coverage and not final.unconfirmed_results

    # A rejected extrapolation must not make its injected table context mandatory.
    extrapolation = ReaderExplanationParagraph("筛选能提高所有任务的召回率。", ["gain"])
    reading = replace(reading, reader_explanation=ReaderExplanation(
        core_thesis=[paragraph], experiment_interpretation=[extrapolation]))
    mixed = review()
    assert mixed.readings[0].reader_explanation.core_thesis == [thesis]
    assert mixed.omitted_sections[url] == ["experiment_interpretation"]
    assert not mixed.readings[0].experimental_results
    assert not mixed.missing_coverage and not mixed.unconfirmed_results


@pytest.mark.parametrize("joined", [False, True])
def test_only_separate_finding_survives_missing_profiling_setup(joined: bool) -> None:
    reading, _ = candidates()
    url = reading.source_url
    facts = {"base": "Both plans use the same engine.", "speed": "Total runtime halves.",
             "sample": "Profiling uses 100 rows.", "cost": "Profiling takes longer."}
    claims = [Claim(text, ClaimStatus.SUPPORTED, evidence=[EvidenceAnchor(url, text)],
                    metadata={"paper_reading": {"claim_id": cid, "section": "experiment"}})
              for cid, text in facts.items()]
    artifact = Artifact(SourceCandidate("Paper", url, SourceType.PAPER, "offline"),
                        "\n".join(facts.values()))
    results = [ExperimentalResult(cid, "Runtime?", [], cid, [], [], [], ids,
               [EvidenceAnchor(url, facts[cid])], "text", "Results", 1, "text_bound")
               for cid, ids in (("speed", ["base", "speed"]), ("cost", ["base", "sample", "cost"]))]
    thesis = ["speed", "cost"] if joined else ["speed"]
    details = [ReaderExplanationParagraph("100 rows were evaluated.", ["sample"])]
    if not joined:
        details.append(ReaderExplanationParagraph(facts["cost"], ["cost"]))
    reading = replace(reading, experimental_results=results,
        evaluation_context=EvaluationContext(claim_references={
            "available_inputs": ["base", "sample"], "outcome_measurement": ["speed", "cost"],
            "data_construction": []}),
        reader_explanation=ReaderExplanation(
            opening_context=[ReaderExplanationParagraph(facts["base"], ["base"])],
            core_thesis=[ReaderExplanationParagraph(" ".join(facts[i] for i in thesis), thesis)],
            experiment_interpretation=details))
    reviewed = review_publication_facts(claims, SchemaReviewer(), model="offline",
                                        readings=[reading], artifacts=[artifact])
    final = model_review_publishable_claims(
        reviewed.claims, CoverageReviewer("supported", thesis), model="offline",
        readings=[reading], artifacts=[artifact], analysis_claims=reviewed.claims,
        fact_review=reviewed, allow_partial_prose=True)
    body = final.readings[0].reader_explanation
    assert body.opening_context and not body.experiment_interpretation
    assert [p.text for p in body.core_thesis] == ([] if joined else [facts["speed"]])
    assert final.unconfirmed_results[url] == ({"speed", "cost"} if joined else {"cost"})


@pytest.mark.parametrize("limit_is_outcome", [False, True])
def test_missing_setup_preserves_only_independent_context(limit_is_outcome: bool) -> None:
    reading, _ = candidates()
    url = reading.source_url
    facts = {
        "method": ("solution", "The engine compiles queries."),
        "limit": ("limitations", "Compilation requires supplied templates."),
        "setup": ("experiment", "The benchmark uses set queries."),
        "score": ("experiment", "Compiled answers agree with SQL."),
    }
    units = [ClaimUnit(section, "fact", text, [EvidenceAnchor(url, text)], cid)
             for cid, (section, text) in facts.items()]
    artifact = Artifact(SourceCandidate("Paper", url, SourceType.PAPER, "offline"),
                        "\n".join(u.text for u in units))
    result = ExperimentalResult("r1", "Agreement?", [], "accuracy", [], [], [], list(facts),
                                units[-1].evidence, "text", "Results", 1, "text_bound")
    reading = replace(reading, claim_units=units, experimental_results=[result],
        evaluation_context=EvaluationContext(claim_references={
            "data_construction": ["setup"], "available_inputs": [],
            "outcome_measurement": ["score", "limit"] if limit_is_outcome else ["score"]}),
        reader_explanation=ReaderExplanation(
            core_thesis=[ReaderExplanationParagraph("Compiled answers agree with SQL.",
                                                     ["method", "setup", "score"])],
            opening_context=[ReaderExplanationParagraph(units[0].text, ["method"])],
            limitations_discussion=[ReaderExplanationParagraph(units[1].text, ["limit"])]))
    reviewed = review_publication_facts(reading_to_claims(reading), SchemaReviewer(),
                                        model="offline", readings=[reading], artifacts=[artifact])
    final = model_review_publishable_claims(
        reviewed.claims, CoverageReviewer("supported", ["score"]), model="offline",
        readings=[reading], artifacts=[artifact], analysis_claims=reviewed.claims,
        fact_review=reviewed, allow_partial_prose=True)
    body = final.readings[0].reader_explanation
    assert body.opening_context
    assert bool(body.limitations_discussion) == (not limit_is_outcome)
    assert not body.core_thesis and not final.readings[0].experimental_results
    assert final.unconfirmed_results[url] == {"r1"}
    assert set(final.missing_coverage[url]) == (
        {"setup", "score", "limit"} if limit_is_outcome else {"setup", "score"})


@pytest.mark.parametrize("explicit", [False, True])
def test_shared_control_after_another_table_is_withdrawn(explicit: bool) -> None:
    reading, _ = candidates()
    url = reading.source_url
    facts = {"gain": "Filtering scores 0.8.", "other": "Rewriting scores 0.9.",
             "control": "The baseline scores 0.6.", "disputed": "Dense retrieval scores 0.5."}
    claims = [Claim(text, ClaimStatus.SUPPORTED, evidence=[EvidenceAnchor(url, text)],
                    metadata={"paper_reading": {"claim_id": cid, "section": "experiment"}})
              for cid, text in facts.items()]
    artifact = Artifact(SourceCandidate("Paper", url, SourceType.PAPER, "offline"),
                        "\n".join(facts.values()))
    tables = [ExperimentalResult("r1", "Recall?", [], "recall", [], [], [], ["gain", "control"],
                                 claims[0].evidence, "table", "Table 1", 1, "text_bound"),
              ExperimentalResult("r2", "Recall?", [], "recall", [], [], [],
                                 ["other", "disputed", "control"], claims[1].evidence,
                                 "table", "Table 2", 2, "text_bound")]
    control = ["control"] if explicit else []
    reading = replace(reading, experimental_results=tables,
        evaluation_context=EvaluationContext(claim_references={
            "data_construction": [], "available_inputs": [], "outcome_measurement": list(facts)}),
        reader_explanation=ReaderExplanation(
            core_thesis=[ReaderExplanationParagraph(facts["gain"], ["gain", *control])],
            experiment_interpretation=[
                ReaderExplanationParagraph(facts["disputed"], ["disputed"]),
                ReaderExplanationParagraph("Rewriting scores 0.9 vs 0.6.", ["other", *control])]))
    reviewed = review_publication_facts(claims, SchemaReviewer(), model="offline",
                                        readings=[reading], artifacts=[artifact])

    def review() -> ModelReviewResult:
        # Only the withdrawn second table explains the shared control.
        return model_review_publishable_claims(
            reviewed.claims, CoverageReviewer("supported", ["gain"]), model="offline",
            readings=[reading], artifacts=[artifact], analysis_claims=reviewed.claims,
            fact_review=reviewed, allow_partial_prose=True)

    if explicit:
        with pytest.raises(PublicationReviewError):
            review()
        return
    final = review()
    thesis, = final.readings[0].reader_explanation.core_thesis
    assert thesis.supporting_claim_ids == ["gain"]
    assert not final.readings[0].experimental_results
    assert not final.readings[0].reader_explanation.experiment_interpretation
    assert final.unconfirmed_results[url] == {"r2"}
    assert set(final.missing_coverage[url]) == {"other", "disputed"}


def test_shared_metric_does_not_select_another_table_result() -> None:
    reading, _ = candidates()
    results = [ExperimentalResult(cid, "Cost?", [], "cost", [], [], [], ["metric", cid],
        [EvidenceAnchor(reading.source_url, "Average cost per task.")],
        "table", "Table 1", 1, "text_bound") for cid in ("a", "b")]
    ids = ["metric", "a", "b"]
    reading = replace(reading, experimental_results=results,
        evaluation_context=EvaluationContext(claim_references={"outcome_measurement": ids}),
        reader_explanation=ReaderExplanation(experiment_interpretation=[
            ReaderExplanationParagraph("Average cost per task on A was $1.", ["metric", "a"])]))
    scoped, required = prose_scope(reading, {"experiment_interpretation": ids})
    assert scoped.experimental_results == results[:1]
    assert required["experiment_interpretation"] == ["metric", "a"]


@pytest.mark.parametrize("independent", [True, False])
def test_incomplete_comparison_withholds_only_dependent_prose(independent: bool) -> None:
    reading, _ = candidates()
    url = reading.source_url
    facts = {"score": "Accuracy is binary.", "scale": "Fluency uses a 0–3 scale.",
             "average": "The composite score is disputed."}
    claims = [Claim(text, ClaimStatus.SUPPORTED, evidence=[EvidenceAnchor(url, text)],
                    metadata={"paper_reading": {"claim_id": cid, "section": "experiment"}})
              for cid, text in facts.items()]
    artifact = Artifact(SourceCandidate("Paper", url, SourceType.PAPER, "offline"),
                        "\n".join(facts.values()))
    score = ExperimentalResult("r1", "Accuracy?", [], "accuracy", [], [], [], ["score"],
        claims[0].evidence, "text", "Results", 1, "text_bound")
    composite = replace(score, result_id="r2", source_kind="table",
                        binding_status="source_conflict", supporting_claim_ids=list(facts))
    valid = ReaderExplanationParagraph("准确性按对错评分。", ["score"])
    disputed = ReaderExplanationParagraph("综合评分存在争议。", ["score", "average"])
    reading = replace(reading, experimental_results=[score, composite],
        evaluation_context=EvaluationContext(claim_references={
            "data_construction": [], "available_inputs": [], "outcome_measurement": list(facts)}),
        reader_explanation=ReaderExplanation(
            experiment_interpretation=[valid] if independent else [],
            limitations_discussion=[disputed]))
    provider = SchemaReviewer()

    def review() -> ModelReviewResult:
        return model_review_publishable_claims(
            claims, provider, model="offline", readings=[reading], artifacts=[artifact],
            analysis_claims=claims, allow_partial_prose=True,
            required_coverage={url: {"experiment_interpretation": list(facts)}})

    if not independent:
        with pytest.raises(AnalysisError, match="Missing experimental result coverage"):
            review()
        assert not provider.requests
        return
    result = review()
    assert [t["text"] for _, _, targets in provider.requests for t in targets.values()
            if t["kind"] == "paragraph"] == [valid.text]
    assert result.readings[0].experimental_results == [score]
    assert result.missing_coverage[url] == ["average"]
    assert result.omitted_sections[url] == ["limitations_discussion"]
    assert result.unconfirmed_results[url] == {"r2"}


@pytest.mark.parametrize("mode", [
    "saved", "confirmed", "withdrawn", "missing_input", "grouped", "conflict", "table",
])
def test_memguide_carry_and_judge_input_are_independent(mode: str) -> None:
    """Reduced Sol/Luna receipts. Only the controls change the saved coverage decisions."""
    reading, _ = candidates()
    url = reading.source_url
    facts = {
        "c12": "The CoT reasoner uses context and the task goal to identify missing slots.",
        "c24": "GPT-4 rates response quality on a 1–10 scale.",
        "c30": "The judge receives context, task goal, reference and predicted responses.",
        "c31": "Table 3 pairs FCP and MemGuide for LLaMA3-8B, Qwen-7B, Mistral-7B and GPT-4o-mini.",
        "c28": "A.I.C. averages accuracy, informativeness and coherence.",
        "c32": "GPT-4 scores are higher for MemGuide under all four settings.",
        "c52": "All four A.I.C. averages are higher for MemGuide.",
    }
    claims = [Claim(text, ClaimStatus.SUPPORTED, evidence=[EvidenceAnchor(url, text)],
                    metadata={"paper_reading": {"claim_id": cid, "section": "experiment"}})
              for cid, text in facts.items()]
    artifact = Artifact(SourceCandidate("MemGuide", url, SourceType.PAPER, "offline"),
                        "\n".join(facts.values()))
    paragraphs = [
        ReaderExplanationParagraph("思维链推理器依据上下文和任务目标识别缺失槽位。", ["c12"]),
        ReaderExplanationParagraph("系统识别缺失槽位。评分器看到上下文、目标、参考和预测回复，"
                                   "GPT-4 给出 1–10 分的质量评分。", ["c12", "c24", "c30"]),
        ReaderExplanationParagraph("表 3 分别用 LLaMA3-8B、Qwen-7B、Mistral-7B 和 GPT-4o-mini "
                                   "配对比较 FCP 与 MemGuide，四组 GPT-4 评分均更高。",
                                   ["c31", "c32"]),
        ReaderExplanationParagraph("A.I.C. 是准确性、信息量和连贯性三项的平均分。"
                                   "四种模型使用 MemGuide 后，这项均分均高于 FCP。",
                                   ["c28", "c31", "c52"]),
    ]
    # Both comparisons share the four settings. Only the first also cites the
    # method: losing that score must not erase the independently covered method.
    results = [ExperimentalResult(rid, "How do the systems compare?", [], metric, [], [], [],
                                  ids, [EvidenceAnchor(url, facts[ids[-1]])],
                                  "text", "Table 3", None, "text_bound")
               for rid, metric, ids in (("r3", "GPT-4", ["c12", "c31", "c32"]),
                                        ("r23", "A.I.C.", ["c28", "c31", "c52"]))]
    grouped = mode in {"grouped", "conflict", "table"}
    if grouped:
        # Only independent text findings can outlive a withheld sibling.
        results = [replace(
            results[0], supporting_claim_ids=["c12", "c31", "c32", "c52"],
            source_kind="table" if mode == "table" else "text",
            binding_status="source_conflict" if mode == "conflict" else "text_bound",
        )]
    context = EvaluationContext(claim_references={
        "available_inputs": ["c12"], "data_construction": [],
        "outcome_measurement": ["c31", "c32", "c28", "c52"]})
    reading = replace(reading, experimental_results=results, evaluation_context=context,
        reader_explanation=ReaderExplanation(
            solution_walkthrough=paragraphs[:1], experiment_interpretation=paragraphs[1:]))
    covered = [["c12"], ["c24"], ["c31", "c32"], ["c28", "c52"]]
    if mode in {"confirmed", "withdrawn"}:
        covered[1].append("c30")
    statuses = ["supported", "supported", "supported", "supported"]
    if mode == "saved" or grouped:
        statuses[3] = "needs_review"
    if mode == "withdrawn":
        statuses[2] = "unsupported"
    sections = ["solution_walkthrough.1", "experiment_interpretation.1",
                "experiment_interpretation.2", "experiment_interpretation.3"]
    provider = Composer({
        "decisions": [{"claim_index": i, "status": "supported", "reason": "Offline control."}
                      for i in range(1, len(facts) + 1)],
        "explanation_decisions": [
            {"paragraph_id": f"p1.{name}", "status": status, "covered_claim_ids": ids,
             "reason": "No decisions may be inferred from this text: c12 c30 c31."}
            for name, status, ids in zip(sections, statuses, covered, strict=True)],
    })
    result = model_review_publishable_claims(
        claims, provider, model="offline", readings=[reading], artifacts=[artifact],
        analysis_claims=claims, allow_partial_prose=True, required_coverage={url: {
            "solution_walkthrough": ["c12"], "experiment_interpretation": list(facts)}})
    assert len(provider.requests) == 1
    assert result.readings[0].reader_explanation.solution_walkthrough[0].text == paragraphs[0].text
    public = [p.text for p in result.readings[0].reader_explanation.experiment_interpretation
              if paragraph_is_public(p, result.claims, source_url=url)]
    assert paragraphs[1].text in public
    assert (paragraphs[2].text in public) == (mode not in {"withdrawn", "conflict", "table"})
    assert (paragraphs[3].text in public) == (mode in {"confirmed", "missing_input"})
    if grouped:
        missing = {"c30", "c28", "c52"}
        if mode != "grouped":
            missing.update({"c31", "c32"})
        assert set(result.missing_coverage[url]) == missing
        assert not result.readings[0].experimental_results
        return
    assert set(result.missing_coverage.get(url, ())) == {
        "saved": {"c30", "c28", "c52"}, "confirmed": set(), "missing_input": {"c30"},
        "withdrawn": {"c31", "c32", "c28", "c52"},
    }[mode]
    assert [r.result_id for r in result.readings[0].experimental_results] == {
        "saved": ["r3"], "confirmed": ["r3", "r23"], "missing_input": ["r3", "r23"],
        "withdrawn": [],
    }[mode]


@pytest.mark.parametrize("summary_first", [True, False])
def test_summary_requires_coverage_in_the_same_paper(summary_first: bool) -> None:
    reading, claim = candidates()
    first, other = reading.source_url, "https://example.org/other"
    setup = ReaderExplanationParagraph("作者评估了 12 个模拟用户。", ["c1"])
    reference = ReaderExplanationParagraph("实验使用了模拟用户。", ["c1"])
    summary = "opening_context" if summary_first else "reader_takeaway"
    papers = [replace(reading, source_url=url, reader_explanation=ReaderExplanation(
        experiment_interpretation=[setup], **{summary: [reference]})) for url in (first, other)]
    claims = [replace(claim, evidence=[replace(claim.evidence[0], source_url=url)])
              for url in (first, other)]
    artifacts = [Artifact(SourceCandidate("Paper", url, SourceType.PAPER, "offline"),
                          claim.evidence[0].quote) for url in (first, other)]
    provider = Composer({
        "decisions": [{"claim_index": i, "status": "supported", "reason": "Offline fact."}
                      for i in (1, 2)],
        "explanation_decisions": [
            {"paragraph_id": f"p{i}.{section}.1", "reason": "Offline control.",
             "status": "supported" if (i, j) != (2, 1) else "needs_review",
             "covered_claim_ids": ["c1"] if j == 1 else []}
            for i in (1, 2) for j, section in enumerate(
                ("experiment_interpretation", summary), 1)],
    })
    with pytest.raises(AnalysisError, match="omitted reviewed context coverage.*c1") as error:
        model_review_publishable_claims(claims, provider, model="offline", readings=papers,
            artifacts=artifacts, analysis_claims=claims, required_coverage={
                url: {"experiment_interpretation": ["c1"]} for url in (first, other)})
    a, b = error.value.readings
    assert paragraph_is_public(getattr(a.reader_explanation, summary)[0],
                               error.value.claims, source_url=first)
    assert not paragraph_is_public(getattr(b.reader_explanation, summary)[0],
                                   error.value.claims, source_url=other)


def test_batch_cache_accepts_shared_coverage_only_from_supported_same_paper() -> None:
    target = {"kind": "paragraph", "source_url": "paper-a", "supporting_claim_ids": ["c1"],
              "required_covered_claim_ids": ["c1"]}
    batch = ReviewTargets({"intro": target, "detail": dict(target)})
    decisions = {"intro": {"status": "supported", "reason": "Summary", "covered_claim_ids": []},
                 "detail": {"status": "supported", "reason": "Setup", "covered_claim_ids": ["c1"]}}
    raw = json.dumps({"decisions": decisions})
    assert batch.cacheable(raw)
    decisions["detail"]["status"] = "needs_review"
    assert not batch.cacheable(json.dumps({"decisions": decisions}))
    batch.targets["detail"]["source_url"] = "paper-b"
    assert not batch.cacheable(raw)


def test_cache_can_reuse_valid_abstention_without_publishing(tmp_path) -> None:
    provider = CoverageReviewer("needs_review", ["c3"])
    cache = CachedLLMProvider(provider, cache_dir=tmp_path, task_name="verifier")
    for _ in range(2):
        with pytest.raises(AnalysisError, match="Final report omitted reviewed context coverage"):
            run_review(cache)
    assert len(provider.requests) == 1 and cache.hit_count == 1
