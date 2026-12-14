"""Candidate deduplication and scoring."""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlparse, urlunparse

from research_radar.models import SourceCandidate


def arxiv_paper_id(host: str | None, path: str) -> str | None:
    """Recognize paper IDs only on arXiv, not arbitrary PDF filenames."""
    if host not in {"arxiv.org", "www.arxiv.org", "export.arxiv.org"}:
        return None
    match = re.fullmatch(
        r"/(?:abs|pdf)/((?:\d{4}\.\d{4,5}|[a-zA-Z.-]+/\d{7})(?:v[1-9]\d*)?)(?:\.pdf)?/?",
        path,
    )
    return match[1] if match else None


def local_pdf_digest(url: str) -> str | None:
    """Recognize only a content address, never a local file path."""
    match = re.fullmatch(r"urn:sha256:([0-9a-f]{64})", url)
    return match[1] if match else None


def openreview_id(url: str) -> str | None:
    """Return the case-sensitive paper ID shared by OpenReview forum and PDF links."""
    parsed = urlparse(url)
    host = parsed.netloc.casefold()
    if host != "openreview.net" and not host.endswith(".openreview.net"):
        return None
    if parsed.path.strip("/") not in {"forum", "pdf"}:
        return None
    ids = parse_qs(parsed.query, keep_blank_values=True).get("id", [])
    return ids[0] if len(ids) == 1 and re.fullmatch(r"[A-Za-z0-9_-]+", ids[0]) else None


def canonicalize_url(url: str) -> str:
    """Return a canonical URL for dedupe."""

    parsed = urlparse(url)
    path = parsed.path.rstrip("/")
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), path, "", "", ""))


def dedupe_candidates(candidates: list[SourceCandidate]) -> list[SourceCandidate]:
    """Deduplicate candidates by canonical id or URL."""

    seen: set[str] = set()
    result: list[SourceCandidate] = []
    for candidate in sorted(candidates, key=lambda item: item.score, reverse=True):
        key = candidate.canonical_id or canonicalize_url(candidate.url)
        if key in seen:
            continue
        seen.add(key)
        result.append(candidate)
    return result


def priority_score(url: str, priority_sources: list[str]) -> float:
    """Return a score boost for priority source domains."""

    host = urlparse(url).netloc.lower()
    for index, source in enumerate(priority_sources):
        source_host = source.lower()
        if host == source_host or host.endswith("." + source_host):
            return max(0.0, 1.0 - index * 0.05)
    return 0.0
