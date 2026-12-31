"""Offline regression for sources listed before their first successful deep read."""

import hashlib
import json
from dataclasses import replace
from pathlib import Path
from unittest.mock import DEFAULT, Mock

import pytest
from reader_fixtures import (
    DEEP_READING_FIXTURE_TEXT,
    FakeConnector,
    SequenceProvider,
    _complete_paper_fixture_text,
    _deep_reading_json,
    supporting_verifier,
)

from research_radar.config import parse_config
from research_radar.discovery.base import DiscoveryContext
from research_radar.exceptions import AnalysisError, DiscoveryError, IngestionError
from research_radar.ingestion import pdf
from research_radar.ingestion.pdf import pdf_filename
from research_radar.models import Artifact, SourceCandidate, SourceType
from research_radar.pipeline import daily
from research_radar.storage.files import read_json, read_jsonl
from research_radar.storage.paper_ledger import (
    LedgerReport,
    build_paper_ledger,
    read_paper_versions,
)


class VersionsConnector:
    """Return versions of one paper, with the oldest ranked first."""

    name = "fake"

    def __init__(self, *versions: int) -> None:
        self.versions = versions

    def discover(self, context: DiscoveryContext) -> list[SourceCandidate]:
        return [SourceCandidate(
            title="Agent memory benchmark paper",
            url=f"https://arxiv.org/abs/2604.01707v{version}",
            canonical_id=f"2604.01707v{version}",
            source_type=SourceType.PAPER, source_name="arxiv",
            summary="An agent memory benchmark paper with evidence evaluation.",
            score=3.0 - version,
        ) for version in self.versions]


def test_partial_reading_skips_only_the_read_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = parse_config({"topics": [{"id": "memory", "queries": ["agent memory"]}]})
    old = tmp_path / "runs" / "partial"
    old.mkdir(parents=True)
    title = "Agent memory benchmark paper"
    v1 = {"title": title, "url": "http://arxiv.org/pdf/2604.01707v1.pdf"}
    v2 = {"title": title, "url": "https://arxiv.org/abs/2604.01707v2"}
    (old / "local_review_preview.json").write_text(json.dumps({
        "topic_id": "memory", "metadata": {"partial": True},
        "sections": [
            {"metadata": {"kind": "deep_reads", "deep_reads": [
                {"source": v1, "claims": [{"text": "Public finding"}]},
            ]}},
            {"metadata": {"kind": "references", "sources": [v2]}},
        ],
    }))
    listed = set()
    ledger = build_paper_ledger(
        tmp_path, "memory", [LedgerReport("old", "2026-10-10", old)], listed_versions=listed,
    )

    attempted = []

    def ingest(source: SourceCandidate, directory: Path) -> Artifact:
        attempted.append(source.url)
        return Artifact(source=source, text=DEEP_READING_FIXTURE_TEXT)

    monkeypatch.setattr(daily, "ingest_source", ingest)
    run = daily.run_daily(
        tmp_path, config, "memory", [VersionsConnector(1, 2)],
        read_versions=read_paper_versions(ledger), listed_versions=frozenset(listed),
        deep_reader=SequenceProvider([_deep_reading_json()]), deep_limit=1,
        verifier=supporting_verifier(),
    )
    assert attempted == [v2["url"]]
    history = {s["metadata"]["source_history"]["version"]: s["metadata"]["source_history"]
               for s in read_jsonl(run / "sources.jsonl")}
    assert history["v1"]["status"] == history["v2"]["status"] == "seen"
    assert history["v1"]["deep_read_succeeded"]
    assert not history["v2"].get("deep_read_succeeded")


def test_preview_listing_is_version_specific_and_does_not_create_success(tmp_path: Path) -> None:
    config = parse_config({"topics": [{"id": "memory", "queries": ["agent memory"]}]})
    old = tmp_path / "runs" / "partial"
    old.mkdir(parents=True)
    sources = [
        {"title": "Old", "url": "https://arxiv.org/abs/2604.01707", "version": "v1"},
        {"title": "Web", "url": "https://example.org/post?id=1", "source_type": "web"},
    ]
    (old / "local_review_preview.json").write_text(json.dumps({
        "topic_id": "memory", "metadata": {"partial": True},
        "sections": [{"metadata": {"kind": "new_updated_sources", "sources": sources}}],
    }))
    listed = set()
    ledger = build_paper_ledger(
        tmp_path, "memory", [LedgerReport("old", "2026-10-10", old)], listed_versions=listed,
    )
    assert not read_paper_versions(ledger)
    assert len(ledger["papers"]) == 1
    run = daily.run_daily(
        tmp_path, config, "memory", [VersionsConnector(1, 2)], listed_versions=frozenset(listed),
    )
    rows = read_jsonl(run / "sources.jsonl")
    assert {s["canonical_id"]: s["metadata"]["source_history"]["status"] for s in rows} == {
        "2604.01707v1": "seen", "2604.01707v2": "version_update",
    }
    assert read_json(run / "summary.json")["public_reportable_source_count"] == 1


