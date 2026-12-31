"""Evaluation roles index one factual ledger instead of paraphrased context claims."""

import copy
import json
from dataclasses import replace
from pathlib import Path

import pytest
from method_contract_controls import Reading, Reviewing, Writing, control
from reader_fixtures import SequenceProvider, _artifact, _claim_units_fixture

from research_radar.analysis import reading_review
from research_radar.analysis.deep_reading import DeepReadingResult
from research_radar.analysis.experimental_results import ExperimentalResult
from research_radar.analysis.localization import localization_failed, localize_report_content
from research_radar.analysis.paper_reading import (
    ReaderContextError,
    model_paper_reading_with_attempts,
    parse_paper_reading,
    reading_to_claims,
    reading_to_dict,
)
from research_radar.analysis.reader_schema import paper_reading_response_schema
from research_radar.analysis.reading_review import context_coverage_requirements
from research_radar.config import parse_config
from research_radar.exceptions import AnalysisError
from research_radar.models import Artifact, ClaimStatus
from research_radar.pipeline import daily, paper

DIMENSIONS = ("data_construction", "available_inputs", "outcome_measurement")


def indexed_fixture() -> dict:
    payload = json.loads(_claim_units_fixture(["Memory benchmark fixture."] * 3))
    body = payload["deep_readings"]
    for unit, identity in zip(body["claim_units"], ("c23", "c24", "c25"), strict=True):
        unit["claim_id"] = identity
        unit["method"] = None
    body["problem_solution"]["mechanism"] = "Memory benchmark fixture."
    body["method_flow"] = {"operations": [], "links": [], "gaps": []}
    body["evaluation_context"] = {"data_construction": [], "available_inputs": ["c23"],
                                  "outcome_measurement": ["c23", "c24", "c25"]}
    return payload


def test_reader_schema_indexes_claim_ids_not_a_second_text_and_evidence_list() -> None:
    body = paper_reading_response_schema()["properties"]["deep_readings"]["items"]["properties"]
    assert "evaluation_context" not in body
    fact, other = body["claim_units"]["items"]["anyOf"]
    roles = fact["properties"]["evaluation_roles"]
    assert roles["type"] == "array"
    assert set(roles["items"]["enum"]) == set(DIMENSIONS)
    assert "evaluation_roles" in fact["required"]
    assert "evaluation_roles" not in other["properties"]
    assert other["additionalProperties"] is False


def test_metrics_covered_by_atomic_facts_do_not_create_a_second_summary_target() -> None:
    payload = indexed_fixture()
    reading = parse_paper_reading(json.dumps(payload), _artifact())
    claims = reading_to_claims(reading, include_context_claims=True)
    assert [c.metadata["paper_reading"]["claim_id"] for c in claims] == ["c23", "c24", "c25"]
    required = context_coverage_requirements(claims, source_url=reading.source_url,
                                            evaluation_context=reading.evaluation_context)
    assert required == {"experiment_interpretation": ["c23", "c24", "c25"]}
    assert reading_to_dict(reading)["evaluation_context"] == payload["deep_readings"][
        "evaluation_context"]


@pytest.mark.parametrize("bad", [["missing"], ["c23", "c23"], ["c23", 1], [""], "c23"])
def test_invalid_role_references_are_not_guessed_or_coerced(bad: object) -> None:
    payload = indexed_fixture()
    payload["deep_readings"]["evaluation_context"]["outcome_measurement"] = bad
    with pytest.raises(AnalysisError, match="[Ee]valuation"):
        parse_paper_reading(json.dumps(payload), _artifact())


@pytest.mark.parametrize("bad", ["interpretation", "missing_evidence", "implicit_id", "dropped"])
def test_role_reference_requires_an_explicit_existing_anchored_fact(bad: str) -> None:
    payload = indexed_fixture()
    unit = payload["deep_readings"]["claim_units"][0]
    if bad == "interpretation":
        unit["claim_kind"] = "interpretation"
    elif bad == "missing_evidence":
        unit["evidence"] = []
    elif bad == "implicit_id":
        unit.pop("claim_id")
        payload["deep_readings"]["evaluation_context"]["available_inputs"] = ["legacy-c1"]
    else:
        unit["text"] = ""
    with pytest.raises(AnalysisError, match="[Ee]valuation"):
        parse_paper_reading(json.dumps(payload), _artifact())


def test_mixed_legacy_assertions_and_new_role_ids_are_not_implicitly_merged() -> None:
    payload = indexed_fixture()
    payload["deep_readings"]["evaluation_context"]["data_construction"] = [
        {"text": "Memory benchmark fixture.", "evidence": [{"quote": "Memory benchmark fixture."}]}]
    with pytest.raises(AnalysisError, match="[Ee]valuation"):
        parse_paper_reading(json.dumps(payload), _artifact())


def test_unknown_role_reference_stops_reader_once_without_a_json_repair_request() -> None:
    payload = indexed_fixture()
    payload["deep_readings"]["evaluation_context"]["outcome_measurement"] = ["unknown"]
    provider = SequenceProvider([json.dumps(payload)])
    with pytest.raises(AnalysisError, match="[Ee]valuation"):
        model_paper_reading_with_attempts(_artifact(), provider, model="fake-reader")
    assert len(provider.messages) == 1


