"""Saved-report projection checks; no model, network or secret backend."""

import hashlib
import json
from pathlib import Path

import pytest

from research_radar.storage.paper_ledger import (
    LedgerReport,
    build_paper_ledger,
    paper_id_for_url,
    read_paper_versions,
)


def saved_report(
    root: Path,
    name: str,
    date: str,
    *,
    topic: str = "memory",
    version: str = "v1",
    deep: bool = False,
    url: str | None = None,
) -> LedgerReport:
    run = root / "runs" / name
    run.mkdir(parents=True)
    source = {
        "title": "Memory evidence",
        "url": url or f"https://arxiv.org/abs/2601.01234{version}",
        "version": version or None,
        "source_type": "paper",
    }
    entry = {
        "title": source["title"],
        "source": source,
        "claims": [
            {
                "text": "Existing public result",
                "evidence": [
                    {"source_url": source["url"], "quote": "Existing evidence", "location": "p. 2"}
                ],
            }
        ],
    }
    sections = (
        [{"metadata": {"kind": "deep_reads", "deep_reads": [entry]}}]
        if deep
        else [{"metadata": {"kind": "new_updated_sources", "sources": [source]}}]
    )
    draft = {
        "title": "Offline report",
        "topic_id": topic,
        "digest": "",
        "lede": "",
        "sections": sections,
        "claims": [],
        "created_at": date + "T09:00:00+00:00",
    }
    (run / "article_draft.json").write_text(json.dumps(draft), encoding="utf-8")
    (run / "wechat.html").write_text("<p>已有报告 / existing report</p>", encoding="utf-8")
    return LedgerReport(report_id=name, report_date=date, run_dir=run)


def test_two_dates_merge_identity_but_keep_version_and_report_provenance(tmp_path: Path) -> None:
    first = saved_report(tmp_path, "first", "2026-10-26", deep=True)
    second = saved_report(tmp_path, "second", "2026-10-27", version="v2")
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    ledger = build_paper_ledger(tmp_path, "memory", [second, first, first])
    assert ledger["topic_id"] == "memory"
    assert len(ledger["papers"]) == 1
    paper = ledger["papers"][0]
    assert len(paper["paper_id"]) == 64
    assert [(o["report_id"], o["version"], o["paper_index"]) for o in paper["occurrences"]] == [
        ("second", "v2", None),
        ("first", "v1", 0),
    ]
    assert paper["occurrences"][0]["source_url"].endswith("v2")
    assert ledger == build_paper_ledger(tmp_path, "memory", [first, second])
    assert all(path.read_bytes() == data for path, data in before.items())


def test_projection_matches_shared_swift_fixture_and_rebuilds_after_restart(tmp_path: Path) -> None:
    fixture = (
        Path(__file__).parents[1]
        / "apps/macos/ResearchRadar/Tests/Fixtures/Protocol/paper-ledger-result.json"
    )
    expected = json.loads(fixture.read_text())["paper_ledger"]
    first = saved_report(tmp_path, expected["report_ids"][0], "2026-10-26", deep=True)
    second = saved_report(tmp_path, expected["report_ids"][1], "2026-10-27", version="v2")
    assert build_paper_ledger(tmp_path, "memory", [first, second]) == expected
    assert build_paper_ledger(tmp_path, "memory", [second, first]) == expected


def test_duplicate_occurrences_prefer_public_reading_without_losing_source(tmp_path: Path) -> None:
    report = saved_report(tmp_path, "first", "2026-10-26", deep=True)
    path = report.run_dir / "article_draft.json"
    draft = json.loads(path.read_text())
    source = draft["sections"][0]["metadata"]["deep_reads"][0]["source"]
    mirror = {**source, "url": "https://arxiv.org/pdf/2601.01234v1"}
    draft["sections"].append({"metadata": {"kind": "references", "sources": [mirror]}})
    path.write_text(json.dumps(draft))
    occurrences = build_paper_ledger(tmp_path, "memory", [report])["papers"][0]["occurrences"]
    assert len(occurrences) == 1 and occurrences[0]["paper_index"] == 0
    assert occurrences[0]["source_url"] == "https://arxiv.org/abs/2601.01234v1"