@pytest.mark.parametrize("listed", [False, True])
def test_latest_revision_precedes_score_without_implying_a_read(
    tmp_path: Path, listed: bool,
) -> None:
    from research_radar.storage.paper_ledger import paper_identity

    config = parse_config({"topics": [{"id": "memory", "queries": ["agent memory"]}]})
    latest = "https://arxiv.org/abs/2604.01707v10"
    run = daily.run_daily(
        tmp_path, config, "memory", [VersionsConnector(2, 10)],
        listed_versions=frozenset({paper_identity(latest)}) if listed else frozenset(),
    )
    rows = read_jsonl(run / "sources.jsonl")
    assert len(rows) == 2
    assert not any(s["metadata"]["source_history"].get("deep_read_succeeded") for s in rows)
    ranking = read_json(run / "source_selection.json")["ranked_sources"]
    assert [s["url"] for s in ranking if s["deep_selection_eligible"]] == [latest]
    assert read_json(run / "summary.json")["public_reportable_source_count"] == int(not listed)
    if not listed:
        assert latest in (run / "daily.md").read_text()


def test_changed_web_link_is_only_a_display_duplicate(tmp_path: Path) -> None:
    config = parse_config({"topics": [{"id": "memory", "queries": ["agent memory"]}]})
    old = tmp_path / "runs" / "old"
    old.mkdir(parents=True)
    (old / "article_draft.json").write_text(json.dumps({
        "topic_id": "memory", "sections": [{"metadata": {"kind": "references", "sources": [
            {"title": "Agent memory benchmark paper", "url": "https://example.org/old"},
        ]}}],
    }))
    titles: set[str] = set()
    build_paper_ledger(tmp_path, "memory", [LedgerReport("old", "2026-10-10", old)],
                       listed_titles=titles)

    class Links(VersionsConnector):
        def discover(self, context: DiscoveryContext) -> list[SourceCandidate]:
            paper, = super().discover(context)
            web = replace(paper, title=paper.title.upper(), source_type=SourceType.WEB,
                          url="https://example.org/new", canonical_id=None)
            return [paper, web, replace(web, title="Agent memory benchmark paper review",
                                        url="https://example.org/review")]

    run = daily.run_daily(tmp_path, config, "memory", [Links(1)], listed_titles=frozenset(titles))
    assert len(read_jsonl(run / "sources.jsonl")) == 3
    report = (run / "daily.md").read_text()
    assert "https://example.org/new" not in report
    assert "https://example.org/review" in report
    assert "https://arxiv.org/abs/2604.01707v1" in report