def _inline_roles_fixture() -> dict:
    payload = indexed_fixture()
    body = payload["deep_readings"]
    roles = body.pop("evaluation_context")
    for unit in body["claim_units"]:
        unit["evaluation_roles"] = [role for role, ids in roles.items()
                                    if unit["claim_id"] in ids]
    return payload


def test_repeated_inline_role_does_not_change_the_reading_or_coverage() -> None:
    payload = _inline_roles_fixture()
    baseline = SequenceProvider([json.dumps(payload)])
    expected = model_paper_reading_with_attempts(_artifact(), baseline, model="fake-reader")
    unit = payload["deep_readings"]["claim_units"][0]
    unit["evaluation_roles"].append("available_inputs")
    reader = SequenceProvider([json.dumps(payload)])
    actual = model_paper_reading_with_attempts(_artifact(), reader, model="fake-reader")
    assert actual.reading == expected.reading
    assert len(reader.messages) == 1
    claims = reading_to_claims(actual.reading)
    assert context_coverage_requirements(
        claims, source_url=actual.reading.source_url,
        evaluation_context=actual.reading.evaluation_context,
    ) == {"experiment_interpretation": ["c23", "c24", "c25"]}


@pytest.mark.parametrize("kind", ["interpretation", "limitation"])
def test_empty_roles_on_nonfact_are_equivalent_to_omitting_the_field(kind: str) -> None:
    payload = _inline_roles_fixture()
    unit = payload["deep_readings"]["claim_units"][1]
    unit["claim_kind"] = kind
    unit.pop("evaluation_roles")
    artifact = _artifact()
    baseline = SequenceProvider([json.dumps(payload)])
    expected = model_paper_reading_with_attempts(artifact, baseline, model="fake-reader")

    unit["evaluation_roles"] = []
    reader = SequenceProvider([json.dumps(payload)])
    actual = model_paper_reading_with_attempts(artifact, reader, model="fake-reader")
    assert actual.reading == expected.reading
    assert reading_to_claims(actual.reading) == reading_to_claims(expected.reading)
    assert len(reader.messages) == 1


@pytest.mark.parametrize(("case", "reason", "shape"), [
    ("missing", "is required on facts", ""),
    ("not_array", "must be an array", "roles_type=NoneType"),
    ("unknown", "contains an unknown role", "roles_type=list, roles_count=4"),
    ("wrong_kind", "is only allowed on facts", "roles_type=list, roles_count=1"),
    ("nonfact_null", "is only allowed on facts", "roles_type=NoneType"),
    ("nonfact_object", "is only allowed on facts", "roles_type=dict"),
    ("missing_kind", "is only allowed on facts", "roles_type=list, roles_count=0"),
    ("unanchored", "requires an explicit anchored fact", "roles_type=list, roles_count=3"),
])
def test_invalid_inline_role_keeps_diagnostics_when_reader_stops(
    case: str, reason: str, shape: str,
) -> None:
    payload = _inline_roles_fixture()
    unit = payload["deep_readings"]["claim_units"][0]
    if case == "missing":
        unit.pop("evaluation_roles")
    elif case == "not_array":
        unit["evaluation_roles"] = None
    elif case == "unknown":
        unit["evaluation_roles"].extend(["available_inputs", "unknown-role-marker"])
    elif case in {"wrong_kind", "nonfact_null", "nonfact_object"}:
        unit["claim_kind"] = "interpretation"
        unit["evaluation_roles"] = {
            "wrong_kind": ["available_inputs"], "nonfact_null": None, "nonfact_object": {},
        }[case]
    elif case == "missing_kind":
        unit.pop("claim_kind")
        unit["evaluation_roles"] = []
    else:
        unit["evidence"] = []
        unit["evaluation_roles"].append("available_inputs")
    attempt_count = 1 if case == "unanchored" else 2
    reader = SequenceProvider([json.dumps(payload)] * attempt_count)
    with pytest.raises(ReaderContextError, match=reason) as exc:
        model_paper_reading_with_attempts(_artifact(), reader, model="fake-reader")
    assert "claim_units[0].evaluation_roles" in str(exc.value)
    if shape:
        assert shape in str(exc.value)
    assert "unknown-role-marker" not in str(exc.value)
    assert len(reader.messages) == attempt_count
    attempts = exc.value.reader_attempts
    assert [attempt["attempt_index"] for attempt in attempts] == list(range(1, attempt_count + 1))
    assert all(attempt["error_message"] == str(exc.value) for attempt in attempts)


def test_reader_retries_a_misplaced_experiment_label_with_the_validation_error() -> None:
    payload = _inline_roles_fixture()
    unit = payload["deep_readings"]["claim_units"][0]
    invalid = copy.deepcopy(payload)
    invalid["deep_readings"]["claim_units"][0]["claim_kind"] = "interpretation"
    reader = SequenceProvider([json.dumps(invalid), json.dumps(payload)])

    result = model_paper_reading_with_attempts(_artifact(), reader, model="fake-reader")

    assert len(reader.messages) == 2
    assert "claim_units[0].evaluation_roles is only allowed on facts" in (
        reader.messages[1][-1].content
    )
    assert [attempt.status for attempt in result.attempts] == ["failed", "succeeded"]
    assert result.reading.claim_units[0].claim_kind == "fact"
    assert result.reading.evaluation_context.claim_references["available_inputs"] == [
        unit["claim_id"]
    ]


