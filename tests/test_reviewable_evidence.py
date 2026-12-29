"""Local table ambiguity is reviewable, not already public or semantically disproven."""

import copy
import json
import socket
from dataclasses import replace
from pathlib import Path

import pytest
from publication_fixtures import Composer
from reader_fixtures import _artifact, _claim_units_fixture
from review_fixtures import SchemaReviewer
from test_experimental_cell_bindings import saved_result
from test_experimental_results_contract import fixture
from test_method_review_catalog import BoundaryReviewer

from research_radar.analysis.anchor_repair import apply_anchor_resolution
from research_radar.analysis.fact_revision import revise_publication_facts
from research_radar.analysis.method_flow import MethodFlow
from research_radar.analysis.paper_reading import (
    EvaluationContext,
    ReaderExplanation,
    ReaderExplanationParagraph,
    parse_paper_reading,
    validate_paper_reading,
)
from research_radar.analysis.reading_review import (
    build_reading_review_context,
    context_coverage_requirements,
    plan_publication_reading,
    scope_paper_publication,
)
from research_radar.analysis.review import (
    PublicationReviewError,
    fact_is_reviewed,
    model_review_publishable_claims,
    review_publication_facts,
)
from research_radar.models import ClaimStatus
from research_radar.security.secrets import KeychainSecretBackend


@pytest.fixture(autouse=True)
def offline_only(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*_args, **_kwargs) -> None:
        raise AssertionError("No service or secret access during evidence admission tests")

    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(KeychainSecretBackend, "get_secret", forbidden)


def pending_input(tmp_path: Path, text: str | None = None):
    artifact, experiment, original = saved_result(tmp_path)
    original = replace(original, status=ClaimStatus.SUPPORTED, text=text or original.text)
    checked, _, _ = apply_anchor_resolution([original], artifact)
    base, payload = fixture()
    reading = replace(parse_paper_reading(json.dumps(payload), base),
                      source_url=artifact.source.url, experimental_results=[experiment])
    return artifact, reading, original, checked[0]


@pytest.mark.parametrize("text", [
    None,  # Both literal dataset names.
    "MemGuide* JGA is 0.846 on SGD, 0.879 on the other dataset.",
])
def test_table_comparison_reaches_review_with_the_same_cells_across_wordings(
    tmp_path: Path, text: str | None,
):
    artifact, reading, original, pending = pending_input(tmp_path, text)
    assert pending.status == ClaimStatus.NEEDS_REVIEW
    assert not pending.is_publishable()
    assert pending.metadata["evidence_review_candidate"]["code"] == "anchor_semantics"
    reviewer = SchemaReviewer()
    result = review_publication_facts([pending], reviewer, model="offline",
                                     readings=[reading], artifacts=[artifact])
    (_, _, manifest), = reviewer.requests
    target, comparison = manifest.values()
    assert comparison["kind"] == "comparison"
    ref, = target["comparison_units"]
    unit = target["direct_evidence"][ref]
    assert unit["complete"] and unit["metric_binding"] == "exact"
    assert not any("cell_id" in proof for proof in target["direct_evidence"].values())
    column, = unit["tables"]
    assert column["column_headers"] == [["JGA"]]
    bound = target["experimental_results"][0]["assertion"]["cell_ids"]
    assert {c["value"] for c in column["cells"] if c["cell_id"] in bound} == {"0.846", "0.879"}
    assert fact_is_reviewed(result.claims[0])
    assert result.claims[0].text == original.text
    assert result.claims[0].evidence == original.evidence
    assert result.claims[0].metadata["fact_review_admission"]["prior_status"] == "needs_review"
    assert not pending.is_publishable()  # caller's input is never mutated


