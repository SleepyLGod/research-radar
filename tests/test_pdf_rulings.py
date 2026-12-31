"""Reduced layouts from Beyond Recall p.6 and MemoryArena p.7, without saved papers."""

from pathlib import Path

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject

from research_radar.analysis.figures import PdfPageBbox, PdfTextWord
from research_radar.evidence.pdf_tables import attach_table_evidence, table_context_for_match
from research_radar.evidence.quotes import find_quote
from research_radar.models import Artifact, SourceCandidate, SourceType


def _word(text: str, x: float, y: float, width: float = 16) -> PdfTextWord:
    return PdfTextWord(text, x - width / 2, y - 4, x + width / 2, y + 4)


def _table(tmp_path: Path, drawing: str, words: list[PdfTextWord], text: str) -> Artifact:
    # Exercise the actual PDF operators. Only the PDFKit/Poppler word boxes are supplied.
    writer = PdfWriter()
    page = writer.add_blank_page(320, 200)
    stream = DecodedStreamObject()
    stream.set_data(drawing.encode("ascii"))
    page[NameObject("/Contents")] = writer._add_object(stream)
    pdf = tmp_path / "table.pdf"
    writer.write(pdf)
    source = SourceCandidate("Study", "https://example.org/study", SourceType.PAPER, "offline")
    artifact = Artifact(source, "[page 1]\n" + text, str(pdf), "application/pdf")
    return attach_table_evidence(artifact, page_reader=lambda *_: PdfPageBbox(320, 200, words))


def test_right_aligned_table_keeps_wide_labels_in_their_own_columns(tmp_path: Path) -> None:
    words = [_word("Method", 35, 20), _word("name", 54, 20), _word("Drift", 93, 20, 14),
             _word("Other-opt", 119, 20, 34), _word("Off-pool", 154, 20, 32)]
    for y, name, drift, other in [(40, "First", "202", "4"), (60, "Second", "207", "8")]:
        words.extend([_word(name, 35, y), _word(drift, 94, y, 12),
                      _word(other, 134, y, 4), _word("32", 166, y, 8)])
    words.append(_word("Table 1: Counts", 100, 80, 100))
    grid, = _table(tmp_path, "", words, "Method name Drift Other-opt Off-pool\nFirst 202 4 32\n"
                   "Second 207 8 32\nTable 1: Counts").metadata["table_evidence"]
    assert [(c["column_headers"], c["value"]) for c in grid["cells"][:3]] == [
        (["Drift"], "202"), (["Other-opt"], "4"), (["Off-pool"], "32")]


@pytest.mark.parametrize("defect", ["", "shift", "text", "joined"])
def test_multiplier_columns_need_aligned_literal_rows(tmp_path: Path, defect: str) -> None:
    words = [_word("Method", 30, 20), _word("Speed", 89.3, 20, 22),
             _word("Cost", 118, 20, 28), _word("Red.", 139.3, 20, 14),
             _word("F1", 184, 20, 16), _word("Table 1: Cost", 100, 80, 100)]
    for y, name, value in [(40, "A", "1.00×"), (60, "B", "1.50×")]:
        words.extend([_word(name, 30, y), _word(value, 90, y, 20),
                      _word("4×2" if defect == "joined" else "4×",
                            138 + (2 if defect == "shift" and name == "B" else 0), y),
                      _word("0.8", 184, y)])
    text = "Method Speed Cost Red. F1\nA 1.00× 4× 0.8\nB 1.50× 4× 0.8\nTable 1: Cost"
    if defect == "text":
        text = text.replace("1.50×", "1.05×")
    grid, = _table(tmp_path, "", words, text).metadata["table_evidence"]
    if defect:
        assert grid["binding"] == "unresolved" and not grid["cells"]
    else:
        assert [(c["row_headers"], c["column_headers"], c["value"]) for c in grid["cells"][3:]] == [
            (["B"], ["Speed"], "1.50×"), (["B"], ["Cost Red."], "4×"), (["B"], ["F1"], "0.8")]


@pytest.mark.parametrize("shift", [0, 2])
def test_multiword_metrics_need_unambiguous_column_edges(tmp_path: Path, shift: int) -> None:
    # A stub-only line separates the metrics from the first row of values.
    words = [_word("System", 30, 20), _word("LLM", 69, 20, 14),
             _word("calls", 85, 20, 14), _word("(K)", 97, 20, 6),
             _word("Latency", 123, 20, 28), _word("(s)", 143, 20, 6),
             _word("Group", 30, 32), _word("Table 1: Cost", 100, 80, 100)]
    for y, name, calls, seconds in [(44, "A", "466", "60.94"), (56, "B", "279", "38.92")]:
        words.extend([_word(name, 40, y), _word(calls, 94, y, 12),
                      _word(seconds, 138 + (shift if name == "B" else 0), y)])
    text = "System LLM calls (K) Latency (s)\nGroup\nA 466 60.94\nB 279 38.92\nTable 1: Cost"
    grid, = _table(tmp_path, "", words, text).metadata["table_evidence"]
    if shift:
        assert grid["binding"] == "unresolved" and not grid["cells"]
    else:
        assert [(c["column_headers"], c["value"]) for c in grid["cells"]] == [
            (["LLM calls (K)"], "466"), (["Latency (s)"], "60.94"),
            (["LLM calls (K)"], "279"), (["Latency (s)"], "38.92")]


