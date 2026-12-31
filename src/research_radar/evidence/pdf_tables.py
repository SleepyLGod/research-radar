"""Positioned PDF table excerpts; geometry may bind cells, never approve their meaning."""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import replace
from pathlib import Path
from statistics import median

from research_radar.analysis.figures import PdfPageBbox, PdfPageBboxReader, PdfTextWord
from research_radar.evidence.pdf_rulings import PageRulings, read_rulings
from research_radar.evidence.quotes import QuoteMatch
from research_radar.evidence.tables import TABLE_CAPTION as _CAPTION
from research_radar.models import Artifact

_VALUE = re.compile(r"[+−-]?\d+(?:,\d{3})*(?:\.\d+)?(?:[eE][+-]?\d+)?[%×]?\Z")
_TABLE_EVIDENCE_VERSION = 12


def _box(words: list[PdfTextWord]) -> list[float]:
    return [min(w.x_min for w in words), min(w.y_min for w in words),
            max(w.x_max for w in words), max(w.y_max for w in words)]


def _lines(page: PdfPageBbox) -> list[list[PdfTextWord]]:
    lines: list[list[PdfTextWord]] = []
    for word in sorted(page.words, key=lambda w: ((w.y_min + w.y_max) / 2, w.x_min)):
        values = (word.x_min, word.y_min, word.x_max, word.y_max)
        if (not all(math.isfinite(v) for v in values)
                or not 0 <= word.x_min < word.x_max <= page.width
                or not 0 <= word.y_min < word.y_max <= page.height):
            return []
        middle = (word.y_min + word.y_max) / 2
        if lines and abs(middle - median((w.y_min + w.y_max) / 2 for w in lines[-1])) < (
            min(word.y_max - word.y_min, lines[-1][0].y_max - lines[-1][0].y_min) / 3
        ):
            lines[-1].append(word)
        else:
            lines.append([word])
    attached = set()
    for i, line in enumerate(lines):
        if not all(w.text in {"*", "∗", "†", "‡"} for w in line):
            continue
        neighbours = [j for j, row in enumerate(lines) if j != i and any(
            w.text[:1].isalnum() for w in row) and all(any(
                word.y_min < mark.y_max and mark.y_min < word.y_max
                and -(mark.x_max - mark.x_min) / 2 <= mark.x_min - word.x_max
                <= word.y_max - word.y_min
                and mark.y_max - mark.y_min < word.y_max - word.y_min
                for word in row) for mark in line)]
        if len(neighbours) == 1:
            lines[neighbours[0]].extend(line)
            attached.add(i)
    return [sorted(line, key=lambda w: w.x_min)
            for i, line in enumerate(lines) if i not in attached]


def _text(words: list[PdfTextWord]) -> str:
    return " ".join(w.text for w in words)


def _data(words: list[PdfTextWord]) -> tuple[list[PdfTextWord], list[PdfTextWord]] | None:
    # Recognize malformed numeric tokens too, without treating page labels (111:19) as cells.
    first = next((i for i, w in enumerate(words)
                  if re.fullmatch(r"[+−-]?\d[\d.,eE+−%×-]*", w.text)), None)
    if first is None or first == 0:
        return None
    tail = words[first:]
    # Keep malformed numeric tails in the region so they cannot disappear from the grid.
    if not all(w.text[:1].isdigit() or w.text[:1] in "+−-" for w in tail):
        return None
    return words[:first], tail


def _chunks(line: list[PdfTextWord]) -> list[list[PdfTextWord]]:
    """Separate runs of words divided by a wide blank gutter."""
    chunks: list[list[PdfTextWord]] = [[]]
    for word in line:
        if chunks[-1] and word.x_min - chunks[-1][-1].x_max > max(
            15, (word.y_max - word.y_min) * 1.5,
        ):
            chunks.append([])
        chunks[-1].append(word)
    return chunks


