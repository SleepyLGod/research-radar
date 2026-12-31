"""Rebuildable, topic-scoped paper provenance from immutable public reports."""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from research_radar.discovery.dedupe import (
    arxiv_family,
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
from research_radar.storage.files import read_jsonl
from research_radar.storage.runs import reading_draft_path
from research_radar.storage.source_history import (
    paper_family_key,
    source_family_key,
    source_version,
)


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
    group_sources: bool = True,
) -> dict[str, Any]:
    """Rebuild from saved reports, with optional library-only mirror grouping."""
    root = workspace.resolve()
    references: dict[str, LedgerReport] = {}
    for report in reports:
        previous = references.get(report.report_id)
        if previous is not None and previous != report:
            raise ValueError("Conflicting ledger report references.")
        references[report.report_id] = report
    papers: dict[str, dict[str, Any]] = {}
    source_records: list[tuple[LedgerReport, dict[str, Any]]] = []
    families: dict[str, set[str]] = defaultdict(set)
    fingerprints: dict[str, set[str]] = defaultdict(set)
    preprints: dict[str, set[str]] = defaultdict(set)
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
        report_sources: list[dict[str, Any]] = []
        read_urls: set[str] = set()
        publications: set[str] = set()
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
                    if url and group_sources:
                        report_sources.append(entry["source"])
                        read_urls.add(url)
                        if public and not arxiv_reference_id(url):
                            publications.add(url)
                    if public and url and (pdf_digests is not None or group_sources):
                        if digest := _saved_pdf_digest(report, draft, entry):
                            if group_sources:
                                fingerprints[paper_id_for_url(url)].add(digest)
                            if pdf_digests is not None:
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
                            report_sources.append(source)
        if group_sources:
            _collect_identities(
                report, report_sources, read_urls, families, fingerprints, preprints,
            )
            if publications:
                for packet in _supplement(report.run_dir / "paper_reading_inputs.jsonl"):
                    url = packet.get("source_url")
                    if isinstance(url, str) and url in publications:
                        if target := _declared_preprint(packet.get("chunks")):
                            preprints[paper_id_for_url(url)].add(target)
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
    if group_sources:
        _group_mirrors(result, families, fingerprints, preprints)
    return {
        "schema_version": 1,
        "topic_id": topic_id,
        "report_ids": sorted(references),
        "papers": result,
        "unavailable_reports": sorted(unavailable),
    }


def _supplement(path: Path) -> list[dict[str, Any]]:
    """Missing or unreadable sidecars cannot invalidate a public report."""
    if path.is_symlink() or not path.is_file():
        return []
    try:
        return [row for row in read_jsonl(path) if isinstance(row, dict)]
    except (OSError, ValueError):
        return []


_VERSION_CITATION = re.compile(
    r"(?:^|[.!?]\s+|\b(?:see|in|is|following|on)\s+)(?:(?:an?|the)\s+)?"
    r"(?:preprint|(?:extended|full) version)\s+"
    r"(?:\[\s*(\d+)\s*\]\s+of this (?:work|paper|manuscript)\b"
    r"|of this (?:work|paper|manuscript)\s+\[\s*(\d+)\s*\])",
    re.IGNORECASE,
)


def _declared_preprint(chunks: object) -> str | None:
    """Bind an explicit self-version statement to one numbered bibliography entry."""
    if not isinstance(chunks, list):
        return None
    citations: set[str] = set()
    bibliography = []
    for chunk in chunks:
        if not isinstance(chunk, dict) or not isinstance(chunk.get("text"), str):
            return None
        if chunk.get("role") == "references":
            bibliography.append(chunk["text"])
        else:
            for match in _VERSION_CITATION.finditer(" ".join(chunk["text"].split())):
                citations.add(match[1] or match[2])
    if len(citations) != 1:
        return None
    parts = re.split(r"(?m)^[ \t]*\[\s*(\d+)\s*\]", "\n".join(bibliography))
    entries = [parts[i + 1] for i in range(1, len(parts), 2) if parts[i] in citations]
    if len(entries) != 1:
        return None
    ids = set()
    for token in entries[0].split():
        if "arxiv" not in token.lower():
            continue
        try:
            identifier = arxiv_reference_id(token.strip("()[],.;"))
        except ValueError:
            return None
        if identifier:
            ids.add(arxiv_family(identifier))
    return f"arxiv:{ids.pop()}" if len(ids) == 1 else None


