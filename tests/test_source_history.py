import json
from pathlib import Path

import pytest

from research_radar.discovery.dedupe import dedupe_candidates
from research_radar.models import SourceCandidate, SourceType
from research_radar.storage.files import read_jsonl, write_jsonl
from research_radar.storage.paper_ledger import candidate_paper_identity, paper_identity
from research_radar.storage.source_history import (
    SourceFamilies,
    annotate_source_history,
    append_source_history_outcome_records,
    append_source_history_outcomes,
    is_deep_read_eligible,
    is_reportable_source,
    source_family_key,
    source_family_keys,
)


def test_jsonl_keeps_unicode_separators_but_rejects_truncated_records(tmp_path: Path) -> None:
    path = tmp_path / "history.jsonl"
    rows = [{"title": "a\u2028b\u2029c\u0085d"}, {"title": "next"}]
    write_jsonl(path, rows)
    assert read_jsonl(path) == rows
    with path.open("a", encoding="utf-8") as stream:
        stream.write('{"title":')
    with pytest.raises(json.JSONDecodeError):
        read_jsonl(path)


@pytest.mark.parametrize(("first_url", "other_url"), [
    ("https://arxiv.org/abs/2604.01707v1", "https://arxiv.org/abs/2604.01708v1"),
    ("https://doi.org/10.1234/a", "https://doi.org/10.1234/b"),
])
def test_same_title_does_not_share_deep_success(
    tmp_path: Path, first_url: str, other_url: str,
) -> None:
    first, other = _paper(first_url, ""), _paper(other_url, "")
    _append_deep_outcome(
        tmp_path, first, {"deep_reading_status": "succeeded", "publishable_claim_count": 1}
    )
    assert is_reportable_source(_annotated_deep_source(tmp_path, other))
    _append_deep_outcome(tmp_path, other, {})
    assert is_deep_read_eligible(_annotated_deep_source(tmp_path, other))
    assert not is_deep_read_eligible(_annotated_deep_source(tmp_path, first))


def test_title_only_mirror_does_not_inherit_a_read_after_renaming(tmp_path: Path) -> None:
    doi = _paper("https://doi.org/10.1234/example", "")
    arxiv = "https://arxiv.org/abs/2604.01707"
    mirror = _paper(arxiv, "")
    selected = _annotated_deep_source(tmp_path, doi)
    families = SourceFamilies()
    families.add(selected, source_family_keys(selected))
    assert families.match(source_family_keys(mirror)) == selected
    _append_deep_outcome(
        tmp_path, families.resolved(selected),
        {"deep_reading_status": "succeeded", "publishable_claim_count": 1},
    )

    assert not is_deep_read_eligible(_annotated_deep_source(tmp_path, mirror))
    for version in ("v1", "v2"):
        assert is_deep_read_eligible(_annotated_deep_source(tmp_path, _paper(arxiv + version, "")))

    corrected = _paper(arxiv, "", title="A different paper")
    candidate = _annotated_deep_source(tmp_path, corrected)
    assert is_reportable_source(candidate) and is_deep_read_eligible(candidate)
    original = _annotated_deep_source(tmp_path, doi)
    next_run = SourceFamilies()
    next_run.add(original, source_family_keys(original))
    assert next_run.match(source_family_keys(candidate)) is None
    _append_deep_outcome(tmp_path, candidate, {"deep_reading_status": "ingestion_failed"})
    assert is_deep_read_eligible(_annotated_deep_source(tmp_path, corrected))
    renamed = _paper(doi.url, "", title="Corrected title of the original")
    assert not is_deep_read_eligible(_annotated_deep_source(tmp_path, renamed))