def positioned_tables(
    page: PdfPageBbox, *, physical_page: int, rulings: PageRulings | None = None,
) -> list[dict]:
    """Resolve regular numeric grids with literal headers, or record an unresolved region."""
    lines = _lines(page)
    rulings = rulings or PageRulings()
    results = _page_tables(lines, physical_page=physical_page, rulings=rulings)
    # A line crossing the page gutter is not one table row or one caption.
    regions: dict[tuple[float, float], set[str]] = {}
    for line in lines:
        for chunk in _chunks(line):
            match = _CAPTION.match(_text(chunk))
            if not match:
                continue
            left, _, right, _ = _box(chunk)
            middle = page.width / 2
            bounds = ((0, middle) if right < middle else
                      (middle, page.width) if left > middle else None)
            if bounds:
                regions.setdefault(bounds, set()).add(f"Table {match[1]}")
    for (left, right), labels in regions.items():
        column = replace(page, words=[w for w in page.words
                                     if left <= w.x_min and w.x_max <= right])
        for candidate in _page_tables(_lines(column), physical_page=physical_page, rulings=rulings,
                                      caption_labels=labels):
            label = candidate["label"]
            if label not in labels or any(r["label"] == label and r["binding"] == "positioned"
                                         for r in results):
                continue
            results = [r for r in results if r["label"] != label]
            results.append({**candidate, "column_bounds": [left, right]})
    return results


def _page_tables(
    lines: list[list[PdfTextWord]], *, physical_page: int, rulings: PageRulings,
    caption_labels: set[str] | None = None,
) -> list[dict]:
    """Detect tables within one original-coordinate region; never join page columns."""
    # A cropped crossing caption must not consume a grid before output filtering.
    captions = [(i, f"Table {m[1]}") for i, line in enumerate(lines)
                if (m := _CAPTION.match(_text(line)))
                and (caption_labels is None or f"Table {m[1]}" in caption_labels)]
    blocks: list[list[int]] = []
    current: list[int] = []
    for i, line in enumerate(lines):
        data = _data(line)
        if data:
            if current and line[0].y_min - lines[current[-1]][0].y_max > 30:
                blocks.append(current)
                current = []
            current.append(i)
        elif current:
            label, values = _data(lines[current[-1]])
            if _band_label(line, values[0].x_min, rulings):
                continue
            if max(w.x_max for w in line) < min(w.x_min for w in label):
                continue  # Vertically merged row-group labels, not a new table.
            blocks.append(current)
            current = []
    if current:
        blocks.append(current)
    results = []
    assigned: set[int] = set()
    for caption_index, label in captions:
        caption = _box(lines[caption_index])
        distances = sorted((
            min(abs(caption[1] - _box(lines[b[-1]])[3]),
                abs(_box(lines[b[0]])[1] - caption[3])), j
        ) for j, b in enumerate(blocks))
        record = {"label": label, "physical_page": physical_page,
                  "caption": _text(lines[caption_index]), "binding": "unresolved",
                  "complete_grid": False, "cells": []}
        if (not distances or distances[0][0] > 80
                or distances[0][1] in assigned
                or (len(distances) > 1 and abs(distances[1][0] - distances[0][0]) < 1)):
            results.append(record)
            continue
        j = distances[0][1]
        assigned.add(j)
        results.append(_bind_grid(record, lines, blocks[j], caption_index, rulings))
    return results


def _middle(line: list[PdfTextWord]) -> float:
    return (line[0].y_min + line[0].y_max) / 2


def _band_label(line: list[PdfTextWord], data_left: float, rulings: PageRulings) -> bool:
    return (line[-1].x_max < data_left
            and any(left < line[0].x_min and line[-1].x_max < right
                    for left, right in rulings.row(_middle(line))))


def _centered_label(
    rows: list[list[PdfTextWord]], left: float, right: float,
) -> list[PdfTextWord]:
    """Require every line to fit and share the printed center, within PDF rounding."""
    words = []
    for row in rows:
        part = [w for w in row if w.x_max > left and w.x_min < right]
        if not part:
            continue
        if (part[0].x_min < left or part[-1].x_max > right
                or abs((part[0].x_min + part[-1].x_max - left - right) / 2) >= 0.05):
            return []
        words.extend(part)
    return words