def test_daily_ranks_on_topic_title_not_scattered_abstract_words(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = parse_config({"topics": [{
        "id": "semantic", "queries": ["LLM semantic query processing"],
    }]})
    paper = SourceCandidate(
        title="Run-to-Run Variance in Semantic Query Processing",
        url="https://www.semanticscholar.org/paper/1",
        source_type=SourceType.PAPER, source_name="semantic_scholar",
    )
    noise = replace(paper, title="Operator Manuals for Machines",
                    summary="LLM assistance for processing a query",
                    url="https://www.semanticscholar.org/paper/2")

    class Connector:
        name = "fake"

        def discover(self, context: DiscoveryContext) -> list[SourceCandidate]:
            return [noise, paper]

    monkeypatch.setattr(
        daily, "ingest_source", lambda source, _: Artifact(source, DEEP_READING_FIXTURE_TEXT),
    )
    run = daily.run_daily(
        tmp_path, config, "semantic", [Connector()], deep_limit=1,
        deep_reader=SequenceProvider([_deep_reading_json()]), verifier=supporting_verifier(),
    )
    chosen, rejected = read_json(run / "source_selection.json")["ranked_sources"]
    assert chosen["relevance_score"] == rejected["relevance_score"] < 0.6
    assert chosen["url"] == paper.url and chosen["selected_for_deep_reading"]
    assert rejected["url"] == noise.url and not rejected["deep_selection_eligible"]
    assert not rejected["attempted_for_deep_reading"]


def test_only_visible_sources_get_a_gist_in_the_report_language(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = parse_config({"topics": [{
        "id": "semantic", "queries": ["LLM semantic query processing"],
        "display_name": "Semantic Query Processing",
    }]})
    paper = SourceCandidate(
        "An Efficient Semantic Filter", "https://arxiv.org/abs/2601.00001",
        SourceType.PAPER, "arxiv", summary="LLM filters for semantic query processing.",
    )
    noise = replace(paper, title="Machine Manuals", url="https://arxiv.org/abs/2601.00002",
                    summary="LLM assistance for processing a query")
    connector = FakeConnector()
    monkeypatch.setattr(connector, "discover", lambda context: [noise, paper])
    ingest = Mock(side_effect=IngestionError("Offline fixture"))
    monkeypatch.setattr(daily, "ingest_source", ingest)
    gist = SequenceProvider([json.dumps({"gists": [{"index": 1, "gist": "语义过滤研究。"}]})])
    run = daily.run_daily(
        tmp_path, config, "semantic", [connector], deep_limit=1, language="zh",
        deep_reader=SequenceProvider([]), gist_provider=gist,
        localizer=SequenceProvider([]), localization_model="unused",
    )
    ingest.assert_called_once()
    assert ingest.call_args.args[0].url == paper.url
    prompt = gist.messages[0][-1].content
    assert paper.title in prompt and noise.title not in prompt
    assert len(read_jsonl(run / "sources.jsonl")) == 2
    draft = read_json(run / "article_draft.json")
    sources = next(s["metadata"]["sources"] for s in draft["sections"]
                   if s["metadata"]["kind"] == "new_updated_sources")
    assert [(s["url"], s["gist"]) for s in sources] == [(paper.url, "语义过滤研究。")]


def _pdf_fixture(source: SourceCandidate, directory: Path, data: bytes) -> Artifact:
    directory.mkdir(exist_ok=True)
    path = directory / pdf_filename(source.canonical_id or source.title)
    path.write_bytes(data)
    return Artifact(source, _complete_paper_fixture_text(), str(path), "application/pdf")


@pytest.mark.parametrize("known_pdf", [False, True])
def test_web_pdf_fills_only_an_open_reading_slot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, known_pdf: bool,
) -> None:
    class Links(VersionsConnector):
        def discover(self, context: DiscoveryContext) -> list[SourceCandidate]:
            paper, = super().discover(context)
            link = replace(paper, title="Agent memory retrieval", source_type=SourceType.WEB,
                           url="https://example.org/download", canonical_id=None)
            return [link, paper]

    config = parse_config({"topics": [{"id": "memory", "queries": ["agent memory"]}]})
    connector = Links(1)
    old = b"%PDF-old"
    monkeypatch.setattr(daily, "ingest_source", lambda s, d: _pdf_fixture(s, d, old))
    download = Mock(return_value=b"%PDF-new")
    monkeypatch.setattr(pdf, "download_public", download)
    monkeypatch.setattr(pdf, "extract_pdf", lambda s, p: Artifact(
        s, _complete_paper_fixture_text(), str(p), "application/pdf",
    ))
    # Listing a web result is not a read. A successful PDF reading at that URL is.
    daily.run_daily(tmp_path, config, "memory", [connector])
    download.assert_not_called()
    reader = SequenceProvider([_deep_reading_json()])
    digests = frozenset({hashlib.sha256(old).hexdigest()} if known_pdf else set())
    run = daily.run_daily(
        tmp_path, config, "memory", [connector], deep_reader=reader, deep_limit=1,
        read_pdf_digests=digests, verifier=supporting_verifier(),
    )
    assert len(reader.messages) == 1
    chosen, = read_json(run / "source_selection.json")["selected_sources"]
    if known_pdf:
        assert chosen["url"] == "https://example.org/download"
        progress = read_jsonl(run / "run_progress.jsonl")
        assert any(e["stage"] == "paper_text_quality" and e["status"] == "passed"
                   and e["source_title"] == chosen["title"] for e in progress)
        assert all(s["source_type"] == "paper" for s in read_jsonl(run / "sources.jsonl"))
        daily.run_daily(
            tmp_path, config, "memory", [connector], deep_reader=reader, deep_limit=1,
            read_pdf_digests=digests, verifier=supporting_verifier(),
        )
        download.assert_called_once_with("https://example.org/download")
        assert len(reader.messages) == 1
    else:
        download.assert_not_called()
        assert chosen["url"].endswith("2604.01707v1")


def test_web_checks_require_full_paper_and_skip_read_content(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Links(FakeConnector):
        def discover(self, context: DiscoveryContext) -> list[SourceCandidate]:
            paper, = super().discover(context)
            return [
                replace(paper, title=f"Agent memory {name}", source_type=SourceType.WEB,
                        url=f"https://example.org/{name}")
                for name in ("post.pdf", "short", "mirror", "unavailable", "survey")
            ]

    config = parse_config({"topics": [{"id": "memory", "queries": ["agent memory"]}]})
    responses = {"post.pdf": b"<html>post</html>", "short": b"%PDF-short", "mirror": b"%PDF-old"}

    def fetch(url: str) -> bytes:
        if url.endswith("/unavailable"):
            raise IngestionError("Offline fixture")
        return responses[url.rsplit("/", 1)[1]]

    download = Mock(side_effect=fetch)
    monkeypatch.setattr(pdf, "download_public", download)
    monkeypatch.setattr(pdf, "extract_pdf", lambda s, p: Artifact(
        s, "Abstract" if s.url.endswith("short") else _complete_paper_fixture_text(),
        str(p), "application/pdf",
    ))
    reader = SequenceProvider([])
    run = daily.run_daily(
        tmp_path, config, "memory", [Links()], deep_reader=reader, deep_limit=1,
        read_pdf_digests=frozenset({hashlib.sha256(b"%PDF-old").hexdigest()}),
    )
    assert not reader.messages and download.call_count == 4
    probes = [e for e in read_jsonl(run / "run_progress.jsonl") if e["stage"] == "ingestion"]
    assert any(e["status"] == "failed" for e in probes)
    assert not any(e.get("source_title") for e in probes)
    assert all(s["source_type"] == "web" for s in read_jsonl(run / "sources.jsonl"))
    selection = read_json(run / "source_selection.json")
    assert not any(s["deep_selection_eligible"] for s in selection["ranked_sources"])
    assert not any(s["attempted_for_deep_reading"] for s in selection["ranked_sources"])
    assert not selection["selected_sources"]


@pytest.mark.parametrize(("url", "identifier"), [
    ("https://arxiv.org/abs/2604.01707", "2604.01707"),
    ("https://www.semanticscholar.org/paper/example", "ArXiv:2604.01707"),
    ("https://doi.org/10.48550/arXiv.2604.01707", "DOI:10.48550/arXiv.2604.01707"),
    ("https://openreview.net/forum?id=Ab123", "OpenReview:Ab123"),
])
def test_daily_read_retains_pdf_identity_across_links(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, url: str, identifier: str,
) -> None:
    class Connector(FakeConnector):
        def discover(self, context: DiscoveryContext) -> list[SourceCandidate]:
            return [replace(super().discover(context)[0], url=url, canonical_id=identifier)]

    config = parse_config({"topics": [{"id": "memory", "queries": ["agent memory"]}]})
    content = b"%PDF-same-paper"
    monkeypatch.setattr(daily, "ingest_source", lambda s, d: _pdf_fixture(s, d, content))
    run = daily.run_daily(
        tmp_path, config, "memory", [Connector()], deep_limit=1,
        deep_reader=SequenceProvider([_deep_reading_json()]), verifier=supporting_verifier(),
        figure_extractor=lambda *_: [],
    )
    # Reopen just the report, without the original artifact directory.
    saved = tmp_path / "saved"
    saved.mkdir()
    (saved / "article_draft.json").write_bytes((run / "article_draft.json").read_bytes())
    digests: set[str] = set()
    ledger = build_paper_ledger(
        tmp_path, "memory", [LedgerReport("old", "2026-10-10", saved)], pdf_digests=digests,
    )
    assert read_paper_versions(ledger)
    assert digests == {hashlib.sha256(content).hexdigest()}
    if identifier.startswith("ArXiv:"):
        # A report-only copy still identifies its mirror without downloading either PDF.
        other = tmp_path / "other"
        other.mkdir()
        (other / "article_draft.json").write_text(json.dumps({
            "topic_id": "memory", "sections": [{"metadata": {
                "kind": "references", "sources": [{"title": "Alternate title",
                    "url": "https://arxiv.org/abs/2604.01707v2"}],
            }}],
        }))
        merged = build_paper_ledger(tmp_path, "memory", [
            LedgerReport("old", "2026-10-10", saved), LedgerReport("new", "2026-10-11", other),
        ])
        assert len({p.get("group_id", p["paper_id"]) for p in merged["papers"]}) == 1
        assert read_paper_versions(merged) == read_paper_versions(ledger)


@pytest.mark.parametrize("origin", ["import", "daily", "paper"])
def test_public_pdf_skips_identical_bytes_but_not_changed_revision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, origin: str,
) -> None:
    config = parse_config({"topics": [{"id": "memory", "queries": ["agent memory"]}]})
    old = tmp_path / "runs" / "partial"
    files = old / "artifacts"
    files.mkdir(parents=True)
    content = b"%PDF-original"
    changed = b"%PDF-revised"
    url = "https://arxiv.org/abs/2604.01707"
    if origin == "import":
        url = f"urn:sha256:{hashlib.sha256(content).hexdigest()}"
    else:
        (files / ("paper.pdf" if origin == "paper" else "2604.01707.pdf")).write_bytes(content)
    # A second PDF downloaded in that run never made it into a public reading.
    (files / "2604.01707v2.pdf").write_bytes(changed)
    (old / "local_review_preview.json").write_text(json.dumps({
        "topic_id": "memory", "metadata": {"partial": True, "draft_type": origin},
        "sections": [{"metadata": {"kind": "deep_reads", "deep_reads": [
            {"source": {"title": "Earlier title", "url": url}, "claims": [{"text": "Result"}]},
            {"source": {"title": "Failed", "url": "https://arxiv.org/abs/2604.01707v2"},
             "pdf_sha256": hashlib.sha256(changed).hexdigest(),
             "claims": []},
        ]}}],
    }))
    digests: set[str] = set()
    ledger = build_paper_ledger(
        tmp_path, "memory", [LedgerReport("old", "2026-10-10", old)], pdf_digests=digests,
    )

    assert digests == {hashlib.sha256(content).hexdigest()}

    def ingest(source: SourceCandidate, directory: Path) -> Artifact:
        return _pdf_fixture(source, directory, content if source.url.endswith("v1") else changed)

    monkeypatch.setattr(daily, "ingest_source", ingest)
    run = daily.run_daily(
        tmp_path, config, "memory", [VersionsConnector(1, 2)],
        read_versions=read_paper_versions(ledger), read_pdf_digests=frozenset(digests),
        deep_reader=SequenceProvider([_deep_reading_json()]), deep_limit=1,
        verifier=supporting_verifier(), figure_extractor=lambda *_: [],
    )
    progress = read_jsonl(run / "run_progress.jsonl")
    assert [e["source_url"] for e in progress if e["stage"] == "reader"
            and e["status"] == "succeeded"] == ["https://arxiv.org/abs/2604.01707v2"]


def test_only_known_pdf_is_no_new_content_not_a_new_success(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    content = b"%PDF-original"
    monkeypatch.setattr(daily, "ingest_source", lambda s, d: _pdf_fixture(s, d, content))
    config = parse_config({"topics": [{"id": "memory", "queries": ["agent memory"]}]})
    run = daily.run_daily(
        tmp_path, config, "memory", [VersionsConnector(1, 2)],
        read_pdf_digests=frozenset({hashlib.sha256(content).hexdigest()}),
        deep_reader=SequenceProvider([]), deep_limit=1,
        gist_provider=SequenceProvider([]), language="zh",
        localizer=SequenceProvider([]), localization_model="unused",
    )
    outcome = read_json(run / "manifest.json")["metadata"]["research_outcome"]
    assert outcome["status"] == "no_new_content"
    ranked = read_json(run / "source_selection.json")["ranked_sources"]
    assert ranked[0]["deep_reading_status"] == "deduped_duplicate"
    assert read_json(run / "summary.json")["public_reportable_source_count"] == 0
    assert not read_jsonl(tmp_path / "data/source_history/memory.jsonl")


@pytest.mark.parametrize("fail_first", [False, True])
def test_same_pdf_at_another_source_retries_only_after_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fail_first: bool,
) -> None:
    class Mirrors(VersionsConnector):
        def discover(self, context: DiscoveryContext) -> list[SourceCandidate]:
            first = super().discover(context)[0]
            return [first, replace(first, url="https://example.org/mirror.pdf",
                                   title="Agent memory evaluation", canonical_id="mirror",
                                   score=0.5)]

    config = parse_config({"topics": [{"id": "memory", "queries": ["agent memory"]}]})
    monkeypatch.setattr(daily, "ingest_source", lambda s, d: _pdf_fixture(s, d, b"%PDF-same"))
    reader = Mock(wraps=daily.run_artifact_deep_reading)
    if fail_first:
        reader.side_effect = [AnalysisError("Reading failed"), DEFAULT]
    monkeypatch.setattr(daily, "run_artifact_deep_reading", reader)
    run = daily.run_daily(
        tmp_path, config, "memory", [Mirrors(1)], deep_limit=2,
        deep_reader=SequenceProvider([_deep_reading_json()]),
        verifier=supporting_verifier(), figure_extractor=lambda *_: [],
    )
    assert reader.call_count == (2 if fail_first else 1)
    selected = read_json(run / "source_selection.json")["selected_sources"]
    assert [s["url"] for s in selected] == [
        "https://example.org/mirror.pdf" if fail_first else "https://arxiv.org/abs/2604.01707v1"
    ]
    if not fail_first:
        assert "https://example.org/mirror.pdf" not in (run / "daily.md").read_text()


@pytest.mark.parametrize("listed", [False, True])
def test_daily_reads_distinct_same_title_papers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, listed: bool,
) -> None:
    class SameTitle(VersionsConnector):
        def discover(self, context: DiscoveryContext) -> list[SourceCandidate]:
            first = super().discover(context)[0]
            return [first, replace(
                first, url="https://arxiv.org/abs/2604.01708v1", canonical_id="2604.01708v1",
            )]

    config = parse_config({"topics": [{"id": "memory", "queries": ["agent memory"]}]})
    if listed:
        daily.run_daily(tmp_path, config, "memory", [VersionsConnector(1)])
    monkeypatch.setattr(
        daily, "ingest_source", lambda source, _: Artifact(source, DEEP_READING_FIXTURE_TEXT),
    )
    limit = 1 if listed else 2
    run = daily.run_daily(
        tmp_path, config, "memory", [SameTitle(1)],
        deep_reader=SequenceProvider([_deep_reading_json()] * limit), deep_limit=limit,
    )
    selected = read_json(run / "source_selection.json")["selected_sources"]
    assert len(selected) == limit
    if listed:
        assert selected[0]["url"] == "https://arxiv.org/abs/2604.01708v1"
        sections = read_json(run / "article_draft.json")["sections"]
        seen = next(s["metadata"] for s in sections if s["metadata"]["kind"] == "seen_before")
        assert [s["url"] for s in seen["sources"]] == ["https://arxiv.org/abs/2604.01707v1"]


