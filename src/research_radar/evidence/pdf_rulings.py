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
            left, top = x + a * args[0], height - y - d * args[1]
            if op == b"re":
                path.append((left, top - d * args[3], left + a * args[2], top))
            else:
                path.append((left, top))
            return
        if op == b"S" and len(path) == 2 and len(path[0]) == len(path[1]) == 2:
            (left, top), (right, bottom) = path
            if top == bottom and right > left:
                marks.strokes.append((left, top, right))
        if op in (b"f", b"f*") and len(path) == 1 and len(path[0]) == 4:
            marks.fills.append(path[0])
        path.clear()

    page.extract_text(visitor_operand_before=visit)
    return marks