@pytest.mark.parametrize("joined", [True, False])
def test_group_rule_not_word_width_defines_the_column_path(tmp_path: Path, joined: bool) -> None:
    parent = ([_word("MemoryReasoning", 140, 20, 54)] if joined else
              [_word("Memory", 125, 20, 24), _word("Reasoning", 154, 20, 26)])
    words = [_word("Method", 40, 20), *parent, _word("All", 220, 20)]
    for y, row in [(40, ["TSE", "CII", "CMR"]), (60, ["MuRAG", "37.6", "48.8", "37.9", "45.6"]),
                   (80, ["Mem0-A", "40.0", "32.2", "29.8", "34.1"])]:
        xs = [100, 140, 180] if y == 40 else [40, 100, 140, 180, 220]
        words.extend(_word(s, x, y) for s, x in zip(row, xs, strict=True))
    words.append(_word("Table 2: Accuracy", 100, 100, 160))
    artifact = _table(tmp_path, "q 1 0 0 1 90 170 cm 0 0 m 100 0 l S Q", words,
                      "Method Memory Reasoning All\nTSE CII CMR\nMuRAG 37.6 48.8 37.9 45.6\n"
                      "Mem0-A 40.0 32.2 29.8 34.1\nTable 2: Accuracy")
    grid, = artifact.metadata["table_evidence"]
    assert grid["complete_grid"]
    assert [c["column_headers"] for c in grid["cells"][:4]] == [
        ["Memory Reasoning", "TSE"], ["Memory Reasoning", "CII"],
        ["Memory Reasoning", "CMR"], ["All"]]


@pytest.mark.parametrize("painted", [False, True])
def test_group_labels_stop_at_the_rule_above_the_total(tmp_path: Path, painted: bool) -> None:
    # Two moves between methods paint nothing. The rule above Overall runs right to left.
    drawing = "0 142 m 165 142 m S\n165 95 m 0 95 l s\n"
    rows = [(20 if painted else 32, ["Group", "Method", "SR", "PS"])]
    for y, group, method, other in [(40, "RAG", "BM25", "Dense"), (76, "LLM", "One", "Two")]:
        if painted:
            drawing += "".join(f"{x} {205-y} -40 -10 re B\n" for x in range(40, 161, 40))
            rows.append((y, [group]))
        rows.append((y + 12, ["" if painted else group, method, "11", "12"]))
        rows.append((y + 24, ["", other, "21", "22"]))
    rows.extend([(115, ["", "Overall", "51", "52"]), (132, ["Table 1: Results"])])
    words = [_word(s, x, y) for y, row in rows
             for s, x in zip(row, [20, 58, 100, 140], strict=False) if s]
    text = "\n".join(" ".join(row).strip() for _, row in rows)
    grid, = _table(tmp_path, drawing, words, text).metadata["table_evidence"]
    assert grid["complete_grid"]
    assert [r["row_headers"] for r in grid["source_rows"]] == [
        ["RAG", "BM25"], ["RAG", "Dense"], ["LLM", "One"], ["LLM", "Two"], ["Overall"],
    ]


@pytest.mark.parametrize("defect", ["", "shift", "ambiguous", "unpainted", "changed_text"])
def test_shaded_groups_do_not_fill_or_shift_empty_cells(tmp_path: Path, defect: str) -> None:
    drawing = "85 170 m 230 170 l S\n"
    for x in range(0, 280, 40):
        drawing += f"{x} 144 40 12 re " + ("n\n" if defect == "unpainted" else "f\n")
    words = [_word("Search", 121 if defect == "ambiguous" else 120, 20, 30),
             _word("Math", 200, 20), _word("All", 260, 20), _word("RAG", 20, 50),
             _word("BM25", 20, 65), _word("Avg", 20, 80), _word("Table 3. Main", 100, 100, 160)]
    for y, row in [(40, ["SR", "PS", "SR", "PS"]), (65, ["0.28", "0.09", "0.23", "0.39", "0.19"]),
                   (80, ["0.19", "0.11", "0.26", "0.38"])]:
        for i, value in enumerate(row):
            x = 100 + i * 40
            if defect == "shift" and y == 80 and i >= 2:
                x += 40
            words.append(_word(value, x, y))
    text = ("Search Math All\nSR PS SR PS\nRAG\nBM25 0.280.09 0.23 0.39 0.19\n"
            "Avg 0.19 0.11 0.26 0.38\nTable 3.Main")
    if defect == "changed_text":
        text = text.replace("0.28", "0.29")
    artifact = _table(tmp_path, drawing, words, text)
    grid, = artifact.metadata["table_evidence"]
    assert not grid["complete_grid"]
    if defect:
        assert not grid["cells"]
        return
    assert len(grid["cells"]) == 9
    assert grid["cells"][0]["row_headers"] == ["RAG", "BM25"]
    assert [(c["column_headers"], c["value"]) for c in grid["cells"][:2]] == [
        (["Search", "SR"], "0.28"), (["Search", "PS"], "0.09")]
    assert grid["cells"][-1]["column_headers"] == ["Math", "PS"]
    assert table_context_for_match(artifact, find_quote(text, artifact.text), text, 1) is None