@pytest.mark.parametrize("case", ["both", "retry", "listed", "failed_first"])
def test_daily_keeps_mirror_identity_through_reporting_and_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    doi = "https://doi.org/10.1234/example"
    mirror = "https://arxiv.org/abs/2604.01707"
    other = "https://arxiv.org/abs/2604.01708"
    urls = [other, doi, mirror] if case == "failed_first" else [doi, mirror, other]
    limit = 1 if case == "failed_first" else 2
    retry = case in {"retry", "failed_first"}

    class SameTitle(VersionsConnector):
        def discover(self, context: DiscoveryContext) -> list[SourceCandidate]:
            first = super().discover(context)[0]
            return [
                replace(first, url=url, canonical_id="", score=3.0 - i * 0.5)
                for i, url in enumerate(urls)
            ]

    attempted = []

    def ingest(source: SourceCandidate, directory: Path) -> Artifact:
        attempted.append(source.url)
        if source.url == other and retry and attempted.count(other) == 1:
            raise IngestionError("Fixture unavailable")
        return Artifact(source, DEEP_READING_FIXTURE_TEXT)

    monkeypatch.setattr(daily, "ingest_source", ingest)
    config = parse_config({"topics": [{"id": "memory", "queries": ["agent memory"]}]})

    def run() -> None:
        daily.run_daily(
            tmp_path, config, "memory", [SameTitle(1)], deep_limit=limit,
            deep_reader=SequenceProvider([_deep_reading_json()] * 2),
            verifier=supporting_verifier(count=7 if retry else 14),
        )

    if case == "listed":
        daily.run_daily(tmp_path, config, "memory", [SameTitle(1)])
    else:
        run()
        assert attempted == ([other, doi] if case == "failed_first" else [doi, other])
    history = tmp_path / "data/source_history/memory.jsonl"
    rows = read_jsonl(history)
    if case == "failed_first":
        failed = next(row for row in rows if row["url"] == other)
        assert failed["outcome"]["deep_reading_status"] == "ingestion_failed"
        assert failed["outcome"]["daily_included"] is False
        run()
        assert attempted == [other, doi, other]
        retried = next(row for row in read_jsonl(history)[len(rows):] if row["url"] == other)
        assert retried["outcome"]["deep_reading_status"] == "succeeded"
        assert retried["outcome"]["publishable_claim_count"] > 0
        run()
        assert attempted == [other, doi, other, mirror]
        return
    assert [row["url"] for row in rows] == [doi, other]
    if case == "both":
        for row in rows:
            assert row["outcome"]["deep_reading_status"] == "succeeded"
            assert row["outcome"]["publishable_claim_count"] > 0
    if case == "retry":
        run()
        assert attempted == [doi, other, other]
    if case == "listed":
        run()
        assert attempted == [doi, other]