@pytest.mark.parametrize("aga_status", ["supported", "unsupported", "missing_reference"])
def test_a_shared_fact_does_not_certify_or_depend_on_another_column(
    tmp_path: Path, aga_status: str,
) -> None:
    artifact, reading, _, pending = pending_input(tmp_path)
    jga, = reading.experimental_results
    aga = replace(jga, result_id="r23", metric="AGA", question="What are the AGA values?",
                  observations=[replace(o, value=v) for o, v in zip(
                      jga.observations, ("0.965", "0.976"), strict=True)])
    reading = replace(reading, experimental_results=[jga, aga],
                      evaluation_context=EvaluationContext())

    class Reviewer(SchemaReviewer):
        def complete_with_schema(self, *args, **kwargs):
            reply = super().complete_with_schema(*args, **kwargs)
            decisions = json.loads(reply.content)["decisions"]
            for key, target in self.requests[-1][2].items():
                if target["kind"] == "fact":
                    assert len(target["comparison_units"]) == 2
                    decisions[key]["evidence_refs"] = [
                        ref for ref, proof in target["direct_evidence"].items()
                        if ref not in target["comparison_units"]
                        or proof["proposal"]["metric"] == "JGA"
                    ]
                elif target.get("result_id") == "r23" and aga_status != "supported":
                    decisions[key]["evidence_refs"] = []
                    if aga_status == "unsupported":
                        decisions[key]["status"] = "unsupported"
            return replace(reply, content=json.dumps({"decisions": decisions}))

    reviewer = Reviewer()
    result = review_publication_facts([pending], reviewer, model="offline",
                                      readings=[reading], artifacts=[artifact])
    assert len(reviewer.requests) == 1
    assert fact_is_reviewed(result.claims[0])
    plan = plan_publication_reading(result.claims, reading, source_claims=[pending],
        unconfirmed_results=result.unconfirmed_results.get(reading.source_url))
    assert plan.missing_results == (() if aga_status == "supported" else ("r23",))
    assert result.table_facts == {(reading.source_url, jga.result_id): {"c51"}}


@pytest.mark.parametrize("case", [
    "measurement", "mixed_role", "extra_number", "interpretation", "conflict", "denied",
])
def test_fact_can_cite_its_complete_column_without_repeating_context(
    tmp_path: Path, case: str,
) -> None:
    artifact, reading, original, _ = pending_input(tmp_path)
    text = "MemGuide* JGA is 0.846 on SGD and 0.879 on the other dataset."
    note = "it increases JGA from 0.440 to 0.698"
    if case == "extra_number":
        text += " " + note
    claim = replace(original, text=text,
        evidence=[*original.evidence, replace(original.evidence[0], quote=note, location="")],
        metadata={"paper_reading": {"claim_id": "c51", "source": "claim_units",
                  "claim_kind": "interpretation" if case == "interpretation" else "fact"}})
    checked, _, _ = apply_anchor_resolution([claim], artifact)
    roles = {"data_construction": [], "available_inputs": ["c51"] if case == "mixed_role" else [],
             "outcome_measurement": ["c51"]}
    score, = reading.experimental_results
    reading = replace(reading, evaluation_context=EvaluationContext(claim_references=roles),
        experimental_results=[replace(score, binding_status="source_conflict")
                              if case == "conflict" else score])

    class ColumnReviewer(SchemaReviewer):
        def complete_with_schema(self, *args, **kwargs):
            reply = super().complete_with_schema(*args, **kwargs)
            decisions = json.loads(reply.content)["decisions"]
            for key, target in self.requests[-1][2].items():
                if target["kind"] == "fact":
                    assert any(p.get("quote") == note for p in target["direct_evidence"].values())
                    decisions[key]["evidence_refs"] = target["comparison_units"]
                elif target["kind"] == "comparison" and case == "denied":
                    decisions[key]["status"] = "needs_review"
            return replace(reply, content=json.dumps({"decisions": decisions}))

    reviewer = ColumnReviewer()
    result = review_publication_facts(checked, reviewer, model="offline",
                                      readings=[reading], artifacts=[artifact])
    assert len(reviewer.requests) == 1
    assert fact_is_reviewed(result.claims[0]) is (case == "measurement")


