"""Append-only source history for daily reports."""

from __future__ import annotations

import json
import re
from collections.abc import Collection, Iterable, Iterator
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from research_radar.discovery.dedupe import (
    arxiv_family,
    canonicalize_url,
    openreview_id,
    source_arxiv_id,
    source_openreview_id,
)
from research_radar.models import SourceCandidate, SourceType
from research_radar.storage.files import ensure_dir, read_jsonl

REPORTABLE_HISTORY_STATUSES = {"new", "version_update", "not_tracked"}
OUTCOME_EVENTS = {"daily_outcome", "wechat_draft"}
FAILED_READ_STATUSES = {"ingestion_failed", "insufficient_full_text", "reading_failed"}
_LookupKey = str | tuple[str, str]
_Retries = dict[tuple[str, str | None], dict[str, Any] | None]


def annotate_source_history(
    root: Path,
    topic_id: str,
    candidates: list[SourceCandidate],
    *,
    run_id: str,
    report_history: dict[str, tuple[str | None, bool]] | None = None,
) -> tuple[list[SourceCandidate], dict[str, Any]]:
    """Annotate report history and outstanding read attempts without mutating either."""

    path = root / "data" / "source_history" / f"{_safe_topic(topic_id)}.jsonl"
    records, retries = _latest_records(path)
    saved = report_history or {}
    annotated = [
        _annotate_candidate(candidate, records, retries, saved=saved.get(candidate.url))
        for candidate in candidates
    ]
    report = _history_report(path, annotated, [])
    return annotated, report


