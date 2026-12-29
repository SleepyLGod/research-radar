"""Deterministic evidence anchor resolution and quote-only repair."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, field, replace

from research_radar.analysis.paper_reading import ATTRIBUTION_REVIEW
from research_radar.analysis.providers import LLMProvider, Message
from research_radar.analysis.source_references import (
    SourceIndex,
    SourceReferenceError,
    build_source_index,
)
from research_radar.evidence.pdf_tables import table_context_for_match
from research_radar.evidence.quotes import QuoteMatch, find_quote
from research_radar.evidence.tables import numeric_row, table_source_context
from research_radar.models import (
    Artifact,
    Claim,
    ClaimStatus,
    EvidenceAnchor,
    ReviewFinding,
    dataclass_to_dict,
)

_CONTEXT_BOUNDARY = re.compile(
    r"^(?:\[page \d+\]$|\d+(?:\.\d+)*[.)]?\s+[A-Z]|(?:Table|Figure)\s+\d+\s*[:.])"
)
_CONTEXT_LIMIT = 1200
_SMALL_CARDINALS = "zero one two three four five six seven eight nine ten".split()
_SECTION_REFERENCE = re.compile(r"\bsection\s+(\d+(?:\.\d+)*)\b", re.IGNORECASE)
_RETRIEVAL_SET = re.compile(
    r"\bK\s*(?:∈|=)\s*\{\s*([1-9]\d*(?:\s*,\s*[1-9]\d*)*)\s*\}", re.IGNORECASE,
)
_RETRIEVAL_SCALAR = re.compile(
    r"\b(?:top[-‑–— ]|K\s*=\s*)([1-9]\d*)(?!\d|\.\d)", re.IGNORECASE,
)
_VERSIONED_MODEL = re.compile(r"\b[A-Za-z][\w-]*[ \t]+\d+\.\d+[ \t]+\d+[BM]\b")
_METRIC_CUTOFF = re.compile(
    r"(?<![A-Za-z0-9_])(?P<name>[A-Za-z][A-Za-z0-9_-]*)"
    r"(?P<separator>@|[ \t]+at[ \t]+)(?P<cutoff>\d+)(?!\w|\.\d)", re.IGNORECASE,
)


@dataclass(frozen=True)
class _AnchorIssue:
    reason: str
    reviewable: bool = False


def _candidate_binding(claim: Claim) -> str:
    return hashlib.sha256(json.dumps({"text": claim.text, "status": claim.status.value,
        "evidence": [dataclass_to_dict(e) for e in claim.evidence],
        "identity": claim.metadata.get("paper_reading"),
        "resolution": claim.metadata.get("anchor_resolution")},
        sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def is_evidence_review_candidate(claim: Claim, artifact: Artifact) -> bool:
    """Admit only a fresh local ambiguity, bound to unchanged source and assertion bytes."""
    marker = claim.metadata.get("evidence_review_candidate", {})
    return (claim.status == ClaimStatus.NEEDS_REVIEW
        and not any(key in claim.metadata for key in ("model_review", "fact_review"))
        and marker.get("code") in {"anchor_semantics", "reader_proposal"}
        and marker.get("binding_sha256") == _candidate_binding(claim)
        and marker.get("source_url") == artifact.source.url
        and marker.get("source_text_sha256") == hashlib.sha256(artifact.text.encode()).hexdigest()
        and bool(claim.evidence)
        and all(e.source_url == artifact.source.url
                and find_quote(e.quote, artifact.text) is not None for e in claim.evidence))


@dataclass(frozen=True)
class AnchorResolution:
    """Resolution status for one claim evidence anchor."""

    claim_index: int
    claim_text: str
    status: str
    reason: str
    quote: str | None = None
    resolved_quote: str | None = None
    location: str | None = None
    page: int | None = None
    table: dict[str, object] | None = None
    number_breaks: tuple[int, ...] = ()

    def spaced_quote(self) -> str:
        """Use only PDF spacing within this exact quote for numeric review."""
        text = self.quote or ""
        for i in reversed(self.number_breaks):
            text = text[:i] + " " + text[i:]
        return text


@dataclass(frozen=True)
class AnchorRepairAttempt:
    """Audit record for one quote-only repair attempt."""

    claim_index: int
    claim_text: str
    status: str
    reason: str
    quote: str | None = None
    location: str | None = None
    page: int | None = None
    metadata: dict[str, object] = field(default_factory=dict)


def resolve_quote(
    quote: str, artifact: Artifact, *, location: str | None = None,
) -> AnchorResolution:
    """Resolve a quote against an artifact without semantic fuzzy matching."""

    return _resolve_quote(quote, artifact, location, build_source_index(artifact))


def _resolve_quote(
    quote: str, artifact: Artifact, location: str | None, source: SourceIndex,
) -> AnchorResolution:
    quote = quote.strip()
    try:
        unit = source.selected_unit(quote, location)
    except SourceReferenceError as exc:
        return AnchorResolution(0, "", "failed", f"invalid source selection: {exc}", quote=quote)
    if not quote:
        return AnchorResolution(0, "", "failed", "empty quote", quote=quote)
    if unit is None:
        match = find_quote(quote, artifact.text)
    else:
        original = artifact.text[unit.start : unit.end]
        start = unit.start + len(original) - len(original.lstrip())
        match = QuoteMatch(start, start + len(quote), "source_block")
    if match is not None:
        result = _quote_resolution(quote, artifact, (match.start, match.end), match.kind)
        if unit is not None:
            result = replace(result, location=f"page {unit.page}", page=unit.page)
            # PDF row offsets include the original block's surrounding whitespace.
            match = QuoteMatch(unit.start, unit.end, "source_block")
        context = "\n".join([result.resolved_quote or quote,
                             *(s["text"] for s in result.table["segments"])]) \
            if result.table else result.resolved_quote or quote
        positioned = table_context_for_match(artifact, match, context, result.page)
        if positioned:
            table = result.table or {"segments": [], "headers": [], "quoted_rows": [],
                                     "columns": []}
            rows = _positioned_rows(positioned)
            table = {**table, "headers": [" ".join(c["column_headers"])
                                           for c in positioned["table"]["cells"]],
                     "quoted_rows": rows, "columns": [], "positioned": positioned,
                     "binding": "positioned literal cells"}
            result = replace(result, table=table)
        return result
    return AnchorResolution(0, "", "failed", "quote not found", quote=quote)


def _claim_resolution(
    index: int, claim: Claim, artifact: Artifact, anchors: list[AnchorResolution],
) -> AnchorResolution:
    if not anchors:
        return AnchorResolution(index, claim.text, "failed", "missing evidence")
    for anchor in anchors:
        if anchor.status == "failed" and anchor.reason.startswith("invalid source selection:"):
            return replace(anchor, claim_index=index, claim_text=claim.text)
    if any(e.source_url != artifact.source.url for e in claim.evidence):
        return AnchorResolution(index, claim.text, "failed", "anchor source identity mismatch")
    matched = [anchor for anchor in anchors if anchor.status != "failed"]
    if not matched:
        return AnchorResolution(index, claim.text, "failed", "all anchors unmatched",
                                quote=claim.evidence[0].quote)

    # Tables belong to the individual anchors, not the claim-level summary.
    first = replace(matched[0], claim_index=index, claim_text=claim.text, table=None)
    if len(matched) != len(anchors):
        return replace(first, status="partial", reason="some anchors unmatched")
    if issue := _anchor_issue(claim, matched):
        return replace(first, status="needs_review" if issue.reviewable else "failed",
                       reason=issue.reason)
    return first


def apply_anchor_resolution(
    claims: list[Claim],
    artifact: Artifact,
) -> tuple[list[Claim], list[AnchorResolution], list[ReviewFinding]]:
    """Downgrade claims whose anchors cannot be resolved in the artifact."""

    resolutions: list[AnchorResolution] = []
    checked: list[Claim] = []
    findings: list[ReviewFinding] = []
    source = build_source_index(artifact)
    for index, claim in enumerate(claims, start=1):
        anchors = [_resolve_quote(a.quote, artifact, a.location, source) for a in claim.evidence]
        resolution = _claim_resolution(index, claim, artifact, anchors)
        resolutions.append(resolution)
        if resolution.status in {"matched", "needs_review"}:
            contexts = []
            for anchor, resolved in zip(claim.evidence, anchors, strict=True):
                if (
                    resolved.resolved_quote
                    and (resolved.resolved_quote != anchor.quote or resolved.table)
                    and anchor.source_url == artifact.source.url
                ):
                    context = {
                        "source_url": anchor.source_url,
                        "quote": anchor.quote,
                        "text": resolved.resolved_quote[:_CONTEXT_LIMIT],
                        "location": resolved.location,
                    }
                    if resolved.table:
                        context.update(resolved.table)
                        context["text"] = "\n[separate source excerpt]\n".join(
                            segment["text"] for segment in resolved.table["segments"]
                        )
                    contexts.append(context)
            candidate = replace(
                claim,
                status=ClaimStatus.NEEDS_REVIEW
                    if resolution.status == "needs_review" and claim.is_publishable()
                    else claim.status,
                metadata={
                    **claim.metadata,
                    "anchor_resolution": {
                        "status": resolution.status,
                        "reason": resolution.reason,
                        "evidence_contexts": contexts,
                    },
                },
            )
            # Wording can require a decision, but cannot establish a ranking or refute one.
            reading = claim.metadata.get("paper_reading", {})
            proposal = (resolution.status == "matched" and claim.status == ClaimStatus.NEEDS_REVIEW
                        and (reading.get("publishable_default") is False
                             or reading.get("status_reason") == ATTRIBUTION_REVIEW))
            ambiguous = resolution.status == "needs_review" and claim.is_publishable()
            if ((ambiguous or proposal) and reading.get("claim_id")
                    and not any(key in claim.metadata for key in ("model_review", "fact_review"))):
                candidate = replace(candidate, metadata={**candidate.metadata,
                    "evidence_review_candidate": {
                        "code": "reader_proposal" if proposal else "anchor_semantics",
                        "source_url": artifact.source.url,
                        "source_text_sha256": hashlib.sha256(artifact.text.encode()).hexdigest(),
                        "binding_sha256": _candidate_binding(candidate)}})
            checked.append(candidate)
            if resolution.status == "needs_review":
                findings.append(_resolution_finding(resolution, "warning"))
            continue
        if claim.is_publishable():
            checked.append(
                replace(
                    claim,
                    status=ClaimStatus.UNSUPPORTED,
                    metadata={
                        **claim.metadata,
                        "anchor_resolution": {
                            "status": resolution.status,
                            "reason": resolution.reason,
                        },
                    },
                )
            )
            findings.append(_resolution_finding(resolution, "error"))
        elif resolution.status == "partial" or claim.status == ClaimStatus.NEEDS_REVIEW:
            checked.append(claim)
            findings.append(_resolution_finding(resolution, "warning"))
        else:
            checked.append(claim)
    return checked, resolutions, findings


def apply_anchor_repair(
    claims: list[Claim],
    artifact: Artifact,
    provider: LLMProvider | None,
    *,
    model: str | None,
) -> tuple[list[Claim], list[AnchorResolution], list[AnchorRepairAttempt], list[ReviewFinding]]:
    """Repair missing anchors by asking for exact quotes from the ingested artifact."""

    resolved_claims, resolutions, resolution_findings = apply_anchor_resolution(claims, artifact)
    if provider is None or model is None:
        return resolved_claims, resolutions, [], resolution_findings
    target_indexes: list[int] = []
    attempts: list[AnchorRepairAttempt] = []
    findings: list[ReviewFinding] = []
    for resolution in resolutions:
        if resolution.status not in {"failed", "partial"}:
            continue
        claim = resolved_claims[resolution.claim_index - 1]
        skip_reason = (
            resolution.reason if resolution.reason.startswith("invalid source selection:")
            else _skip_repair_reason(claim)
        )
        if skip_reason is not None:
            attempt = AnchorRepairAttempt(
                resolution.claim_index,
                claim.text,
                "skipped",
                skip_reason,
            )
            attempts.append(attempt)
            findings.append(_repair_finding(attempt, "info"))
            continue
        target_indexes.append(resolution.claim_index)
    if not target_indexes:
        return resolved_claims, resolutions, attempts, [*resolution_findings, *findings]

    payload = _repair_payload(provider, model, resolved_claims, artifact, target_indexes)
    repairs = _parse_repairs(payload)
    repaired = list(resolved_claims)
    seen_attempt_indexes: set[int] = set()
    source = build_source_index(artifact)
    for repair in repairs:
        index = _repair_index(repair)
        if index not in target_indexes:
            continue
        seen_attempt_indexes.add(index)
        claim = repaired[index - 1]
        quote = str(repair.get("quote") or "").strip()
        location = str(repair.get("location") or "").strip() or None
        if not quote:
            attempt = AnchorRepairAttempt(index, claim.text, "rejected", "empty quote")
            attempts.append(attempt)
            findings.append(_repair_finding(attempt, "warning"))
            continue
        quote_resolution = _resolve_quote(quote, artifact, location, source)
        if quote_resolution.status == "failed":
            attempt = AnchorRepairAttempt(
                index,
                claim.text,
                "rejected",
                quote_resolution.reason,
                quote=quote,
                location=location,
            )
            attempts.append(attempt)
            findings.append(_repair_finding(attempt, "warning"))
            continue
        anchor = EvidenceAnchor(
            source_url=artifact.source.url,
            source_title=artifact.source.title,
            quote=(quote if source.selected_unit(quote, location) is not None
                   else quote_resolution.resolved_quote or quote),
            location=location or quote_resolution.location,
        )
        candidate = replace(
            claim,
            status=ClaimStatus.SUPPORTED,
            evidence=[anchor],
            metadata={
                **claim.metadata,
                "anchor_repair": {
                    "status": "accepted",
                    "reason": str(repair.get("reason") or ""),
                },
            },
        )
        if issue := _anchor_issue(candidate, [quote_resolution]):
            attempt = AnchorRepairAttempt(
                index,
                claim.text,
                "rejected",
                issue.reason,
                quote=quote,
                location=location,
                page=quote_resolution.page,
            )
            attempts.append(attempt)
            findings.append(_repair_finding(attempt, "warning"))
            continue
        repaired[index - 1] = candidate
        attempt = AnchorRepairAttempt(
            index,
            claim.text,
            "accepted",
            str(repair.get("reason") or "exact quote resolved"),
            quote=anchor.quote,
            location=anchor.location,
            page=quote_resolution.page,
        )
        attempts.append(attempt)
        findings.append(_repair_finding(attempt, "info"))
    for index in target_indexes:
        if index in seen_attempt_indexes:
            continue
        claim = repaired[index - 1]
        attempt = AnchorRepairAttempt(index, claim.text, "rejected", "no repair returned")
        attempts.append(attempt)
        findings.append(_repair_finding(attempt, "warning"))

    final_claims, final_resolutions, final_findings = apply_anchor_resolution(repaired, artifact)
    return final_claims, resolutions, attempts, [*findings, *final_findings]


def _repair_payload(
    provider: LLMProvider,
    model: str,
    claims: list[Claim],
    artifact: Artifact,
    target_indexes: list[int],
) -> str:
    prompt_claims = "\n".join(
        f"{index}. {claims[index - 1].text}" for index in target_indexes
    )
    repair_source = _repair_text(
        artifact.text,
        [claims[index - 1] for index in target_indexes],
    )
    messages = [
        Message(role="system", content="You return exact evidence quotes only."),
        Message(
            role="user",
            content=(
                "For each listed claim, find an exact quote from the supplied artifact text. "
                "Do not rewrite the claim. Do not add claims. Do not use outside sources. "
                "Return JSON only: {\"repairs\":[{\"claim_index\":1,\"quote\":\"...\","
                "\"location\":\"page or section\",\"reason\":\"...\"}]}.\n\n"
                f"CLAIMS:\n{prompt_claims}\n\n"
                f"ARTIFACT SOURCE URL: {artifact.source.url}\n\n"
                f"ARTIFACT TEXT:\n{repair_source}"
            ),
        ),
    ]
    return provider.complete(messages, model=model).content


def _parse_repairs(raw: str) -> list[dict[str, object]]:
    payload = _load_json(raw)
    if payload is None:
        return []
    if isinstance(payload, dict):
        repairs = payload.get("repairs", [])
    else:
        repairs = payload
    if not isinstance(repairs, list):
        return []
    return [repair for repair in repairs if isinstance(repair, dict)]


def _load_json(raw: str) -> object | None:
    stripped = raw.strip()
    fence = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", stripped, flags=re.DOTALL)
    if fence is not None:
        stripped = fence.group(1).strip()
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        return None


def _repair_index(repair: dict[str, object]) -> int | None:
    value = repair.get("claim_index", repair.get("index"))
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


def _skip_repair_reason(claim: Claim) -> str | None:
    source = claim.metadata.get("paper_reading", {}).get("source")
    if source == "unsupported_or_rejected_claims":
        return "unsupported or rejected by reader"
    reason = str(claim.metadata.get("paper_reading", {}).get("status_reason") or "")
    if reason.startswith("claim too broad"):
        return reason
    if reason in {
        "not publishable by default",
        ATTRIBUTION_REVIEW,
        "essence bundles multiple claims",
        "claim requires external verification",
    }:
        return reason
    if reason in {"missing evidence", "supported by supplied evidence"}:
        return None
    if claim.status in {ClaimStatus.NEEDS_REVIEW, ClaimStatus.SPECULATIVE}:
        return f"claim status is {claim.status.value}"
    if claim.status == ClaimStatus.UNSUPPORTED and not claim.evidence:
        return "unsupported claim lacks repairable reader metadata"
    return None


def _resolution_finding(resolution: AnchorResolution, severity: str) -> ReviewFinding:
    return ReviewFinding(
        severity=severity,
        message=f"Anchor resolution {resolution.status}: {resolution.reason}",
        claim_text=resolution.claim_text,
        metadata={
            "kind": "anchor_resolution",
            "status": resolution.status,
            "reason": resolution.reason,
        },
    )


def _repair_finding(attempt: AnchorRepairAttempt, severity: str) -> ReviewFinding:
    return ReviewFinding(
        severity=severity,
        message=f"Anchor repair {attempt.status}: {attempt.reason}",
        claim_text=attempt.claim_text,
        metadata={
            "kind": "anchor_repair",
            "status": attempt.status,
            "reason": attempt.reason,
        },
    )


def _quote_resolution(
    quote: str,
    artifact: Artifact,
    span: tuple[int, int],
    reason: str,
) -> AnchorResolution:
    resolved, table_context = _evidence_window(artifact.text, span[0], span[1])
    table = table_source_context(artifact.text, span[0], span[1], limit=_CONTEXT_LIMIT)
    resolution_reason = f"table {reason}" if table_context else reason
    page = _page_number(artifact.text, span[0])
    start, end = span
    breaks = artifact.metadata.get("pdf_number_breaks", ())
    return AnchorResolution(
        0,
        "",
        "matched",
        resolution_reason,
        quote=quote,
        resolved_quote=resolved,
        location=f"page {page}" if page is not None else None,
        page=page,
        table=table,
        number_breaks=(tuple(i - start for i in breaks if start < i < end)
                       if breaks and artifact.text[start:end] == quote else ()),
    )


def _line_window(
    text: str, start: int, end: int, *, lower: int = 0, upper: int | None = None,
) -> str:
    upper = len(text) if upper is None else upper
    window_start = text.rfind("\n", 0, start)
    window_start = 0 if window_start < 0 else window_start + 1
    if end - lower <= _CONTEXT_LIMIT:
        window_start = lower
    window_end = text.find("\n", end)
    window_end = upper if window_end < 0 else min(window_end, upper)
    while window_end - window_start < _CONTEXT_LIMIT:
        next_end = text.find("\n", window_end + 1)
        if next_end < 0:
            next_end = upper
        next_end = min(next_end, upper)
        if next_end <= window_end or next_end - window_start > _CONTEXT_LIMIT:
            break
        window_end = next_end
    return text[window_start:window_end].strip()


def _evidence_window(text: str, start: int, end: int) -> tuple[str, bool]:
    lines = _line_spans(text)
    line_index = _line_index_for_position(lines, start)
    if line_index is None:
        return _line_window(text, start, end), False
    end_index = _line_index_for_position(lines, end - 1) or line_index
    lower = 0
    for index in range(line_index + 1):
        if _CONTEXT_BOUNDARY.match(lines[index][2].strip()):
            lower = (
                index + 1
                if lines[index][2].startswith("[page ") and index < line_index
                else index
            )
    upper = next(
        (index for index in range(end_index + 1, len(lines))
         if _CONTEXT_BOUNDARY.match(lines[index][2].strip())),
        len(lines),
    )
    context_start = (
        lines[lower][0]
        if _CONTEXT_BOUNDARY.match(lines[lower][2].strip())
        else lines[line_index][0]
    )
    context_end = lines[upper][0] if upper < len(lines) else len(text)
    lines = lines[lower:upper]
    line_index -= lower
    end_index -= lower
    if _has_table_context(lines, line_index):
        return _table_window(lines, line_index, end_index), True
    return _line_window(text, start, end, lower=context_start, upper=context_end), False


def _line_spans(text: str) -> list[tuple[int, int, str]]:
    spans: list[tuple[int, int, str]] = []
    cursor = 0
    for line in text.splitlines():
        end = cursor + len(line)
        spans.append((cursor, end, line))
        cursor = end + 1
    return spans


def _line_index_for_position(
    lines: list[tuple[int, int, str]],
    position: int,
) -> int | None:
    for index, (start, end, _) in enumerate(lines):
        if start <= position <= end:
            return index
    return None


def _has_table_context(lines: list[tuple[int, int, str]], line_index: int) -> bool:
    current = lines[line_index][2]
    nearby = [
        line
        for _, _, line in lines[max(0, line_index - 4) : min(len(lines), line_index + 4)]
    ]
    if re.search(r"\btable\s+\d+", current.casefold()):
        return True
    return _is_table_data_line(current) and any(
        _is_table_signal_line(line) for line in nearby
    )


def _table_window(
    lines: list[tuple[int, int, str]], line_index: int, end_index: int,
) -> str:
    start = max(0, line_index - 4)
    if (
        _CONTEXT_BOUNDARY.match(lines[0][2].strip())
        and lines[end_index][1] - lines[0][0] <= _CONTEXT_LIMIT
    ):
        start = 0
    end = min(len(lines), max(end_index + 1, line_index + 4))
    while end < len(lines) and lines[end][1] - lines[start][0] <= _CONTEXT_LIMIT:
        end += 1
    while start < line_index and _is_unrelated_table_boundary(lines[start][2]):
        start += 1
    while end > end_index + 1 and _is_unrelated_table_boundary(lines[end - 1][2]):
        end -= 1
    selected = [line for _, _, line in lines[start:end]]
    while len("\n".join(selected).strip()) > _CONTEXT_LIMIT and len(selected) > 1:
        center = line_index - start
        if center > 1:
            selected.pop(0)
            start += 1
            continue
        if end > end_index + 1:
            selected.pop()
            end -= 1
            continue
        break
    return "\n".join(selected).strip()


def _is_unrelated_table_boundary(line: str) -> bool:
    stripped = line.strip()
    return not stripped or re.fullmatch(r"\[page \d+\]", stripped) is not None


def _is_table_signal_line(line: str) -> bool:
    normalized = line.casefold()
    if re.search(r"\btable\s+\d+", normalized):
        return True
    return sum(
        1
        for token in (
            "method",
            "overall",
            "benchmark",
            "dataset",
            "f1",
            "bleu",
            "score",
            "accuracy",
        )
        if token in normalized
    ) >= 2


def _is_table_data_line(line: str) -> bool:
    return len(_numbers(line)) >= 2 and bool(re.search(r"[A-Za-z]", line))


def _page_number(text: str, position: int) -> int | None:
    markers = list(re.finditer(r"(?m)^\[page (?P<page>\d+)\]\s*$", text[: position + 1]))
    if not markers:
        return None
    return int(markers[-1].group("page"))


def _anchor_issue(claim: Claim, resolutions: list[AnchorResolution]) -> _AnchorIssue | None:
    numeric = _numeric_anchor_failure(claim, resolutions)
    if numeric and not numeric.reviewable:
        return numeric
    return _key_entity_anchor_failure(claim, resolutions) or numeric


def _declares_percent(text: str) -> bool:
    return "(%)" in text or "are percentages" in text.casefold()


def _positioned_cells(positioned: dict) -> list[tuple[dict, set[str]]]:
    """Local comparison tokens only. The original cell and its unit stay separate."""
    table = positioned["table"]
    caption_percent = _declares_percent(table["caption"])
    selected = set(positioned["selected_cell_ids"])
    cells = []
    for cell in table["cells"]:
        if cell["cell_id"] not in selected:
            continue
        numbers = set(_numbers(cell["value"]))
        percent = caption_percent or any(map(
            _declares_percent, cell["row_headers"] + cell["column_headers"]))
        if (table["complete_grid"] and percent and cell["value"] in numbers
                and not cell["value"].endswith("%")):
            numbers.add(cell["value"] + "%")
        cells.append((cell, numbers))
    return cells


def table_binds_measurements(claim: Claim, cells: list[dict]) -> bool:
    """Locate numbers only in this assertion's bound observations, not neighboring rows."""
    values = _table_values(claim.text)
    bound = {(c["table_id"], c["cell_id"]) for c in cells}
    if not values or not bound:
        return False
    located = set()
    for context in claim.metadata.get("anchor_resolution", {}).get("evidence_contexts", []):
        if positioned := context.get("positioned"):
            for cell, numbers in _positioned_cells(positioned):
                if (positioned["table"]["table_id"], cell["cell_id"]) in bound:
                    located.update(numbers)
    return values <= located


