"""Sparse evidence citations retain target coverage and the exact positive-approval boundary."""

import copy
import json
from dataclasses import replace
from pathlib import Path

import pytest
from review_fixtures import mixed_claim, selection_reply

from research_radar.analysis.experimental_results import experimental_assertion_identity
from research_radar.analysis.review_targets import (
    ReviewContractError,
    ReviewTargets,
    build_review_targets,
    validate_review_response,
)


def v3_schema(contract: ReviewTargets) -> dict:
    """The prior fixed-boolean request shape, retained solely for historical validation."""
    schema = copy.deepcopy(contract.schema)
    schema["$id"] = "urn:research-radar:review-targets:v3"
    for key, target in contract.targets.items():
        item = schema["properties"]["decisions"]["properties"][key]
        item["properties"].pop("evidence_refs", None)
        item["properties"]["evidence_selection"] = {"type": "object",
            "properties": {ref: {"type": "boolean"} for ref in target["direct_evidence"]},
            "required": list(target["direct_evidence"]), "additionalProperties": False}
        item["required"] = list(item["properties"])
    return schema


def test_new_schema_requires_short_citations_not_one_boolean_per_offered_record() -> None:
    contract = build_review_targets([mixed_claim()], "")
    assert contract.schema["$id"] == "urn:research-radar:review-targets:v4"
    key, target = next(iter(contract.targets.items()))
    shape = contract.schema["properties"]["decisions"]["properties"][key]
    assert set(shape["required"]) == {"status", "reason", "evidence_refs"}
    assert shape["properties"]["evidence_refs"]["items"]["enum"] == list(target["direct_evidence"])
    assert shape["additionalProperties"] is False


def test_subset_citations_preserve_exact_raw_text_and_canonical_proof_identity() -> None:
    contract = build_review_targets([mixed_claim()], "")
    reply = selection_reply(contract)
    key = next(iter(contract.targets))
    chosen = next(iter(contract.targets[key]["direct_evidence"]))
    reply["decisions"][key]["evidence_refs"] = [chosen]
    raw = json.dumps(reply, ensure_ascii=False, indent=2)
    result = json.loads(contract.normalize(raw))
    assert result["decisions"][0]["status"] == "supported"
    assert result["structured_review"]["raw_response"] == raw
    assert result["structured_review"]["schema_id"] == contract.schema["$id"]
    assert result["structured_review"]["selected_evidence"][key] == [
        contract.evidence_bindings[key][chosen]]
    assert result["structured_review"]["targets"] == contract.targets


@pytest.mark.parametrize(("refs", "code"), [
    (None, "review_invalid_decision_fields"),
    (["not-offered"], "review_invalid_evidence_refs"),
    ([1], "review_invalid_evidence_refs"),
    ({}, "review_invalid_evidence_refs"),
    ([], "review_supported_without_evidence"),
])
def test_invalid_citations_cannot_authorize_a_target(refs: object, code: str) -> None:
    contract = build_review_targets([mixed_claim()], "")
    reply = selection_reply(contract)
    row, = reply["decisions"].values()
    if refs is None:
        del row["evidence_refs"]
    else:
        row["evidence_refs"] = refs
    with pytest.raises(ReviewContractError, match=code):
        validate_review_response(json.dumps(reply), contract.schema)


@pytest.mark.parametrize("bad", ["foreign", "missing"])
def test_bad_paragraph_refs_never_approve_cache_or_poison_another_batch(bad: str) -> None:
    claim = mixed_claim()
    paragraph = {"paragraph_id": "p1.experiment_interpretation.10",
                 "source_url": claim.evidence[0].source_url, "text": "One comparison.",
                 "supporting_claim_ids": ["c47"]}
    contract = build_review_targets([claim], json.dumps({"paragraphs": [paragraph]}))
    fact, prose = contract.targets
    first, last = contract.select({fact}), contract.select({prose})
    answer = selection_reply(last)
    row = answer["decisions"][prose]
    row["covered_claim_ids"] = ["c47"]
    row["evidence_refs"] = row["evidence_refs"] * 2 + ["s1"] if bad == "foreign" else []
    raw = json.dumps(answer)
    assert not last.cacheable(raw)
    rejected = json.loads(last.normalize(raw))
    assert rejected["structured_review"]["raw_response"] == raw
    merged = contract.assemble_batches([
        json.loads(first.normalize(json.dumps(selection_reply(first)))), rejected])
    assert merged["structured_review"]["invalid_paragraphs"] == {prose: bad + "_reference"}
    assert prose not in merged["structured_review"]["selected_evidence"]
    assert not merged["explanation_decisions"]
    assert set(contract.reuse_supported(merged)) == {fact}