def test_fresh_output_cannot_use_legacy_context_assertions_instead_of_ids() -> None:
    payload = indexed_fixture()
    payload["deep_readings"]["evaluation_context"] = {key: [
        {"text": "Memory benchmark fixture.", "evidence": [{"quote": "Memory benchmark fixture."}]}]
        for key in DIMENSIONS}
    provider = SequenceProvider([json.dumps(payload)])
    with pytest.raises(AnalysisError, match="[Ee]valuation"):
        model_paper_reading_with_attempts(_artifact(), provider, model="fake-reader")
    assert len(provider.messages) == 1


def test_role_index_does_not_create_or_transfer_fact_approval() -> None:
    reading = parse_paper_reading(json.dumps(indexed_fixture()), _artifact())
    claims = reading_to_claims(reading)
    assert all("fact_review" not in c.metadata for c in claims)
    rejected = [replace(claims[0], status="needs_review"), *claims[1:]]
    with pytest.raises(AnalysisError, match="[Ee]valuation"):
        context_coverage_requirements(rejected, source_url=reading.source_url,
                                      evaluation_context=reading.evaluation_context)


def test_chinese_assembly_distinguishes_role_hint_from_incomplete_comparison() -> None:
    reading = parse_paper_reading(json.dumps(indexed_fixture()), _artifact())
    claims = reading_to_claims(reading)
    approved = claims[1:]
    method_only = replace(reading, claim_units=[
        replace(unit, section="solution") for unit in reading.claim_units
    ])
    without_experiment = reading_review.plan_publication_reading(
        approved, method_only, source_claims=claims,
    )
    assert not without_experiment.gaps
    assert without_experiment.required["experiment_interpretation"] == ["c24", "c25"]
    comparison = ExperimentalResult("r1", "", [], "", [], [], [], ["c23", "c24"],
                                    [], "text", "", None, "text_bound")
    reading = replace(reading, experimental_results=[comparison])
    blocked = reading_review.plan_publication_reading(approved, reading, source_claims=claims)
    assert blocked.gaps == {"missing_result_ids": ("r1",)}
    assert "c23" not in blocked.required["experiment_interpretation"]
    independent = replace(comparison, supporting_claim_ids=["c24"])
    reading = replace(reading, experimental_results=[independent])
    unresolved = reading_review.plan_publication_reading(approved, reading, source_claims=claims)
    assert unresolved.gaps == {"unscoped_evaluation_claim_ids": ("c23",)}
    assert "c24" in unresolved.required["experiment_interpretation"]


def test_old_context_stays_old_without_assigning_equivalent_atomic_ids() -> None:
    payload = indexed_fixture()
    context = {key: [] for key in DIMENSIONS}
    context["outcome_measurement"] = [{"text": "Memory benchmark fixture.",
        "evidence": [{"quote": "Memory benchmark fixture."}]}]
    payload["deep_readings"]["evaluation_context"] = copy.deepcopy(context)
    reading = parse_paper_reading(json.dumps(payload), _artifact())
    saved = reading_to_dict(reading)["evaluation_context"]
    assert saved["outcome_measurement"][0]["text"] == context["outcome_measurement"][0]["text"]
    assert saved["outcome_measurement"][0]["evidence"][0]["quote"] == "Memory benchmark fixture."
    assert reading.evaluation_context.claim_references is None


def paper_control(name: str) -> tuple[Artifact, dict, dict, dict]:
    """Assign explicit editorial evaluation roles to the existing two-paper controls."""
    artifact, response, chinese = control(name)
    roles = ({"data_construction": ["m1"], "available_inputs": ["m5", "e1"],
              "outcome_measurement": ["m6", "e2"]} if name == "memconflict" else
             {"data_construction": ["e1"], "available_inputs": ["m1", "m4"],
              "outcome_measurement": ["e2"]})
    body = response["deep_readings"]
    body.pop("evaluation_context", None)
    for unit in body["claim_units"]:
        if unit["claim_kind"] == "fact":
            unit["evaluation_roles"] = [role for role, ids in roles.items()
                                        if unit["claim_id"] in ids]
    return artifact, response, chinese, roles