def test_known_mirror_keeps_its_history_after_a_title_collision(tmp_path: Path) -> None:
    first = _paper("https://arxiv.org/abs/2604.01707v1", "")
    mirror = _paper("https://example.org/mirror", "CorpusId:abc")
    other = _paper("https://arxiv.org/abs/2604.01708v2", "")
    _append_deep_outcome(
        tmp_path, first, {"deep_reading_status": "succeeded", "publishable_claim_count": 1}
    )
    _append_deep_outcome(tmp_path, mirror, {})
    _append_deep_outcome(tmp_path, other, {})
    matched = _annotated_deep_source(tmp_path, mirror)
    assert matched.metadata["source_history"]["previous_version"] == "v1"
    assert not is_deep_read_eligible(matched)
    assert is_deep_read_eligible(_annotated_deep_source(tmp_path, other))


def test_legacy_title_collision_cannot_transfer_version_or_deep_success(tmp_path: Path) -> None:
    first = _paper("https://arxiv.org/abs/2604.01707v2", "")
    other = _paper("https://arxiv.org/abs/2604.01708v1", "")
    _append_deep_outcome(
        tmp_path, first, {"deep_reading_status": "succeeded", "publishable_claim_count": 1}
    )
    _append_deep_outcome(tmp_path, other, {})
    path = tmp_path / "data/source_history/agent-memory.jsonl"
    rows = read_jsonl(path)
    # Older writers appended the previous paper's aliases after the current ID.
    rows[1]["family_keys"].append(rows[0]["family_key"])
    write_jsonl(path, rows)
    assert not is_deep_read_eligible(_annotated_deep_source(tmp_path, first))
    assert is_deep_read_eligible(_annotated_deep_source(tmp_path, other))
    update = _paper("https://arxiv.org/abs/2604.01708v2", "")
    history = _annotated_deep_source(tmp_path, update).metadata["source_history"]
    assert history["status"] == "version_update"


def test_source_history_tracks_new_seen_and_version_update(tmp_path: Path) -> None:
    first = _paper("http://arxiv.org/abs/2604.01707v1", "2604.01707v1")
    annotated_first, first_report = annotate_source_history(
        tmp_path,
        "agent-memory",
        [first],
        run_id="run-1",
    )

    annotated_retry, retry_report = annotate_source_history(
        tmp_path,
        "agent-memory",
        [_paper("http://arxiv.org/abs/2604.01707v1", "2604.01707v1")],
        run_id="run-2",
    )

    append_source_history_outcomes(
        tmp_path,
        "agent-memory",
        [first],
        run_id="run-1",
        event="daily_outcome",
        outcome_by_url={first.url: {"daily_included": True}},
    )

    annotated_seen, seen_report = annotate_source_history(
        tmp_path,
        "agent-memory",
        [_paper("http://arxiv.org/abs/2604.01707v1", "2604.01707v1")],
        run_id="run-3",
    )

    annotated_update, update_report = annotate_source_history(
        tmp_path,
        "agent-memory",
        [_paper("http://arxiv.org/abs/2604.01707v2", "2604.01707v2")],
        run_id="run-4",
    )

    assert annotated_first[0].metadata["source_history"]["status"] == "new"
    assert annotated_retry[0].metadata["source_history"]["status"] == "new"
    assert annotated_seen[0].metadata["source_history"]["status"] == "seen"
    assert annotated_update[0].metadata["source_history"]["status"] == "version_update"
    assert not is_reportable_source(annotated_seen[0])
    assert is_reportable_source(annotated_update[0])
    assert seen_report["omitted_seen_sources"][0]["family_key"] == "arxiv:2604.01707"
    assert update_report["counts"]["version_update"] == 1
    history_rows = read_jsonl(tmp_path / "data" / "source_history" / "agent-memory.jsonl")
    assert [row["event"] for row in history_rows] == ["daily_outcome"]
    assert history_rows[0]["family_keys"][0] == "arxiv:2604.01707"
    assert first_report["appended_count"] == 0
    assert retry_report["appended_count"] == 0