def _header_spans(
    headers: list[list[PdfTextWord]], centers: list[float], rulings: PageRulings,
    bands: list[tuple[float, float]],
) -> dict[PdfTextWord, range] | None:
    """A partial underline spans its columns, not just the width of the printed name."""
    spans = {}
    if not headers:
        return spans
    for left, y, right in sorted(rulings.strokes, key=lambda s: s[1]):
        if not _middle(headers[0]) < y < _middle(headers[-1]):
            continue
        cols = [i for i, x in enumerate(centers) if left < x < right]
        if not 1 < len(cols) < len(centers):
            continue
        rows = [[w for w in line if w not in spans and left < w.x_max and w.x_min < right]
                for line in headers if _middle(line) < y]
        if not bands:
            words = _centered_label(rows, left, right)
            if not words:
                return None
            spans.update(dict.fromkeys(words, range(cols[0], cols[-1] + 1)))
            continue
        # A shared rule can cover several names. Require a unique partition
        # centered on actual cell borders, consistent across all printed lines.
        start = cols[0]
        while start <= cols[-1]:
            matches = []
            for end in range(start + 1, cols[-1] + 1):
                words = _centered_label(rows, bands[start][0], bands[end][1])
                if words:
                    matches.append((end, words))
            if len(matches) != 1:
                return None
            end, words = matches[0]
            spans.update(dict.fromkeys(words, range(start, end + 1)))
            start = end + 1
        if any(w not in spans for row in rows for w in row):
            return None
    return spans


def _ruled_groups(
    lines: list[list[PdfTextWord]], block: list[int], split: int, rulings: PageRulings,
) -> tuple[dict[int, list[PdfTextWord]], float] | None:
    """A printed band must contain one left stub and only the accounted data rows."""
    left, _, right, _ = _box([w for i in block for w in lines[i]])
    rules = sorted((y, x0, x1) for x0, y, x1 in rulings.strokes if x0 < left and right < x1)
    first, last = _middle(lines[block[0]]), _middle(lines[block[-1]])
    above = [r for r in rules if r[0] < first]
    below = [r for r in rules if r[0] > last]
    middle = [r for r in rules if first < r[0] < last]
    if not above or not middle or not below:
        return None
    edges = [above[-1], *middle, below[0]]
    groups = {}
    for (top, x0, x1), (bottom, lo, hi) in zip(edges, edges[1:], strict=False):
        if (x0, x1) != (lo, hi):
            return None
        rows = []
        labels = []
        for i, line in enumerate(lines):
            if not top < _middle(line) < bottom:
                continue
            stub = [w for w in line if round(w.x_min) < split]
            if stub:
                if stub[0].x_min < x0 or stub[-1].x_max >= split:
                    return None
                labels.append(stub)
            if i in block:
                rows.append(i)
            elif stub != line:
                return None
        if len(labels) != 1 or not rows:
            return None
        groups.update(dict.fromkeys(rows, labels[0]))
    return (groups, below[0][0]) if len(groups) == len(block) else None


