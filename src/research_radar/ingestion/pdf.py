"""PDF ingestion."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import TYPE_CHECKING

from research_radar.discovery.dedupe import (
    arxiv_reference_id,
    openreview_id,
    source_arxiv_id,
    source_openreview_id,
)
from research_radar.exceptions import IngestionError
from research_radar.ingestion.download import MAX_BYTES, download_public
from research_radar.models import Artifact, SourceCandidate
from research_radar.storage.files import ensure_dir

if TYPE_CHECKING:
    from pypdf import PageObject


def _pdf_response(url: str) -> bytes | None:
    data = download_public(url)
    return data if data.startswith(b"%PDF-") else None


def download_pdf(url: str) -> bytes:
    """Verify the response before persisting it as a paper."""
    data = _pdf_response(url)
    if data is None:
        raise IngestionError("HTTP 200 but not a PDF")
    return data


def pdf_filename(identifier: str) -> str:
    """Return the stored daily PDF name for a discovery identifier."""
    return identifier.replace("/", "-").replace(" ", "_")[:120] + ".pdf"


def pdf_digest(path: Path) -> str | None:
    """Match exact PDF bytes only; a missing or unsafe artifact proves nothing."""
    try:
        if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
            return None
        with path.open("rb") as stream:
            if path.stat().st_size > MAX_BYTES or stream.read(5) != b"%PDF-":
                return None
            stream.seek(0)
            return hashlib.file_digest(stream, "sha256").hexdigest()
    except OSError:
        return None


def ingest_pdf(source: SourceCandidate, artifact_dir: Path) -> Artifact:
    """Download and extract text from a PDF source."""

    data = download_pdf(_pdf_url(source))
    return _store_pdf(source, artifact_dir, source.canonical_id or source.title, data)


def ingest_web_pdf(source: SourceCandidate, artifact_dir: Path) -> Artifact | None:
    """Check the link itself; a non-PDF response is normal for a web result."""
    data = _pdf_response(source.url)
    if data is None:
        return None
    return _store_pdf(source, artifact_dir, hashlib.sha256(source.url.encode()).hexdigest(), data)


def _store_pdf(
    source: SourceCandidate, artifact_dir: Path, identifier: str, data: bytes,
) -> Artifact:
    ensure_dir(artifact_dir)
    path = artifact_dir / pdf_filename(identifier)
    try:
        path.write_bytes(data)
    except OSError as exc:
        raise IngestionError("PDF could not be saved.") from exc
    return extract_pdf(source, path)


def _page_text(page: PageObject) -> tuple[str, list[int]]:
    """Keep the original text and record forward PDF spacing before glued numbers."""
    runs: list[str] = []
    gaps: set[int] = set()
    object_starts: list[int] = []

    def operand(op: bytes, args: list, *_: object) -> None:
        if op == b"Do":
            object_starts.append(len(runs))
        # A negative leading TJ adjustment advances the next run along the line.
        if op != b"TJ" or not args or not isinstance(args[0], list) or not args[0]:
            return
        if isinstance(args[0][0], (int, float)) and args[0][0] < 0:
            gaps.add(len(runs))

    def after_operand(op: bytes, *_: object) -> None:
        if op == b"Do":
            # pypdf emits the individual runs of a Form XObject, then their text again.
            start = object_starts.pop()
            if start < len(runs) and "".join(runs[start:-1]).endswith(runs[-1]):
                runs.pop()
                gaps.discard(len(runs))

    def visit(text: str, *_: object) -> None:
        if text:
            runs.append(text)

    text = page.extract_text(visitor_operand_before=operand, visitor_operand_after=after_operand,
                             visitor_text=visit) or ""
    if "".join(runs) != text:
        return text.strip(), []
    breaks = []
    offset = len(text.lstrip()) - len(text)
    for i, run in enumerate(runs):
        if i and i in gaps and runs[i - 1][-1].isalpha() and run[0].isdigit():
            breaks.append(offset)
        offset += len(run)
    return text.strip(), breaks


def extract_pdf(source: SourceCandidate, path: Path) -> Artifact:
    """Extract text from an existing PDF file."""

    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise IngestionError("Install pypdf to ingest PDF files.") from exc
    try:
        reader = PdfReader(str(path))
        page_text = []
        number_breaks = []
        offset = 0
        for index, page in enumerate(reader.pages, start=1):
            text, breaks = _page_text(page)
            if text:
                prefix = f"[page {index}]\n"
                number_breaks.extend(offset + len(prefix) + i for i in breaks)
                page_text.append(prefix + text)
                offset += len(page_text[-1]) + 2
    except Exception as exc:  # pypdf raises several specific parser exceptions.
        raise IngestionError(f"Failed to parse PDF: {path}") from exc
    if not page_text:
        raise IngestionError(f"No text extracted from PDF: {path}")
    return Artifact(
        source=source,
        text="\n\n".join(page_text),
        artifact_path=str(path),
        content_type="application/pdf",
        metadata={"page_count": len(page_text), "acquisition_kind": "pdf",
                  "pdf_number_breaks": number_breaks},
    )


def _pdf_url(source: SourceCandidate) -> str:
    pdf_url = source.metadata.get("pdf_url")
    if (isinstance(pdf_url, str) and pdf_url
            and not (arxiv_reference_id(source.url) or openreview_id(source.url))):
        return pdf_url
    if review_id := source_openreview_id(source):
        return f"https://openreview.net/pdf?id={review_id}"
    if arxiv_id := source_arxiv_id(source):
        return f"https://arxiv.org/pdf/{arxiv_id}.pdf"
    return source.url


def has_pdf_signal(source: SourceCandidate) -> bool:
    """Return whether a paper source has enough information for PDF ingestion."""
    pdf_url = source.metadata.get("pdf_url")
    return bool(
        (isinstance(pdf_url, str) and pdf_url)
        or source.url.lower().endswith(".pdf")
        or source_openreview_id(source)
        or source_arxiv_id(source)
    )