def test_repeated_citations_keep_the_same_evidence_and_raw_receipt() -> None:
    claim = mixed_claim()
    paragraph = {"paragraph_id": "p1.experiment_interpretation.1",
                 "source_url": claim.evidence[0].source_url, "text": "One comparison.",
                 "supporting_claim_ids": ["c47"]}
    contract = build_review_targets([claim], json.dumps({"paragraphs": [paragraph]}))
    reply = selection_reply(contract)
    fact, prose = contract.targets
    reply["decisions"][prose]["covered_claim_ids"] = ["c47"]
    expected = copy.deepcopy(reply["decisions"])
    for row in reply["decisions"].values():
        row["evidence_refs"] += row["evidence_refs"][:1]
    raw = json.dumps(reply)
    receipt = json.loads(contract.normalize(raw))
    audit = receipt["structured_review"]
    assert audit["raw_response"] == raw
    assert contract.reuse_supported(receipt) == expected
    assert receipt["explanation_decisions"][0]["covered_claim_ids"] == ["c47"]
    for key in (fact, prose):
        assert audit["selected_evidence"][key] == [
            contract.evidence_bindings[key][ref] for ref in expected[key]["evidence_refs"]]


@pytest.mark.parametrize("status", ["needs_review", "unsupported", "speculative"])
def test_nonpublic_status_can_abstain_without_fabricating_a_citation(status: str) -> None:
    contract = build_review_targets([mixed_claim()], "")
    reply = selection_reply(contract, status=status)
    next(iter(reply["decisions"].values()))["evidence_refs"] = []
    result = json.loads(contract.normalize(json.dumps(reply)))
    assert result["decisions"][0]["status"] == status
    assert not any(result["structured_review"]["selected_evidence"].values())


@pytest.mark.parametrize("status", ["supported", "needs_review"])
def test_another_target_or_registry_identifier_is_not_a_valid_citation(status: str) -> None:
    left = mixed_claim()
    right = replace(copy.deepcopy(left), text="Another exact assertion.")
    right.metadata["paper_reading"]["claim_id"] = "c48"
    contract = build_review_targets([left, right], "")
    first, other = contract.targets
    for foreign in [next(iter(contract.targets[other]["direct_evidence"])), "s1"]:
        reply = selection_reply(contract)
        reply["decisions"][first]["status"] = status
        reply["decisions"][first]["evidence_refs"] = [foreign]
        receipt = json.loads(contract.normalize(json.dumps(reply)))
        assert receipt["structured_review"]["invalid_facts"] == {first: "foreign_reference"}
        assert set(contract.reuse_supported(receipt)) == {other}