def _bind_grid(
    record: dict, lines: list[list[PdfTextWord]], block: list[int], caption: int,
    rulings: PageRulings,
) -> dict:
    multi = [i for i in block if len(_data(lines[i])[1]) > 1]
    if multi:
        label_left = min(w.x_min for i in multi for w in _data(lines[i])[0])
        # A versioned dataset name can contain a number, but sits left of method rows.
        block = [i for i in block if max(w.x_max for w in lines[i]) >= label_left]
    rows = [_data(lines[i]) for i in block]
    counts = {len(values) for _, values in rows}
    if (len(rows) < 2
            or any(not _VALUE.fullmatch(w.text) and w.text != "-"
                   for _, values in rows for w in values)):
        return {**record, "reason": "incomplete or inseparable numeric cells"}
    count = max(counts)
    centers = [median((v[c].x_min + v[c].x_max) / 2 for _, v in rows if len(v) == count)
               for c in range(count)]
    if any(b <= a for a, b in zip(centers, centers[1:], strict=False)):
        return record
    label_right = max(w.x_max for labels, _ in rows for w in labels)
    if count == 1:
        value_left = min(values[0].x_min for _, values in rows)
        if value_left <= label_right:
            return {**record, "reason": "overlapping attribute and value columns"}
        cuts = [(label_right + value_left) / 2,
                max(values[0].x_max + values[0].y_max - values[0].y_min for _, values in rows)]
    else:
        cuts = [centers[0] - (centers[1] - centers[0]) / 2]
        cuts += [(a + b) / 2 for a, b in zip(centers, centers[1:], strict=False)]
        cuts += [centers[-1] + (centers[-1] - centers[-2]) / 2]
    if any(not cuts[c] < (w.x_min + w.x_max) / 2 < cuts[c + 1]
           for _, values in rows for c, w in enumerate(values)):
        return {**record, "reason": "ambiguous cell columns"}
    first = block[0]
    titles = {i: lines[i] for i in range(max(0, first - 1), block[-1])
              if i not in block and _band_label(lines[i], centers[0], rulings)}
    bands = []
    if titles:
        bands = [(lo, hi) for lo, hi in rulings.row(_middle(lines[min(titles)]))
                 if any(lo < x < hi for x in centers)]
        if len(bands) != count or any(
            not bands[c][0] <= w.x_min < w.x_max <= bands[c][1]
            for _, values in rows for c, w in enumerate(values)
        ):
            return {**record, "reason": "ambiguous painted column boundaries"}
    if len(counts) != 1 and not bands:
        return {**record, "reason": "incomplete or inseparable numeric cells"}
    rules = sorted(y for left, y, right in rulings.strokes
                   if left < centers[0] and centers[-1] < right)
    above = [y for y in rules if y < _middle(lines[first])]
    header_indices = []
    for i in range(first - 1, -1, -1):
        if i in titles:
            continue
        if len(above) >= 2 and _middle(lines[i]) < above[-2]:
            break
        text = _text(lines[i])
        if (i == caption or _CAPTION.match(text) or re.match(r"(?:Figure|Fig\.)\s+\d", text)
                or _data(lines[i])
                or lines[first][0].y_min - lines[i][0].y_max > 100
                or lines[i + 1][0].y_min - lines[i][0].y_max > max(
                    20, 2 * (lines[i][0].y_max - lines[i][0].y_min))):
            break
        header_indices.insert(0, i)
    columns: list[list[str]] = [[] for _ in centers]
    header_boxes: list[list[dict]] = [[] for _ in centers]
    spans = _header_spans([lines[i] for i in header_indices], centers, rulings, bands)
    if spans is None:
        return {**record, "reason": "ambiguous column groups"}
    # A stub-only group name may follow the metrics. For right-aligned tables
    # bind whole labels, not just their final words, to the printed right edges.
    leaf = next((i for i in reversed(header_indices) if lines[i][-1].x_max > cuts[0]), None)
    if leaf is not None and counts == {count}:
        edges = [label_right, *(w.x_max for w in rows[0][1])]
        labels = [[w for w in lines[leaf] if edges[c] <= w.x_min < edges[c + 1]]
                  for c in range(count)]
        # A stub heading can extend past every row name. Do not pull its
        # trailing words across the gutter into the first metric.
        labels[0] = _chunks(labels[0])[-1]
        # Glyph bounds can differ slightly between the header and data fonts.
        # Require the values themselves to share the same printed right edge.
        if all(label and abs(label[-1].x_max - edges[c + 1]) < 0.5
               and abs(values[c].x_max - edges[c + 1]) < 0.05
               for c, label in enumerate(labels) for _, values in rows):
            spans.update({w: range(c, c + 1) for c, label in enumerate(labels) for w in label})
    for i in header_indices:
        previous = []
        for c in range(count):
            words = [w for w in lines[i] if (c in spans[w] if w in spans else
                     min(w.x_max, cuts[c + 1]) - max(w.x_min, cuts[c])
                     >= (w.x_max - w.x_min) * 0.15)]
            if i == leaf and any(w in previous and w not in spans for w in words):
                return {**record, "reason": "missing or ambiguous column headers"}
            previous = words
            if words:
                columns[c].append(_text(words))
                header_boxes[c].append({"text": _text(words), "box": _box(words)})
    if any(not column for column in columns) or len({tuple(c) for c in columns}) != count:
        return {**record, "reason": "missing or ambiguous column headers"}
    label_left = min(w.x_min for label, _ in rows for w in label)
    groups = [lines[i] for i in range(block[0], block[-1] + 1)
              if i not in block and i not in titles and max(w.x_max for w in lines[i]) < label_left]
    group_centers = [(_box(g)[1] + _box(g)[3]) / 2 for g in groups]
    # The row-name column must be printed in the header and every data row.
    split = None
    ruled_groups = {}
    if not titles and header_indices:
        starts = {round(labels[0].x_min) for labels, _ in rows}
        header = {round(w.x_min) for w in lines[header_indices[-1]]}
        stub = max(starts)
        if (len(starts) > 1 and stub in header
                and all(stub in {round(w.x_min) for w in labels} for labels, _ in rows)):
            ruled = _ruled_groups(lines, block, stub, rulings)
            if ruled:
                ruled_groups, bottom = ruled
                record = {**record, "body_bottom": bottom}
                split = stub
            elif not groups and len(starts) == 2 and starts <= header:
                split = stub
    group = []
    cells = []
    for row_index, (labels, values) in zip(block, rows, strict=True):
        if row_index != first and any(
            _middle(lines[row_index - 1]) < y < _middle(lines[row_index]) for y in rules
        ):
            group = []
        if titles:
            group = titles.get(row_index - 1, group)
        elif split is not None:
            left = [w for w in labels if round(w.x_min) < split]
            group = ruled_groups.get(row_index, left or group)
            if row_index == first and not group:
                return {**record, "reason": "missing row group"}
            labels = labels[len(left):]
        row_headers = [_text(labels)]
        row_boxes = [{"text": _text(labels), "box": _box(labels)}]
        if groups and not ruled_groups:
            middle = (_box(lines[row_index])[1] + _box(lines[row_index])[3]) / 2
            nearest = min(range(len(groups)), key=lambda n: abs(middle - group_centers[n]))
            group = groups[nearest]
        if group:
            row_headers.insert(0, _text(group))
            row_boxes.insert(0, {"text": _text(group), "box": _box(group)})
        for c, word in enumerate(values):
            cells.append({"row_headers": row_headers, "column_headers": columns[c],
                          "value": word.text, "box": _box([word]),
                          "row_header_boxes": row_boxes, "column_header_boxes": header_boxes[c]})
    return {**record, "binding": "positioned", "complete_grid": len(counts) == 1, "cells": cells,
            **({"first_group": _text(titles[first - 1])} if first - 1 in titles else {}),
            "header_lines": [_text(lines[i]) for i in header_indices],
            "caption_above": caption < block[0],
            "footer_prefix": [w.text for w in lines[block[-1] + 1][:2]]
                if block[-1] + 1 < len(lines) else [],
            "box": _box([w for i in block + header_indices + [caption] for w in lines[i]])}