def test_seen_retry_candidate_does_not_hide_new_version(tmp_path: Path) -> None:
    config = parse_config({"topics": [{
        "id": "memory", "queries": ["agent memory"], "source_intent": "research_brief",
    }]})

    daily.run_daily(tmp_path, config, "memory", [VersionsConnector(1)])
    run = daily.run_daily(tmp_path, config, "memory", [VersionsConnector(1, 2)])
    assert read_json(run / "summary.json")["public_reportable_source_count"] == 1
    assert "https://arxiv.org/abs/2604.01707v2" in (run / "daily.md").read_text()


def test_listed_source_can_be_read_then_is_suppressed(monkeypatch, tmp_path: Path) -> None:
    config = parse_config({"topics": [{"id": "memory", "queries": ["agent memory"]}]})
    daily.run_daily(tmp_path, config, "memory", [FakeConnector()])
    reader = SequenceProvider([_deep_reading_json()])
    verifier = supporting_verifier()
    monkeypatch.setattr(
        daily,
        "ingest_source",
        lambda source, _: Artifact(
            source=source,
            text=DEEP_READING_FIXTURE_TEXT,
        ),
    )
    run = daily.run_daily(
        tmp_path,
        config,
        "memory",
        [FakeConnector()],
        deep_reader=reader,
        deep_limit=1,
        verifier=verifier,
    )
    draft = read_json(run / "article_draft.json")
    assert len(reader.messages) == 1
    assert draft["metadata"]["deep_read_count"] == 1
    assert draft["metadata"]["research_outcome"]["status"] == "ready"
    seen = next(
        section for section in draft["sections"] if section["metadata"]["kind"] == "seen_before"
    )
    assert not seen["metadata"]["sources"]
    assert (
        read_json(run / "summary.json")["research_outcome"] == draft["metadata"]["research_outcome"]
    )
    again = daily.run_daily(
        tmp_path,
        config,
        "memory",
        [FakeConnector()],
        deep_reader=reader,
        deep_limit=1,
        verifier=verifier,
    )
    assert len(reader.messages) == 1
    assert read_json(again / "summary.json")["research_outcome"]["status"] == "no_new_content"
    assert len(verifier.messages) == 1