def _numeric_anchor_failure(
    claim: Claim,
    resolutions: list[AnchorResolution],
) -> _AnchorIssue | None:
    for resolution in resolutions:
        if resolution.table and resolution.table.get("error"):
            return _AnchorIssue(str(resolution.table["error"]))
    claim_text = _retrieval_parameter_text(claim.text)
    anchor_text = _retrieval_parameter_text(" ".join(
        _source_context_text(resolution) for resolution in resolutions))
    metric_names = {match["name"].casefold() for text in (claim_text, anchor_text)
                    for match in _METRIC_CUTOFF.finditer(text) if match["separator"] == "@"}

    def tokens(text: str) -> set[str]:
        parameters: set[str] = set()

        def metric(match: re.Match[str]) -> str:
            name = match["name"].casefold()
            if name not in metric_names:
                return match[0]
            parameters.add(f"metric:{name}@{match['cutoff']}")
            return " "

        # An explicit repeated annotation identifies a coordinated cutoff without
        # inferring aliases or borrowing a cutoff as evidence for a measured score.
        text = re.sub(
            r"(?P<head>\(\s*(?P<name>[A-Za-z][A-Za-z0-9_-]*)@\d+\s*\))"
            r"(?P<join>[ \t]+and[ \t]+)at[ \t]+(?P<cutoff>\d+)[ \t]*"
            r"\(\s*(?P=name)@(?P=cutoff)\s*\)",
            lambda match: f"{match['head']}{match['join']}{match['name']}@{match['cutoff']}",
            text, flags=re.IGNORECASE,
        )
        # A metric's cutoff is an identity, never evidence for a measured score.
        text = _METRIC_CUTOFF.sub(metric, text)
        # A section number can neither supply nor disprove a measurement.
        return parameters | set(_numbers(_SECTION_REFERENCE.sub(" ", text)))

    anchored = tokens(anchor_text)
    claimed = tokens(claim_text)
    # Either side may contain a spaced thousands separator. If the two
    # readings disagree on support, the verifier must decide.
    triad = r"(?<=\d),[ \t]+(?=\d{3}(?!\d))"
    grouped_claim = re.sub(triad, ",", claim_text)
    grouped_anchor = re.sub(triad, ",", anchor_text)
    if grouped_claim != claim_text or grouped_anchor != anchor_text:
        if (claimed <= anchored) != (tokens(grouped_claim) <= tokens(grouped_anchor)):
            return _AnchorIssue("PDF number boundary requires semantic review", True)
    missing = claimed - anchored
    if missing:
        # Prose can express a negative change in words. Only the Verifier can check direction.
        if missing <= {n[1:] for n in anchored if n.startswith("-")}:
            return _AnchorIssue("numeric direction requires semantic review", True)
        # A hyphenated identifier is not a measurement. Only defer when the same
        # name and version occur together in the assertion and its cited text.
        versions = {
            version for name, version in re.findall(r"\b([A-Za-z]\w*)-(\d+\.\d+)\b", anchor_text)
            if re.search(rf"\b{name} {re.escape(version)}\b", claim_text, re.IGNORECASE)
        }
        if missing <= versions:
            return _AnchorIssue("version notation requires semantic review", True)
        # A caption or header can supply a unit, not establish the intended metric.
        percentages = {n for r in resolutions if r.table and (p := r.table.get("positioned"))
                       for _, values in _positioned_cells(p) for n in values if n.endswith("%")}
        if missing <= percentages:
            return _AnchorIssue("table percentage unit requires semantic review", True)
        if not any(r.table and r.table.get("positioned") for r in resolutions):
            # Match the phrase, not the last word of a compound number.
            written = {word for r in resolutions for word in re.findall(
                r"(?<![\w\-\u2010-\u2015])((?:(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|"
                r"ninety|point|hundred|thousand|million|billion|trillion)\s+(?:and\s+)?)?[a-z]+)\s+percent\b",
                (r.quote or "").lower())}
            if missing <= {f"{n}%" for n, word in enumerate(_SMALL_CARDINALS) if word in written}:
                return _AnchorIssue("percentage notation requires semantic review", True)
            # A unit can mark a glued quantity even when the writer paraphrased
            # the preceding word. Bare digits still need a matching prefix.
            quoted = "\n".join(r.quote or "" for r in resolutions)
            spaced = "\n".join(r.spaced_quote() for r in resolutions)
            words = set(re.findall(r"\b[a-z]+\b", claim_text.lower()))
            separated = re.sub(
                r"\b[A-Za-z]+(?=(?P<scaled>\d+(?:[ \t]*\.[ \t]*\d+)?[ \t]*[%×])|\d)",
                lambda m: m[0] + " " if m["scaled"] or m[0].lower() in words else m[0], spaced)
            if separated != quoted and missing <= tokens(separated):
                return _AnchorIssue("PDF number boundary requires semantic review", True)
            if _cited_table_percentages(spaced, missing):
                return _AnchorIssue("table percentage unit requires semantic review", True)
        return _AnchorIssue("numeric anchor missing claim values")
    sections = set(_SECTION_REFERENCE.findall(claim_text))
    if sections and not sections.issubset(_numbers(anchor_text)):
        return _AnchorIssue("section reference requires semantic review", True)
    return None


