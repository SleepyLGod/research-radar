"""Optional source exhibits for paragraphs that survived final review."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import replace
from typing import Any

from research_radar.analysis.experimental_results import ExperimentalResult, bound_comparison_column
from research_radar.analysis.review import fact_is_reviewed
from research_radar.models import Claim

# Public section order and the label keys shared by the article renderers.
SECTIONS = (
    ("opening_context", "opening_context"),
    ("core_thesis", "core_thesis"),
    ("problem_walkthrough", "problem"),
    ("solution_walkthrough", "solution"),
    ("experiment_interpretation", "experiments"),
    ("related_work_context", "related_work"),
    ("limitations_discussion", "limitations"),
    ("plain_language_story", "plain_example"),
    ("reader_takeaway", "reader_takeaway"),
)


def _table_sources(results: list[ExperimentalResult], reviewed: dict[str, Claim]) -> list[str]:
    """A shared source block may start with a neighboring table's caption."""
    sources = []
    for result in results:
        if result.source_kind != "table":
            continue
        labels = result.table_labels
        for cid in result.supporting_claim_ids:
            if cid not in reviewed:
                continue
            for anchor in result.shared_anchors(reviewed[cid]):
                caption = re.match(r"^(Table \d+)[:.]\s", anchor.quote)
                page = re.fullmatch(r"page (\d+)(?:; source block [^;]+)?", anchor.location or "")
                if (caption and caption[1] in labels and page
                        and result.physical_page in (None, int(page[1]))):
                    sources.append(f"{caption[1]} · p. {page[1]}")
    return list(dict.fromkeys(sources))


def _tables(
    results: list[ExperimentalResult], reviewed: dict[str, Claim], indices: dict[str, int],
) -> tuple[list[dict], list[str]]:
    groups: dict[tuple, dict] = {}
    for result in results:
        selected = bound_comparison_column(result, reviewed)
        if selected is None or selected[0] not in indices:
            continue
        cid, column = selected
        values = {tuple(c["row_headers"]): c["value"] for c in column["cells"]}
        key = (column["table_id"], column["document_sha256"], frozenset(values))
        group = groups.setdefault(key, {
            "label": result.source_label, "page": column["physical_page"],
            "claim_indices": [], "columns": [],
            "rows": [{"headers": list(row), "values": []} for row in values],
        })
        metric = " / ".join(column["column_headers"][0])
        if metric not in group["columns"]:
            group["columns"].append(metric)
            if indices[cid] not in group["claim_indices"]:
                group["claim_indices"].append(indices[cid])
            for row in group["rows"]:
                row["values"].append(values[tuple(row["headers"])])
    tables = list(groups.values())
    displayed = {f"{t['label']} · p. {t['page']}" for t in tables}
    cited = {cid: reviewed[cid] for cid in indices if cid in reviewed}
    return tables, [s for s in _table_sources(results, cited) if s not in displayed]


def unique_figures(figures: list[dict]) -> list[dict]:
    """Use source asset identity, not the numbered copy or similarity of captions."""
    seen = set()
    kept = []
    for figure in figures:
        if not isinstance(figure, dict):
            continue
        path = figure.get("original_path") or figure.get("relative_path")
        key = (figure.get("source_url"), path)
        if path and key in seen:
            continue
        seen.add(key)
        kept.append(figure)
    return kept


def _cites_figure(figure: dict, support: dict[str, Claim]) -> bool:
    # matched_claim is only a lexical ranking hint. Require an actual cited caption.
    label, caption = figure.get("label"), figure.get("caption")
    if not label or not caption or not caption.startswith((label + ":", label + ".")):
        return False
    return any(a.source_url == figure.get("source_url")
               and " ".join(caption.split()) in " ".join(a.quote.split())
               for claim in support.values() for a in claim.evidence)


def reader_attachments(
    results: list[ExperimentalResult], claims: list[Claim],
    citations: dict[str, list[list[int]]], figures: list[dict],
) -> dict[str, list[dict]]:
    """Index only explicit public citations, in their post-review paragraph order."""
    attachments = {}
    # Conditions may appear elsewhere in approved prose. The actual table anchor
    # must still be cited by the paragraph that displays it.
    cited = {i for groups in citations.values() for group in groups for i in group}
    reviewed = {}
    for i in cited:
        claim = claims[i]
        original = claim.metadata.get("localization", {}).get("original_text", claim.text)
        if fact_is_reviewed(replace(claim, text=original)):
            reviewed[claim.metadata["paper_reading"]["claim_id"]] = claim
    remaining = [f for f in figures if f.get("relative_path") and f.get("renderable", True)]
    for key, groups in citations.items():
        blocks = []
        for indices in groups:
            refs = {claims[i].metadata["paper_reading"]["claim_id"]: i for i in indices}
            support = {cid: claims[i] for cid, i in refs.items()}
            tables, sources = (_tables(results, reviewed, refs)
                               if key == "experiment_interpretation" else ([], []))
            paths = [f["relative_path"] for f in remaining if _cites_figure(f, support)]
            remaining = [f for f in remaining if f["relative_path"] not in paths]
            blocks.append({"tables": tables, "figures": paths} if tables or paths else {})
            if sources:
                blocks[-1]["table_sources"] = sources
        if any(blocks):
            attachments[key] = blocks
    return attachments


def reading_blocks(entry: dict[str, Any], key: str) -> Iterator[tuple[str, list, list, str]]:
    """Yield prose with its exhibits. Missing optional metadata leaves legacy prose intact."""
    explanation = entry.get("reader_explanation")
    text = explanation.get(key) if isinstance(explanation, dict) else None
    if not isinstance(text, str) or not text.strip():
        return
    parts = text.split("\n\n")
    blocks = entry.get("reader_attachments", {}).get(key, [])
    if len(blocks) != len(parts):
        for part in parts:
            yield part, [], [], ""
        return
    shown: list[dict] = []
    for part, block in zip(parts, blocks, strict=True):
        figures = [f for f in unique_figures(entry.get("figures") or [])
                   if f.get("relative_path") in block.get("figures", [])]
        tables = [table for table in block.get("tables", []) if table not in shown]
        shown.extend(tables)
        yield part, tables, figures, " / ".join(block.get("table_sources", []))
