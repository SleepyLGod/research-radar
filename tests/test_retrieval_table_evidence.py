"""Saved retrieval notation and literal multi-line table headers stay reviewable."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from research_radar.analysis.anchor_repair import (
    apply_anchor_resolution,
    is_evidence_review_candidate,
    resolve_quote,
)
from research_radar.analysis.review import apply_model_review_decisions, fact_is_reviewed
from research_radar.evidence.tables import table_source_context
from research_radar.models import (
    Artifact,
    Claim,
    ClaimStatus,
    EvidenceAnchor,
    SourceCandidate,
    SourceType,
)

SAVED = json.loads(
    (Path(__file__).parent / "fixtures/method_flow/retrieval_table_evidence.json").read_text()
)


def source_and_claim(
    text: str, quotes: list[str], source: str | None = None,
) -> tuple[Artifact, Claim]:
    """Use public source text without repairing quotations or adding review decisions."""
    artifact = Artifact(
        SourceCandidate("MemConflict", SAVED["source_url"], SourceType.PAPER, "offline"),
        source if source is not None else "\n\n".join(quotes),
    )
    claim = Claim(text, ClaimStatus.SUPPORTED,
                  evidence=[EvidenceAnchor(artifact.source.url, quote) for quote in quotes])
    return artifact, claim


def test_a_version_can_explain_notation_but_cannot_supply_a_score() -> None:
    artifact, claim = source_and_claim("The generator was Sonnet 4.6.", ["We used sonnet-4.6."])
    claim.metadata["paper_reading"] = {"claim_id": "generator"}
    score = replace(claim, text="The score was 4.6.")
    (pending, rejected), _, _ = apply_anchor_resolution([claim, score], artifact)
    assert is_evidence_review_candidate(pending, artifact)
    assert not is_evidence_review_candidate(rejected, artifact)
    assert not pending.is_publishable() and not rejected.is_publishable()


@pytest.mark.parametrize(("quote", "text", "status"), [
    ("The error was 10³.", "The error was 103.", "failed"),
    ("White-box retrieval with𝐾∈{2,500}.", "White-box retrieval: K=2 and K=500.", "needs_review"),
    ("White-box retrieval with𝐾∈{2,500}.", "White-box retrieval uses K=2500.", "failed"),
])
def test_numeric_evidence_preserves_exponents_and_set_members(
    quote: str, text: str, status: str,
) -> None:
    artifact, claim = source_and_claim(text, [quote])
    _, (resolution,), _ = apply_anchor_resolution([claim], artifact)
    assert resolution.status == status


def test_saved_retrieval_set_needs_review_of_default_and_sensitivity_roles() -> None:
    artifact, claim = source_and_claim(**SAVED["retrieval"])
    claim.metadata["paper_reading"] = {"claim_id": "setup"}
    (checked,), _, _ = apply_anchor_resolution([claim], artifact)
    assert is_evidence_review_candidate(checked, artifact)
    assert checked.text == claim.text and checked.evidence == claim.evidence
    assert not checked.is_publishable() and not fact_is_reviewed(checked)


@pytest.mark.parametrize(("value", "status"), [("3", "matched"), ("2", "needs_review"),
                                               ("999", "failed")])
def test_main_assignment_is_distinct_from_a_sensitivity_value_or_missing_number(
    value: str, status: str,
) -> None:
    artifact, claim = source_and_claim(**SAVED["retrieval"])
    claim = replace(claim, text=f"The main white-box evaluation uses K={value}.")
    checked, resolutions, _ = apply_anchor_resolution([claim], artifact)
    assert resolutions[0].status == status
    assert not fact_is_reviewed(checked[0])


def test_same_values_do_not_override_a_verifiers_default_role_rejection() -> None:
    artifact, original = source_and_claim(**SAVED["retrieval"])
    wrong = replace(original, text=(
        "The default white-box retrieval depth is K=2, with K=3 and K=5 in sensitivity analysis."
    ))
    checked, _, _ = apply_anchor_resolution([wrong], artifact)
    # Numeric presence is not a semantic approval of default versus sensitivity roles.
    assert not fact_is_reviewed(checked[0])
    reviewed, _ = apply_model_review_decisions(checked, json.dumps({"decisions": [{
        "claim_index": 1, "status": "unsupported",
        "reason": "Default and sensitivity roles are swapped; the main setting is K=3.",
    }]}))
    assert not reviewed[0].is_publishable()


@pytest.mark.parametrize("saved", SAVED["table"]["claims"], ids=lambda c: c["claim_id"])
def test_saved_multiline_headers_do_not_turn_metric_names_into_systems(saved: dict) -> None:
    artifact, claim = source_and_claim(saved["text"], saved["quotes"], SAVED["table"]["text"])
    checked, resolutions, _ = apply_anchor_resolution([claim], artifact)
    assert resolutions[0].status == "matched"
    assert not fact_is_reviewed(checked[0])
    context = resolve_quote(saved["quotes"][1], artifact).table
    assert context is not None and context["columns"] == []
    assert "SEH@3 SRS SEH@3 SRS SEH@3 SRS SEH@3 SRS" in context["headers"]
    assert all(
        artifact.text[s["start"]:s["end"]] == s["text"] for s in context["segments"]
    )


@pytest.mark.parametrize("text", [
    "OtherSystem has SRS of 0.5879.", "MemOS has SRS of 0.9879.",
])
def test_multiline_headers_preserve_entity_and_value_rejections(text: str) -> None:
    saved = SAVED["table"]["claims"][1]
    artifact, claim = source_and_claim(text, saved["quotes"], SAVED["table"]["text"])
    checked, _, _ = apply_anchor_resolution([claim], artifact)
    assert not checked[0].is_publishable()


def test_multiline_header_roles_come_from_source_not_a_metric_name_allowlist() -> None:
    row = "MemOS 0.80 0.59"
    source = "Table 4. Evaluation.\nMemory\nSystem\nMacro\nAverage\nZZZ YYY\n" + row
    artifact, claim = source_and_claim("MemOS reports ZZZ of 0.80.", [row], source)
    checked, resolutions, _ = apply_anchor_resolution([claim], artifact)
    assert resolutions[0].status == "matched"
    assert not fact_is_reviewed(checked[0])


@pytest.mark.parametrize("boundary", ["[page 2]", "4 Results", "Table 5. Other results.", ""])
def test_multiline_header_search_does_not_borrow_earlier_table_metrics(boundary: str) -> None:
    row = "MemOS 0.80 0.59"
    source = f"Table 4. Earlier evaluation.\nMemory\nSystem\nZZZ YYY\n{boundary}\n{row}"
    artifact, claim = source_and_claim("MemOS reports ZZZ of 0.80.", [row], source)
    checked, _, _ = apply_anchor_resolution([claim], artifact)
    assert not checked[0].is_publishable()


def test_multiline_header_search_keeps_its_character_budget() -> None:
    row = "MemOS 0.80 0.59"
    source = "Table 4. Evaluation.\n" + "Memory\n" * 200 + "ZZZ YYY\n" + row
    start = source.index(row)
    context = table_source_context(source, start, start + len(row))
    assert context is not None and context["segments"] == []
    assert context["headers"] == [] and context["columns"] == []
    artifact, claim = source_and_claim("MemOS reports ZZZ of 0.80.", [row], source)
    checked, _, _ = apply_anchor_resolution([claim], artifact)
    assert not checked[0].is_publishable()


@pytest.mark.parametrize("value", ["0.4375", "0.8449"])
def test_glued_table_cells_are_not_split_to_recover_a_claim_value(value: str) -> None:
    row = "MemOS 0.37930.3818 0.43750.23610.8449 0.5539"
    source = "Table 3. Evaluation.\nMemory System Dynamic Static Conditional Average\n" + row
    artifact, claim = source_and_claim(f"MemOS reports {value}.", [row], source)
    checked, resolutions, _ = apply_anchor_resolution([claim], artifact)
    assert resolutions[0].reason == "numeric anchor missing claim values"
    assert not checked[0].is_publishable()


def test_separate_pdf_row_can_support_review_but_not_lend_another_methods_score() -> None:
    # StateMemBench: the second table's header and data are separate source blocks.
    summary = ("Long context 0.5500.666 0.6120.587\nMem0 0.566 0.594 0.481 0.462\n"
               "StateMem (ours) 0.580 0.656 0.566 0.592")
    detail = "Long context0.666 0.957 1.000\nMem0 0.594 0.929 0.589"
    source = f"[page 6]\nTable 4: Accuracy\n{summary}\n\n[page 21]\ndeepseek-flash\n{detail}"
    artifact, claim = source_and_claim(
        "StateMem scored 0.656, long context 0.666, and Mem0 0.594.", [summary, detail], source)
    artifact.metadata["pdf_number_breaks"] = [source.index("context0.666") + len("context")]
    claim.metadata["paper_reading"] = {"claim_id": "c61"}
    wrong = replace(claim, text=claim.text.replace("0.666", "0.929"))
    (pending, rejected), _, _ = apply_anchor_resolution([claim, wrong], artifact)
    assert is_evidence_review_candidate(pending, artifact)
    assert pending.evidence == claim.evidence and not pending.is_publishable()
    assert not rejected.is_publishable() and not is_evidence_review_candidate(rejected, artifact)


def test_unrelated_counts_do_not_establish_a_retrieval_setting() -> None:
    artifact, claim = source_and_claim(
        "White-box retrieval uses K=2 and K=5.", ["The study used 2 queries and 5 trials."]
    )
    checked, _, _ = apply_anchor_resolution([claim], artifact)
    assert not checked[0].is_publishable()


@pytest.mark.parametrize("name", ["Figure 1", "Fig. 1"])
def test_table_headers_cannot_capture_a_distant_figure_title(name: str) -> None:
    row = "MemGuide 0.80 3.19"
    source = (
        f"{name}: WrongSystem performance across tasks\nLegend\nPrimary\nSecondary\n"
        f"Tertiary\nMethod JGA DTE\n{row}\nTable 2: Actual table."
    )
    artifact, claim = source_and_claim("WrongSystem reports JGA of 0.80.", [row], source)
    checked, _, _ = apply_anchor_resolution([claim], artifact)
    assert not checked[0].is_publishable()


def test_set_delimiters_are_not_thousands_separators() -> None:
    artifact, claim = source_and_claim(
        "White-box retrieval uses K=2 and K=500.", ["White-box retrieval settings: K∈{2,500}."]
    )
    _, resolutions, _ = apply_anchor_resolution([claim], artifact)
    assert resolutions[0].status == "needs_review"


def test_nonset_thousands_separators_keep_their_numeric_meaning() -> None:
    quote = "White-box retrieval uses K=2 for 2,500 queries."
    artifact, claim = source_and_claim(
        "White-box retrieval uses K=2 for 2500 queries.", [quote]
    )
    checked, resolutions, _ = apply_anchor_resolution([claim], artifact)
    assert resolutions[0].status == "matched"
    assert not fact_is_reviewed(checked[0])