def attach_table_evidence(
    artifact: Artifact, *, page_reader: PdfPageBboxReader | None = None,
) -> Artifact:
    """Supplement unchanged PDF text with tables; unavailable layout stays unknown."""
    if artifact.content_type != "application/pdf" or not artifact.artifact_path:
        return artifact
    path = Path(artifact.artifact_path)
    if not path.is_file():
        return artifact
    if page_reader is None:
        from research_radar.analysis.figures import read_pdf_page_bbox
        page_reader = read_pdf_page_bbox
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    text_digest = hashlib.sha256(artifact.text.encode()).hexdigest()
    cache_identity = [digest, text_digest, _TABLE_EVIDENCE_VERSION]
    if artifact.metadata.get("table_evidence_identity") == cache_identity:
        return artifact
    pages = []
    current = 1
    for line in artifact.text.splitlines():
        if match := re.fullmatch(r"\[page (\d+)\]", line):
            current = int(match[1])
        if _CAPTION.match(line) and current not in pages:
            pages.append(current)
    tables = []
    boxes = {n: page for n in pages if (page := page_reader(path, n)) is not None}
    rulings = read_rulings(data, boxes)
    for page_number, page in boxes.items():
        for table in positioned_tables(page, physical_page=page_number,
                                       rulings=rulings.get(page_number)):
            if table["binding"] == "positioned":
                original_rows = _original_grid_rows(table, artifact.text, page)
                if original_rows is None:
                    table = {**table, "binding": "unresolved", "complete_grid": False, "cells": [],
                             "reason": "positioned grid and original text rows disagree"}
                else:
                    _restore_header_spacing(table, artifact.text[:original_rows[0]["start"]])
                    table = {**table, "source_rows": original_rows}
            provenance = {"source_url": artifact.source.url, "document_sha256": digest,
                          "source_text_sha256": text_digest, **table}
            identity = hashlib.sha256(json.dumps(provenance, sort_keys=True).encode()).hexdigest()
            tables.append({"table_id": "table-" + identity, **provenance,
                           "cells": [{"cell_id": f"c{i}", **cell}
                                     for i, cell in enumerate(table["cells"], 1)]})
    return replace(artifact, metadata={**artifact.metadata,
        "table_evidence_identity": cache_identity, "table_evidence": tables})