def _cited_table_percentages(text: str, missing: set[str]) -> bool:
    """Require the literal values and a percentage declaration in the same cited table."""
    if not all(n.endswith("%") for n in missing):
        return False
    parts = re.split(r"(?im)^table[ \t]*(\d+)[ \t]*(?::|\(continued\))", text)
    tables: dict[str, str] = {}
    for number, block in zip(parts[1::2], parts[2::2], strict=True):
        tables[number] = tables.get(number, "") + "\n" + block
    values = {n[:-1] for n in missing}
    return any(_declares_percent(block)
               and values.issubset(_numbers(block)) for block in tables.values())


def _key_entity_anchor_failure(
    claim: Claim,
    resolutions: list[AnchorResolution],
) -> _AnchorIssue | None:
    table_failure = _table_anchor_row_failure(claim, resolutions)
    if table_failure is not None and not table_failure.reviewable:
        return table_failure
    depths = _retrieval_depths(claim.text)
    if depths and depths != _retrieval_depths(" ".join(r.quote or "" for r in resolutions)):
        return _AnchorIssue("retrieval setting requires semantic review", True)
    entities = _key_entities(claim.text)
    if not entities:
        return table_failure
    anchor_text = " ".join(_source_context_text(resolution) for resolution in resolutions)
    normalized_anchor = _compact_key(anchor_text)
    missing = [
        entity for entity in entities if _compact_key(entity) not in normalized_anchor
        and not (re.fullmatch(r"top[-‑–—](\d+)", entity, re.IGNORECASE)
                 and re.search(r"\d+", entity)[0] in depths)
    ]
    if missing:
        return _AnchorIssue("anchor missing key entities: " + ", ".join(missing), True)
    return table_failure


