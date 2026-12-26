"""Offline regression for sources listed before their first successful deep read."""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from reader_fixtures import (
    DEEP_READING_FIXTURE_TEXT,
    FakeConnector,
    SequenceProvider,
    _deep_reading_json,
    supporting_verifier,
)

from research_radar.config import parse_config
from research_radar.discovery.base import DiscoveryContext
from research_radar.exceptions import DiscoveryError, IngestionError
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
    ledger = build_paper_ledger(tmp_path, "memory", [LedgerReport("old", "2026-10-10", old)])

    attempted = []

    def ingest(source: SourceCandidate, directory: Path) -> Artifact:
        attempted.append(source.url)
        return Artifact(source=source, text=DEEP_READING_FIXTURE_TEXT)

    monkeypatch.setattr(daily, "ingest_source", ingest)
    daily.run_daily(
        tmp_path, config, "memory", [VersionsConnector(1, 2)],
        read_versions=read_paper_versions(ledger),
        deep_reader=SequenceProvider([_deep_reading_json()]), deep_limit=1,
        verifier=supporting_verifier(),
    )
    assert attempted == [v2["url"]]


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