def test_full_text_failure_is_retained_and_can_retry(monkeypatch, tmp_path: Path) -> None:
    config = parse_config({"topics": [{"id": "memory", "queries": ["agent memory"]}]})
    reader = SequenceProvider([_deep_reading_json()])
    verifier = supporting_verifier()

    def fail(source, directory):
        raise IngestionError("Fixture source unavailable")

    monkeypatch.setattr(daily, "ingest_source", fail)
    failed = daily.run_daily(
        tmp_path,
        config,
        "memory",
        [FakeConnector()],
        deep_reader=reader,
        deep_limit=1,
        verifier=verifier,
    )
    outcome = read_json(failed / "summary.json")["research_outcome"]
    assert outcome == {"status": "incomplete", "reasons": ["full_text_unavailable"]}
    assert not verifier.messages
    assert "verification" not in read_json(failed / "article_draft.json")["lede"].lower()
    monkeypatch.setattr(
        daily,
        "ingest_source",
        lambda source, _: Artifact(
            source=source,
            text=DEEP_READING_FIXTURE_TEXT,
        ),
    )
    retried = daily.run_daily(
        tmp_path, config, "memory", [FakeConnector()], deep_reader=reader, deep_limit=1,
        verifier=verifier,
    )
    assert read_json(retried / "summary.json")["research_outcome"]["status"] == "ready"


