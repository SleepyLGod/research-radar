"""Only losslessly bundled source anchors can stop being separate evidence choices."""

import copy
import json

import pytest
from test_table_comparison_review import DATA, approval, target_id

from research_radar.analysis.experimental_results import experimental_assertion_identity
from research_radar.analysis.review_targets import build_review_targets, validate_review_response
from research_radar.exceptions import AnalysisError
from research_radar.models import Claim, ClaimStatus, EvidenceAnchor, dataclass_to_dict


def caption_contract(*, defect: str = "", extra: bool = False, final: bool = False):
    case = copy.deepcopy(DATA["cases"][0])
    row = case["claim"]
    # Reproduce the duplication pattern with a synthetic caption and original table cells.
    caption = {"source_url": DATA["source_url"], "quote": "Table 3 compares FCP and MemGuide.",
               "location": "page 6; Table 3 caption", "source_title": "MemGuide", "confidence": 1}
    case["proposal"]["evidence"].append(copy.deepcopy(caption))
    offered = {**caption, "confidence": 0.7}
    if defect == "quote":
        offered["quote"] += " Independent evaluation condition."
    elif defect == "location":
        offered["location"] = "page 7; separate paragraph"
    elif defect == "source":
        offered["source_url"] = "https://other.test/paper"
    elif defect == "not_source_evidence":
        case["proposal"]["evidence"].pop()
        case["proposal"]["conditions"].append(caption["quote"])
    elif defect == "incomplete":
        cells = case["binding"]["source_evidence"]["cells"]
        cells.remove(next(cell for cell in cells if cell["column_headers"] == ["JGA"]))
    row["evidence"].append(offered)
    if extra:
        row["evidence"].append({**caption, "quote": "Scores are measured on held-out sessions."})
    claim = Claim(row["text"], ClaimStatus(row["status"]), [EvidenceAnchor(**e)
        for e in row["evidence"]], row["rationale"], row["metadata"])
    for binding in case["binding"]["assertions"]:
        if binding["claim_id"] == "c33":
            binding["assertion_sha256"] = experimental_assertion_identity(claim)
    context = {"experimental_result_proposals": [{"source_url": DATA["source_url"],
        "results": [case["proposal"]], "bindings": [case["binding"]]}]}
    if not final:
        return claim, build_review_targets([claim], json.dumps(context))
    condition = Claim("Scores use held-out sessions.", ClaimStatus.SUPPORTED,
                      [claim.evidence[-1]], metadata={"paper_reading": {"claim_id": "condition"}})
    context["paragraphs"] = [
        {"paragraph_id": "score", "source_url": DATA["source_url"],
         "text": claim.text, "supporting_claim_ids": ["c33"]},
        {"paragraph_id": "mixed", "source_url": DATA["source_url"],
         "text": claim.text + " " + condition.text, "supporting_claim_ids": ["c33", "condition"]}]
    return claim, build_review_targets([claim, condition], json.dumps(context),
        reviewed_facts={(DATA["source_url"], cid) for cid in ("c33", "condition")})


def test_caption_already_in_the_complete_unit_is_confirmed_once_without_losing_source() -> None:
    claim, targets = caption_contract()
    target = targets.targets[target_id(targets, "fact")]
    ordinary = set(target["direct_evidence"]) - set(target["comparison_units"])
    assert not ordinary
    unit = target["direct_evidence"][target["comparison_units"][0]]
    assert unit["complete"]
    assert {**dataclass_to_dict(claim.evidence[-1]), "confidence": 1} in unit[
        "proposal"]["evidence"]
    reply = approval(targets)
    decision = reply["decisions"][target_id(targets, "fact")]
    assert decision["evidence_refs"] == target["comparison_units"]
    assert targets.normalize(json.dumps(reply))


@pytest.mark.parametrize("defect", ["quote", "location", "source", "not_source_evidence",
                                    "incomplete"])
def test_nonidentical_unbundled_or_incomplete_context_keeps_its_own_choice(defect: str) -> None:
    _, targets = caption_contract(defect=defect)
    target = targets.targets[target_id(targets, "fact")]
    assert set(target["direct_evidence"]) - set(target.get("comparison_units", []))
    reply = approval(targets)
    decision = reply["decisions"][target_id(targets, "fact")]
    decision["evidence_refs"] = []
    with pytest.raises(AnalysisError):
        validate_review_response(json.dumps(reply), targets.schema)