@pytest.mark.parametrize(
    "url", ["file:///private/offline", "https://user:pass@example.org/paper", "javascript:alert(1)"]
)
def test_unsafe_links_are_not_exposed(tmp_path: Path, url: str) -> None:
    report = saved_report(tmp_path, "first", "2026-10-26")
    path = report.run_dir / "article_draft.json"
    value = json.loads(path.read_text())
    value["sections"][0]["metadata"]["sources"][0]["url"] = url
    path.write_text(json.dumps(value))
    assert not build_paper_ledger(tmp_path, "memory", [report])["papers"]


def test_mirror_identity_does_not_depend_on_title_or_report_order(tmp_path: Path) -> None:
    first = saved_report(tmp_path, "first", "2026-10-26")
    second = saved_report(tmp_path, "second", "2026-10-27")
    path = second.run_dir / "article_draft.json"
    value = json.loads(path.read_text())
    source = value["sections"][0]["metadata"]["sources"][0]
    source.update(title="An alternative display title", url="https://arxiv.org/pdf/2601.01234v1")
    path.write_text(json.dumps(value))
    ledger = build_paper_ledger(tmp_path, "memory", [first, second])
    assert len(ledger["papers"]) == 1
    assert (
        ledger["papers"][0]["paper_id"]
        == build_paper_ledger(tmp_path, "memory", [first])["papers"][0]["paper_id"]
    )
    source.update(url="https://arxiv.org/abs/2601.99999v1", title="Memory evidence")
    path.write_text(json.dumps(value))
    assert len(build_paper_ledger(tmp_path, "memory", [first, second])["papers"]) == 2


def test_unknown_version_and_non_paper_sources_are_not_guessed(tmp_path: Path) -> None:
    report = saved_report(tmp_path, "legacy", "2026-10-26", version="")
    path = report.run_dir / "article_draft.json"
    draft = json.loads(path.read_text())
    draft["sections"][0]["metadata"]["sources"].append(
        {
            "title": "Implementation",
            "url": "https://github.com/example/project",
            "source_type": "repository",
        }
    )
    path.write_text(json.dumps(draft))
    ledger = build_paper_ledger(tmp_path, "memory", [report])
    assert len(ledger["papers"]) == 1
    assert ledger["papers"][0]["occurrences"][0]["version"] is None


def test_query_identified_papers_are_distinct_and_references_are_included(tmp_path: Path) -> None:
    report = saved_report(tmp_path, "first", "2026-10-26")
    path = report.run_dir / "article_draft.json"
    value = json.loads(path.read_text())
    urls = [
        "https://openreview.net/forum?id=A",
        "https://openreview.net/forum?id=B",
        "https://example.org/paper?id=A&id=B",
        "https://example.org/paper?id=B&id=A",
        "https://example.org/paper?id=A+B",
        "https://example.org/paper?id=A%20B",
    ]
    value["sections"] = [
        {
            "metadata": {
                "kind": "references",
                "sources": [
                    {"title": "Query-identified paper", "url": url, "source_type": "paper"}
                    for url in urls
                ],
            }
        }
    ]
    path.write_text(json.dumps(value))
    ledger = build_paper_ledger(tmp_path, "memory", [report])
    assert len(ledger["papers"]) == 6
    assert all(paper["occurrences"][0]["paper_index"] is None for paper in ledger["papers"])


def test_seen_occurrences_reuse_recorded_paper_type_across_reports(tmp_path: Path) -> None:
    first = saved_report(tmp_path, "first", "2026-10-26")
    second = saved_report(tmp_path, "second", "2026-10-27")
    for report, kind in [(first, "references"), (second, "seen_before")]:
        source = {"title": "ACL paper", "url": "https://aclanthology.org/2026.acl-long.1/"}
        if kind == "references":
            source["source_type"] = "paper"
        path = report.run_dir / "article_draft.json"
        value = json.loads(path.read_text())
        value["sections"] = [{"metadata": {"kind": kind, "sources": [source]}}]
        path.write_text(json.dumps(value))
    ledger = build_paper_ledger(tmp_path, "memory", [second, first])
    assert len(ledger["papers"]) == 1
    assert [item["report_date"] for item in ledger["papers"][0]["occurrences"]] == [
        "2026-10-27",
        "2026-10-26",
    ]


