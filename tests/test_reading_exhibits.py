"""Offline source excerpts, scoped to the surviving paragraph and its own paper."""

import json
from dataclasses import replace

import pytest
from publication_fixtures import URL, Composer, candidates

from research_radar.analysis.experimental_results import ExperimentalObservation, ExperimentalResult
from research_radar.analysis.localization import compose_reading
from research_radar.analysis.paper_reading import (
    ParagraphReview,
    ReaderExplanation,
    ReaderExplanationParagraph,
)
from research_radar.analysis.reading_review import paragraph_binding
from research_radar.analysis.review import _fact_binding
from research_radar.compose.draft import build_daily_draft, build_paper_draft
from research_radar.compose.markdown import render_markdown
from research_radar.compose.paper import render_paper_brief
from research_radar.compose.reading import reading_blocks
from research_radar.compose.wechat import (
    render_wechat_html,
    render_wechat_publish_html,
    wechat_publish_html_issues,
)
from research_radar.exceptions import AnalysisError
from research_radar.models import EvidenceAnchor, SourceCandidate, SourceType

SOURCE = SourceCandidate("Same title", URL, SourceType.PAPER, "fixture")
QUOTE = "A FCP 0.64 5.37\nA MemGuide 0.63 3.46"


def comparison(*, partial: bool = False):
    reading, claim = candidates()
    anchor = EvidenceAnchor(URL, QUOTE, "page 6")
    # The second column is intentionally in reverse storage order.
    cells = [{"cell_id": str(i), "column_headers": [metric], "row_headers": ["A", row],
              "value": value} for i, (metric, row, value) in enumerate([
                  ("JGA", "FCP", "0.64"), ("JGA", "MemGuide", "0.63"),
                  ("DTE", "MemGuide", "3.46"), ("DTE", "FCP", "5.37")])]
    table = dict(physical_page=6, label="Table 3", source_url=URL, table_id="t",
                 document_sha256="doc", source_text_sha256="text", complete_grid=True, cells=cells)
    positioned = {"table": table, "selected_cell_ids": ["0", "1", "2"] + ([] if partial else ["3"])}
    claim = replace(claim, text="Experiment: Both metrics decrease.", evidence=[anchor],
                    metadata={"paper_reading": {"claim_id": "c1", "section": "experiment"},
                              "anchor_resolution": {"evidence_contexts": [
                                  {"quote": QUOTE, "source_url": URL, "positioned": positioned}]}})
    claim.metadata["model_review"] = dict(status="supported", requested_status="supported",
                                          reviewed_text=claim.text)
    claim.metadata["fact_review"] = dict(claim.metadata["model_review"],
                                         binding_sha256=_fact_binding(claim))
    p = ReaderExplanationParagraph("在该设置下，轮次和准确率都下降。", ["c1"])
    p = replace(p, review=ParagraphReview("supported", "", URL, paragraph_binding(p, [claim], URL)))
    results = [ExperimentalResult(metric, "Comparison", [], metric, [], [], [], ["c1"],
                                  [anchor], "table", "Table 3", 6, "text_bound")
               for metric in ("JGA", "DTE")]
    return replace(reading, source_url=URL, experimental_results=results,
                   reader_explanation=ReaderExplanation(experiment_interpretation=[p])), claim


def article(reading, claim, figures=None):
    return build_daily_draft("test", [SOURCE], [claim], language="zh", readings=[reading],
                             deep_read_sources=[SOURCE], reviewed_prose_only=True,
                             figures_by_source_url={URL: figures or []})


@pytest.mark.parametrize("partial", [False, True])
def test_writer_sees_only_columns_that_can_accompany_its_paragraph(partial: bool) -> None:
    reading, claim = comparison(partial=partial)
    answer = {"reader_explanation": {"experiment_interpretation": [
        {"text": "轮次更少，但准确率也下降了。", "supporting_claim_ids": ["c1"]},
    ]}}
    provider = Composer(answer)
    candidate = compose_reading(reading, [claim], provider, model="offline")
    payload = json.loads(provider.requests[0][-1].content.split(
        "FACT-REVIEWED CANDIDATES (JSON):\n")[1])
    offered = [r["metric"] for r in payload["experimental_result_proposals"]
               if r.get("inline_column")]
    assert offered == (["JGA"] if partial else ["JGA", "DTE"])
    paragraph, = candidate.experiment_interpretation
    assert paragraph.review is None
    pending = replace(reading, reader_explanation=candidate)
    assert "原表摘录" not in render_markdown(article(pending, claim))
    md = render_markdown(article(reading, claim))
    assert all(metric in md for metric in offered)
    assert ("DTE" in md) == (not partial)


