"""PDF ingestion."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING
from urllib.request import Request, urlopen

from research_radar.discovery.dedupe import openreview_id
from research_radar.exceptions import IngestionError
from research_radar.models import Artifact, SourceCandidate
from research_radar.storage.files import ensure_dir

if TYPE_CHECKING:
    from pypdf import PageObject


def ingest_pdf(source: SourceCandidate, artifact_dir: Path) -> Artifact:
    """Download and extract text from a PDF source."""

    ensure_dir(artifact_dir)
    pdf_url = _pdf_url(source)
    filename = (source.canonical_id or source.title).replace("/", "-").replace(" ", "_")[:120]
    path = artifact_dir / f"{filename}.pdf"
    request = Request(pdf_url, headers={"User-Agent": "ResearchRadar/0.0.0"})
    try:
        with urlopen(request, timeout=60) as response:
            path.write_bytes(response.read())
    except OSError as exc:
        raise IngestionError(f"Failed to download PDF source: {source.url}") from exc
    return extract_pdf(source, path)


def _page_text(page: PageObject) -> tuple[str, list[int]]:
    """Keep the original text and record forward PDF spacing before glued numbers."""
    runs: list[str] = []
    gaps: set[int] = set()

    def operand(op: bytes, args: list, *_: object) -> None:
        # A negative leading TJ adjustment advances the next run along the line.
        if op != b"TJ" or not args or not isinstance(args[0], list) or not args[0]:
            return
        if isinstance(args[0][0], (int, float)) and args[0][0] < 0:
            gaps.add(len(runs))

    def visit(text: str, *_: object) -> None:
        if text:
            runs.append(text)

    text = page.extract_text(visitor_operand_before=operand, visitor_text=visit) or ""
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
    if isinstance(pdf_url, str) and pdf_url:
        return pdf_url
    arxiv_id = _external_arxiv_id(source)
    if arxiv_id is not None:
        return f"https://arxiv.org/pdf/{arxiv_id}.pdf"
    url = source.url
    if "arxiv.org/abs/" in url:
        return url.replace("/abs/", "/pdf/") + ".pdf"
    openreview_id = _openreview_pdf_id(source)
    if openreview_id is not None:
        return f"https://openreview.net/pdf?id={openreview_id}"
    return url


def has_pdf_signal(source: SourceCandidate) -> bool:
    """Return whether a paper source has enough information for PDF ingestion."""

    pdf_url = source.metadata.get("pdf_url")
    if isinstance(pdf_url, str) and pdf_url:
        return True
    if _external_arxiv_id(source) is not None:
        return True
    if _openreview_pdf_id(source) is not None:
        return True
    url = source.url.lower()
    return url.endswith(".pdf") or "arxiv.org/pdf/" in url or "arxiv.org/abs/" in url


def _external_arxiv_id(source: SourceCandidate) -> str | None:
    external_ids = source.metadata.get("external_ids", {})
    if isinstance(external_ids, dict):
        value = external_ids.get("ArXiv") or external_ids.get("arxiv")
        if isinstance(value, str) and value:
            return value
    canonical_id = source.canonical_id or ""
    if canonical_id.startswith("ArXiv:"):
        return canonical_id.removeprefix("ArXiv:")
    doi_prefix = "DOI:10.48550/arXiv."
    if canonical_id.startswith(doi_prefix):
        return canonical_id.removeprefix(doi_prefix)
    return None


def _openreview_pdf_id(source: SourceCandidate) -> str | None:
    canonical_id = source.canonical_id or ""
    if canonical_id.startswith("OpenReview:"):
        return canonical_id.removeprefix("OpenReview:")
    return openreview_id(source.url)