def _collect_identities(
    report: LedgerReport, sources: list[dict[str, Any]], read_urls: set[str],
    families: dict[str, set[str]], fingerprints: dict[str, set[str]],
    preprints: dict[str, set[str]],
) -> None:
    """Use only identifiers belonging to the reported URL, not inferred aliases."""
    missing: dict[str, str | None] = {}

    def record(url: str, direct: str | None, family: str) -> None:
        if not direct:
            families[paper_id_for_url(url)].add(family)
        elif family.startswith("arxiv:") and family != direct:
            preprints[paper_id_for_url(url)].add(family)

    for source in sources:
        url = paper_source_reference(source.get("url"))
        if not url:
            continue
        key = paper_id_for_url(url)
        if digest := local_pdf_digest(url):
            fingerprints[key].add(digest)
            continue
        direct = paper_family_key(_paper_candidate(url))
        saved = source.get("family_key")
        if direct:
            families[key].add(direct)
        if isinstance(saved, str) and saved.startswith(("arxiv:", "doi:", "openreview:")):
            record(url, direct, saved)
        elif "family_key" not in source and not (direct or "").startswith("arxiv:"):
            missing[url] = direct
        # A duplicate can be downloaded but skipped before reading. Never credit a read.
        if url not in read_urls:
            read_urls.add(url)
            if digest := _arxiv_digest(report, url):
                fingerprints[key].add(digest)

    # Older reports omitted the provider ID. The original discovery record is optional.
    if not missing:
        return
    for row in _supplement(report.run_dir / "sources.jsonl"):
        url = row.get("url")
        if not isinstance(url, str) or url not in missing:
            continue
        try:
            family = paper_family_key(_paper_candidate(url, row))
        except ValueError:
            continue  # Malformed provider URLs are not identity evidence.
        if family:
            record(url, missing[url], family)


def _group_mirrors(
    papers: list[dict[str, Any]], families: dict[str, set[str]], fingerprints: dict[str, set[str]],
    preprints: dict[str, set[str]],
) -> None:
    """Annotate library rows only. Reading, retry and evidence IDs stay immutable."""
    representatives: dict[str, str] = {}
    groups: dict[str, str] = {}
    by_digest: dict[str, list[str]] = defaultdict(list)
    for paper in sorted(papers, key=lambda p: not any(
        o["paper_index"] is not None for o in p["occurrences"]
    )):
        key = paper["paper_id"]
        if len(families[key]) > 1:
            continue
        if families[key]:
            groups[key] = representatives.setdefault(next(iter(families[key])), key)
        # An opaque URL serving different files is not a bridge between papers.
        if families[key] or len(fingerprints[key]) == 1:
            for digest in fingerprints[key]:
                by_digest[digest].append(key)
    for keys in by_digest.values():
        identified = {groups[k] for k in keys if k in groups}
        if len(identified) > 1:
            continue  # A shared file cannot resolve conflicting publication identities.
        primary = next(iter(identified), keys[0])
        for key in keys:
            groups[key] = primary
    # Resolve declarations after mirrors. Never bridge distinct arXiv families.
    targets: dict[str, set[str]] = defaultdict(set)
    for key, links in preprints.items():
        if len(families[key]) <= 1 and (families[key] or len(fingerprints[key]) <= 1):
            targets[groups.get(key, key)].update(links)
    arxiv_rows = {v for k, v in representatives.items() if k.startswith("arxiv:")}
    for paper in papers:
        key = paper["paper_id"]
        primary = groups.get(key, key)
        links = targets[primary]
        if primary not in arxiv_rows and len(links) == 1:
            primary = representatives.get(next(iter(links)), primary)
        if primary != key:
            paper["group_id"] = primary


def _arxiv_digest(report: LedgerReport, url: str) -> str | None:
    if identifier := arxiv_reference_id(url):
        return pdf_digest(report.run_dir / "artifacts" / pdf_filename(identifier))
    return None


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
    return _arxiv_digest(report, url)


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


def _paper_candidate(url: str, row: dict[str, Any] | None = None) -> SourceCandidate:
    canonical = row.get("canonical_id") if row else None
    metadata = row.get("metadata") if row else None
    return SourceCandidate(
        url=url, title="", source_type=SourceType.PAPER, source_name="saved_report",
        canonical_id=canonical if isinstance(canonical, str) else None,
        metadata=metadata if isinstance(metadata, dict) else {},
    )


def _is_paper(source: dict[str, Any]) -> bool:
    if source.get("source_type") == "paper" or source.get("source_group") == "research_papers":
        return True
    url = paper_source_reference(source.get("url"))
    if url is None:
        return False
    key = source_family_key(_paper_candidate(url))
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
        candidate = _paper_candidate(url)
        key = source_family_key(candidate)
        version = source_version(candidate)
    if key and key.startswith("url:") and parts.query and "?" not in key:
        key += "?" + parts.query
    return hashlib.sha256(f"paper-ledger:1:{key}".encode()).hexdigest(), version