def test_setup_inventory_can_cite_a_complete_row_without_a_redundant_quote() -> None:
    claim = replace(mixed_claim(), text="The corpus has 7 projects in Finance and 6 in Technology.")
    claim.evidence[0] = replace(claim.evidence[0], quote="Table 2: Corpus inventory.",
                                source_title="Corpus", location="page 1")
    positioned = claim.metadata["anchor_resolution"]["evidence_contexts"][0]["positioned"]
    cells = [{"cell_id": f"{row}-{domain}", "row_headers": [row],
              "column_headers": [domain], "value": value}
             for row, values in [("Project count", ("7", "6")), ("Phases", ("4", "3"))]
             for domain, value in zip(("Finance", "Technology"), values, strict=True)]
    positioned["table"]["cells"] = cells
    positioned["selected_cell_ids"] = [c["cell_id"] for c in cells]
    url = claim.evidence[0].source_url
    contract = build_review_targets([claim], "", setup_facts={(url, "c47")})
    key, target = next(iter(contract.targets.items()))
    proofs = target["direct_evidence"]
    caption, = [p for p in proofs.values() if "quote" in p]
    unit = {"complete": True, "proposal": {"supporting_claim_ids": ["c47"], "evidence": [caption]},
            "tables": [positioned["table"]]}
    contract.targets["comparison"] = {"kind": "comparison", "source_url": url, "result_id": "r1",
                                      "direct_evidence": {"e0": unit}}
    projects, phases = [
        [ref for ref, proof in proofs.items() if proof.get("row_headers") == [row]]
        for row in ("Project count", "Phases")
    ]
    reply = selection_reply(contract)
    for refs in (projects, projects[:1], phases, [projects[0], phases[1]]):
        reply["decisions"][key]["evidence_refs"] = refs
        assert contract.cacheable(json.dumps(reply)) == (refs == projects)
    reply["decisions"][key]["evidence_refs"] = projects
    reply["decisions"]["comparison"]["status"] = "needs_review"
    assert not contract.cacheable(json.dumps(reply))
    reply["decisions"]["comparison"]["status"] = "supported"
    proofs["extra"] = {**caption, "quote": "Only projects after filtering were counted."}
    assert not contract.cacheable(json.dumps(reply))
    reply["decisions"][key]["evidence_refs"] = [*projects, "extra"]
    assert contract.cacheable(json.dumps(reply))


def test_positioned_and_experimental_cell_share_one_choice_not_a_whole_row() -> None:
    claim = mixed_claim()
    source = claim.evidence[0].source_url
    positioned = claim.metadata["anchor_resolution"]["evidence_contexts"][0]["positioned"]
    table = positioned["table"]
    cell = {**table["cells"][0], "table_id": table["table_id"], "source_url": source,
            "physical_page": 1, "anchor_indexes": [0]}
    cells = [cell, {**cell, "table_id": "other-table"},
             {**cell, "cell_id": "cell2", "column_headers": ["Other metric"]}]
    assertion = {"claim_id": "c47", "assertion_sha256": experimental_assertion_identity(claim),
                 "cells": cells}
    context = {"experimental_result_proposals": [{"source_url": source, "bindings": [
        {"result_id": "r1", "binding_sha256": "fixture", "assertions": [assertion]}]}],
        "paragraphs": [{"paragraph_id": "p1.experiment_interpretation.1",
                        "source_url": source, "text": claim.text, "supporting_claim_ids": ["c47"]}]}
    fact, paragraph = build_review_targets([claim], json.dumps(context)).targets.values()
    assert fact["experimental_results"][0]["assertion"] == assertion
    assert paragraph["direct_evidence"] == fact["direct_evidence"]
    choices = list(fact["direct_evidence"].values())
    assert len(choices) == 4  # Prose plus three distinct cells, all with the same value.
    assert {(p["table_id"], p["cell_id"]) for p in choices if "cell_id" in p} == {
        (c["table_id"], c["cell_id"]) for c in cells}


def test_target_order_does_not_route_reasons_or_claims_by_position() -> None:
    left = mixed_claim()
    right = replace(copy.deepcopy(left), text="Different assertion.")
    right.metadata["paper_reading"]["claim_id"] = "c48"
    contract = build_review_targets([left, right], "")
    reply = selection_reply(contract)
    for index, row in enumerate(reply["decisions"].values()):
        row["reason"] = f"Explicit control {index}"
    reversed_reply = {"decisions": dict(reversed(list(reply["decisions"].items())))}
    assert json.loads(contract.normalize(json.dumps(reply)))["decisions"] == json.loads(
        contract.normalize(json.dumps(reversed_reply)))["decisions"]


def test_complete_target_coverage_is_required_and_no_decision_is_filled_in() -> None:
    contract = build_review_targets([mixed_claim()], "")
    with pytest.raises(ReviewContractError, match="target_set_mismatch"):
        contract.normalize('{"decisions":{}}')


def test_old_boolean_answer_is_not_silently_converted_for_new_request() -> None:
    contract = build_review_targets([mixed_claim()], "")
    key, target = next(iter(contract.targets.items()))
    raw = json.dumps({"decisions": {key: {"status": "supported", "reason": "Historical control",
        "evidence_selection": dict.fromkeys(target["direct_evidence"], True)}}})
    validate_review_response(raw, v3_schema(contract))
    with pytest.raises(ReviewContractError, match="decision_fields"):
        contract.normalize(raw)