def _restore_header_spacing(table: dict, before_rows: str) -> None:
    """Use source spacing only for identical header lines and unique literal spans."""
    headers = table["header_lines"]
    original = before_rows.rstrip().splitlines()[-len(headers):]
    if "".join("".join(headers).split()) != "".join("".join(original).split()):
        return
    text = " ".join(" ".join(original).split())
    offsets = [i for i, ch in enumerate(text) if not ch.isspace()]
    compact = "".join(text.split())
    for cell in table["cells"]:
        for i, box in enumerate(cell["column_header_boxes"]):
            label = "".join(box["text"].split())
            start = compact.find(label)
            if start >= 0 and start == compact.rfind(label):
                literal = text[offsets[start]:offsets[start + len(label) - 1] + 1]
                cell["column_headers"][i] = box["text"] = literal
    table["header_lines"] = original


def _printed_below(table: dict, page: PdfPageBbox, extra: list[str]) -> bool:
    """Account for chart text before its legend, never a prefix of a printed word."""
    left, right = table.get("column_bounds", (0, page.width))
    words = [w for w in page.words if w.y_min > table["body_bottom"]
             and left <= w.x_min and w.x_max <= right]
    # Chart labels can run vertically in PDF order or horizontally in visual order.
    used = set()
    for line in [words, *_lines(replace(page, words=words))]:
        for start in range(len(line)):
            text = ""
            for end in range(start, len(line)):
                if line[end] in used:
                    break
                text += "".join(line[end].text.split())
                if text in extra:
                    used.update(line[start:end + 1])
                    extra.remove(text)
                    if not extra:
                        return True
                    break
                if not any(s.startswith(text) for s in extra):
                    break
    return False