def test_unreadable_and_other_topic_reports_do_not_erase_valid_records(tmp_path: Path) -> None:
    valid = saved_report(tmp_path, "valid", "2026-10-26")
    other = saved_report(tmp_path, "other", "2026-10-27", topic="different", deep=True)
    missing = LedgerReport("missing", "2026-10-28", tmp_path / "runs/missing")
    ledger = build_paper_ledger(tmp_path, "memory", [valid, other, missing])
    assert len(ledger["papers"]) == 1
    assert ledger["unavailable_reports"] == ["missing", "other"]
    assert read_paper_versions(ledger) == frozenset()


@pytest.mark.parametrize("kind", ["outside", "symlink"])
def test_report_paths_cannot_escape_the_workspace(tmp_path: Path, kind: str) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    outside = saved_report(tmp_path / "outside", "private", "2026-10-26")
    reference = outside
    if kind == "symlink":
        link = workspace / "linked"
        link.symlink_to(outside.run_dir, target_is_directory=True)
        reference = LedgerReport("private", "2026-10-26", link)
    ledger = build_paper_ledger(workspace, "memory", [reference])
    assert ledger["papers"] == []
    assert ledger["unavailable_reports"] == ["private"]


def test_local_imports_group_only_identical_bytes_in_same_topic(tmp_path: Path) -> None:
    def imported(name: str, digest: str, topic: str = "memory") -> LedgerReport:
        return saved_report(tmp_path, name, "2026-10-26", version="", deep=True,
                            url="urn:sha256:" + digest, topic=topic)

    entries = [
        imported("one", "a" * 64), imported("renamed", "a" * 64),
        imported("changed", "b" * 64), imported("other", "a" * 64, "database"),
    ]
    ledger = build_paper_ledger(tmp_path, "memory", entries)
    assert ledger["unavailable_reports"] == ["other"]
    assert sorted(len(p["occurrences"]) for p in ledger["papers"]) == [1, 2]
    assert all(o["version"] is None for p in ledger["papers"] for o in p["occurrences"])


def test_mirror_listing_keeps_original_read_and_version(tmp_path: Path) -> None:
    old = saved_report(tmp_path, "old", "2026-10-26", deep=True)
    mirror = saved_report(tmp_path, "other", "2026-10-27", version="v2",
                          url="https://catalog.example/paper/42")
    record = {"url": "https://catalog.example/paper/42", "canonical_id": "DOI:10.1234/test",
              "metadata": {"external_ids": {"ArXiv": "2601.01234"}}}
    (mirror.run_dir / "sources.jsonl").write_text(json.dumps(record))
    ledger = build_paper_ledger(tmp_path, "memory", [mirror, old])
    original = paper_id_for_url("https://arxiv.org/abs/2601.01234")
    assert {p.get("group_id", p["paper_id"]) for p in ledger["papers"]} == {original}
    assert read_paper_versions(ledger) == {(original, "v1")}
    assert ledger["papers"][0]["occurrences"][0]["source_url"] == record["url"]
    assert ledger == build_paper_ledger(tmp_path, "memory", [old, mirror])


def test_downloaded_copy_of_import_does_not_promote_listings_to_reads(tmp_path: Path) -> None:
    content = b"%PDF-original"
    digest = hashlib.sha256(content).hexdigest()
    local = saved_report(tmp_path, "local", "2026-10-26", deep=True, version="",
                         url="urn:sha256:" + digest)
    listing = saved_report(tmp_path, "catalog", "2026-10-27")
    updated = saved_report(tmp_path, "new", "2026-10-28", version="v2", deep=True)
    for report, version, body in [(listing, "v1", content), (updated, "v2", b"%PDF-changed")]:
        artifacts = report.run_dir / "artifacts"
        artifacts.mkdir()
        (artifacts / f"2601.01234{version}.pdf").write_bytes(body)
    reports = [local, listing, updated]
    ledger = build_paper_ledger(tmp_path, "memory", reports)
    source = paper_id_for_url("https://arxiv.org/abs/2601.01234")
    local_id = paper_id_for_url("urn:sha256:" + digest)
    assert {p.get("group_id", p["paper_id"]) for p in ledger["papers"]} == {source}
    assert read_paper_versions(ledger) == {(local_id, None), (source, "v2")}
    raw = build_paper_ledger(tmp_path, "memory", reports, group_sources=False)
    assert read_paper_versions(raw) == read_paper_versions(ledger)
    assert all("group_id" not in p for p in raw["papers"])
    (listing.run_dir / "artifacts/2601.01234v1.pdf").write_bytes(b"%PDF-different")
    changed = build_paper_ledger(tmp_path, "memory", reports)
    assert all("group_id" not in p for p in changed["papers"])