@pytest.mark.parametrize("case", ["sibling", "setup", "mixed", "unclassified", "conflict"])
def test_incomplete_table_keeps_only_independently_confirmed_outcomes(
    tmp_path: Path, case: str,
) -> None:
    artifact, reading, original, pending = pending_input(tmp_path)
    other = replace(original, text="A separate measurement.", status=ClaimStatus.UNSUPPORTED,
                    metadata={"paper_reading": {"claim_id": "other"}})
    score, = reading.experimental_results
    roles = {"data_construction": [], "available_inputs": [], "outcome_measurement": ["c51"]}
    if case in {"setup", "mixed"}:
        roles["available_inputs"].append("other")
    if case not in {"setup", "unclassified"}:
        roles["outcome_measurement"].append("other")
    score = replace(score, supporting_claim_ids=["c51", "other"],
                    binding_status="source_conflict" if case == "conflict" else "text_bound")
    reading = replace(reading, method_flow=MethodFlow(), reader_explanation=ReaderExplanation(),
        experimental_results=[score], evaluation_context=EvaluationContext(claim_references=roles))
    facts = review_publication_facts([pending, other], SchemaReviewer(), model="offline",
                                     readings=[reading], artifacts=[artifact])
    approved = [c for c in facts.claims if fact_is_reviewed(c)]
    assert len(approved) == 1
    plan = plan_publication_reading(approved, reading, source_claims=facts.claims,
        unconfirmed_results=facts.unconfirmed_results.get(reading.source_url))
    assert plan.missing_results == (score.result_id,)
    assert not scope_paper_publication(reading, approved, plan, plan.gaps)[1]
    scoped, offered, required = scope_paper_publication(
        reading, approved, plan, plan.gaps, table_facts=facts.table_facts)
    assert not scoped.experimental_results
    if case != "sibling":
        assert not offered
        return
    assert offered == approved and required["experiment_interpretation"] == ["c51"]
    prose = ReaderExplanation(experiment_interpretation=[
        ReaderExplanationParagraph(original.text, ["c51"])])
    reviewer = SchemaReviewer()
    final = model_review_publishable_claims(offered, reviewer, model="offline",
        readings=[replace(scoped, reader_explanation=prose)], artifacts=[artifact],
        analysis_claims=offered, fact_review=facts, allow_partial_prose=True)
    paragraph, = [t for _, _, targets in reviewer.requests for t in targets.values()
                  if t["kind"] == "paragraph"]
    assert paragraph["comparison_units"]
    assert not final.readings[0].experimental_results
    assert not final.missing_coverage and not final.omitted_sections[reading.source_url]


@pytest.mark.parametrize("case", ["independent", "no_cell", "also_outcome", "inventory"])
def test_final_review_separates_table_setup_from_unconfirmed_score(
    tmp_path: Path, case: str,
) -> None:
    artifact, reading, original, pending = pending_input(tmp_path)
    setup = replace(original, text="Table 5 includes SGD and MultiWOZ 2.2.",
                    metadata={"paper_reading": {"claim_id": "c1", "source": "claim_units"}})
    checked, _, _ = apply_anchor_resolution([setup], artifact)
    score, = reading.experimental_results
    roles = {"data_construction": ["c1"], "available_inputs": [], "outcome_measurement": ["c51"]}
    if case == "also_outcome":
        roles["outcome_measurement"].append("c1")
    if case == "inventory":
        roles["data_construction"].append(roles["outcome_measurement"].pop())
    reading = replace(reading, method_flow=MethodFlow(), reader_explanation=ReaderExplanation(),
        experimental_results=[replace(score, supporting_claim_ids=["c1", "c51"])],
        evaluation_context=EvaluationContext(claim_references=roles))
    facts = review_publication_facts([*checked, pending], SchemaReviewer(), model="offline",
                                    readings=[reading], artifacts=[artifact]).claims
    assert all(map(fact_is_reviewed, facts))
    prose = ReaderExplanation(core_thesis=[ReaderExplanationParagraph(setup.text, ["c1"])],
        experiment_interpretation=[ReaderExplanationParagraph(original.text, ["c1", "c51"])])

    class Reviewer(SchemaReviewer):
        def complete_with_schema(self, *args, **kwargs):
            reply = super().complete_with_schema(*args, **kwargs)
            decisions = json.loads(reply.content)["decisions"]
            for key, target in self.requests[-1][2].items():
                if target["kind"] == "comparison":
                    decisions[key]["status"] = "needs_review"
                elif case == "no_cell" and target.get("claim_id") == "c1":
                    decisions[key]["evidence_refs"] = [
                        ref for ref, proof in target["direct_evidence"].items()
                        if "cell_id" not in proof]
            return replace(reply, content=json.dumps({"decisions": decisions}))

    def final():
        return model_review_publishable_claims(facts, Reviewer(), model="offline",
            readings=[replace(reading, reader_explanation=prose)], artifacts=[artifact],
            analysis_claims=facts, allow_partial_prose=True)

    if case in {"no_cell", "also_outcome"}:
        with pytest.raises(PublicationReviewError):
            final()
        return
    paper, = final().readings
    assert paper.reader_explanation.core_thesis[0].text == setup.text
    assert not paper.reader_explanation.experiment_interpretation
    assert not paper.experimental_results


def test_final_review_cannot_use_the_factual_admission_exception(tmp_path: Path):
    artifact, reading, _, pending = pending_input(tmp_path)
    reviewer = BoundaryReviewer()
    result = model_review_publishable_claims([pending], reviewer, model="offline",
                                            readings=[reading], artifacts=[artifact])
    assert reviewer.requests == []
    assert result.claims == [pending]