def _original_grid_rows(
    table: dict, text: str, page: PdfPageBbox | None = None,
) -> list[dict] | None:
    """Account for every original body line, including lines no numeric parser can read."""
    def compact(*parts: str) -> str:
        return "".join("".join(parts).split())

    markers = list(re.finditer(r"(?m)^\[page (\d+)\]\s*\n", text))
    pages = [i for i, marker in enumerate(markers)
             if int(marker[1]) == table["physical_page"]]
    if len(pages) != 1 or not table["header_lines"]:
        return None
    index = pages[0]
    page_start = markers[index].end()
    page_end = markers[index + 1].start() if index + 1 < len(markers) else len(text)
    lines, spans, offset = [], [], page_start
    for raw in text[page_start:page_end].splitlines(keepends=True):
        lines.append(raw.rstrip("\r\n"))
        spans.append((offset, offset + len(raw.rstrip("\r\n"))))
        offset += len(raw)
    captions = [i for i, line in enumerate(lines)
                if (m := _CAPTION.match(line)) and f"Table {m[1]}" == table["label"]]
    if len(captions) != 1:
        return None
    caption = captions[0]
    previous = max((i for i in range(caption) if _CAPTION.match(lines[i])), default=-1)
    following = next((i for i in range(caption + 1, len(lines)) if _CAPTION.match(lines[i])),
                     len(lines))
    candidates = (range(caption + 1, following) if table["caption_above"]
                  else range(previous + 1, caption))
    header = compact(table.get("first_group", table["header_lines"][-1]))
    headers = [i for i in candidates if compact(lines[i]) == header]
    if len(headers) != 1:
        return None
    first = headers[0] + 1
    end = caption if not table["caption_above"] else following
    footer = "".join(table["footer_prefix"])
    if table["caption_above"] and footer:
        end = next((i for i in range(first, end)
                    if compact(lines[i]).startswith(footer)), end)
    rows: dict[tuple[str, ...], list[tuple[int, dict]]] = {}
    for i, cell in enumerate(table["cells"], 1):
        rows.setdefault(tuple(cell["row_headers"]), []).append((i, cell))
    original = iter(i for i in range(first, end) if lines[i].strip())
    previous_group = (table["first_group"],) if "first_group" in table else ()
    result = []
    for row, cells in rows.items():
        i = next(original, None)
        if i is None:
            return None
        group = row[:-1]
        if group and group != previous_group and compact(lines[i]) == compact(*group):
            previous_group = group
            i = next(original, None)
            if i is None:
                return None
        values = [cell["value"] for _, cell in cells]
        choices = (row,) if group != previous_group else (row, row[-1:])
        expected = {compact(*parts, *values) for parts in choices}
        if compact(lines[i]) not in expected:
            return None
        previous_group = group
        result.append({"start": spans[i][0], "end": spans[i][1], "text": lines[i],
                       "row_headers": list(row), "cell_ids": [f"c{n}" for n, _ in cells]})
    extra = [compact(lines[i]) for i in original]
    if extra and not (page and "body_bottom" in table and table["caption_above"]
                      and end < following and _printed_below(table, page, extra)):
        return None
    return result


def table_context_for_match(
    artifact: Artifact, match: QuoteMatch, context: str, page: int | None,
) -> dict | None:
    """Read cells inside an already located source span, on the same page and table."""
    labels = {f"Table {m[1]}" for m in _CAPTION.finditer(context)}
    # A ragged grid can inform the Reader without displacing the original text
    # anchors or presenting an incomplete comparison as a closed evidence unit.
    candidates = [t for t in artifact.metadata.get("table_evidence", [])
                  if t["binding"] == "positioned" and t["complete_grid"]
                  and t["physical_page"] == page
                  and t["label"] in labels and t["source_url"] == artifact.source.url
                  and t["source_text_sha256"] == hashlib.sha256(artifact.text.encode()).hexdigest()]
    matches = []
    for table in candidates:
        selected = [cell_id for row in table["source_rows"]
                    if match.start <= row["start"] and row["end"] <= match.end
                    for cell_id in row["cell_ids"]]
        if selected:
            matches.append({"table": table, "selected_cell_ids": selected})
    return matches[0] if len(matches) == 1 else None