def test_digest_cannot_bridge_two_distinct_arxiv_ids(tmp_path: Path) -> None:
    content = b"%PDF-shared"
    local = saved_report(tmp_path, "local", "2026-10-26", version="", deep=True,
                         url="urn:sha256:" + hashlib.sha256(content).hexdigest())
    reports = [local]
    for identifier in ("2601.01234v1", "2601.05678v1"):
        report = saved_report(tmp_path, identifier, "2026-10-27",
                              url="https://arxiv.org/abs/" + identifier)
        artifacts = report.run_dir / "artifacts"
        artifacts.mkdir()
        (artifacts / f"{identifier}.pdf").write_bytes(content)
        reports.append(report)
    ledger = build_paper_ledger(tmp_path, "memory", reports)
    assert len(ledger["papers"]) == 3
    assert all("group_id" not in p for p in ledger["papers"])


def test_same_title_or_ambiguous_catalogue_does_not_join_papers(tmp_path: Path) -> None:
    paper = saved_report(tmp_path, "first", "2026-10-26", deep=True)
    url = "https://catalog.example/publication"
    alias = saved_report(tmp_path, "later", "2026-10-27", url=url)
    record = alias.run_dir / "sources.jsonl"
    rows = [{"url": url, "canonical_id": "ArXiv:" + aid} for aid in ("2601.01234", "2601.05678")]
    for body in ["", "{", json.dumps({**rows[0], "url": url + "/other"}),
                 json.dumps({"url": url, "canonical_id": "https://[broken"}),
                 "\n".join(map(json.dumps, rows))]:
        record.write_text(body)
        ledger = build_paper_ledger(tmp_path, "memory", [paper, alias])
        assert len(ledger["papers"]) == 2
        assert all("group_id" not in p for p in ledger["papers"])


def test_invalid_catalogue_ids_are_not_evidence_of_identity(tmp_path: Path) -> None:
    reports = []
    for name in ("one", "two"):
        url = f"https://catalog.example/{name}"
        report = saved_report(tmp_path, name, "2026-10-27", url=url)
        (report.run_dir / "sources.jsonl").write_text(json.dumps({
            "url": url, "canonical_id": "arXiv:missing",
        }))
        reports.append(report)
    ledger = build_paper_ledger(tmp_path, "memory", reports)
    assert all("group_id" not in p for p in ledger["papers"])


def test_declared_preprint_groups_only_for_display(tmp_path: Path) -> None:
    preprint = saved_report(tmp_path, "preprint", "2026-10-26", version="v3", deep=True)
    url = "https://doi.org/10.1234/article"
    article = saved_report(tmp_path, "article", "2026-10-27", url=url, version="", deep=True)
    packet = {"source_url": url, "chunks": [
        {"role": "other", "text": "See an extended version of this manuscript [ 7]."},
        {"role": "related_work", "text": "Following a preprint [7] of this work, ..."},
        {"role": "references", "text": (
            "[6] Different paper. arXiv:2601.09999\n"
            "[7] A different title. https://doi.org/10.48550/arXiv.2601.01234\n"
            "arXiv:2601.01234v1\n[8] Other work. arXiv:2601.11111"
        )},
    ]}
    (article.run_dir / "paper_reading_inputs.jsonl").write_text(json.dumps(packet))
    reports = [article, preprint]
    raw = build_paper_ledger(tmp_path, "memory", reports, group_sources=False)
    ledger = build_paper_ledger(tmp_path, "memory", reports)
    assert len({p.get("group_id", p["paper_id"]) for p in ledger["papers"]}) == 1
    assert len(read_paper_versions(ledger)) == 2
    for paper in ledger["papers"]:
        paper.pop("group_id", None)
    assert ledger == raw