def _retrieval_depths(text: str) -> set[str]:
    """Detect explicit settings; defaults and sensitivity roles need semantic review."""
    if not re.search(r"\bretriev\w*\b|\bwhite[- ]box\b", text, re.IGNORECASE):
        return set()
    return set(_RETRIEVAL_SCALAR.findall(_retrieval_parameter_text(text)))


def _retrieval_parameter_text(text: str) -> str:
    # Normalize the math variable (including PDF "with𝐾"), never values like 10³.
    text = re.sub(
        r"\b(with)?([^\x00-\x7f])(?=\s*[=∈])",
        lambda m: f"{m[1] or ''} K" if unicodedata.normalize("NFKC", m[2]) == "K" else m[0],
        text, flags=re.IGNORECASE,
    )
    # Commas inside an explicit set separate members, not thousands.
    text = _RETRIEVAL_SET.sub(lambda m: m[0].replace(",", " "), text)
    # A retrieval depth and the following count are separate ("k=3, 600 queries").
    text = re.sub(r"(\bk[ \t]*=[ \t]*\d+),[ \t]+(?=\d)", r"\1; ", text, flags=re.IGNORECASE)
    return re.sub(r"\btop[-‑–—](?=\d)", "top ", text, flags=re.IGNORECASE)


def _assertion_row(line: str) -> tuple[str, list[str]] | None:
    # Normalize only for comparison. Source block boundaries and quotes must stay literal.
    return numeric_row(_VERSIONED_MODEL.sub(lambda m: "".join(m[0].split()), line))


