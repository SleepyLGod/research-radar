"""Real wrong-column replies cannot establish a complete table comparison."""

import copy
import json
import socket
from pathlib import Path

import pytest

from research_radar.analysis.review_targets import build_review_targets, validate_review_response
from research_radar.exceptions import AnalysisError
from research_radar.models import Claim, ClaimStatus, EvidenceAnchor
from research_radar.security.secrets import KeychainSecretBackend

DATA = json.loads((Path(__file__).parent / "fixtures/method_flow/table_comparison_review.json")
                  .read_text())


@pytest.fixture(autouse=True)
def offline_only(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*_args, **_kwargs) -> None:
        raise AssertionError("No model, network or credentials in table comparison regression")

    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(KeychainSecretBackend, "get_secret", forbidden)


def contract(case: dict):
    row = case["claim"]
    claim = Claim(row["text"], ClaimStatus(row["status"]),
        [EvidenceAnchor(**e) for e in row["evidence"]], row["rationale"], row["metadata"])
    context = {"experimental_result_proposals": [{"source_url": DATA["source_url"],
        "results": [case["proposal"]], "bindings": [case["binding"]]}]}
    return build_review_targets([claim], json.dumps(context, ensure_ascii=False))


def approval(targets) -> dict:
    decisions = {}
    for identity, shape in targets.schema["properties"]["decisions"]["properties"].items():
        fields = shape["properties"]
        decisions[identity] = {"status": "supported", "reason": "Offline structural control.",
            "evidence_refs": fields["evidence_refs"]["items"].get("enum", [])}
    return {"decisions": decisions}


def target_id(targets, kind: str) -> str:
    key, = [k for k, t in targets.targets.items() if t["kind"] == kind]
    return key


@pytest.mark.parametrize("case", DATA["cases"], ids=["JGA", "Slot Accuracy"])
def test_actual_wrong_columns_become_complete_literal_metric_units(case: dict) -> None:
    targets = contract(case)
    target = targets.targets[target_id(targets, "fact")]
    assert target["comparison_units"]
    ref, = target["comparison_units"]
    unit = target["direct_evidence"][ref]
    assert unit["complete"] is True
    assert unit["metric_binding"] == "exact"
    assert len(unit["tables"]) == 1
    table = unit["tables"][0]
    assert len(table["cells"]) == 8
    metric = case["proposal"]["metric"].casefold()
    assert all(" ".join(c["column_headers"]).casefold() == metric for c in table["cells"])
    missing_row = ["Mistral-7B", "MemGuide"]
    expected = "0.80" if metric == "jga" else "0.56"
    assert any(c["row_headers"] == missing_row and c["value"] == expected for c in table["cells"])
    assert unit["proposal"] == case["proposal"]  # Paired strings and directions are not inferred.
    reply = approval(targets)
    normalized = json.loads(targets.normalize(json.dumps(reply)))
    assert normalized["structured_review"]["schema_id"].endswith(":v6")
    assert normalized["structured_review"]["raw_response"] == json.dumps(reply)
    assert normalized["structured_review"]["selected_evidence"]


@pytest.mark.parametrize("case", DATA["cases"], ids=["JGA", "Slot Accuracy"])
def test_old_flat_references_are_not_comparison_evidence(case: dict) -> None:
    key = case["original_target_id"]
    schema = {"properties": {"decisions": {"properties": {key: case["original_schema"]}}}}
    validate_review_response(json.dumps({"decisions": {key: case["original_decision"]}}), schema)
    targets = contract(case)
    reply = approval(targets)
    targets.normalize(json.dumps(reply))
    decision = reply["decisions"][target_id(targets, "fact")]
    decision["evidence_refs"] = case["original_decision"]["evidence_refs"]
    rejected = json.loads(targets.normalize(json.dumps(reply)))
    assert not rejected["decisions"]
    assert target_id(targets, "fact") not in rejected["structured_review"]["selected_evidence"]
    assert rejected["structured_review"]["invalid_facts"]


@pytest.mark.parametrize("status", ["unsupported", "supported"])
def test_comparison_is_required_and_rejection_survives_split_review(status: str) -> None:
    targets = contract(DATA["cases"][0])
    fact, comparison = target_id(targets, "fact"), target_id(targets, "comparison")
    reply = approval(targets)
    del reply["decisions"][comparison]
    with pytest.raises(AnalysisError, match="review_target_set_mismatch"):
        targets.normalize(json.dumps(reply))

    parts = []
    for key in (fact, comparison):
        batch = targets.select({key})
        reply = approval(batch)
        if key == comparison:
            reply["decisions"][key].update(status=status, evidence_refs=[])
        parts.append(json.loads(batch.normalize(json.dumps(reply))))
    merged = targets.assemble_batches(parts)
    if status == "supported":
        assert not merged.get("comparison_decisions")
        assert not batch.cacheable(json.dumps(reply))
        assert not targets.reuse_supported(merged)
    else:
        assert merged["comparison_decisions"][0]["status"] == "unsupported"
    assert merged["structured_review"]["invalid_facts"] == {fact: "unconfirmed_comparison"}
    assert not merged["decisions"]


@pytest.mark.parametrize("defect", ["missing_cell", "wrong_value", "foreign", "duplicate_cell",
                                    "wrong_page"])