def test_negative_decision_is_not_upgraded_or_retried(tmp_path: Path):
    artifact, reading, _, pending = pending_input(tmp_path)
    reviewer = BoundaryReviewer(reject_id="c51")
    result = review_publication_facts([pending], reviewer, model="offline",
                                     readings=[reading], artifacts=[artifact])
    assert result.claims[0].status == ClaimStatus.UNSUPPORTED
    assert not fact_is_reviewed(result.claims[0])
    again = review_publication_facts(result.claims, reviewer, model="offline",
                                    readings=[reading], artifacts=[artifact])
    assert len(reviewer.requests) == 1
    assert again.claims == result.claims


@pytest.mark.parametrize("bad", ["text", "quote", "source", "prior_review", "marker"])
def test_stale_or_reviewed_candidate_is_never_admitted(tmp_path: Path, bad: str):
    artifact, reading, _, pending = pending_input(tmp_path)
    if bad == "text":
        pending = replace(pending, text="Altered assertion")
    elif bad == "quote":
        pending = replace(pending, evidence=[replace(pending.evidence[0], quote="Changed quote")])
    elif bad == "source":
        artifact = replace(artifact, text=artifact.text + "\nDifferent version")
    elif bad == "prior_review":
        pending = replace(pending, metadata={**pending.metadata,
                                           "model_review": {"requested_status": "needs_review"}})
    else:
        metadata = copy.deepcopy(pending.metadata)
        metadata["evidence_review_candidate"]["binding_sha256"] = "forged"
        pending = replace(pending, metadata=metadata)
    reviewer = BoundaryReviewer()
    result = review_publication_facts([pending], reviewer, model="offline",
                                     readings=[reading], artifacts=[artifact])
    assert not reviewer.requests
    assert result.claims == [pending]


@pytest.mark.parametrize("bad", ["wrong_value", "missing_quote", "foreign_source"])
def test_invalid_evidence_does_not_gain_a_candidate_marker(tmp_path: Path, bad: str):
    artifact, _, original, _ = pending_input(tmp_path)
    if bad == "wrong_value":
        original = replace(original, text="On SGD, MemGuide reports JGA 0.879.")
    elif bad == "missing_quote":
        original = replace(original, evidence=[replace(original.evidence[0], quote="Not present")])
    else:
        original = replace(original, evidence=[replace(e, source_url="https://example.org/other")
                                               for e in original.evidence])
    checked, _, _ = apply_anchor_resolution([original], artifact)
    assert not checked[0].is_publishable()
    assert "evidence_review_candidate" not in checked[0].metadata


@pytest.mark.parametrize("reject", [True, False])
def test_memconflict_novelty_hedge_needs_a_decision_not_a_keyword(reject: bool) -> None:
    quote = "To the best of our knowledge, MemConflict is among the first"
    text = ("The firstness claim is hedged with to the best of our knowledge rather than "
            "supported by an exhaustive comparison.")
    artifact = replace(_artifact(), text=quote)
    payload = json.loads(_claim_units_fixture(
        [text], section="critical_assessment", claim_kind="critique", text=quote))
    payload["deep_readings"]["claim_units"][0]["claim_id"] = "c78"
    reading = parse_paper_reading(json.dumps(payload), artifact)
    claims, _ = validate_paper_reading(reading, artifact)
    pending, _, _ = apply_anchor_resolution(claims, artifact)
    assert not pending[0].is_publishable()

    reviewer = BoundaryReviewer(reject_id="c78" if reject else None)
    result = review_publication_facts(pending, reviewer, model="offline",
                                      readings=[reading], artifacts=[artifact])
    assert result.reviewed_count == 1
    assert fact_is_reviewed(result.claims[0]) is not reject
    assert result.claims[0].is_publishable() is not reject


def test_unchanged_pending_fact_does_not_repeat_plain_review() -> None:
    artifact = _artifact()
    payload = json.loads(_claim_units_fixture(["An unverified proposal.", artifact.text]))
    proposal, fact = payload["deep_readings"]["claim_units"]
    proposal.update(claim_id="a", publishable_default=False)
    fact["claim_id"] = "b"
    reading = parse_paper_reading(json.dumps(payload), artifact)
    claims, _ = validate_paper_reading(reading, artifact)
    checked, _, _ = apply_anchor_resolution(claims, artifact)
    reviewer = Composer({"decisions": [
        {"claim_index": 1, "status": "supported", "reason": "Offline decision."}]})
    initial = review_publication_facts(checked, reviewer, model="offline",
                                       readings=[reading], artifacts=[artifact])
    result = revise_publication_facts(initial, Composer([]), model="offline",
        verifier=reviewer, verifier_model="offline", artifacts=[artifact])
    assert len(reviewer.requests) == 1
    assert result.revision_audit is None
    assert [fact_is_reviewed(c) for c in result.claims] == [False, True]