def test_same_exhibit_is_shown_once_without_losing_other_columns_or_claims() -> None:
    reading, claim = comparison()
    draft = article(reading, claim)
    entry = next(e for s in draft.sections for e in s.metadata.get("deep_reads", []))
    key = "experiment_interpretation"
    table, = entry["reader_attachments"][key][0]["tables"]
    entry["reader_explanation"][key] = "First\n\nSecond"
    entry["reader_attachments"][key].append({"tables": [
        table.copy(), dict(table, columns=["Other", "DTE"]), dict(table, claim_indices=[1]),
    ]})
    first, second = reading_blocks(entry, key)
    assert first[1] == [table] and second[0] == "Second"
    assert len(second[1]) == 2 and table not in second[1]


def test_local_paper_keeps_reviewed_table_and_gaps_but_requires_verified_text() -> None:
    reading, claim = comparison()
    note = "部分完成。尚缺方法证据。"
    image = {"relative_path": "figures/model.png", "caption": "Figure 1: Architecture",
             "source_url": SOURCE.url, "renderable": True}
    ranked = dict(image, matched_claim="ranking only", explanation="not reviewed",
                  asset_path="/private/run/model.png")
    draft = build_paper_draft("test", SOURCE, reading, [claim], language="zh", gap_note=note,
        figures_by_source_url={SOURCE.url: [ranked, ranked], "other": [{"caption": "Other"}]})
    entry, = draft.sections[0].metadata["deep_reads"]
    assert entry["figures"] == [image] and draft.metadata["figure_count"] == 1
    assert "model.png" not in str(entry["reader_attachments"])
    assert draft.metadata["partial"] and draft.lede == note
    html = render_wechat_html(draft)
    assert note in html and "JGA: 0.64" in html
    empty = replace(reading, reader_explanation=ReaderExplanation())
    with pytest.raises(AnalysisError, match="No verified"):
        build_paper_draft("test", SOURCE, empty, [claim], language="zh", gap_note=note)
    daily = build_daily_draft("test", [SOURCE], [claim], language="zh", readings=[empty],
        deep_read_sources=[SOURCE], reviewed_prose_only=True,
        figures_by_source_url={SOURCE.url: [ranked]})
    assert daily.metadata["deep_read_count"] == daily.metadata["figure_count"] == 0
    assert not any(s.metadata.get("figures") for s in daily.sections)


def test_bound_rows_keep_identity_in_all_outputs() -> None:
    reading, claim = comparison()
    draft = article(reading, claim)
    for md in (render_paper_brief(reading, [claim], language="zh", reviewed_prose_only=True),
               render_markdown(draft)):
        assert "没有已核验" not in md and "没有可发布" not in md
        assert "Table 3 · p. 6" in md and "A / FCP | 0.64 | 5.37" in md
        assert "A / MemGuide | 0.63 | 3.46" in md
    for html in (render_wechat_html(draft), render_wechat_publish_html(draft)):
        assert "JGA: 0.64　DTE: 5.37" in html
        assert "JGA: 0.63　DTE: 3.46" in html
    assert not wechat_publish_html_issues(render_wechat_publish_html(draft))


@pytest.mark.parametrize("change", [
    {"source_label": "Table 2"}, {"physical_page": 9}, {"binding_status": "source_conflict"},
    {"metric": "Other score"}, {"supporting_claim_ids": ["unknown"]},
    {"uncertainty": ["Subset only."]}, {"evidence": [EvidenceAnchor(URL+"v2", QUOTE, "page 6")]},
])
def test_unbound_result_leaves_only_the_approved_text(change: dict) -> None:
    reading, claim = comparison()
    reading = replace(reading, experimental_results=[replace(reading.experimental_results[0],
                                                              **change)])
    md = render_paper_brief(reading, [claim], language="zh", reviewed_prose_only=True)
    assert "都下降" in md and "原表摘录" not in md


def test_single_reviewed_paper_skips_daily_index_not_other_material() -> None:
    reading, claim = comparison()
    draft = article(reading, claim)
    other = replace(SOURCE, title="New source", url=URL+"v2")
    daily = build_daily_draft("test", [SOURCE, other], [claim], language="zh",
        readings=[reading], deep_read_sources=[SOURCE], reviewed_prose_only=True)
    for render in (render_wechat_html, render_wechat_publish_html):
        html = render(draft)
        assert "今日摘要" not in html and "目录" not in html
        assert "参考资料" in html and "都下降" in html
        assert "New source" in render(daily) and "今日摘要" in render(daily)


@pytest.mark.parametrize("change", [{}, {"source_url": URL+"v2"}, {"location": "page 8"},
                                    {"quote": "Table 4: Different caption."}])