def test_discovery_failure_does_not_claim_verification_rejected(tmp_path: Path) -> None:
    class FailedConnector:
        name = "arxiv"

        def discover(self, context):
            raise DiscoveryError("Fixture discovery unavailable")

    config = parse_config({"topics": [{"id": "memory", "queries": ["agent memory"]}]})
    verifier = SequenceProvider([])
    run = daily.run_daily(
        tmp_path,
        config,
        "memory",
        [FailedConnector()],
        deep_reader=SequenceProvider([]),
        deep_limit=1,
        verifier=verifier,
    )
    draft = read_json(run / "article_draft.json")
    assert not verifier.messages
    assert draft["metadata"]["research_outcome"]["status"] == "incomplete"
    assert "discovery_failed" in draft["metadata"]["research_outcome"]["reasons"]
    assert "verification" not in draft["lede"].lower()


def test_actual_verifier_rejections_have_no_public_deep_entry(monkeypatch, tmp_path: Path) -> None:
    config = parse_config({"topics": [{"id": "memory", "queries": ["agent memory"]}]})
    verifier = SequenceProvider(
        [
            json.dumps(
                {
                    "decisions": [
                        {"index": index, "status": "unsupported", "reason": "Fixture rejection."}
                        for index in range(1, 7)
                    ]
                }
            )
        ]
    )
    monkeypatch.setattr(
        daily,
        "ingest_source",
        lambda source, _: Artifact(
            source=source,
            text=DEEP_READING_FIXTURE_TEXT,
        ),
    )
    run = daily.run_daily(
        tmp_path,
        config,
        "memory",
        [FakeConnector()],
        deep_reader=SequenceProvider([_deep_reading_json()]),
        deep_limit=1,
        verifier=verifier,
    )
    draft = read_json(run / "article_draft.json")
    assert len(verifier.messages) == 1
    assert draft["metadata"]["deep_read_count"] == 0
    assert draft["metadata"]["research_outcome"] == {
        "status": "incomplete",
        "reasons": ["verification_no_public_claims"],
    }
    assert "verification ran" in draft["lede"]


