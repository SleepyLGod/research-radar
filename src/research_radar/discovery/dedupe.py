"""Candidate deduplication and scoring."""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlparse, urlunparse

from research_radar.models import SourceCandidate

_ARXIV_ID = r"(?:\d{4}\.\d{4,5}|[a-zA-Z.-]+/\d{7})(?:v[1-9]\d*)?"


def arxiv_paper_id(host: str | None, path: str) -> str | None:
    """Recognize paper IDs only on arXiv, not arbitrary PDF filenames."""
    if host not in {"arxiv.org", "www.arxiv.org", "export.arxiv.org"}:
        return None
    match = re.fullmatch(rf"/(?:abs|pdf)/({_ARXIV_ID})(?:\.pdf)?/?", path)
    return match[1] if match else None


def arxiv_reference_id(value: str) -> str | None:
    """Read a paper ID from an arXiv link, discovery ID or arXiv DOI."""
    if "://" in value:
        parts = urlparse(value)
        if parts.hostname not in {"doi.org", "dx.doi.org"}:
            path = parts.path.replace("/html/", "/abs/", 1)
            return arxiv_paper_id(parts.hostname, path)
        value = parts.path.lstrip("/")
    identifier = re.sub(r"^(?:doi:)?(?:10\.48550/)?arxiv[:./\s]", "", value, flags=re.I)
    return identifier if re.fullmatch(_ARXIV_ID, identifier) else None


def arxiv_family(identifier: str) -> str:
    """Return the shared ID without an explicit revision."""
    return re.sub(r"v\d+$", "", identifier)


def source_arxiv_id(source: SourceCandidate) -> str | None:
    """A matching discovery ID may refine an unversioned link, never replace it."""
    identifier = arxiv_reference_id(source.url)
    external = source.metadata.get("external_ids")
    extra = external.get("ArXiv") or external.get("arxiv") if isinstance(external, dict) else None
    for value in (source.canonical_id, extra):
        candidate = arxiv_reference_id(value) if isinstance(value, str) else None
        if candidate and (not identifier or arxiv_family(candidate) == identifier):
            identifier = candidate
    return identifier


def local_pdf_digest(url: str) -> str | None:
    """Recognize only a content address, never a local file path."""
    match = re.fullmatch(r"urn:sha256:([0-9a-f]{64})", url)
    return match[1] if match else None


def openreview_id(url: str) -> str | None:
    """Return the case-sensitive paper ID shared by OpenReview forum and PDF links."""
    try:
        parsed = urlparse(url)
    except ValueError:
        return None
    host = parsed.netloc.casefold()
    if host != "openreview.net" and not host.endswith(".openreview.net"):
        return None
    if parsed.path.strip("/") not in {"forum", "pdf"}:
        return None
    ids = parse_qs(parsed.query, keep_blank_values=True).get("id", [])
    return ids[0] if len(ids) == 1 and re.fullmatch(r"[A-Za-z0-9_-]+", ids[0]) else None


def source_openreview_id(source: SourceCandidate) -> str | None:
    """Prefer the public link to a secondary discovery label."""
    if review_id := openreview_id(source.url):
        return review_id
    if source.canonical_id and source.canonical_id.startswith("OpenReview:"):
        return source.canonical_id.removeprefix("OpenReview:")
    return None


def canonicalize_url(url: str) -> str:
    """Return a canonical URL for dedupe."""

    if review_id := openreview_id(url):
        return f"https://openreview.net/forum?id={review_id}"
    parsed = urlparse(url)
    path = parsed.path.rstrip("/")
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), path, "", "", ""))


def dedupe_candidates(candidates: list[SourceCandidate]) -> list[SourceCandidate]:
    """Deduplicate candidates by canonical id or URL."""

    seen: set[str] = set()
    result: list[SourceCandidate] = []
    for candidate in sorted(candidates, key=lambda item: item.score, reverse=True):
        if review_id := source_openreview_id(candidate):
            key = f"OpenReview:{review_id}"
        else:
            key = source_arxiv_id(candidate) or candidate.canonical_id or canonicalize_url(
                candidate.url
            )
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