def _table_values(clause: str) -> set[str]:
    """Only measurements belong in cell checks; the full anchor still checks identity."""
    text = re.sub(r"\b(?:table|figure|page)\s+\d+\b", "", clause, flags=re.IGNORECASE)
    return set(_numbers(_VERSIONED_MODEL.sub(" ", _SECTION_REFERENCE.sub(" ", text))))


def _positioned_issue(
    text: str, positioned: list[dict], outside: set[str],
) -> _AnchorIssue | None:
    """Check a single literal measurement. Never reconstruct comparisons from prose."""
    values = _table_values(text)
    if not values:
        return None
    if len(positioned) != 1 or len(values - outside) != 1:
        return _AnchorIssue("table comparison requires semantic review", True)
    cells = _positioned_cells(positioned[0])
    rows = {tuple(c["row_headers"]) for c, _ in cells
            if all(_entity_in_text(part, text) for part in c["row_headers"])}
    paths = {tuple(c["column_headers"]) for c, _ in cells}
    columns = [p for p in paths if all(_entity_in_text(part, text) for part in p)]
    if not columns:
        leaves = [p for p in paths if _entity_in_text(p[-1], text)]
        if leaves and any(_entity_in_text(part, text) for p in paths for part in p[:-1]):
            return _AnchorIssue("table assertion has mismatched column group")
        columns = leaves
    if len(rows) != 1 or len(columns) > 1:
        return _AnchorIssue("table comparison has ambiguous positioned binding", True)
    available = {n for c, numbers in cells if tuple(c["row_headers"]) in rows
                 and (not columns or tuple(c["column_headers"]) in columns) for n in numbers}
    if not (values - outside) <= available:
        return _AnchorIssue("table anchor positioned cell mismatch")
    if values & outside or not columns:
        return _AnchorIssue("table comparison requires semantic review", True)
    return None