def test_source_history_marks_semantic_scholar_mirror_seen_after_arxiv(
    tmp_path: Path,
) -> None:
    title = "SuperLocalMemory V3.3: Biologically Inspired Agent Memory Systems"
    arxiv = _paper(
        "https://arxiv.org/abs/2604.04514v1",
        "2604.04514v1",
        title=title,
        source_name="arxiv",
    )
    semantic = _paper(
        "https://www.semanticscholar.org/paper/b8db259beccaeb20365a18a1a9373d966aa0fa46",
        "CorpusId:b8db259beccaeb20365a18a1a9373d966aa0fa46",
        title=title,
        source_name="semantic_scholar",
    )

    annotated_first, _ = annotate_source_history(
        tmp_path,
        "agent-memory",
        [arxiv],
        run_id="run-1",
    )
    append_source_history_outcomes(
        tmp_path,
        "agent-memory",
        [arxiv],
        run_id="run-1",
        event="daily_outcome",
        outcome_by_url={arxiv.url: {"daily_included": True}},
    )
    annotated_second, report = annotate_source_history(
        tmp_path,
        "agent-memory",
        [semantic],
        run_id="run-2",
    )

    assert annotated_first[0].metadata["source_history"]["status"] == "new"
    assert annotated_second[0].metadata["source_history"]["status"] == "seen"
    assert not is_reportable_source(annotated_second[0])
    family_keys = annotated_second[0].metadata["source_history"]["family_keys"]
    assert family_keys[0].startswith("title:superlocalmemory-v3-3")
    assert "corpusid:b8db259beccaeb20365a18a1a9373d966aa0fa46" in family_keys
    assert report["omitted_seen_sources"][0]["family_keys"] == family_keys
    history_rows = read_jsonl(tmp_path / "data" / "source_history" / "agent-memory.jsonl")
    assert len(history_rows) == 1
    assert history_rows[0]["event"] == "daily_outcome"


def test_source_history_merges_outcomes_across_bridged_aliases(tmp_path: Path) -> None:
    history_path = tmp_path / "data" / "source_history" / "agent-memory.jsonl"
    history_path.parent.mkdir(parents=True)
    rows = [
        {
            "event": "daily_outcome",
            "family_key": "title:old-title",
            "family_keys": ["title:old-title", "doi:10.1234/shared"],
            "seen_at": "2026-08-09T00:00:00+00:00",
            "outcome": {"daily_included": True, "deep_reading_status": "succeeded"},
        },
        {
            "event": "wechat_draft",
            "family_key": "doi:10.1234/shared",
            "family_keys": ["doi:10.1234/shared", "title:new-title"],
            "seen_at": "2026-08-10T00:00:00+00:00",
            "outcome": {
                "wechat_draft_status": "created",
                "wechat_title": "Bridged title",
            },
        },
    ]
    history_path.write_text(
        "".join(json.dumps(row) + "\n" for row in rows),
        encoding="utf-8",
    )

    annotated, _ = annotate_source_history(
        tmp_path,
        "agent-memory",
        [
            _paper(
                "https://example.com/old-title",
                "",
                title="Old Title",
                source_name="web",
            )
        ],
        run_id="run-3",
    )

    previous = annotated[0].metadata["source_history"]["previous_outcome"]
    assert previous["daily_included"] is True
    assert previous["deep_reading_status"] == "succeeded"
    assert previous["wechat_draft_status"] == "created"
    assert previous["wechat_title"] == "Bridged title"


