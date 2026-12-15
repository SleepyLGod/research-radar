"""Read painted PDF rules and cell backgrounds in the text reader's coordinate space."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from io import BytesIO

from pypdf import PageObject, PdfReader
from pypdf.errors import PyPdfError

from research_radar.analysis.figures import PdfPageBbox


@dataclass
class PageRulings:
    """Horizontal strokes and filled rectangles, measured from the top left."""

    strokes: list[tuple[float, float, float]] = field(default_factory=list)
    fills: list[tuple[float, float, float, float]] = field(default_factory=list)

    def row(self, y: float) -> list[tuple[float, float]]:
        """Return the actual painted intervals at a row's vertical center."""
        return sorted((left, right) for left, top, right, bottom in self.fills if top < y < bottom)


def read_rulings(data: bytes, pages: dict[int, PdfPageBbox]) -> dict[int, PageRulings]:
    """Supplement word boxes only on pages sharing the unrotated PDF page frame."""
    if not pages or not data.startswith(b"%PDF-"):
        return {}
    result = {}
    try:
        reader = PdfReader(BytesIO(data))
    except (PyPdfError, ValueError) as error:
        logging.getLogger(__name__).debug("PDF graphics unavailable: %s", type(error).__name__)
        return {}
    for number, bbox in pages.items():
        try:
            page = reader.pages[number - 1]
            if (page.rotation or page.mediabox != page.cropbox
                    or list(page.cropbox) != [0, 0, bbox.width, bbox.height]):
                continue
            result[number] = _painted_marks(page, bbox.height)
        except (PyPdfError, ValueError, IndexError) as error:
            logging.getLogger(__name__).debug("No rulings on page %d: %s", number,
                                              type(error).__name__)
    return result


def _painted_marks(page: PageObject, height: float) -> PageRulings:
    marks = PageRulings()
    path = []

    def visit(op: bytes, args: list, matrix: list, _: list) -> None:
        a, b, c, d, x, y = matrix
        if op in (b"m", b"l", b"re") and not b and not c:
            x0, y0 = x + a * args[0], height - y - d * args[1]
            if op == b"re":
                path.append((op, x0, y0, x0 + a * args[2], y0 - d * args[3]))
            else:
                path.append((op, x0, y0))
            return
        fill_and_stroke = op in (b"B", b"B*", b"b", b"b*")
        match path:
            case [(b"m", x0, y0), (b"l", x1, y1)] if fill_and_stroke or op in (b"S", b"s"):
                if y0 == y1 and x0 != x1:
                    marks.strokes.append((min(x0, x1), y0, max(x0, x1)))
            case [(b"re", x0, y0, x1, y1)] if fill_and_stroke or op in (b"f", b"F", b"f*"):
                marks.fills.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
        path.clear()

    page.extract_text(visitor_operand_before=visit)
    return marks