def _table_anchor_row_failure(
    claim: Claim,
    resolutions: list[AnchorResolution],
) -> _AnchorIssue | None:
    positioned = [r for r in resolutions if r.table and r.table.get("positioned")]
    if positioned and not any(_is_table_resolution(r) and _quoted_table_rows(r)
                              for r in resolutions if r not in positioned):
        tables = [r.table["positioned"] for r in positioned]
        grid = {n for p in tables for c in p["table"]["cells"] for n in _numbers(c["value"])}
        outside = {n for r in resolutions if not r.table for n in _numbers(r.quote or "")
                   if n.isdigit() and n not in grid}
        return _positioned_issue(claim.text, tables, outside)
    selected = [row for r in resolutions if _is_table_resolution(r)
                for line in _quoted_table_rows(r) if (row := _assertion_row(line))]
    if not selected:
        return None
    column_failure = _table_column_failure(claim, resolutions)
    if column_failure:
        return column_failure
    headers = " ".join(str(header) for r in resolutions if r.table
                       for header in r.table["headers"])
    offered_labels = [
        parsed[0] for resolution in resolutions if resolution.table
        for segment in resolution.table["segments"] if segment["role"] == "rows"
        for line in segment["text"].splitlines() if (parsed := _assertion_row(line))
    ]
    entities = _key_entities(claim.text) + _VERSIONED_MODEL.findall(claim.text)
    names = [name for name in entities if not _entity_in_text(name, headers)]
    labels = [*offered_labels, *(label for label, _ in selected)]
    if not any(_entity_in_text(name, label) for name in names for label in labels):
        return None
    method_rows = {}
    for label in labels:
        if (_entity_in_text(label, claim.text)
                and not any(_entity_in_text(name, label) for name in names)):
            names.append(label)
    for entity in names:
        matching = [values for label, values in selected if _entity_in_text(entity, label)]
        if matching:
            method_rows[entity] = matching
        elif len(resolutions) == 1 and any(
            _entity_in_text(entity, label) for label in offered_labels
        ):
            return _AnchorIssue(f"table anchor row missing method entity: {entity}")

    # Bind known row names only. A new, unbound name breaks carry-over from the last clause.
    clauses = re.split(
        r"(?<!\d),|,(?!\d)|;|\b(?:versus|vs\.?|whereas|while|and)\b",
        claim.text, flags=re.IGNORECASE,
    )
    active: list[str] = []
    mixed_evidence = False
    for clause in clauses:
        mentioned = [entity for entity in names if _entity_in_text(entity, clause)]
        if mentioned:
            active = [entity for entity in mentioned if entity in method_rows]
        values = _table_values(clause)
        if not values or not active:
            continue
        if len(active) != 1:
            return _AnchorIssue("table comparison has ambiguous method-value binding", True)
        entity = active[0]
        if any(values.issubset(_numbers(" ".join(row))) for row in method_rows[entity]):
            continue
        # A cited row can be separated from its header. It can support review, not
        # establish a column binding. Never borrow the score from another method.
        row_values = {n for _, cells in selected for n in _numbers(" ".join(cells))}
        if values.isdisjoint(row_values) and any(
            _supplementary_support(r, entity, values) for r in resolutions
        ):
            mixed_evidence = True
            continue
        return _AnchorIssue(f"table anchor row missing method values: {entity}")
    if mixed_evidence:
        return _AnchorIssue("value cited outside the table requires semantic review", True)
    if set(names) - method_rows.keys():
        return _AnchorIssue("table entity roles require semantic review", True)
    return None