def test_a_comparison_confirmation_never_covers_additional_independent_text() -> None:
    _, targets = caption_contract(extra=True)
    target = targets.targets[target_id(targets, "fact")]
    ordinary = set(target["direct_evidence"]) - set(target["comparison_units"])
    assert len(ordinary) == 1
    proof = target["direct_evidence"][next(iter(ordinary))]
    assert proof["quote"] == "Scores are measured on held-out sessions."
    reply = approval(targets)
    assert json.loads(targets.normalize(json.dumps(reply)))["decisions"]
    reply["decisions"][target_id(targets, "fact")]["evidence_refs"] = target["comparison_units"]
    rejected = json.loads(targets.normalize(json.dumps(reply)))
    assert not rejected["decisions"]
    assert rejected["structured_review"]["invalid_facts"]


def test_complete_column_can_stand_alone_only_for_its_reviewed_facts() -> None:
    _, targets = caption_contract(extra=True, final=True)
    reply = approval(targets)
    for key, target in targets.targets.items():
        decision = reply["decisions"][key]
        if target["kind"] == "paragraph":
            decision["covered_claim_ids"] = target["supporting_claim_ids"]
        if target["kind"] == "paragraph" and target.get("comparison_units"):
            decision["evidence_refs"] = target["comparison_units"]
    result = json.loads(targets.normalize(json.dumps(reply)))
    assert len(result["decisions"]) == 2
    assert [p["paragraph_id"] for p in result["explanation_decisions"]] == ["score"]
    assert targets.assemble_batches([result])["decisions"] == result["decisions"]
    reply["decisions"][target_id(targets, "comparison")]["status"] = "needs_review"
    result = json.loads(targets.normalize(json.dumps(reply)))
    assert not result["explanation_decisions"]
    assert [d["claim_index"] for d in result["decisions"]] == [2]


def test_rechecked_table_claims_need_their_own_columns_not_an_unrelated_quote() -> None:
    url = DATA["source_url"]
    claims, proposals = [], []
    for case in copy.deepcopy(DATA["cases"]):
        row = case["claim"]
        original = row["metadata"].pop("localization")["original_text"]
        claim = Claim(original, ClaimStatus.SUPPORTED,
            [EvidenceAnchor(**e) for e in row["evidence"]], metadata=row["metadata"])
        claim.evidence.append(EvidenceAnchor(url, "See also the baseline discussion.", "page 5"))
        for binding in case["binding"]["assertions"]:
            if binding["claim_id"] == claim.metadata["paper_reading"]["claim_id"]:
                binding["assertion_sha256"] = experimental_assertion_identity(claim)
        claims.append(claim)
        proposals.append({"source_url": url, "results": [case["proposal"]],
                          "bindings": [case["binding"]]})
    ids = [c.metadata["paper_reading"]["claim_id"] for c in claims]
    paragraph = {"paragraph_id": "results", "text": " ".join(c.text for c in claims),
                 "source_url": url, "supporting_claim_ids": ids}
    targets = build_review_targets(claims, json.dumps({"paragraphs": [paragraph],
        "experimental_result_proposals": proposals}), reviewed_facts={(url, cid) for cid in ids},
        recheck_facts=True)
    reply = approval(targets)
    for key, target in targets.targets.items():
        if "comparison_units" in target:
            reply["decisions"][key]["evidence_refs"] = list(target["comparison_units"])
    key = target_id(targets, "paragraph")
    decision = reply["decisions"][key]
    decision["covered_claim_ids"] = ids
    result = json.loads(targets.normalize(json.dumps(reply)))
    assert len(result["decisions"]) == 2 and result["explanation_decisions"]

    decision["evidence_refs"].pop()
    assert not json.loads(targets.normalize(json.dumps(reply)))["explanation_decisions"]
    proofs = targets.targets[key]["direct_evidence"]
    decision["evidence_refs"].append(next(ref for ref, p in proofs.items() if "quote" in p))
    assert not targets.cacheable(json.dumps(reply))
    assert not json.loads(targets.normalize(json.dumps(reply)))["explanation_decisions"]