@pytest.mark.parametrize("entry", ["paper", "daily"])
@pytest.mark.parametrize("case", [
    "supported", "verifier_rejected", "missing_bound", "unbound", "unrelated",
])
def test_english_indexed_conditions_reach_verifier_and_require_approval(
    entry: str, case: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    artifact, response, _, roles = paper_control("memconflict")
    artifact = replace(artifact, source=replace(artifact.source, score=1,
        summary="Agent memory retrieval and evaluation with source-grounded methods."))
    body = response["deep_readings"]
    locally_unavailable = {
        "missing_bound": "e2", "unbound": "e2", "unrelated": "e3",
    }.get(case)
    if case != "unbound":
        _add_comparison(response)
    body["reader_explanation"] = {"solution_walkthrough": [
        {"text": unit["text"], "supporting_claim_ids": [unit["claim_id"]]}
        for unit in body["claim_units"]
        if unit["claim_id"] != locally_unavailable]}
    order: list[str] = []

    class Reviewer(Reviewing):
        def complete_with_schema(self, *args, **kwargs):
            result = super().complete_with_schema(*args, **kwargs)
            if case != "verifier_rejected":
                return result
            decisions = json.loads(result.content)
            key, = [key for key, target in self.requests[-1][2].items()
                    if target["kind"] == "fact" and target["claim_id"] == "e2"]
            decisions["decisions"][key]["status"] = "needs_review"
            return replace(result, content=json.dumps(decisions))

    class Connector:
        name = "offline"

        def discover(self, _context):
            return [artifact.source]

    config = parse_config({"topics": [{"id": "memory", "queries": ["agent memory"]}]})
    module = paper if entry == "paper" else daily
    monkeypatch.setattr(module, "ingest_source", lambda *_: artifact)
    if locally_unavailable:
        deep_read = module.run_artifact_deep_reading

        def read_with_rejected_anchor(*args: object, **kwargs: object) -> DeepReadingResult:
            result = deep_read(*args, **kwargs)
            return replace(result, claims=[
                replace(claim, status=ClaimStatus.NEEDS_REVIEW, metadata={
                    **claim.metadata, "anchor_resolution": {"status": "needs_review"},
                }) if claim.metadata["paper_reading"]["claim_id"] == locally_unavailable
                else claim
                for claim in result.claims
            ])

        monkeypatch.setattr(module, "run_artifact_deep_reading", read_with_rejected_anchor)
    reader, verifier = Reading(response, order), Reviewer(order)
    options = dict(verifier=verifier, verifier_model="offline", language="en")

    def execute() -> Path:
        if entry == "paper":
            return paper.run_paper(tmp_path, config, "memory", artifact.source.url,
                                   reader, model="offline", **options)
        return daily.run_daily(tmp_path, config, "memory", [Connector()], deep_reader=reader,
            deep_model="offline", deep_limit=1, figure_extractor=lambda *_: [], **options)

    if case in {"verifier_rejected", "missing_bound"}:
        error = ("omitted reviewed context coverage" if case == "verifier_rejected"
                 else "Experimental result has unavailable or ambiguous factual support")
        with pytest.raises(AnalysisError, match=error):
            execute()
        assert not list(tmp_path.rglob("paper.md"))
        assert not list(tmp_path.rglob("article_draft.json"))
    else:
        run = execute()
        report = (run / ("paper.md" if entry == "paper" else "wechat.html")).read_text()
        assert body["reader_explanation"]["solution_walkthrough"][0]["text"] in report
        condition = next(unit["text"] for unit in body["claim_units"] if unit["claim_id"] == "e2")
        assert (condition in report) == (case != "unbound")
        if case == "unrelated":
            unrelated = next(unit["text"] for unit in body["claim_units"]
                             if unit["claim_id"] == "e3")
            assert unrelated not in report
    if case == "missing_bound":
        assert order == ["reader"]
        return
    assert order == ["reader", "review"]
    manifest = verifier.requests[0][2]
    required = {identity for target in manifest.values()
                for identity in target.get("required_covered_claim_ids", [])}
    expected = {identity for ids in roles.values() for identity in ids}
    if locally_unavailable:
        expected.discard(locally_unavailable)
        assert locally_unavailable not in required
    assert expected <= required


@pytest.mark.parametrize("name", ["memconflict", "memguide"])
def test_indexed_reader_to_final_chinese_uses_one_fact_ledger(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    artifact, response, chinese, roles = paper_control(name)
    order = []
    verifier = Reviewing(order)
    writer = Writing(chinese, order)
    monkeypatch.setattr(paper, "ingest_source", lambda *_: artifact)
    run = paper.run_paper(tmp_path, parse_config({"topics": [{"id": "memory",
        "queries": ["agent memory"]}]}), "memory", artifact.source.url,
        Reading(response, order), model="offline", verifier=verifier, verifier_model="offline",
        localizer=writer, localization_model="offline", language="zh")
    assert order == ["reader", "review", "writer", "review"]
    ids = {t["claim_id"] for t in verifier.requests[0][2].values() if t["kind"] == "fact"}
    assert ids == {u["claim_id"] for u in response["deep_readings"]["claim_units"]}
    assert not any(i.startswith("context-") for i in ids)
    body = (run / "paper.md").read_text().split("## 证据链")[0]
    assert all(s in body for s in (("top-3", "宏平均") if name == "memconflict"
                                  else ("Mistral-7B", "0.73", "0.80", "2.52", "1.21")))
    assert "## 方法与机制" in body and "## 局限与未来工作" in body
    saved = json.loads((run / "readings.jsonl").read_text().splitlines()[0])
    assert saved["evaluation_context"] == roles


@pytest.mark.parametrize("bad", ["missing", "foreign_source", "ambiguous"])
def test_coverage_never_borrows_another_sources_or_duplicate_fact(bad: str) -> None:
    reading = parse_paper_reading(json.dumps(indexed_fixture()), _artifact())
    claims = reading_to_claims(reading)
    if bad == "missing":
        claims = claims[1:]
    elif bad == "foreign_source":
        claims[0] = replace(claims[0], evidence=[
            replace(claims[0].evidence[0], source_url="https://other.test/paper")])
    else:
        claims.append(claims[0])
    with pytest.raises(AnalysisError, match="Evaluation context"):
        context_coverage_requirements(claims, source_url=reading.source_url,
                                      evaluation_context=reading.evaluation_context)


def test_no_eligible_facts_cannot_skip_required_context_or_call_writer() -> None:
    reading = parse_paper_reading(json.dumps(indexed_fixture()), _artifact())
    claims = [replace(c, status="needs_review") for c in reading_to_claims(reading)]
    writer = SequenceProvider([])
    result = localize_report_content(readings=[reading], claims=claims, sources=[],
        provider=writer, model="offline", language="zh", verified_facts=True)
    assert localization_failed(result)
    assert "Evaluation context" in result.attempts[0].error_message
    assert not writer.messages


@pytest.mark.parametrize(("stage", "comparison", "section"), [
    ("facts", True, "experiment"),
    ("facts", False, "experiment"),
    ("facts", False, "experiments"),
    ("facts", False, "evaluation"),
    ("uncited", True, "experiment"),
    ("unstated", True, "experiment"),
    ("final", True, "experiment"),
    ("unrelated", False, "evaluation"),
])
def test_required_indexed_fact_cannot_be_overruled_by_approved_chinese_paragraphs(
    stage: str, comparison: bool, section: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    artifact, response, chinese, _ = paper_control("memconflict")
    for unit in response["deep_readings"]["claim_units"]:
        if unit["section"] == "experiment":
            unit["section"] = section
    if comparison:
        _add_comparison(response)
    rejected = "e3" if stage == "unrelated" else "e2"
    if stage in {"uncited", "unstated"}:
        paragraph = chinese["reader_explanation"]["experiment_interpretation"][0]
        paragraph["supporting_claim_ids"].remove("e1")
        if stage == "unstated":
            paragraph["text"] = "总体分数按冲突类型做宏平均。"
    if stage in {"facts", "unrelated"}:
        omitted = {rejected, "e1"} if comparison else {rejected}
        chinese["claims"] = [c for c in chinese["claims"] if c["claim_id"] not in omitted]
        paragraph = chinese["reader_explanation"]["experiment_interpretation"][0]
        paragraph["supporting_claim_ids"] = [i for i in paragraph["supporting_claim_ids"]
                                              if i not in omitted]
        paragraph["text"] = (
            "黑盒检查答案，白盒检查检索和排序。"
            + ("" if comparison else "白盒默认取 top-3 条记忆。")
            + ("总体分数采用宏平均。" if stage == "unrelated"
               else "作者报告，没有系统在所有指标和冲突类型上占优。")
        )
    order: list[str] = []

    class Reviewer(Reviewing):
        def complete_with_schema(self, *args, **kwargs):
            result = super().complete_with_schema(*args, **kwargs)
            final = stage in {"uncited", "unstated", "final"}
            if len(self.requests) != (2 if final else 1):
                return result
            field, identity = (("paragraph_id", "p1.experiment_interpretation.1")
                               if final else ("claim_id", rejected))
            targets = self.requests[-1][2]
            key, = [k for k, target in targets.items() if target.get(field) == identity]
            decisions = json.loads(result.content)
            if stage in {"uncited", "unstated"}:
                assert "e1" in targets[key]["required_covered_claim_ids"]
                if stage == "unstated":
                    decisions["decisions"][key]["covered_claim_ids"].remove("e1")
            else:
                decisions["decisions"][key]["status"] = "needs_review"
            return replace(result, content=json.dumps(decisions))

    monkeypatch.setattr(paper, "ingest_source", lambda *_: artifact)
    def execute() -> Path:
        return paper.run_paper(tmp_path, parse_config({"topics": [{"id": "memory",
            "queries": ["agent memory"]}]}), "memory", artifact.source.url,
            Reading(response, order), model="offline", verifier=Reviewer(order),
            verifier_model="offline", localizer=Writing(chinese, order),
            localization_model="offline", language="zh")

    if stage == "unrelated":
        run = execute()
        body = (run / "paper.md").read_text().split("## 证据链")[0]
        assert "top-3" in body and "宏平均" in body
        assert "占优" not in body
        assert order == ["reader", "review", "writer", "review"]
        assert not (run / "publication_gaps.json").exists()
        return

    run = execute()
    if stage == "uncited":
        assert order == ["reader", "review", "writer", "review"]
        assert not (run / "publication_gaps.json").exists()
        assert paragraph["text"] in (run / "paper.md").read_text()
        return
    if stage in {"final", "unstated"}:
        assert order == ["reader", "review", "writer", "review"]
        gaps = json.loads((run / "publication_gaps.json").read_text())
        assert gaps == {
            artifact.source.url: {"final_prose_sections": ["experiment_interpretation"],
                                  "uncovered_claim_ids": ["e1", "e2"],
                                  "missing_result_ids": ["comparison"]},
        }
        body = (run / "paper.md").read_text().split("## 证据链")[0]
        assert "不含未来会话" in body and "宏平均" not in body and "top-3" not in body
        return
    assert order == ["reader", "review", "amend", "writer", "review"]
    expected = ({"missing_result_ids": ["comparison"]} if comparison
                else {"unscoped_evaluation_claim_ids": ["e2"]})
    gaps = json.loads((run / "publication_gaps.json").read_text())
    assert gaps == {artifact.source.url: expected}
    assert json.loads((run / "manifest.json").read_text())["metadata"]["publication_status"] == (
        "partial"
    )
    for name in ("paper.md", "deep_reading.md"):
        body = (run / name).read_text().split("## 证据链")[0]
        assert "部分完成" in body and "占优" in body and "宏平均" not in body
        assert ("top-3" in body) is not comparison
    assert not (run / "local_review_preview.md").exists()
    assert not (run / "article_draft.json").exists()


@pytest.mark.parametrize("reject_condition", ["binding", "paragraph", "omit", "jga_only", None])
def test_final_review_keeps_only_comparisons_with_their_required_conditions(
    reject_condition: str | None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    artifact, response, chinese, _ = paper_control("memguide")
    body = response["deep_readings"]
    anchors = {unit["claim_id"]: unit["evidence"] for unit in body["claim_units"]}
    body["experimental_results"] = [
        {"result_id": "jga", "question": "How does MemGuide perform with Mistral-7B?",
         "conditions": ["Confirmation-type responses"], "metric": "JGA",
         "observations": [{"subject": "MemGuide", "value": "0.80"}],
         "comparison_scope": ["Mistral-7B reader"], "uncertainty": [],
         "supporting_claim_ids": ["e1", "e2"], "evidence": anchors["e2"],
         "source_kind": "text", "source_label": "Evaluation", "physical_page": None,
         "binding_status": "text_bound"},
        {"result_id": "single-session", "question": "What does the single-session variant keep?",
         "conditions": ["Single-session variant"], "metric": "QA memory",
         "observations": [{"subject": "Single-session variant", "value": "retained"}],
         "comparison_scope": ["Single-session variant"], "uncertainty": [],
         "supporting_claim_ids": ["l1"], "evidence": anchors["l1"],
         "source_kind": "text", "source_label": "Single-session variant", "physical_page": None,
         "binding_status": "text_bound"},
    ]
    condition = "实验使用 MS-TOD 中带有确认型回复标注的会话。"
    score = "在 Mistral-7B 设置下，MemGuide 的 JGA 从 0.73 升至 0.80。"
    independent = "单会话变体保留问答记忆，但关闭缺失槽位引导筛选。"
    chinese["reader_explanation"]["experiment_interpretation"] = [
        {"text": condition, "supporting_claim_ids": ["e1"]},
        {"text": score, "supporting_claim_ids": ["e2"]},
        {"text": independent, "supporting_claim_ids": ["l1"]},
    ]
    if reject_condition in {"jga_only", "paragraph"}:
        # The same experiment also reports DTE. The prose discusses only JGA.
        jga = next(u for u in body["claim_units"] if u["claim_id"] == "e2")
        jga["text"] = "With Mistral-7B, JGA increases from 0.73 to 0.80."
        body["claim_units"].append(dict(jga, claim_id="e3",
            text="With Mistral-7B, DTE decreases from 2.52 to 1.21."))
        result = body["experimental_results"][0]
        result["supporting_claim_ids"].append("e3")
        result["observations"].append({"subject": "MemGuide DTE", "value": "1.21"})
    if reject_condition == "omit":
        # A shared setup does not make the auxiliary measurement mandatory.
        body["experimental_results"][0]["supporting_claim_ids"].append("l1")
        chinese["reader_explanation"]["experiment_interpretation"] = [
            {"text": independent, "supporting_claim_ids": ["l1"]}]
    if reject_condition == "binding":
        body["experimental_results"][0]["supporting_claim_ids"].append("private-unknown")
        chinese["claims"] = [c for c in chinese["claims"] if c["claim_id"] not in {"e1", "e2"}]
        chinese["reader_explanation"]["experiment_interpretation"] = [
            {"text": independent, "supporting_claim_ids": ["l1"]},
        ]

    class Reviewer(Reviewing):
        def complete_with_schema(self, *args, **kwargs):
            result = super().complete_with_schema(*args, **kwargs)
            if reject_condition != "paragraph" or len(self.requests) != 2:
                return result
            decisions = json.loads(result.content)
            key, = [k for k, target in self.requests[-1][2].items()
                    if target["kind"] == "paragraph" and target["text"] == condition]
            decisions["decisions"][key]["status"] = "needs_review"
            return replace(result, content=json.dumps(decisions))

    order: list[str] = []
    monkeypatch.setattr(paper, "ingest_source", lambda *_: artifact)
    run = paper.run_paper(tmp_path, parse_config({"topics": [{"id": "memory",
        "queries": ["agent memory"]}]}), "memory", artifact.source.url,
        Reading(response, order), model="offline", verifier=Reviewer(order),
        verifier_model="offline", localizer=Writing(chinese, order),
        localization_model="offline", language="zh")

    assert order == ["reader", "review", "writer", "review"]
    for filename in ("paper.md", "deep_reading.md"):
        prose = (run / filename).read_text().split("## 证据链")[0]
        assert (score in prose) is (reject_condition in {None, "jga_only"})
        assert (condition in prose) is (reject_condition in {None, "jga_only"})
        assert independent in prose and "识别当前任务还缺哪些槽位" in prose
    final = json.loads((run / "localized_readings.jsonl").read_text())
    assert [result["result_id"] for result in final["experimental_results"]] == (
        ["single-session"] if reject_condition else ["jga", "single-session"])
    gap_path = run / "publication_gaps.json"
    if reject_condition in {"omit", "jga_only"}:
        assert not gap_path.exists()
        return
    if reject_condition == "binding":
        gaps = json.loads(gap_path.read_text())[artifact.source.url]
        assert gaps == {"invalid_result_bindings": [
            "experimental_results[0]: unknown supporting_claim_ids[2]"]}
        assert "private-unknown" not in (run / "reader_attempts.jsonl").read_text()
        assert "部分完成" in (run / "paper.md").read_text()
    elif reject_condition:
        gaps = json.loads(gap_path.read_text())[artifact.source.url]
        assert gaps == {"final_prose_sections": ["experiment_interpretation"],
                        "uncovered_claim_ids": ["e1", "e2"],
                        "missing_result_ids": ["jga"]}
        assert score in (run / "publication_candidates.jsonl").read_text()
    else:
        assert not gap_path.exists()


def _add_comparison(response: dict) -> None:
    body = response["deep_readings"]
    anchor = next(unit["evidence"] for unit in body["claim_units"] if unit["claim_id"] == "e2")
    body["experimental_results"] = [{
        "result_id": "comparison", "question": "How was the experiment evaluated?",
        "conditions": ["K=3"], "metric": "Accuracy",
        "observations": [{"subject": "Evaluation", "value": "Macro average"}],
        "comparison_scope": ["White-box evaluation"], "uncertainty": [],
        "supporting_claim_ids": ["e1", "e2"], "evidence": anchor,
        "source_kind": "text", "source_label": "Evaluation setup", "physical_page": None,
        "binding_status": "text_bound",
    }]


@pytest.mark.parametrize(("gap", "app"), [
    ("comparison", False), ("comparison", True), ("both", True), ("scope", True), ("final", True),
    ("no_prose", True), ("all_withheld", True), ("binding", True),
])
def test_daily_retains_independent_reviewed_reading_in_local_preview(
    gap: str, app: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    kept, kept_response, chinese, _ = paper_control("memguide")
    blocked, blocked_response, second, _ = paper_control("memconflict")
    if gap in {"comparison", "both", "binding"}:
        _add_comparison(blocked_response)
        # A missing comparison must not remove the method's independent input.
        result = blocked_response["deep_readings"]["experimental_results"][0]
        result["supporting_claim_ids"].append("m1")
        if gap == "binding":
            result["supporting_claim_ids"].append("unknown")
    if gap in {"comparison", "both", "scope", "binding"}:
        omitted = {"e2"} if gap == "scope" else {"e1", "e2"}
        second["claims"] = [c for c in second["claims"] if c["claim_id"] not in omitted]
        second["reader_explanation"]["experiment_interpretation"] = [{
            "text": "黑盒检查答案，白盒检查检索和排序。"
                    + ("白盒默认取 top-3 条记忆。" if gap == "scope" else "")
                    + "没有系统在所有指标和冲突类型上占优。",
            "supporting_claim_ids": ["m6", "e3"] + (["e1"] if gap == "scope" else []),
        }]
    if gap == "both":
        chinese["claims"] = [c for c in chinese["claims"] if c["claim_id"] != "e2"]
        chinese["reader_explanation"]["experiment_interpretation"] = [{
            "text": "实验使用 MS-TOD 中带有确认型回复标注的会话。",
            "supporting_claim_ids": ["e1"],
        }]
    if gap == "no_prose":
        body = blocked_response["deep_readings"]
        body["method_flow"] = {"operations": [], "links": [], "gaps": []}
        for unit in body["claim_units"]:
            if unit["claim_kind"] == "fact":
                unit["evaluation_roles"] = []
        experiment = second["reader_explanation"]["experiment_interpretation"]
        second["reader_explanation"] = {"experiment_interpretation": experiment[:1]}
    artifacts = {a.source.url: replace(a, source=replace(a.source, score=1,
        summary="Agent memory retrieval and evaluation with source-grounded methods."))
        for a in (kept, blocked)}
    order: list[str] = []

    class Connector:
        name = "offline"
        diagnostics = {
            "query_count": 2, "failed_query_count": 1,
            "queries": [{"status": "failed", "http_status": 429, "error_type": "HTTPError",
                         "query": "private-query", "error": "private-error"}],
        }

        def discover(self, _context):
            duplicate = replace(kept.source, url="https://example.org/mirror", score=0,
                                summary="Agent memory retrieval and evaluation.")
            return [a.source for a in artifacts.values()] + [duplicate]

    class Reader(Reading):
        def complete_with_schema(self, messages, **kwargs):
            if "revisions" not in kwargs["response_schema"]["properties"]:
                self.response = (blocked_response if f"URL: {blocked.source.url}" in
                                 messages[-1].content else kept_response)
            return super().complete_with_schema(messages, **kwargs)

    class Writer(Writing):
        def complete(self, messages, **kwargs):
            self.response = second if blocked.source.url in messages[-1].content else chinese
            return super().complete(messages, **kwargs)

    class Reviewer(Reviewing):
        def complete_with_schema(self, *args, **kwargs):
            result = super().complete_with_schema(*args, **kwargs)
            decisions = json.loads(result.content)
            for key, target in self.requests[-1][2].items():
                if gap == "all_withheld":
                    if target["kind"] == "paragraph":
                        decisions["decisions"][key]["status"] = "needs_review"
                    continue
                if gap in {"final", "no_prose"}:
                    experiment = second["reader_explanation"]["experiment_interpretation"][0]
                    if target.get("text") == experiment["text"]:
                        decisions["decisions"][key]["status"] = "needs_review"
                    continue
                if (gap != "binding" and target["kind"] == "fact" and target["claim_id"] == "e2"
                        and (gap == "both" or {a["source_url"] for a in target["evidence"]}
                             == {blocked.source.url})):
                    decisions["decisions"][key]["status"] = "needs_review"
            return replace(result, content=json.dumps(decisions))

    monkeypatch.setattr(daily, "ingest_source", lambda source, *_: artifacts[source.url])
    config = parse_config({"topics": [{"id": "memory", "queries": ["agent memory"]}]})
    def figures(artifacts, *_args, **_kwargs):
        return {a.source.url: [{"relative_path": "figures/original.png", "caption": a.source.title}]
                for a in artifacts}, []

    monkeypatch.setattr(daily, "extract_reading_figures", figures)
    def run() -> Path:
        return daily.run_daily(tmp_path, config, "memory", [Connector()],
            deep_reader=Reader({}, order),
            deep_model="offline", deep_limit=2, verifier=Reviewer(order), verifier_model="offline",
            localizer=Writer(chinese, order), localization_model="offline", language="zh",
            allow_local_partial=app)

    if gap == "all_withheld":
        with pytest.raises(AnalysisError, match="publication_gaps.json"):
            run()
        assert not list(tmp_path.rglob("local_review_preview.*"))
        assert not list(tmp_path.rglob("article_draft.json"))
        return
    reason = {"comparison": "实验比较依据不足", "both": "实验比较依据不足",
              "binding": "实验比较的事实引用无效",
              "scope": "实验口径未核实",
              "no_prose": "没有正文通过终审",
              "final": "终审通过的正文未完整交代必要条件"}[gap]
    if app:
        from research_radar.app_bridge.handlers import _report_summary
        from research_radar.storage.paper_ledger import LedgerReport, build_paper_ledger

        directory = run()
        report = _report_summary(directory, "2026-12-15")
        discovery = json.loads((directory / "manifest.json").read_text())["metadata"]["discovery"]
        assert discovery["connector_diagnostics"]["offline"] == {
            "query_count": 2, "failed_query_count": 1,
            "queries": [{"http_status": 429, "error_type": "HTTPError"}],
        }
        assert "private-" not in json.dumps(discovery)
        selection = json.loads((directory / "source_selection.json").read_text())
        assert selection["selected_count"] == 2
        assert {row["url"] for row in selection["ranked_sources"]
                if row["deep_selection_eligible"] and row["deep_reading_status"] == "succeeded"
                } == {kept.source.url, blocked.source.url}
        assert (directory / "sources.jsonl").is_file()
        assert not (tmp_path / "data/source_history/memory.jsonl").exists()
        count = 1 if gap == "no_prose" else 2
        assert report["partial"] and report["deep_read_count"] == count
        assert set(report["paper_titles"]) == ({kept.source.title} if count == 1
                                               else {kept.source.title, blocked.source.title})
        assert report["publishable_claim_count"] > 0
        assert blocked.source.title in report["summary"] and reason in report["summary"]
        draft = json.loads(Path(report["article_draft_path"]).read_text())
        entries = draft["sections"][1]["metadata"]["deep_reads"]
        assert all(entry["reader_citations"] for entry in entries)
        assert all(entry["figures"][0]["caption"] == entry["title"] for entry in entries)
        assert not draft["sections"][2]["metadata"]["sources"]
        html = Path(report["report_html_path"]).read_text()
        assert "部分完成" in html and reason in html and "宏平均" not in html
        assert ("Mistral-7B" in html) == (gap != "both")
        prose = " ".join(text for entry in entries for text in entry["reader_explanation"].values())
        assert ("白盒默认取 top-3" in prose) == (gap == "scope")
        ledger = build_paper_ledger(tmp_path, "memory", [
            LedgerReport("run", "2026-12-15", directory)])
        assert not ledger["unavailable_reports"] and len(ledger["papers"]) == count
        assert not (directory / "run_error.json").exists()
    else:
        with pytest.raises(AnalysisError, match="local_review_preview.md"):
            run()
        error, = tmp_path.rglob("run_error.json")
        assert json.loads(error.read_text())["stage"] == "compose"
        assert not list(tmp_path.rglob("local_review_preview.json"))
    preview, = tmp_path.rglob("local_review_preview.md")
    text = preview.read_text()
    assert kept.source.url in text and blocked.source.url in text
    assert "宏平均" not in text
    assert reason in text and "不可投递" in text
    assert order.count("writer") == (2 if app else 1)
    assert order[-1] == "review"
    expected = {"comparison": {"missing_result_ids": ["comparison"]},
                "binding": {"invalid_result_bindings": [
                    "experimental_results[0]: unknown supporting_claim_ids[3]"]},
                "both": {"missing_result_ids": ["comparison"]},
                "scope": {"unscoped_evaluation_claim_ids": ["e2"]},
                "no_prose": {"final_prose_sections": ["experiment_interpretation"]},
                "final": {"uncovered_claim_ids": ["e1", "e2"]}}[gap]
    gaps = json.loads(preview.with_name("publication_gaps.json").read_text())
    expected_gaps = {blocked.source.url: expected}
    if gap == "both":
        expected_gaps[kept.source.url] = {"unscoped_evaluation_claim_ids": ["e2"]}
    assert gaps == expected_gaps
    for name in ("daily.md", "wechat.html", "article_draft.json"):
        assert not list(tmp_path.rglob(name))