def _supplementary_support(r: AnchorResolution, entity: str, values: set[str]) -> bool:
    if not r.table:
        for line in r.spaced_quote().splitlines():
            row = _assertion_row(line)
            if (row and _entity_in_text(entity, row[0])
                    and values.issubset(_numbers(" ".join(row[1])))):
                return True
    # An aggregate may instead be reported in prose.
    return not _quoted_table_rows(r) and values.issubset(_numbers(r.quote or ""))


def _table_column_failure(
    claim: Claim, resolutions: list[AnchorResolution],
) -> _AnchorIssue | None:
    for resolution in resolutions:
        if not resolution.table or not resolution.table["columns"]:
            continue
        columns = resolution.table["columns"]
        rows = [row for raw in resolution.table["quoted_rows"] if (row := _assertion_row(raw))]
        active_rows = rows
        for clause in re.split(r";|\b(?:versus|vs\.?|whereas|while|and)\b", claim.text,
                               flags=re.IGNORECASE):
            mentioned = [row for row in rows if _entity_in_text(row[0], clause)]
            if mentioned:
                active_rows = mentioned
            metrics = [i for i, column in enumerate(columns) if _entity_in_text(column, clause)]
            if len(metrics) > 1:
                return _AnchorIssue(
                    "table column binding ambiguous: split independent metric assertions", True)
            values = _table_values(clause)
            if not metrics or not values:
                continue
            metric = metrics[0]
            if sum(_entity_in_text(columns[metric], h) for h in resolution.table["headers"]) > 1:
                return _AnchorIssue("table column appears in multiple header lines", True)
            if not any(values.issubset(set(_numbers(row[1][metric]))) for row in active_rows):
                return _AnchorIssue(f"table anchor column mismatch: {columns[metric]}")
    return None


def _entity_in_text(entity: str, text: str) -> bool:
    key = _compact_key(entity)
    if not key:
        return False
    pattern = r"(?<![a-z0-9])" + r"[^a-z0-9]*".join(key) + r"(?![a-z0-9])"
    return re.search(pattern, unicodedata.normalize("NFKC", text).casefold()) is not None