def test_legacy_v3_duplicate_json_choice_keys_fail_instead_of_being_deduplicated():
    contract = build_review_targets([mixed_claim()], "")
    key, target = next(iter(contract.targets.items()))
    ref, other = target["direct_evidence"]
    raw = ('{"decisions":{' + json.dumps(key) + ':{"status":"supported",'
           '"reason":"Offline control","evidence_selection":{'
           + json.dumps(ref) + ':true,' + json.dumps(ref) + ':true,'
           + json.dumps(other) + ':true}}}}')
    with pytest.raises(ReviewContractError, match="duplicate"):
        validate_review_response(raw, v3_schema(contract))


def test_legacy_v3_positive_without_evidence_remains_invalid() -> None:
    contract = build_review_targets([mixed_claim()], "")
    key, target = next(iter(contract.targets.items()))
    raw = json.dumps({"decisions": {key: {"status": "supported", "reason": "Observed failure shape",
        "evidence_selection": dict.fromkeys(target["direct_evidence"], False)}}})
    with pytest.raises(ReviewContractError, match="supported_without_evidence"):
        validate_review_response(raw, v3_schema(contract))


@pytest.mark.parametrize("status", ["needs_review", "unsupported", "speculative"])
def test_legacy_v3_abstention_keeps_original_status_and_no_selected_proof(status: str) -> None:
    contract = build_review_targets([mixed_claim()], "")
    key, target = next(iter(contract.targets.items()))
    raw = json.dumps({"decisions": {key: {"status": status, "reason": "Historical uncertainty",
        "evidence_selection": dict.fromkeys(target["direct_evidence"], False)}}})
    result = validate_review_response(raw, v3_schema(contract))
    assert result["decisions"][key]["status"] == status
    assert not any(result["decisions"][key]["evidence_selection"].values())


@pytest.mark.parametrize("mask", range(4))
@pytest.mark.parametrize("status", ["supported", "needs_review"])
def test_sparse_and_boolean_forms_have_the_same_approval_boundary(mask: int, status: str) -> None:
    contract = build_review_targets([mixed_claim()], "")
    key, target = next(iter(contract.targets.items()))
    refs = list(target["direct_evidence"])
    selected = [ref for index, ref in enumerate(refs) if mask & (1 << index)]
    row = {"status": status, "reason": "Explicit equivalent offline controls."}
    current = {"decisions": {key: {**row, "evidence_refs": selected}}}
    legacy = {"decisions": {key: {**row, "evidence_selection": {
        ref: ref in selected for ref in refs}}}}
    outcomes = []
    for payload, schema in ((legacy, v3_schema(contract)), (current, contract.schema)):
        try:
            validate_review_response(json.dumps(payload), schema)
        except ReviewContractError as error:
            outcomes.append(error.diagnostics["code"])
        else:
            outcomes.append("valid")
    assert outcomes[0] == outcomes[1]
    if outcomes[1] == "valid":
        normalized = json.loads(contract.normalize(json.dumps(current)))
        assert normalized["structured_review"]["selected_evidence"][key] == [
            contract.evidence_bindings[key][ref] for ref in selected]


@pytest.mark.parametrize("legacy", [False, True])
def test_invalid_current_and_legacy_reviews_never_enter_cache(tmp_path: Path, legacy: bool) -> None:
    from research_radar.analysis.model_cache import CachedLLMProvider
    from research_radar.analysis.providers import Message, ModelResponse

    contract = build_review_targets([mixed_claim()], "")
    key, target = next(iter(contract.targets.items()))

    class Invalid:
        name = "offline-invalid"
        supports_response_schema = True
        calls = 0

        def complete_with_schema(
            self, messages: list[Message], *, model: str, response_schema: dict,
        ) -> ModelResponse:
            self.calls += 1
            field, refs = (("evidence_selection", dict.fromkeys(target["direct_evidence"], False))
                           if legacy else ("evidence_refs", []))
            return ModelResponse(json.dumps({"decisions": {key: {"status": "supported",
                "reason": "Offline invalid control", field: refs}}}), model)

    provider = Invalid()
    cached = CachedLLMProvider(provider, cache_dir=tmp_path, task_name="review")
    with pytest.raises(ReviewContractError):
        cached.complete_with_schema([Message("user", "Offline exact target")], model="offline",
            response_schema=v3_schema(contract) if legacy else contract.schema)
    assert provider.calls == 1
    assert not list(tmp_path.rglob("*.json"))