def test_source_history_does_not_suppress_from_legacy_discovery_row(tmp_path: Path) -> None:
    history_path = tmp_path / "data" / "source_history" / "agent-memory.jsonl"
    history_path.parent.mkdir(parents=True)
    history_path.write_text(
        json.dumps(
            {
                "event": "new",
                "family_key": "arxiv:2604.01707",
                "latest_version": "v1",
                "run_id": "old-run",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    annotated, _ = annotate_source_history(
        tmp_path,
        "agent-memory",
        [_paper("http://arxiv.org/abs/2604.01707v1", "2604.01707v1")],
        run_id="run-2",
    )

    assert annotated[0].metadata["source_history"]["status"] == "new"


def test_source_history_seeds_arxiv_version_after_mirror_first(
    tmp_path: Path,
) -> None:
    title = "SuperLocalMemory V3.3: Biologically Inspired Agent Memory Systems"
    semantic = _paper(
        "https://www.semanticscholar.org/paper/b8db259beccaeb20365a18a1a9373d966aa0fa46",
        "CorpusId:b8db259beccaeb20365a18a1a9373d966aa0fa46",
        title=title,
        source_name="semantic_scholar",
    )

    annotate_source_history(tmp_path, "agent-memory", [semantic], run_id="run-1")
    append_source_history_outcomes(
        tmp_path,
        "agent-memory",
        [semantic],
        run_id="run-1",
        event="daily_outcome",
        outcome_by_url={semantic.url: {"daily_included": True}},
    )
    annotated_v1, _ = annotate_source_history(
        tmp_path,
        "agent-memory",
        [
            _paper(
                "https://arxiv.org/abs/2604.04514v1",
                "2604.04514v1",
                title=title,
                source_name="arxiv",
            )
        ],
        run_id="run-2",
    )
    annotated_v2, report_v2 = annotate_source_history(
        tmp_path,
        "agent-memory",
        [
            _paper(
                "https://arxiv.org/abs/2604.04514v2",
                "2604.04514v2",
                title=title,
                source_name="arxiv",
            )
        ],
        run_id="run-3",
    )

    assert annotated_v1[0].metadata["source_history"]["status"] == "seen"
    assert annotated_v2[0].metadata["source_history"]["status"] == "version_update"
    assert report_v2["counts"]["version_update"] == 1
    rows = read_jsonl(tmp_path / "data" / "source_history" / "agent-memory.jsonl")
    assert [row["event"] for row in rows] == ["daily_outcome"]


def test_source_family_key_normalizes_doi() -> None:
    source = _paper("https://doi.org/10.48550/arXiv.2504.04062", "DOI:10.48550/arXiv.2504.04062")

    assert source_family_key(source) == "arxiv:2504.04062"


def test_source_family_key_does_not_treat_plain_doi_suffix_as_arxiv() -> None:
    source = _paper("https://doi.org/10.1234/2504.04062", "DOI:10.1234/2504.04062")

    assert source_family_key(source) == "doi:10.1234/2504.04062"


def test_source_family_keys_include_paper_title_alias() -> None:
    source = _paper(
        "https://www.semanticscholar.org/paper/abc",
        "CorpusId:abc",
        title="Memory in the LLM Era",
        source_name="semantic_scholar",
    )

    assert source_family_keys(source) == [
        "title:memory-in-the-llm-era",
        "corpusid:abc",
    ]


def test_source_history_daily_outcome_is_available_on_seen_source(
    tmp_path: Path,
) -> None:
    source = _paper("http://arxiv.org/abs/2604.01707v1", "2604.01707v1")
    annotate_source_history(tmp_path, "agent-memory", [source], run_id="run-1")
    outcome = append_source_history_outcomes(
        tmp_path,
        "agent-memory",
        [source],
        run_id="run-1",
        event="daily_outcome",
        outcome_by_url={
            source.url: {
                "daily_included": True,
                "deep_reading_status": "succeeded",
                "publishable_claim_count": 3,
            }
        },
    )

    annotated_seen, report = annotate_source_history(
        tmp_path,
        "agent-memory",
        [_paper("http://arxiv.org/abs/2604.01707v1", "2604.01707v1")],
        run_id="run-2",
    )

    previous_outcome = annotated_seen[0].metadata["source_history"]["previous_outcome"]
    assert outcome["appended_count"] == 1
    assert previous_outcome["daily_included"] is True
    assert previous_outcome["deep_reading_status"] == "succeeded"
    assert previous_outcome["publishable_claim_count"] == 3
    assert report["omitted_seen_sources"][0]["previous_outcome"] == previous_outcome


def test_source_history_merges_daily_and_wechat_outcomes(tmp_path: Path) -> None:
    source = _paper("http://arxiv.org/abs/2604.01707v1", "2604.01707v1")
    annotated, _ = annotate_source_history(
        tmp_path,
        "agent-memory",
        [source],
        run_id="run-1",
    )
    append_source_history_outcomes(
        tmp_path,
        "agent-memory",
        annotated,
        run_id="run-1",
        event="daily_outcome",
        outcome_by_url={
            source.url: {
                "daily_included": True,
                "deep_reading_status": "succeeded",
                "publishable_claim_count": 3,
            }
        },
    )
    append_source_history_outcomes(
        tmp_path,
        "agent-memory",
        annotated,
        run_id="run-1",
        event="wechat_draft",
        outcome_by_url={
            source.url: {
                "wechat_draft_status": "created",
                "wechat_title": "Daily title",
            }
        },
    )

    annotated_seen, _ = annotate_source_history(
        tmp_path,
        "agent-memory",
        [source],
        run_id="run-2",
    )

    previous = annotated_seen[0].metadata["source_history"]["previous_outcome"]
    assert previous["daily_included"] is True
    assert previous["deep_reading_status"] == "succeeded"
    assert previous["publishable_claim_count"] == 3
    assert previous["wechat_draft_status"] == "created"
    assert previous["wechat_title"] == "Daily title"


def test_source_history_wechat_draft_outcome_records_serialized_source(
    tmp_path: Path,
) -> None:
    append_source_history_outcome_records(
        tmp_path,
        "agent-memory",
        [
            {
                "title": "Fixture Paper",
                "url": "https://example.com/paper",
                "source_type": "paper",
                "source_name": "fixture",
                "metadata": {
                    "source_history": {
                        "family_key": "title:fixture-paper",
                        "family_keys": ["title:fixture-paper"],
                    }
                },
            }
        ],
        run_id="run-1",
        event="wechat_draft",
        outcome_by_url={
            "https://example.com/paper": {
                "wechat_draft_status": "created",
                "wechat_title": "Daily title",
                "wechat_created_at": "2026-06-24T00:00:00+00:00",
            }
        },
    )

    rows = read_jsonl(tmp_path / "data" / "source_history" / "agent-memory.jsonl")
    assert rows[0]["event"] == "wechat_draft"
    assert rows[0]["family_key"] == "title:fixture-paper"
    assert rows[0]["outcome"]["wechat_title"] == "Daily title"


def test_source_history_ignores_unsuccessful_empty_outcome(tmp_path: Path) -> None:
    source = _paper("http://arxiv.org/abs/2604.01707v1", "2604.01707v1")
    annotate_source_history(tmp_path, "agent-memory", [source], run_id="run-1")
    append_source_history_outcomes(
        tmp_path,
        "agent-memory",
        [source],
        run_id="run-1",
        event="daily_outcome",
        outcome_by_url={source.url: {}},
    )

    annotated_retry, _ = annotate_source_history(
        tmp_path,
        "agent-memory",
        [_paper("http://arxiv.org/abs/2604.01707v1", "2604.01707v1")],
        run_id="run-2",
    )

    history = annotated_retry[0].metadata["source_history"]
    assert history["status"] == "new"
    assert "previous_outcome" not in history


@pytest.mark.parametrize(
    "outcome,eligible",
    [
        ({}, True),
        ({"fulltext_status": "failed"}, True),
        ({"deep_reading_status": "failed"}, True),
        ({"deep_reading_status": "succeeded", "publishable_claim_count": 0}, True),
        ({"deep_reading_status": "succeeded", "publishable_claim_count": 2}, False),
        ({"deep_reading_status": "succeeded"}, True),
        ({"publishable_claim_count": 2}, True),
        ({"deep_reading_status": "succeeded", "publishable_claim_count": None}, True),
        ({"deep_reading_status": "succeeded", "publishable_claim_count": True}, True),
    ],
)
def test_deep_eligibility_for_seen_outcomes(
    tmp_path: Path,
    outcome: dict,
    eligible: bool,
) -> None:
    source = _paper("https://arxiv.org/abs/2604.01707v1", "2604.01707v1")
    _append_deep_outcome(tmp_path, source, outcome)
    annotated = _annotated_deep_source(tmp_path, source)
    assert annotated.metadata["source_history"]["status"] == "seen"
    assert not is_reportable_source(annotated)
    assert is_deep_read_eligible(annotated) is eligible


def test_deep_success_survives_later_outcomes_and_version_bump(tmp_path: Path) -> None:
    v1 = _paper("https://arxiv.org/abs/2604.01707v1", "2604.01707v1")
    v2 = _paper("https://arxiv.org/abs/2604.01707v2", "2604.01707v2")
    assert is_deep_read_eligible(_annotated_deep_source(tmp_path, v1))
    _append_deep_outcome(
        tmp_path,
        v1,
        {"deep_reading_status": "succeeded", "publishable_claim_count": 2},
    )
    mirror_v1 = _paper("https://arxiv.org/pdf/2604.01707v1.pdf", "")
    for outcome in [{}, {"deep_reading_status": "failed", "publishable_claim_count": 0}]:
        _append_deep_outcome(tmp_path, v1, outcome)
        assert not is_deep_read_eligible(_annotated_deep_source(tmp_path, v1))
    _append_deep_outcome(tmp_path, mirror_v1, {"deep_reading_status": "ingestion_failed"})
    assert not is_deep_read_eligible(_annotated_deep_source(tmp_path, mirror_v1))
    append_source_history_outcomes(
        tmp_path,
        "agent-memory",
        [v1],
        run_id="delivery",
        event="wechat_draft",
        outcome_by_url={v1.url: {"wechat_draft_status": "created"}},
    )
    assert not is_deep_read_eligible(_annotated_deep_source(tmp_path, v1))
    assert is_deep_read_eligible(_annotated_deep_source(tmp_path, v2))
    _append_deep_outcome(tmp_path, v2, {})
    assert _annotated_deep_source(tmp_path, v2).metadata["source_history"]["status"] == "seen"
    assert is_deep_read_eligible(_annotated_deep_source(tmp_path, v2))
    assert not is_deep_read_eligible(_annotated_deep_source(tmp_path, v1))
    # An unversioned mirror is written with _outcome_row's latest-version fallback.
    mirror = _paper("https://example.com/mirror", "CorpusId:mirror")
    _append_deep_outcome(tmp_path, mirror, {})
    assert is_deep_read_eligible(_annotated_deep_source(tmp_path, v2))


def test_deep_success_alias_bridge_does_not_reassign_version(tmp_path: Path) -> None:
    path = tmp_path / "data" / "source_history" / "agent-memory.jsonl"
    path.parent.mkdir(parents=True)
    rows = [
        {
            "family_keys": ["doi:10.1234/a", "title:old-title"],
            "latest_version": "v1",
            "outcome": {"deep_reading_status": "succeeded", "publishable_claim_count": 2},
        },
        {
            "family_keys": ["arxiv:2604.01707", "title:new-title"],
            "latest_version": "v2",
            "outcome": {},
        },
        {
            "family_keys": ["doi:10.1234/a", "arxiv:2604.01707"],
            "latest_version": "v2",
            "outcome": {"deep_reading_status": "failed", "publishable_claim_count": 0},
        },
    ]
    for row in rows:
        row["event"] = "daily_outcome"
        row["outcome"]["daily_included"] = True
    original = "".join(json.dumps(row) + "\n" for row in rows)
    path.write_text(original, encoding="utf-8")
    for version, eligible in [("v1", False), ("v2", True)]:
        source = _paper(f"https://arxiv.org/abs/2604.01707{version}", f"2604.01707{version}")
        assert is_deep_read_eligible(_annotated_deep_source(tmp_path, source)) is eligible
    old_alias = _paper("https://example.com/old", "", title="Old Title")
    assert is_deep_read_eligible(_annotated_deep_source(tmp_path, old_alias))
    assert path.read_text(encoding="utf-8") == original


def test_unknown_legacy_deep_history_remains_eligible(tmp_path: Path) -> None:
    mirror = _paper("https://example.com/paper", "CorpusId:paper")
    _append_deep_outcome(
        tmp_path,
        mirror,
        {"deep_reading_status": "succeeded", "publishable_claim_count": 2},
    )
    v1 = _paper("https://arxiv.org/abs/2604.01707v1", "2604.01707v1")
    _append_deep_outcome(tmp_path, v1, {})
    assert is_deep_read_eligible(_annotated_deep_source(tmp_path, v1))
    assert is_deep_read_eligible(v1)


def test_partial_outcomes_do_not_manufacture_deep_success(tmp_path: Path) -> None:
    source = _paper("https://arxiv.org/abs/2604.01707v1", "2604.01707v1")
    _append_deep_outcome(tmp_path, source, {"deep_reading_status": "succeeded"})
    _append_deep_outcome(tmp_path, source, {"publishable_claim_count": 2})
    assert is_deep_read_eligible(_annotated_deep_source(tmp_path, source))


def test_late_older_deep_success_does_not_satisfy_newer_version(tmp_path: Path) -> None:
    v1 = _paper("https://arxiv.org/abs/2604.01707v1", "2604.01707v1")
    v2 = _paper("https://arxiv.org/abs/2604.01707v2", "2604.01707v2")
    _append_deep_outcome(tmp_path, v2, {})
    _append_deep_outcome(
        tmp_path,
        v1,
        {"deep_reading_status": "succeeded", "publishable_claim_count": 2},
    )
    _append_deep_outcome(tmp_path, v2, {})
    assert is_deep_read_eligible(_annotated_deep_source(tmp_path, v2))
    assert not is_deep_read_eligible(_annotated_deep_source(tmp_path, v1))
    mirror = _paper("https://example.com/mirror", "CorpusId:mirror")
    _append_deep_outcome(
        tmp_path,
        mirror,
        {"deep_reading_status": "succeeded", "publishable_claim_count": 1},
    )
    assert not is_deep_read_eligible(_annotated_deep_source(tmp_path, v2))
    assert not is_deep_read_eligible(_annotated_deep_source(tmp_path, mirror))
    rows = read_jsonl(tmp_path / "data" / "source_history" / "agent-memory.jsonl")
    assert rows[-1]["latest_version"] == "v2"
    assert all("_deep_success_versions" not in row for row in rows)


def _append_deep_outcome(tmp_path: Path, source: SourceCandidate, outcome: dict) -> None:
    append_source_history_outcomes(
        tmp_path,
        "agent-memory",
        [source],
        run_id="run",
        event="daily_outcome",
        outcome_by_url={source.url: {"daily_included": True, **outcome}},
    )


def test_older_revision_is_skipped_unless_it_has_an_actual_failed_attempt(tmp_path: Path) -> None:
    old = _paper("https://arxiv.org/abs/2604.01707v2", "")
    newer = _paper("https://arxiv.org/abs/2604.01707v3", "")
    _append_deep_outcome(tmp_path, newer, {"deep_reading_status": "ingestion_failed"})
    assert not is_deep_read_eligible(_annotated_deep_source(tmp_path, old))
    _append_deep_outcome(tmp_path, old, {"deep_reading_status": "reading_failed"})
    assert is_deep_read_eligible(_annotated_deep_source(tmp_path, old))
    _append_deep_outcome(tmp_path, old, {
        "deep_reading_status": "succeeded", "publishable_claim_count": 1,
    })
    assert not is_deep_read_eligible(_annotated_deep_source(tmp_path, old))
    assert is_deep_read_eligible(_annotated_deep_source(tmp_path, newer))


def test_delayed_older_outcome_does_not_readvertise_the_latest_version(tmp_path: Path) -> None:
    v1 = _paper("https://arxiv.org/abs/2604.01707v1", "2604.01707v1")
    v2 = _paper("https://arxiv.org/abs/2604.01707v2", "2604.01707v2")
    _append_deep_outcome(
        tmp_path,
        v2,
        {"deep_reading_status": "succeeded", "publishable_claim_count": 2},
    )
    _append_deep_outcome(tmp_path, v1, {})

    annotated = _annotated_deep_source(tmp_path, v2)
    history = annotated.metadata["source_history"]
    assert history["status"] == "seen"
    assert history["previous_version"] == "v2"
    assert history["deep_read_succeeded"] is True
    assert not is_reportable_source(annotated)
    assert not is_deep_read_eligible(annotated)
    assert is_deep_read_eligible(_annotated_deep_source(
        tmp_path, _paper("https://arxiv.org/abs/2604.01707v3", "2604.01707v3")
    ))


def test_openreview_id_survives_discovery_and_legacy_history(tmp_path: Path) -> None:
    first = _paper("https://openreview.net/forum?id=AbC", "OpenReview:AbC")
    pdf = _paper("https://openreview.net/pdf?id=AbC", "")
    other = _paper("https://openreview.net/forum?id=abc", "")
    assert dedupe_candidates([first, pdf, other]) == [first, other]
    assert paper_identity(first.url) == paper_identity(pdf.url) != paper_identity(other.url)
    history = tmp_path / "data/source_history/agent-memory.jsonl"
    history.parent.mkdir(parents=True)
    history.write_text(json.dumps({
        "event": "daily_outcome", "family_key": "openreview:abc", "url": first.url,
        "outcome": {"daily_included": True, "deep_reading_status": "succeeded",
                    "publishable_claim_count": 1},
    }))
    assert not is_deep_read_eligible(_annotated_deep_source(tmp_path, pdf))
    assert is_reportable_source(_annotated_deep_source(tmp_path, other))


@pytest.mark.parametrize(("suffix", "canonical", "version"), [
    ("", "2604.01707v2", "v2"), ("v2", "ArXiv:2604.01707", "v2"),
    ("v1", "ArXiv:2604.01707v2", "v1"), ("", "ArXiv:2604.01999v2", None),
    ("", "2604.01707", None),
])
def test_history_and_ledger_agree_on_discovered_version(
    tmp_path: Path, suffix: str, canonical: str, version: str | None,
) -> None:
    url = "https://arxiv.org/abs/2604.01707"
    candidate = _annotated_deep_source(tmp_path, _paper(url + suffix, canonical))
    assert candidate.metadata["source_history"]["version"] == version
    assert candidate_paper_identity(candidate) == (paper_identity(url)[0], version)


def _annotated_deep_source(tmp_path: Path, source: SourceCandidate) -> SourceCandidate:
    sources, _ = annotate_source_history(tmp_path, "agent-memory", [source], run_id="check")
    return sources[0]


def _paper(
    url: str,
    canonical_id: str,
    *,
    title: str = "Memory in the LLM Era",
    source_name: str = "arxiv",
) -> SourceCandidate:
    return SourceCandidate(
        title=title,
        url=url,
        canonical_id=canonical_id,
        source_type=SourceType.PAPER,
        source_name=source_name,
        summary="An agent memory benchmark paper.",
        metadata={"relevance": {"status": "relevant"}},
    )