def test_incomplete_or_inconsistent_source_does_not_form_an_approved_unit(defect: str) -> None:
    case = copy.deepcopy(DATA["cases"][0])
    cells = case["binding"]["source_evidence"]["cells"]
    chosen = next(c for c in cells if c["row_headers"] == ["Mistral-7B", "MemGuide"]
                  and c["column_headers"] == ["JGA"])
    if defect == "missing_cell":
        cells.remove(chosen)
    elif defect == "wrong_value":
        chosen["value"] = "2.08"
    elif defect == "foreign":
        chosen["source_url"] = "https://foreign.test"
    elif defect == "duplicate_cell":
        cells.append(copy.deepcopy(chosen))
    else:
        case["proposal"]["physical_page"] = 999
    targets = contract(case)
    target = targets.targets[target_id(targets, "fact")]
    assert not all(target["direct_evidence"][r]["complete"] for r in target["comparison_units"])
    reply = approval(targets)
    with pytest.raises(AnalysisError, match="review_invalid_decision"):
        targets.normalize(json.dumps(reply))


def test_unknown_metric_alias_is_not_silently_mapped_to_JGA() -> None:
    case = copy.deepcopy(DATA["cases"][0])
    case["proposal"]["metric"] = "Joint Goal Accuracy"
    targets = contract(case)
    target = targets.targets[target_id(targets, "fact")]
    unit = target["direct_evidence"][target["comparison_units"][0]]
    assert unit["metric_binding"] == "semantic_review_required"
    assert unit["proposal"]["metric"] == "Joint Goal Accuracy"
    assert len({tuple(c["column_headers"]) for c in unit["tables"][0]["cells"]}) > 1


def test_prose_only_metric_definition_is_not_forced_into_a_table_comparison() -> None:
    case = copy.deepcopy(DATA["cases"][0])
    case["claim"]["metadata"].pop("anchor_resolution")
    targets = contract(case)
    target = targets.targets[target_id(targets, "fact")]
    assert "comparison_units" not in target


def test_a_paragraph_inherits_the_closed_units_not_the_old_flat_choices() -> None:
    case = DATA["cases"][0]
    row = case["claim"]
    claim = Claim(row["text"], ClaimStatus(row["status"]),
        [EvidenceAnchor(**e) for e in row["evidence"]], row["rationale"], row["metadata"])
    context = {"experimental_result_proposals": [{"source_url": DATA["source_url"],
        "results": [case["proposal"]], "bindings": [case["binding"]]}],
        "paragraphs": [{"paragraph_id": "p1.experiment_interpretation.1",
            "source_url": DATA["source_url"], "text": claim.text,
            "supporting_claim_ids": ["c33"]}]}
    targets = build_review_targets([claim], json.dumps(context))
    fact, paragraph, comparison = targets.targets.values()
    assert comparison["kind"] == "comparison"
    assert fact["comparison_units"] == paragraph["comparison_units"]
    assert fact["direct_evidence"] == paragraph["direct_evidence"]
    reply = approval(targets)
    paragraph_id = next(k for k, t in targets.targets.items() if t["kind"] == "paragraph")
    reply["decisions"][paragraph_id]["covered_claim_ids"] = ["c33"]
    assert targets.normalize(json.dumps(reply))
    reply["decisions"][paragraph_id]["evidence_refs"] = []
    result = json.loads(targets.normalize(json.dumps(reply)))
    assert not result["explanation_decisions"] and result["decisions"]
    decision, = result["comparison_decisions"]
    assert decision["status"] == "supported"

    confirmed = {decision["target_id"]}
    final = build_review_targets([claim], json.dumps(context), confirmed_comparisons=confirmed)
    assert list(final.targets.values()) == [fact, paragraph]
    proposal = context["experimental_result_proposals"][0]["results"][0]
    context["experimental_result_proposals"][0]["results"] = [
        {**proposal, "conditions": ["Different evaluation scope."]}]
    changed = build_review_targets([claim], json.dumps(context), confirmed_comparisons=confirmed)
    assert target_id(changed, "comparison") not in confirmed


def test_unchanged_receipt_retains_explicit_unit_confirmation() -> None:
    targets = contract(DATA["cases"][0])
    reply = approval(targets)
    receipt = json.loads(targets.normalize(json.dumps(reply)))
    reused = targets.reuse_supported(receipt)
    assert reused == reply["decisions"]
    assembled = targets.assemble(receipt, None)
    assert assembled["structured_review"]["receipts"] == [receipt]
    assert "raw_response" not in assembled["structured_review"]


def test_an_invalid_comparison_response_cannot_enter_model_cache(tmp_path: Path) -> None:
    from research_radar.analysis.model_cache import CachedLLMProvider
    from research_radar.analysis.providers import ModelResponse

    targets = contract(DATA["cases"][0])
    reply = approval(targets)
    del reply["decisions"][target_id(targets, "comparison")]

    class Provider:
        name = "offline"
        supports_response_schema = True
        calls = 0

        def complete_with_schema(self, _messages, *, model, response_schema):
            self.calls += 1
            return ModelResponse(json.dumps(reply), model)

    provider = Provider()
    cached = CachedLLMProvider(provider, cache_dir=tmp_path, task_name="review")
    with pytest.raises(AnalysisError):
        cached.complete_with_schema([], model="offline", response_schema=targets.schema)
    assert provider.calls == 1
    assert not list(tmp_path.rglob("*.json"))