@pytest.mark.parametrize("name", ["memconflict", "memguide"])
@pytest.mark.parametrize("bad", ["empty", "foreign"])
def test_invalid_final_citations_withhold_only_dependent_prose(
    name: str, bad: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from method_contract_controls import Reading, Reviewing, Writing
    from test_evaluation_fact_index import paper_control

    from research_radar.config import parse_config
    from research_radar.pipeline import paper

    artifact, response, chinese, _ = paper_control(name)
    order: list[str] = []

    class Reviewer(Reviewing):
        def complete_with_schema(self, *args, **kwargs):
            answer = super().complete_with_schema(*args, **kwargs)
            if len(self.requests) == 2:
                payload = json.loads(answer.content)
                key, = [k for k, t in self.requests[-1][2].items()
                        if t.get("paragraph_id") == "p1.experiment_interpretation.1"]
                row = payload["decisions"][key]
                row["evidence_refs"] = [] if bad == "empty" else ["s1"]
                return replace(answer, content=json.dumps(payload))
            return answer

    reviewer = Reviewer(order)
    monkeypatch.setattr(paper, "ingest_source", lambda *_: artifact)
    run = paper.run_paper(tmp_path, parse_config({"topics": [{"id": "memory",
        "queries": ["agent memory"]}]}), "memory", artifact.source.url,
        Reading(response, order), model="offline", verifier=reviewer, verifier_model="offline",
        localizer=Writing(chinese, order), localization_model="offline", language="zh")
    assert order == ["reader", "review", "writer", "review"]
    assert len(reviewer.requests) == 2
    assert (run / "publication_candidates.jsonl").is_file()
    prose = (run / "paper.md").read_text().split("## 证据链")[0]
    assert "部分完成" in prose
    assert chinese["reader_explanation"]["limitations_discussion"][0]["text"] in prose
    assert ("0.80" if name == "memguide" else "宏平均") not in prose
    gaps = json.loads((run / "publication_gaps.json").read_text())[artifact.source.url]
    assert "experiment_interpretation" in gaps["final_prose_sections"]


def test_invalid_experiment_citation_keeps_independent_reviewed_prose(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from method_contract_controls import Reading, Reviewing, Writing
    from test_evaluation_fact_index import paper_control

    from research_radar.config import parse_config
    from research_radar.pipeline import paper

    artifact, response, chinese, _ = paper_control("memguide")
    order: list[str] = []

    class Reviewer(Reviewing):
        def complete_with_schema(self, *args, **kwargs):
            answer = super().complete_with_schema(*args, **kwargs)
            payload = json.loads(answer.content)
            for key, target in self.requests[-1][2].items():
                if target.get("paragraph_id") == "p1.experiment_interpretation.1":
                    payload["decisions"][key]["evidence_refs"] = ["not-offered"]
            return replace(answer, content=json.dumps(payload))

    monkeypatch.setattr(paper, "ingest_source", lambda *_: artifact)
    run = paper.run_paper(tmp_path, parse_config({"topics": [{"id": "memory",
        "queries": ["agent memory"]}]}), "memory", artifact.source.url,
        Reading(response, order), model="offline", verifier=Reviewer(order),
        verifier_model="offline",
        localizer=Writing(chinese, order), localization_model="offline", language="zh")
    assert order == ["reader", "review", "writer", "review"]
    prose = (run / "paper.md").read_text().split("## 证据链")[0]
    assert "部分完成" in prose and "识别当前任务还缺哪些槽位" in prose
    assert "0.73" not in prose and "0.80" not in prose
    gap = json.loads((run / "publication_gaps.json").read_text())[artifact.source.url]
    assert gap["final_prose_sections"] == ["experiment_interpretation"]