def _is_table_resolution(resolution: AnchorResolution) -> bool:
    return bool(
        resolution.resolved_quote
        and (
            resolution.table or resolution.reason.startswith("table ")
            or _looks_like_table_window(resolution.resolved_quote)
        )
    )


def _looks_like_table_window(text: str) -> bool:
    lines = text.splitlines()
    return any(_is_table_signal_line(line) for line in lines) and any(
        _is_table_data_line(line) for line in lines
    )


def _quoted_table_rows(resolution: AnchorResolution) -> list[str]:
    if resolution.table:
        return list(resolution.table["quoted_rows"])
    context = resolution.resolved_quote or ""
    match = find_quote(resolution.quote or "", context)
    if match is None:
        return []
    return [
        line for start, end, line in _line_spans(context)
        if start < match.end and end > match.start and _assertion_row(line) is not None
    ]


def _source_context_text(resolution: AnchorResolution) -> str:
    if resolution.table:
        if positioned := resolution.table.get("positioned"):
            return "\n".join([
                *(s["text"] for s in resolution.table["segments"]),
                *resolution.table["headers"], *_positioned_rows(positioned),
            ])
        return " ".join(segment["text"] for segment in resolution.table["segments"])
    return resolution.resolved_quote or ""


def _positioned_rows(positioned: dict) -> list[str]:
    rows: dict[tuple[str, ...], list[str]] = {}
    for cell in positioned["table"]["cells"]:
        if cell["cell_id"] in positioned["selected_cell_ids"]:
            rows.setdefault(tuple(cell["row_headers"]), []).append(cell["value"])
    return [" ".join([*headers, *values]) for headers, values in rows.items()]


def _key_entities(text: str) -> list[str]:
    """Recognize explicit identities, not arbitrary hyphenated prose or variables."""
    candidates: list[str] = []
    patterns = (
        # Prefer complete versioned identities before their acronym/name fragments.
        r"\b(?=[A-Za-z0-9.\-‑–—]*\d)[A-Za-z][A-Za-z0-9]*"
        r"(?:[.\-‑–—][A-Za-z0-9]+)+\b",
        r"\b[A-Z][A-Za-z]*(?:[.\-‑–—][A-Z][A-Za-z0-9]+)+\b",
        r"\b[A-Z]{3,}[A-Z0-9]*\b",
        r"\b[A-Z][A-Za-z]+(?:[A-Z][A-Za-z0-9]+)+\b",
        r"\bF1\b",
        r"\bBLEU[-‑–—]?1\b",
    )
    for pattern in patterns:
        candidates.extend(match.group(0) for match in re.finditer(pattern, text))
    blocked = {"LLM", "LLMS", "AI", "GPU", "GPUS", "PDF"}
    entities: list[str] = []
    seen: set[str] = set()
    for candidate in candidates:
        key = _compact_key(candidate)
        if (
            not key
            or (candidate == candidate.casefold() and not any(ch.isdigit() for ch in candidate))
            or candidate.upper() in blocked
            or key in seen
            or any(key in existing or existing in key for existing in seen)
        ):
            continue
        seen.add(key)
        entities.append(candidate)
    return entities


def _compact_key(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text)
    return re.sub(r"[^a-z0-9]+", "", normalized.casefold())


def _numbers(text: str) -> list[str]:
    numbers = []
    # Consume whole decimals before checking boundaries: a unit must not turn 23.8pp into 23.
    # A spaced comma separates values unless the next triad is zero-padded (65, 000).
    integer = r"\d+(?:,(?:\d{3}|[ \t]+0\d{2})(?!\d))*"
    magnitude = rf"{integer}(?:[ \t]*\.[ \t]*\d+)?(?:[eE][+-]?\d+)?(?:[ \t]*%)?"
    number = rf"[-−]?{magnitude}"
    # Read both endpoints together so a trailing percent applies to both. A sign
    # attached to a separate value (e.g. two table cells "3 -2") is not a range.
    separator = r"(?:[ \t]*(?:[–—]|(?i:to))[ \t]*|[-−][ \t]*|[ \t]+[-−][ \t]+)"
    # Consume identifier digits separately so "GPT-4.1—320s" retains only 320.
    # PDF text can join the article "a" to a quantity ("a6.7× difference").
    identifier = rf"(?<=[\w@‑–-])(?<!\ba(?=\d))-?{magnitude}"
    pattern = rf"{identifier}|(?:({number}){separator})?({number})"
    for match in re.finditer(pattern, text):
        start, end = match.groups()
        if start and end.endswith("%") and not start.endswith("%"):
            start += "%"
        for value in (start, end):
            if value:
                numbers.append(re.sub(r"[ \t,]", "", value).replace("−", "-"))
    return numbers


def _repair_text(text: str, claims: list[Claim]) -> str:
    """Return compact source windows likely to contain exact repair quotes."""

    if len(text) <= 60_000:
        return text
    lines = text.splitlines()
    query_numbers = {number for claim in claims for number in _numbers(claim.text)}
    query_terms = {
        token
        for claim in claims
        for token in re.findall(r"[A-Za-z][A-Za-z0-9_-]{3,}", claim.text.casefold())
        if token
        not in {
            "experiment",
            "solution",
            "problem",
            "claim",
            "table",
            "paper",
            "method",
            "overall",
        }
    }
    scored = []
    for index, line in enumerate(lines):
        line_lower = line.casefold()
        score = 0
        score += 10 * sum(1 for number in query_numbers if number in line)
        score += sum(1 for term in query_terms if term in line_lower)
        if score:
            scored.append((score, index))
    selected_lines: set[int] = set(range(min(120, len(lines))))
    for _, index in sorted(scored, reverse=True)[:40]:
        for window_index in range(max(0, index - 3), min(len(lines), index + 4)):
            selected_lines.add(window_index)
    chunks = []
    current: list[str] = []
    last = -2
    for index in sorted(selected_lines):
        if index != last + 1 and current:
            chunks.append("\n".join(current))
            current = []
        current.append(lines[index])
        last = index
    if current:
        chunks.append("\n".join(current))
    return "\n\n--- source window ---\n\n".join(chunks)[:60_000]