@pytest.mark.parametrize(("statement", "reference"), [
    ("See our technical report [7].", "[7] arXiv:2601.01234"),
    ("See our prior work [7].", "[7] arXiv:2601.01234"),
    ("This is not a preprint [7] of this work.", "[7] arXiv:2601.01234"),
    ("See a preprint [8] of this paper.", "[7] arXiv:2601.01234"),
    ("See a preprint [7] of this paper.", "[7] No link.\n[8]Other arXiv:2601.01234"),
    ("See a preprint [7] of this paper.", "[7] arXiv:2601.01234\n[7] Other"),
    ("See a preprint [7] of this paper.", "[7] arXiv:2601.01234 and arXiv:2601.11111"),
    ("See a preprint [7] of this paper.", "[7] arXiv:2601.01234extra"),
    ("See a preprint [7] of this paper.", "[7] https://[arxiv.org/abs/2601.01234"),
])
def test_unproven_versions_stay_separate(tmp_path: Path, statement: str, reference: str) -> None:
    preprint = saved_report(tmp_path, "preprint", "2026-10-26", deep=True)
    url = "https://example.org/record.pdf"
    article = saved_report(tmp_path, "article", "2026-10-27", url=url, deep=True)
    packet = {"source_url": url, "chunks": [
        {"role": "other", "text": statement},
        {"role": "references", "text": reference},
    ]}
    (article.run_dir / "paper_reading_inputs.jsonl").write_text(json.dumps(packet))
    ledger = build_paper_ledger(tmp_path, "memory", [preprint, article])
    assert len(ledger["papers"]) == 2
    assert all("group_id" not in p for p in ledger["papers"])


def test_publication_link_requires_matching_source_and_consistent_target(tmp_path: Path) -> None:
    preprint = saved_report(tmp_path, "preprint", "2026-10-26", deep=True)
    url = "https://doi.org/10.1234/article"
    article = saved_report(tmp_path, "article", "2026-10-27", url=url, deep=True)
    packet = article.run_dir / "paper_reading_inputs.jsonl"
    sources = article.run_dir / "sources.jsonl"

    def work_count() -> int:
        ledger = build_paper_ledger(tmp_path, "memory", [preprint, article])
        assert not ledger["unavailable_reports"]
        return len({p.get("group_id", p["paper_id"]) for p in ledger["papers"]})

    def statement(source: str, target: str) -> str:
        return json.dumps({"source_url": source, "chunks": [
            {"role": "other", "text": "See a preprint [7] of this paper."},
            {"role": "references", "text": f"[7] https://arxiv.org/abs/{target}"},
        ]})

    packet.write_text("{")
    assert work_count() == 2
    packet.write_text(statement(url + "-other", "2601.01234"))
    assert work_count() == 2
    packet.write_text(statement(url, "2601.01234"))
    assert work_count() == 1
    sources.write_text(json.dumps({
        "url": url, "metadata": {"external_ids": {"ArXiv": "2601.01234"}},
    }))
    packet.write_text("")
    assert work_count() == 1
    packet.write_text(statement(url, "2601.11111"))
    assert work_count() == 2


@pytest.mark.parametrize("proof", ["doi", "pdf"])
def test_two_public_mirrors_share_a_row_but_keep_both_targets(tmp_path: Path, proof: str) -> None:
    first = saved_report(tmp_path, "one", "2026-10-26", deep=True,
                         url="https://doi.org/10.1234/Example")
    other = saved_report(tmp_path, "two", "2026-10-27", deep=True,
                         url="https://catalog.example/record")
    for report in (first, other):
        path = report.run_dir / "article_draft.json"
        draft = json.loads(path.read_text())
        entry = draft["sections"][0]["metadata"]["deep_reads"][0]
        if proof == "doi":
            entry["source"]["family_key"] = "doi:10.1234/example"
        else:
            entry["pdf_sha256"] = "a" * 64
        path.write_text(json.dumps(draft))
    ledger = build_paper_ledger(tmp_path, "memory", [first, other])
    rows = ledger["papers"]
    assert len({p.get("group_id", p["paper_id"]) for p in rows}) == 1
    assert len(read_paper_versions(ledger)) == 2
    assert {(o["report_id"], o["paper_index"]) for p in rows for o in p["occurrences"]} == {
        ("one", 0), ("two", 0),
    }