def append_source_history_outcomes(
    root: Path,
    topic_id: str,
    candidates: list[SourceCandidate],
    *,
    run_id: str,
    event: str,
    outcome_by_url: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Append source outcome rows for successful daily or publish stages."""

    if event not in OUTCOME_EVENTS:
        raise ValueError(f"Unsupported source history outcome event: {event}")
    path = root / "data" / "source_history" / f"{_safe_topic(topic_id)}.jsonl"
    records, _ = _latest_records(path)
    rows = [
        _outcome_row(candidate, records, run_id, event, outcome)
        for candidate in candidates
        if (outcome := outcome_by_url.get(candidate.url)) is not None
    ]
    rows = [row for row in rows if row is not None]
    if rows:
        _append_jsonl(path, rows)
    return {"history_path": str(path), "event": event, "appended_count": len(rows)}


def append_source_history_outcome_records(
    root: Path,
    topic_id: str,
    sources: list[dict[str, Any]],
    *,
    run_id: str,
    event: str,
    outcome_by_url: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Append source outcome rows from serialized source candidates."""

    if event not in OUTCOME_EVENTS:
        raise ValueError(f"Unsupported source history outcome event: {event}")
    path = root / "data" / "source_history" / f"{_safe_topic(topic_id)}.jsonl"
    rows = [
        _outcome_record(row, run_id, event, outcome)
        for row in sources
        if (outcome := outcome_by_url.get(str(row.get("url") or ""))) is not None
    ]
    rows = [row for row in rows if row is not None]
    if rows:
        _append_jsonl(path, rows)
    return {"history_path": str(path), "event": event, "appended_count": len(rows)}


def is_reportable_source(source: SourceCandidate) -> bool:
    """Return whether a source should appear in today's report."""

    status = source.metadata.get("source_history", {}).get("status", "not_tracked")
    return str(status) in REPORTABLE_HISTORY_STATUSES


def is_deep_read_eligible(source: SourceCandidate) -> bool:
    """Return history eligibility for deep reading; relevance is gated separately."""

    history = source.metadata.get("source_history", {})
    if history.get("deep_read_succeeded") or history.get("superseded"):
        return False
    status = str(history.get("status", "not_tracked"))
    if status in REPORTABLE_HISTORY_STATUSES:
        return True
    return status == "seen"


def source_family_key(source: SourceCandidate) -> str | None:
    """Return a stable source family key for history dedupe."""

    return _primary_source_family_key(source)


def source_family_keys(source: SourceCandidate) -> list[str]:
    """Reuse the resolved family when a candidate has passed through selection."""
    return _record_family_keys(source.metadata.get("source_history")) or _discovered_keys(source)


def _discovered_keys(source: SourceCandidate) -> list[str]:
    key = _primary_source_family_key(source)
    if source.source_type != SourceType.PAPER or (key and key.startswith("openreview:")):
        return [key] if key else []

    title_key = _title_family_key(source.title)
    title_family = f"title:{title_key}" if title_key else None
    keys: list[str] = []
    if key and not _weak_paper_family_key(key):
        keys.append(key)
    if title_family:
        keys.append(title_family)
    if key and _weak_paper_family_key(key):
        keys.append(key)
    return keys


def _lookup_keys(keys: list[str]) -> Iterator[_LookupKey]:
    # Discovery puts the source's own ID first among IDs. A mirror inferred
    # from its title can disambiguate that title, not establish identity alone.
    titles = [key for key in keys if key.startswith("title:")]
    if not titles:
        yield from keys
        return
    ids = [key for key in keys if not key.startswith("title:")]
    yield from ids[:1]
    for key in ids:
        yield key, titles[0]
    yield from titles


def _compatible_ids(keys: Collection[str], aliases: Collection[str]) -> bool:
    # A title can bridge different catalogues, not different IDs in the same one.
    for key in keys:
        if key.startswith(("arxiv:", "doi:", "openreview:")) and key not in aliases:
            prefix = key.partition(":")[0] + ":"
            if any(alias.startswith(prefix) for alias in aliases):
                return False
    return True


class SourceFamilies:
    """Track the first selected source and its aliases without flattening identities."""

    def __init__(self) -> None:
        self._index: dict[_LookupKey, SourceCandidate] = {}
        self._aliases: dict[str, list[str]] = {}

    def match(self, keys: list[str]) -> SourceCandidate | None:
        """Resolve a mirror and remember its IDs for subsequent title matches."""
        for key in _lookup_keys(keys):
            primary = self._index.get(key)
            if primary and _compatible_ids(keys, self._aliases[primary.url]):
                self.add(primary, keys)
                return primary
        return None

    def add(self, source: SourceCandidate, keys: list[str]) -> None:
        """Associate aliases with the accepted representative, not its revision."""
        aliases = self._aliases.setdefault(source.url, [])
        for key in keys:
            if key not in aliases:
                aliases.append(key)
        for lookup in _lookup_keys(keys):
            self._index[lookup] = source

    def resolved(self, source: SourceCandidate) -> SourceCandidate:
        """Carry known aliases into reports and history without changing the discovery record."""
        keys = self._aliases.get(source.url)
        history = source.metadata.get("source_history")
        if not history or not keys or keys == _record_family_keys(history):
            return source
        history = {**history, "family_keys": list(keys)}
        return replace(source, metadata={**source.metadata, "source_history": history})

    def register(self, source: SourceCandidate, keys: list[str]) -> SourceCandidate | None:
        """Keep the first source, returning it for later mirrors."""
        primary = self.match(keys)
        if primary is None:
            self.add(source, keys)
        return primary


def _primary_source_family_key(source: SourceCandidate) -> str | None:
    """Return the strongest single source-family key for compatibility."""

    canonical_id = source.canonical_id or ""
    if review_id := source_openreview_id(source):
        return f"openreview:{review_id}"
    arxiv_id = source_arxiv_id(source)
    if arxiv_id:
        return f"arxiv:{arxiv_family(arxiv_id)}"
    doi = _doi(canonical_id) or _doi(source.url)
    if doi:
        return f"doi:{doi.casefold()}"
    if canonical_id:
        return canonical_id.casefold()
    github = _github_repo(source.url)
    if github:
        return f"github:{github}"
    if source.url:
        return f"url:{canonicalize_url(source.url)}"
    return None


def source_version(source: SourceCandidate) -> str | None:
    """Return a source version string when one is detectable."""

    match = re.search(r"v(\d+)$", source_arxiv_id(source) or "", re.IGNORECASE)
    return f"v{match.group(1)}" if match else None


def latest_versions(identities: Iterable[tuple[str, str | None]]) -> dict[str, str | None]:
    """Keep the highest explicit revision per identity, never comparing titles."""
    latest: dict[str, str | None] = {}
    for key, version in identities:
        if not latest.get(key) or _is_newer_version(version, latest[key]):
            latest[key] = version
    return latest


def _annotate_candidate(
    candidate: SourceCandidate,
    records: dict[_LookupKey, dict[str, Any]],
    retries: _Retries,
    *,
    saved: tuple[str | None, bool] | None,
) -> SourceCandidate:
    family_keys = _discovered_keys(candidate)
    family_key = family_keys[0] if family_keys else None
    version = source_version(candidate)
    if candidate.metadata.get("relevance", {}).get("status") != "relevant":
        return _with_history(candidate, "not_reported", family_key, family_keys, version, None)
    if family_key is None:
        return _with_history(candidate, "not_tracked", None, [], version, None)
    previous = next(_matching_records(records, family_keys), None)
    previous_version = (
        str(previous.get("latest_version")) if previous and previous.get("latest_version") else None
    )
    # A report can advance the known version without proving a read of that version.
    revision = version or previous_version
    if saved and (not previous_version or _is_newer_version(saved[0], previous_version)):
        previous_version = saved[0]
    if previous is None and saved is None:
        status = "new"
    elif _is_newer_version(version, previous_version):
        status = "version_update"
    else:
        status = "seen"
    failure = retries.get((_attempt_id(family_keys), revision))
    return _with_history(
        candidate,
        status,
        family_key,
        _merged_family_keys(previous, family_keys) if previous else family_keys,
        version,
        previous_version,
        previous_outcome=failure or (previous["outcome"] if previous else None),
        superseded=(
            version is not None and failure is None and _is_newer_version(previous_version, version)
        ),
        deep_read_succeeded=(saved is not None and saved[1]) or (
            failure is None and previous is not None
            and revision in previous["_deep_success_versions"]
        ),
    )


def _matching_records(
    records: dict[_LookupKey, dict[str, Any]],
    family_keys: list[str],
) -> Iterator[dict[str, Any]]:
    aliases = set(family_keys)
    seen: set[int] = set()
    for key in _lookup_keys(family_keys):
        previous = records.get(key)
        if previous is None or id(previous) in seen:
            continue
        if _compatible_ids(aliases, previous["family_keys"]):
            yield previous
            seen.add(id(previous))
            aliases.update(previous["family_keys"])


def _with_history(
    candidate: SourceCandidate,
    status: str,
    family_key: str | None,
    family_keys: list[str],
    version: str | None,
    previous_version: str | None,
    *,
    previous_outcome: dict[str, Any] | None = None,
    superseded: bool = False,
    deep_read_succeeded: bool = False,
) -> SourceCandidate:
    history = {
        "status": status,
        "family_key": family_key,
        "family_keys": family_keys,
        "version": version,
        "previous_version": previous_version,
    }
    if previous_outcome is not None:
        history["previous_outcome"] = previous_outcome
    if superseded:
        history["superseded"] = True
    if deep_read_succeeded:
        history["deep_read_succeeded"] = True
    return replace(
        candidate,
        metadata={
            **candidate.metadata,
            "source_history": history,
        },
    )


def _history_row(
    candidate: SourceCandidate,
    family_key: str,
    family_keys: list[str],
    version: str | None,
    previous_version: str | None,
    status: str,
    run_id: str,
) -> dict[str, Any]:
    return {
        "event": status,
        "family_key": family_key,
        "family_keys": family_keys,
        "latest_version": version,
        "previous_version": previous_version,
        "title": candidate.title,
        "url": candidate.url,
        "canonical_id": candidate.canonical_id,
        "source_type": candidate.source_type.value,
        "source_name": candidate.source_name,
        "published_at": candidate.published_at,
        "run_id": run_id,
        "seen_at": datetime.now(UTC).isoformat(),
    }


def _outcome_row(
    candidate: SourceCandidate,
    records: dict[_LookupKey, dict[str, Any]],
    run_id: str,
    event: str,
    outcome: dict[str, Any],
) -> dict[str, Any] | None:
    family_keys = source_family_keys(candidate)
    if not family_keys:
        return None
    previous = next(_matching_records(records, family_keys), None)
    previous_version = (
        str(previous.get("latest_version")) if previous and previous.get("latest_version") else None
    )
    version = source_version(candidate) or previous_version
    row = _history_row(
        candidate,
        family_keys[0],
        _merged_family_keys(previous, family_keys) if previous else family_keys,
        version,
        previous_version,
        event,
        run_id,
    )
    row["outcome"] = outcome
    return row


def _outcome_record(
    source: dict[str, Any],
    run_id: str,
    event: str,
    outcome: dict[str, Any],
) -> dict[str, Any] | None:
    metadata = source.get("metadata", {})
    history = metadata.get("source_history", {}) if isinstance(metadata, dict) else {}
    family_keys = _record_family_keys(history)
    if not family_keys:
        return None
    row = {
        "event": event,
        "family_key": family_keys[0],
        "family_keys": family_keys,
        "latest_version": history.get("version"),
        "previous_version": history.get("previous_version"),
        "title": source.get("title"),
        "url": source.get("url"),
        "canonical_id": source.get("canonical_id"),
        "source_type": source.get("source_type"),
        "source_name": source.get("source_name"),
        "published_at": source.get("published_at"),
        "run_id": run_id,
        "seen_at": datetime.now(UTC).isoformat(),
        "outcome": outcome,
    }
    return row


def _record_family_keys(history: object) -> list[str]:
    if not isinstance(history, dict):
        return []
    keys = history.get("family_keys")
    if isinstance(keys, list):
        values = [str(key) for key in keys if isinstance(key, str) and key]
    else:
        values = []
    family_key = history.get("family_key")
    if isinstance(family_key, str) and family_key:
        values.append(family_key)
    return list(dict.fromkeys(values))


def _attempt_id(keys: list[str]) -> str:
    return next((key for key in keys if not key.startswith("title:")), "")


def _latest_records(path: Path) -> tuple[dict[_LookupKey, dict[str, Any]], _Retries]:
    records: dict[_LookupKey, dict[str, Any]] = {}
    retries: _Retries = {}
    for row in read_jsonl(path):
        family_keys = _row_family_keys(row)
        included = _is_successful_outcome(row)
        # A verified read of this ID and revision wins over any failed link,
        # regardless of row order. A title match alone cannot clear a retry.
        identity = _attempt_id(family_keys)
        outcome = row.get("outcome")
        if identity and row.get("event") == "daily_outcome" and isinstance(outcome, dict):
            key = (identity, row.get("latest_version"))
            if included and _deep_success_versions(row):
                retries[key] = None
            elif outcome.get("deep_reading_status") in FAILED_READ_STATUSES:
                retries.setdefault(key, outcome)
        if not included:
            continue
        lookups = set(_lookup_keys(family_keys))
        resolved: dict[str, Any] | None = None
        for previous in sorted(
            _matching_records(records, family_keys),
            key=lambda record: str(record.get("seen_at") or ""),
        ):
            lookups.update(previous["_lookups"])
            resolved = _merge_outcome_record(resolved, previous)
        resolved = _merge_outcome_record(resolved, row)
        resolved["_lookups"] = lookups
        for lookup in lookups:
            records[lookup] = resolved
    return records, retries


def _is_successful_outcome(row: dict[str, Any]) -> bool:
    event = row.get("event")
    outcome = row.get("outcome")
    if not isinstance(outcome, dict):
        return False
    if event == "daily_outcome":
        return outcome.get("daily_included") is True
    if event == "wechat_draft":
        return outcome.get("wechat_draft_status") == "created"
    return False


def _merge_outcome_record(
    previous: dict[str, Any] | None,
    current: dict[str, Any],
) -> dict[str, Any]:
    # Folded outcomes mix versions. Only raw, paired evidence establishes success;
    # once folded, carry the index without reinterpreting the merged outcome.
    deep_success_versions = _deep_success_versions(current)
    if previous is not None:
        deep_success_versions |= _deep_success_versions(previous)
    if previous is None:
        return {
            **current,
            "_deep_success_versions": deep_success_versions,
            "family_keys": _row_family_keys(current),
            "outcome": dict(current.get("outcome", {})),
        }
    previous_outcome = previous.get("outcome", {})
    current_outcome = current.get("outcome", {})
    latest = current.get("latest_version") or previous.get("latest_version")
    if latest and _is_newer_version(previous.get("latest_version"), latest):
        latest = previous["latest_version"]
    return {
        **previous,
        **current,
        "_deep_success_versions": deep_success_versions,
        "latest_version": latest,
        "family_keys": list(
            dict.fromkeys([*_row_family_keys(previous), *_row_family_keys(current)])
        ),
        "outcome": {
            **(previous_outcome if isinstance(previous_outcome, dict) else {}),
            **(current_outcome if isinstance(current_outcome, dict) else {}),
        },
    }


def _deep_success_versions(row: dict[str, Any]) -> set[str | None]:
    if "_deep_success_versions" in row:
        return set(row["_deep_success_versions"])
    outcome = row.get("outcome")
    if not isinstance(outcome, dict):
        return set()
    count = outcome.get("publishable_claim_count")
    if (
        outcome.get("deep_reading_status") == "succeeded"
        and isinstance(count, (int, float))
        and not isinstance(count, bool)
        and count > 0
    ):
        version = row.get("latest_version")
        return {str(version) if version else None}
    return set()


def _row_family_keys(row: dict[str, Any]) -> list[str]:
    # Older rows folded case or omitted the query; the original URL is authoritative.
    if review_id := openreview_id(str(row.get("url") or "")):
        return [f"openreview:{review_id}"]
    keys = _record_family_keys(row)
    # Legacy rows may have inherited a different same-title paper's ID.
    primary = row.get("family_key")
    if isinstance(primary, str):
        return [key for key in keys if _compatible_ids([primary], [key])]
    return keys


def _merged_family_keys(previous: dict[str, Any], family_keys: list[str]) -> list[str]:
    return list(dict.fromkeys([*family_keys, *_row_family_keys(previous)]))


def _history_report(
    path: Path,
    candidates: list[SourceCandidate],
    appended: list[dict[str, Any]],
) -> dict[str, Any]:
    counts: dict[str, int] = {}
    omitted_seen_sources = []
    for candidate in candidates:
        history = candidate.metadata.get("source_history", {})
        status = str(history.get("status", "not_tracked"))
        counts[status] = counts.get(status, 0) + 1
        if status == "seen":
            omitted_seen_sources.append(
                {
                    "title": candidate.title,
                    "url": candidate.url,
                    "family_key": history.get("family_key"),
                    "family_keys": history.get("family_keys", []),
                    "version": history.get("version"),
                    "previous_outcome": history.get("previous_outcome"),
                }
            )
    return {
        "history_path": str(path),
        "counts": counts,
        "appended_count": len(appended),
        "omitted_seen_sources": omitted_seen_sources,
    }


def _append_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    ensure_dir(path.parent)
    path.parent.chmod(0o700)
    with path.open("a", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def _is_newer_version(version: str | None, previous_version: str | None) -> bool:
    if version is None or version == previous_version:
        return False
    current = _version_number(version)
    if previous_version is None:
        return current is not None and current > 1
    previous = _version_number(previous_version)
    if current is None or previous is None:
        return version != previous_version
    return current > previous


def _version_number(version: str) -> int | None:
    match = re.fullmatch(r"v(\d+)", version, re.IGNORECASE)
    return int(match.group(1)) if match else None


def _weak_paper_family_key(key: str) -> bool:
    return key.startswith(("url:", "corpusid:", "openalex:"))


def _title_family_key(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.casefold()).strip("-")


def _doi(value: str) -> str | None:
    raw = value.removeprefix("DOI:").removeprefix("doi:")
    raw = raw.removeprefix("https://doi.org/").removeprefix("http://doi.org/")
    if raw.startswith("10."):
        return raw
    return None


def _github_repo(url: str) -> str | None:
    match = re.search(r"github\.com/([^/\s]+)/([^/\s?#]+)", url, re.IGNORECASE)
    if not match:
        return None
    return f"{match.group(1).casefold()}/{match.group(2).casefold()}"


def _safe_topic(topic_id: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", topic_id).strip("-") or "topic"