def test_literal_source_pointer_does_not_assert_cell_binding(change: dict) -> None:
    reading, claim = comparison()
    caption = EvidenceAnchor(URL, "Table 3: End-to-end QA.", "page 9", confidence=0.7)
    claim = replace(claim, evidence=[caption])
    claim.metadata["fact_review"]["binding_sha256"] = _fact_binding(claim)
    p = reading.reader_explanation.experiment_interpretation[0]
    p = replace(p, review=ParagraphReview("supported", "", URL, paragraph_binding(p, [claim], URL)))
    result = replace(reading.experimental_results[0], source_label="Table 3 and Section 5.3",
                     physical_page=9, uncertainty=["Different subsets"],
                     evidence=[replace(caption, confidence=1.0, **change)])
    reading = replace(reading, experimental_results=[result],
                      reader_explanation=ReaderExplanation(experiment_interpretation=[p]))
    draft = article(reading, claim)
    for output in (render_paper_brief(reading, [claim], language="zh", reviewed_prose_only=True),
                   render_markdown(draft), render_wechat_html(draft),
                   render_wechat_publish_html(draft)):
        assert ("Table 3 · p. 9" in output) == (not change)
        assert "原表摘录" not in output and "都下降" in output


@pytest.mark.parametrize(("label", "page", "visible"), [
    ("Table 12 and Section 4", 6, True),
    ("Table 12 and Section 4.1", 6, True),
    ("Table 12.1", 6, False),
    ("Table 1", 6, False),
    ("Table 12", 7, False),
])
def test_shared_block_caption_must_match_the_cited_result(
    label: str, page: int, visible: bool,
) -> None:
    from research_radar.compose.reading import reader_attachments

    reading, claim = comparison()
    anchor = EvidenceAnchor(URL, "Table 12: Costs.\nThe results in Table 1 show a decrease.",
                            "page 6; source block example:2")
    claim = replace(claim, evidence=[anchor])
    claim.metadata["fact_review"]["binding_sha256"] = _fact_binding(claim)
    result = replace(reading.experimental_results[0], source_label=label, physical_page=page,
                     evidence=[anchor], binding_status="unresolved", observations=[])
    blocks = reader_attachments([result], [claim], {"experiment_interpretation": [[0]]}, [])
    assert blocks == ({"experiment_interpretation": [{"table_sources": ["Table 12 · p. 6"]}]}
                      if visible else {})


def test_missing_table_pointer_preserves_paragraphs() -> None:
    reading, claim = comparison()
    draft = article(reading, claim)
    entry = next(section.metadata["deep_reads"][0] for section in draft.sections
                 if section.metadata["kind"] == "deep_reads")
    entry["reader_explanation"]["experiment_interpretation"] = "First result.\n\nSecond result."
    entry.pop("reader_attachments")
    html = render_wechat_html(draft)
    assert "First result.</p><p>Second result." in html


def test_qualified_excerpt_needs_literal_column_rows_and_surviving_conditions() -> None:
    from research_radar.compose.reading import reader_attachments

    reading, claim = comparison()
    setup = replace(claim, text="Confirmation sessions only.",
                    metadata={"paper_reading": {"claim_id": "setup"}})
    setup.metadata["fact_review"] = dict(status="supported", requested_status="supported",
                                         binding_sha256=_fact_binding(setup))
    baseline = ExperimentalObservation("A FCP", "5.37")
    method = ExperimentalObservation("A MemGuide", "3.46")
    result = replace(reading.experimental_results[1], observations=[method, baseline],
                     uncertainty=["How failed episodes count is unclear."],
                     supporting_claim_ids=["setup", "c1"])

    def tables(proposal: ExperimentalResult, groups: list[list[int]]) -> list[dict]:
        blocks = reader_attachments([proposal], [setup, claim],
                                    {"experiment_interpretation": groups}, [])
        return [t for b in blocks.get("experiment_interpretation", []) for t in b.get("tables", [])]

    groups = [[0], [1]]
    table, = tables(result, groups)
    assert table["claim_indices"] == [1] and table["columns"] == ["DTE"]
    assert not tables(result, [[1]])
    assert not tables(result, [[0]])
    assert not tables(replace(result, observations=[method]), groups)
    assert not tables(replace(result, observations=[method, replace(baseline, value="3.46")]),
                      groups)
    assert not tables(replace(result, metric="Dialogue turn efficiency"), groups)
    assert not tables(replace(result, binding_status="source_conflict"), groups)


def test_changed_source_grid_cannot_reuse_fact_decision() -> None:
    reading, claim = comparison()
    context = claim.metadata["anchor_resolution"]["evidence_contexts"][0]
    context["positioned"]["table"]["cells"][0]["value"] = "123456"
    md = render_paper_brief(reading, [claim], language="zh", reviewed_prose_only=True)
    assert "原表摘录" not in md and "123456" not in md


