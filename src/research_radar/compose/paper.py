"""Markdown rendering for a single-paper research brief."""

from __future__ import annotations

from research_radar.analysis.explanation_policy import (
    claim_section_text,
    public_explanation,
)
from research_radar.analysis.paper_reading import PaperReading
from research_radar.compose.markdown import comparison_markdown
from research_radar.compose.reading import SECTIONS, reader_attachments, reading_blocks
from research_radar.evidence.policy import publishable_claims
from research_radar.models import Claim


def render_paper_brief(
    reading: PaperReading,
    claims: list[Claim],
    *,
    language: str = "en",
    reviewed_prose_only: bool = False,
) -> str:
    """Render a conservative, evidence-backed paper brief."""

    verified = publishable_claims(claims)
    if reading.source_url:
        verified = [claim for claim in verified
                    if {a.source_url for a in claim.evidence} == {reading.source_url}]
    citations: dict[str, list[list[int]]] = {}
    explanation, _ = public_explanation(
        reading.reader_explanation,
        verified,
        source_url=reading.source_url,
        include_fallbacks=not reviewed_prose_only,
        citations=citations,
    )
    entry = {"reader_explanation": explanation, "reader_attachments": reader_attachments(
        reading.experimental_results, verified, citations, [],
    )}
    labels = _paper_labels(language)
    lines = [f"# {labels['title']}: {reading.title}", ""]
    for key, label in SECTIONS:
        blocks = list(reading_blocks(entry, key))
        if blocks:
            lines.append(f"## {labels[label]}")
        for text, tables, _, sources in blocks:
            lines.extend([text, ""])
            for table in tables:
                lines.extend(comparison_markdown(table, language))
            if sources:
                lines.extend([f"*{sources}*", ""])
    if not reviewed_prose_only and not explanation["reader_takeaway"]:
        critique = claim_section_text(verified, "critical_assessment")
        if critique and critique not in explanation.values():
            lines.extend([f"## {labels['critique']}", critique, ""])
    lines.extend([f"## {labels['evidence']}", _evidence_trail(verified, language=language)])
    return "\n".join(lines).strip() + "\n"


def _paper_labels(language: str) -> dict[str, str]:
    if language == "zh":
        return {
            "title": "ResearchRadar 论文简报", "core_thesis": "本质判断",
            "opening_context": "领域背景", "problem": "问题与动机",
            "solution": "方法与机制", "experiments": "实验与评估",
            "plain_example": "通俗例子", "related_work": "相关工作",
            "limitations": "局限与未来工作", "critique": "中立批判",
            "reader_takeaway": "研究启示", "evidence": "证据链",
        }
    return {
        "title": "ResearchRadar Paper Brief", "core_thesis": "Essence",
        "opening_context": "Background", "problem": "Problems and Motivation",
        "solution": "Solution", "experiments": "Experiments",
        "plain_example": "Plain-language Example", "related_work": "Related Work",
        "limitations": "Limitations and Future Work", "critique": "Critique",
        "reader_takeaway": "Takeaway", "evidence": "Evidence Trail",
    }


def _evidence_trail(claims: list[Claim], *, language: str) -> str:
    if not claims:
        return "No publishable claims passed evidence validation."
    blocks = []
    for claim in claims:
        anchors = []
        for anchor in claim.evidence:
            location = f" ({anchor.location})" if anchor.location else ""
            source = anchor.source_title or anchor.source_url
            anchors.append(f"- {source}{location}: {anchor.quote}")
        claim_text = _localized_claim_text(claim.text, language=language)
        blocks.append(claim_text + "\n" + "\n".join(anchors))
    return "\n\n".join(blocks)


def _localized_claim_text(text: str, *, language: str) -> str:
    if language != "zh":
        return text
    prefix_map = {
        "Problem:": "问题：",
        "Solution:": "方法：",
        "Related work:": "相关工作：",
        "Experiment:": "实验：",
        "Limitations:": "局限：",
        "Critical assessment:": "批判判断：",
        "Essence:": "本质：",
    }
    for prefix, localized in prefix_map.items():
        if text.startswith(prefix):
            return localized + text[len(prefix) :].lstrip()
    return text
