"""PDF-only acquisition for the desktop reader."""

from __future__ import annotations

import hashlib
from pathlib import Path

from research_radar.discovery.dedupe import arxiv_paper_id, local_pdf_digest, openreview_id
from research_radar.exceptions import IngestionError
from research_radar.ingestion.download import MAX_BYTES, public_url_parts
from research_radar.ingestion.paper_quality import passes_research_brief_text_quality
from research_radar.ingestion.pdf import download_pdf, extract_pdf
from research_radar.models import Artifact, SourceCandidate

_INVALID = "Use a public arXiv, OpenReview or PDF link without credentials or extra parameters."


def _unavailable(reason: str) -> IngestionError:
    return IngestionError(f"Could not obtain readable PDF full text: {reason}.")


def public_paper_url(url: str) -> str:
    """Normalize arXiv links without resolving an unspecified version."""
    parts = public_url_parts(url)
    if parts.query:
        paper_id = openreview_id(url)
        if not paper_id or parts.query != f"id={paper_id}":
            raise IngestionError(_INVALID)
        return f"https://openreview.net/pdf?id={paper_id}"
    if arxiv_id := arxiv_paper_id(parts.hostname, parts.path):
        return f"https://arxiv.org/pdf/{arxiv_id}"
    if not parts.path.lower().endswith(".pdf"):
        raise IngestionError(_INVALID)
    return parts._replace(fragment="").geturl()


def ingest_public_pdf(source: SourceCandidate, directory: Path) -> Artifact:
    """Never use the generic web-page or abstract fallback for a desktop paper."""
    data = download_pdf(public_paper_url(source.url))
    try:
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "paper.pdf"
        path.write_bytes(data)
    except OSError:
        raise _unavailable("PDF could not be saved") from None
    return _read_pdf(source, path)


def ingest_local_pdf(source: SourceCandidate, workspace: Path) -> Artifact:
    """Read the immutable, content-addressed import without resolving any user path."""
    digest = local_pdf_digest(source.url)
    if not digest:
        raise _unavailable("invalid local PDF identity")
    folder = workspace / "imports"
    path = folder / f"{digest}.pdf"
    try:
        if folder.is_symlink() or path.is_symlink() or not path.is_file():
            raise _unavailable("local PDF missing")
        with path.open("rb") as stream:
            data = stream.read(MAX_BYTES + 1)
    except OSError:
        raise _unavailable("cannot read local PDF") from None
    if (len(data) > MAX_BYTES or not data.startswith(b"%PDF-")
            or hashlib.sha256(data).hexdigest() != digest):
        raise _unavailable("invalid or changed local PDF")
    return _read_pdf(source, path)


def _read_pdf(source: SourceCandidate, path: Path) -> Artifact:
    try:
        artifact = extract_pdf(source, path)
    except IngestionError:
        raise _unavailable("PDF text extraction failed") from None
    if not passes_research_brief_text_quality(artifact):
        raise _unavailable("insufficient readable text")
    return artifact
