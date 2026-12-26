"""Rebuildable, topic-scoped paper provenance from immutable public reports."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from research_radar.discovery.dedupe import (
    arxiv_paper_id,
    arxiv_reference_id,
    canonicalize_url,
    local_pdf_digest,
    openreview_id,
)
from research_radar.exceptions import OperationCancelled
from research_radar.ingestion.pdf import pdf_digest, pdf_filename
from research_radar.models import SourceCandidate, SourceType
from research_radar.security.redaction import redact_text
from research_radar.storage.runs import reading_draft_path
from research_radar.storage.source_history import source_family_key, source_version


@dataclass(frozen=True)
class LedgerReport:
    """One saved report reference; dates describe inclusion, not publication."""

    report_id: str
    report_date: str
    run_dir: Path

    def __post_init__(self) -> None:
        if (
            not self.report_id
            or date.fromisoformat(self.report_date).isoformat() != self.report_date
        ):
            raise ValueError("Invalid ledger report reference.")


def build_paper_ledger(
    workspace: Path,
    topic_id: str,
    reports: list[LedgerReport],
    *,
    cancelled: Callable[[], bool] = lambda: False,
    pdf_digests: set[str] | None = None,
    listed_versions: set[tuple[str, str | None]] | None = None,
    listed_titles: set[str] | None = None,
) -> dict[str, Any]:
    """Read saved report content only; never resolve secrets or infer paper relations."""
    root = workspace.resolve()
    references: dict[str, LedgerReport] = {}
    for report in reports:
        previous = references.get(report.report_id)
        if previous is not None and previous != report:
            raise ValueError("Conflicting ledger report references.")
        references[report.report_id] = report
    papers: dict[str, dict[str, Any]] = {}
    source_records: list[tuple[LedgerReport, dict[str, Any]]] = []
    unavailable: list[str] = []
    for report in sorted(references.values(), key=lambda r: (r.report_date, r.report_id)):
        if cancelled():
            raise OperationCancelled("Paper ledger read cancelled.")
        try:
            draft, _ = read_saved_draft(root, report.run_dir)
            if draft.get("topic_id") != topic_id or not isinstance(draft.get("sections"), list):
                raise ValueError("Report topic or sections do not match.")
        except (OSError, ValueError, UnicodeError):
            unavailable.append(report.report_id)
            continue
        reading_index = 0
        for section in draft["sections"]:
            metadata = section.get("metadata") if isinstance(section, dict) else None
            if not isinstance(metadata, dict):
                continue
            kind = metadata.get("kind")
            if kind == "deep_reads":
                entries = metadata.get("deep_reads", [])
                if not isinstance(entries, list):
                    continue
                for entry in entries:
                    index = reading_index
                    reading_index += 1
                    if not isinstance(entry, dict) or not isinstance(entry.get("source"), dict):
                        continue
                    claims = entry.get("claims")
                    public = (
                        isinstance(claims, list)
                        and bool(claims)
                        and all(
                            isinstance(claim, dict)
                            and isinstance(claim.get("text"), str)
                            and bool(claim["text"].strip())
                            for claim in claims
                        )
                    )
                    url = _include(
                        papers,
                        report,
                        entry["source"],
                        index if public else None,
                        title=entry.get("title"),
                    )
                    if public and url and pdf_digests is not None:
                        if digest := _saved_pdf_digest(report, draft, entry):
                            pdf_digests.add(digest)
                    if public and url and listed_titles is not None:
                        title = entry.get("title") or entry["source"].get("title")
                        if isinstance(title, str) and title.strip():
                            listed_titles.add(title.strip().casefold())
            elif kind in {"new_updated_sources", "seen_before", "references"}:
                sources = metadata.get("sources", [])
                if isinstance(sources, list):
                    for source in sources:
                        if isinstance(source, dict):
                            source_records.append((report, source))
    # Legacy seen entries omit source_type; reuse explicit paper identity from any report.
    known_papers = set(papers)
    for _, source in source_records:
        if _is_paper(source) and (url := paper_source_reference(source.get("url"))):
            known_papers.add(paper_id_for_url(url))
    for report, source in source_records:
        url = paper_source_reference(source.get("url"))
        if not url:
            continue
        # Reports also list web sources that do not belong in the paper ledger.
        identity = _saved_identity(url, source)
        if listed_versions is not None:
            listed_versions.add(identity)
        title = source.get("title")
        if listed_titles is not None and isinstance(title, str) and title.strip():
            listed_titles.add(title.strip().casefold())
        if identity[0] in known_papers:
            _include(papers, report, source, None)
    result = []
    for paper in papers.values():
        occurrences = sorted(
            paper["occurrences"].values(),
            key=lambda o: (o["report_date"], o["report_id"], o["occurrence_id"]),
            reverse=True,
        )
        result.append(
            {
                "paper_id": paper["paper_id"],
                "title": occurrences[0]["title"],
                "occurrences": occurrences,
            }
        )
    result.sort(key=lambda p: (p["occurrences"][0]["report_date"], p["paper_id"]), reverse=True)
    return {
        "schema_version": 1,
        "topic_id": topic_id,
        "report_ids": sorted(references),
        "papers": result,
        "unavailable_reports": sorted(unavailable),
    }


def _saved_pdf_digest(
    report: LedgerReport, draft: dict[str, Any], entry: dict[str, Any],
) -> str | None:
    if "pdf_sha256" in entry:
        digest = entry["pdf_sha256"]
        return digest if isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest) else None
    # Single-paper reports and earlier daily drafts have no per-reading fingerprint.
    url = entry["source"]["url"]
    if digest := local_pdf_digest(url):
        return digest
    # A daily run can also contain PDFs from failed attempts. Never scan the directory.
    artifacts = report.run_dir / "artifacts"
    metadata = draft.get("metadata")
    if isinstance(metadata, dict) and metadata.get("draft_type") == "paper":
        return pdf_digest(artifacts / "paper.pdf")
    if identifier := arxiv_reference_id(url):
        return pdf_digest(artifacts / pdf_filename(identifier))
    return None


def read_paper_versions(ledger: dict[str, Any]) -> frozenset[tuple[str, str | None]]:
    """Only a public reading, not a listing, satisfies automatic deep reading."""
    return frozenset(
        (paper["paper_id"], occurrence["version"])
        for paper in ledger["papers"]
        for occurrence in paper["occurrences"]
        if occurrence["paper_index"] is not None
    )


def read_saved_draft(root: Path, run: Path) -> tuple[dict[str, Any], str]:
    """Read a contained public draft and hash the exact bytes that were parsed."""
    resolved = run.resolve(strict=True)
    resolved.relative_to(root)
    parent = run.absolute()
    while parent.resolve() != root:
        if parent.is_symlink() or parent.parent == parent:
            raise ValueError("Ledger run must not traverse a symlink.")
        parent = parent.parent
    path = reading_draft_path(resolved)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Ledger draft must be a regular file.")
    data = path.read_bytes()
    value = json.loads(data.decode("utf-8"))
    if not isinstance(value, dict):
        raise ValueError("Ledger draft must be an object.")
    return value, hashlib.sha256(data).hexdigest()


def paper_source_reference(value: object) -> str | None:
    """Accept public web sources and local content addresses, never file URLs."""
    if not isinstance(value, str):
        return None
    if local_pdf_digest(value):
        return value
    try:
        url = urlsplit(value)
        if (
            url.scheme.lower() not in {"http", "https"}
            or not url.hostname
            or url.username
            or url.password
        ):
            return None
    except ValueError:
        return None
    return value


def _is_paper(source: dict[str, Any]) -> bool:
    if source.get("source_type") == "paper" or source.get("source_group") == "research_papers":
        return True
    url = paper_source_reference(source.get("url"))
    if url is None:
        return False
    key = source_family_key(
        SourceCandidate(
            url=url,
            title="",
            source_name="saved_report",
            source_type=SourceType.PAPER,
        )
    )
    return bool(key and key.startswith(("arxiv:", "doi:")))


def _saved_identity(url: str, source: dict[str, Any]) -> tuple[str, str | None]:
    paper_id, inferred = paper_identity(url)
    explicit = source.get("version")
    return paper_id, explicit if isinstance(explicit, str) and explicit.strip() else inferred


def _include(
    papers: dict[str, dict[str, Any]],
    report: LedgerReport,
    source: dict[str, Any],
    paper_index: int | None,
    *,
    title: object = None,
) -> str | None:
    url = paper_source_reference(source.get("url"))
    raw_title = title or source.get("title")
    if url is None or not isinstance(raw_title, str) or not raw_title.strip():
        return None
    paper_id, version = _saved_identity(url, source)
    title_text = redact_text(re.sub(r"https?://[^\s<>\"]+", "[SOURCE_URL]", raw_title))[
        :500
    ].strip()
    occurrence_id = hashlib.sha256(
        json.dumps([report.report_id, paper_id, version]).encode()
    ).hexdigest()
    paper = papers.setdefault(paper_id, {"paper_id": paper_id, "occurrences": {}})
    occurrence = {
        "occurrence_id": occurrence_id,
        "report_id": report.report_id,
        "report_date": report.report_date,
        "version": version,
        "source_url": url,
        "title": title_text,
        "paper_index": paper_index,
    }
    previous = paper["occurrences"].get(occurrence_id)
    if previous is None or (previous["paper_index"] is None and paper_index is not None):
        paper["occurrences"][occurrence_id] = occurrence
    return url


def paper_id_for_url(url: str) -> str:
    """Return the ledger family identity without collapsing generic query IDs."""
    return paper_identity(url)[0]


def candidate_paper_identity(source: SourceCandidate) -> tuple[str, str | None]:
    """Match the saved paper, using the discovery ID when the URL omits its version."""
    paper_id, version = paper_identity(source.url)
    return paper_id, version or source_version(source)


def paper_identity(url: str) -> tuple[str, str | None]:
    """Keep paper versions separate from the broader discovery source family."""
    parts = urlsplit(url)
    version = None
    if identifier := arxiv_paper_id(parts.hostname, parts.path):
        suffix = re.search(r"v\d+$", identifier)
        version = suffix[0] if suffix else None
        key = "arxiv:" + identifier.removesuffix(version or "")
    elif openreview_id(url) or parts.path.lower().endswith(".pdf"):
        key = f"url:{canonicalize_url(url)}"
    else:
        candidate = SourceCandidate(url=url, title="", source_name="saved_report",
                                    source_type=SourceType.PAPER)
        key = source_family_key(candidate)
        version = source_version(candidate)
    if key and key.startswith("url:") and parts.query and "?" not in key:
        key += "?" + parts.query
    return hashlib.sha256(f"paper-ledger:1:{key}".encode()).hexdigest(), version