def test_reader_nonpublic_proposal_needs_a_real_explicit_fact_decision(tmp_path: Path):
    artifact, payload = fixture()
    reading = parse_paper_reading(json.dumps(payload), artifact)
    from research_radar.analysis.paper_reading import reading_to_claims

    proposal = reading_to_claims(reading)[0]
    proposal = replace(proposal, status=ClaimStatus.NEEDS_REVIEW, metadata={
        **proposal.metadata, "paper_reading": {**proposal.metadata["paper_reading"],
            "publishable_default": False}})
    pending, _, _ = apply_anchor_resolution([proposal], artifact)
    assert pending[0].metadata["evidence_review_candidate"]["code"] == "reader_proposal"
    reviewer = BoundaryReviewer()
    result = review_publication_facts(pending, reviewer, model="offline",
                                     readings=[reading], artifacts=[artifact])
    assert fact_is_reviewed(result.claims[0])


def test_known_unverified_context_is_visible_but_not_a_positive_prose_obligation(tmp_path: Path):
    artifact, reading, _, pending = pending_input(tmp_path)
    known = replace(pending, status=ClaimStatus.SUPPORTED, metadata={"paper_reading": {
        "claim_id": "known", "source": "claim_units"}})
    reading = replace(reading, evaluation_context=EvaluationContext(claim_references={
        "data_construction": ["c51", "known"], "available_inputs": [], "outcome_measurement": []}))
    required = context_coverage_requirements([known], source_url=artifact.source.url,
        evaluation_context=reading.evaluation_context, source_claims=[pending, known])
    assert required == {"experiment_interpretation": ["known"]}
    context, _ = build_reading_review_context([reading], [known], [artifact],
                                             source_claims=[pending, known])
    proposal = json.loads(context)["evaluation_context_proposals"][0]
    assert proposal["conditions"]["data_construction"] == ["c51", "known"]
    assert proposal["unavailable_claim_ids"] == ["c51"]
    # Missing/foreign identity remains an invalid index, never silently discarded.
    from research_radar.exceptions import AnalysisError

    with pytest.raises(AnalysisError):
        context_coverage_requirements([], source_url=artifact.source.url,
            evaluation_context=reading.evaluation_context, source_claims=[])


def test_a_whole_declared_evaluation_dimension_cannot_disappear(tmp_path: Path):
    from research_radar.exceptions import AnalysisError

    artifact, reading, _, pending = pending_input(tmp_path)
    reading = replace(reading, evaluation_context=EvaluationContext(claim_references={
        "data_construction": ["c51"], "available_inputs": [], "outcome_measurement": []}))
    with pytest.raises(AnalysisError, match="Evaluation context"):
        context_coverage_requirements([], source_url=artifact.source.url,
            evaluation_context=reading.evaluation_context, source_claims=[pending])


@pytest.mark.parametrize("bad", ["missing", "unknown", "duplicate", "state", "reason"])
def test_invalid_pending_decisions_cannot_escape_as_public_claims(tmp_path: Path, bad: str):
    from research_radar.exceptions import AnalysisError

    artifact, reading, _, pending = pending_input(tmp_path)
    before = copy.deepcopy(pending)
    reviewer = SchemaReviewer(bad)
    with pytest.raises(AnalysisError):
        review_publication_facts([pending], reviewer, model="offline",
                                 readings=[reading], artifacts=[artifact])
    assert pending == before and not pending.is_publishable()
    assert len(reviewer.requests) == 1


def test_pending_evidence_cannot_fall_back_to_an_unconstrained_reviewer(tmp_path: Path):
    artifact, reading, _, pending = pending_input(tmp_path)
    reviewer = BoundaryReviewer()
    reviewer.supports_response_schema = False
    result = review_publication_facts([pending], reviewer, model="offline",
                                     readings=[reading], artifacts=[artifact])
    assert result.claims == [pending]
    assert not reviewer.requests


def test_local_table_ambiguity_does_not_trigger_a_quote_repair_call(tmp_path: Path):
    from research_radar.analysis.anchor_repair import apply_anchor_repair

    artifact, _, original, _ = pending_input(tmp_path)
    class ForbiddenRepair:
        def complete(self, *_args, **_kwargs):
            raise AssertionError("Semantic ambiguity is not a missing quotation")
    claims, _, attempts, _ = apply_anchor_repair([original], artifact, ForbiddenRepair(),
                                                model="offline")
    assert not attempts and not claims[0].is_publishable()