def test_unanchored_evidence_does_not_invoke_or_blame_verifier(monkeypatch, tmp_path: Path) -> None:
    config = parse_config({"topics": [{"id": "memory", "queries": ["agent memory"]}]})
    payload = json.loads(_deep_reading_json())
    for section in payload["deep_readings"].values():
        if isinstance(section, dict) and "evidence" in section:
            section["evidence"] = [{"quote": "Absent quotation with no source support."}]
    verifier = SequenceProvider([])
    monkeypatch.setattr(
        daily,
        "ingest_source",
        lambda source, _: Artifact(source=source, text=DEEP_READING_FIXTURE_TEXT),
    )
    run = daily.run_daily(
        tmp_path, config, "memory", [FakeConnector()],
        deep_reader=SequenceProvider([json.dumps(payload)]), deep_limit=1, verifier=verifier,
    )
    draft = read_json(run / "article_draft.json")
    assert not verifier.messages
    assert draft["metadata"]["research_outcome"] == {
        "status": "incomplete", "reasons": ["reading_failed"],
    }
    assert draft["metadata"]["deep_read_count"] == 0
    assert "verification" not in draft["lede"].lower()


def test_new_paper_is_ranked_before_previously_listed_paper(monkeypatch, tmp_path: Path) -> None:
    config = parse_config({"topics": [{"id": "memory", "queries": ["agent memory"]}]})
    daily.run_daily(tmp_path, config, "memory", [FakeConnector()])

    class TwoPapers(FakeConnector):
        def discover(self, context):
            previous = super().discover(context)[0]
            return [
                previous,
                replace(previous, title="New memory paper", url="https://example.com/new"),
            ]

    ingested = []

    def ingest(source, directory):
        ingested.append(source.url)
        return Artifact(source=source, text=DEEP_READING_FIXTURE_TEXT)

    monkeypatch.setattr(daily, "ingest_source", ingest)
    daily.run_daily(
        tmp_path,
        config,
        "memory",
        [TwoPapers()],
        deep_reader=SequenceProvider([_deep_reading_json()]),
        deep_limit=1,
    )
    assert ingested == ["https://example.com/new"]