def test_missing_cell_only_removes_incomplete_metric_and_changed_prose_loses_table() -> None:
    reading, claim = comparison(partial=True)
    md = render_markdown(article(reading, claim))
    assert "A / FCP | 0.64" in md and "DTE" not in md
    p = reading.reader_explanation.experiment_interpretation[0]
    reading = replace(reading, reader_explanation=ReaderExplanation(
        experiment_interpretation=[replace(p, text="Withdrawn")]))
    md = render_paper_brief(reading, [claim], language="zh", reviewed_prose_only=True)
    assert "Withdrawn" not in md and "原表摘录" not in md


def test_only_cited_figure_is_inline_once_and_uncertain_figures_keep_gallery() -> None:
    reading, claim = comparison()
    caption = "Figure 2: How memory is filtered."
    anchor = EvidenceAnchor(URL, caption, "page 1")
    claim = replace(claim, evidence=[anchor])
    p = ReaderExplanationParagraph("相关方法", ["c1"])
    p = replace(p, review=ParagraphReview("supported", "", URL, paragraph_binding(p, [claim], URL)))
    reading = replace(reading, reader_explanation=ReaderExplanation(
        solution_walkthrough=[p], limitations_discussion=[p]))
    first = dict(label="Figure 2", source_url=URL, caption=caption, original_path="fig.pdf",
                 relative_path="figures/first.png", matched_claim=claim.text)
    other = dict(first, original_path="alt.pdf", relative_path="figures/other.png",
                 label="Figure 3", caption="Figure 3: Related memory.")
    draft = article(reading, claim, [first, dict(first, relative_path="figures/copy.png"), other])
    local = render_wechat_html(draft)
    assert local.count('src="figures/first.png"') == 1 and "copy.png" not in local
    assert local.index("first.png") < local.rindex("相关方法") < local.index("other.png")
    md = render_markdown(draft)
    assert md.count("first.png") == 1 and "](<figures/first.png>)" in md
    missing = article(reading, claim, [dict(first, renderable=False)])
    assert "<img " not in render_wechat_html(missing)
    assert "![" not in render_markdown(missing)
    published = render_wechat_publish_html(draft)
    assert 'src="figures/' not in published and "requires WeChat media upload" in published
    foreign = article(reading, claim, [dict(first, source_url=URL+"v2")])
    assert not any(e.get("reader_attachments") for section in foreign.sections
                   for e in section.metadata.get("deep_reads", []))


def test_figure_metadata_cannot_add_unreviewed_prose_to_a_new_draft() -> None:
    reading, claim = comparison()
    figure = dict(source_url=URL, title="Figure 2", label="Figure 2",
                  caption="Figure 2: Both metrics by training time.",
                  relative_path="figures/first.png", matched_claim=claim.text,
                  localized_caption="图 2：两个指标都上升。", explanation="图中两个指标都上升。",
                  attribution="Original paper", license="CC BY", reuse_status="needs_manual_review")
    draft = article(reading, claim, [figure])
    for output in (render_wechat_html(draft), render_wechat_publish_html(draft)):
        assert "都下降" in output and "都上升" not in output
        assert figure["caption"] in output
    attached = next(e["figures"][0] for section in draft.sections
                    for e in section.metadata.get("deep_reads", []))
    assert set(attached).isdisjoint({"explanation", "localized_caption", "matched_claim"})
    assert attached["attribution"] == "Original paper" and attached["license"] == "CC BY"
    assert attached["reuse_status"] == "needs_manual_review"
    assert "都上升" in figure["explanation"]


def test_partial_report_keeps_reviewed_method_without_reviving_missing_comparisons() -> None:
    reading, claim = comparison()
    paragraph = ReaderExplanationParagraph("先分解任务，再逐步处理。", ["c1"])
    paragraph = replace(paragraph, review=ParagraphReview(
        "supported", "", URL, paragraph_binding(paragraph, [claim], URL)))
    gaps = ["Contract accuracy", "Game reviews", "Declassified archives", "BioDEX"]
    reading = replace(reading, reader_explanation=ReaderExplanation(
        solution_walkthrough=[paragraph],
        experiment_interpretation=[ReaderExplanationParagraph(name, ["c1"]) for name in gaps],
    ))
    draft = article(reading, claim)
    for output in (render_paper_brief(reading, [claim], language="zh", reviewed_prose_only=True),
                   render_markdown(draft), render_wechat_html(draft),
                   render_wechat_publish_html(draft)):
        assert paragraph.text in output
        assert not any(name in output for name in gaps)
        assert "原表摘录" not in output
