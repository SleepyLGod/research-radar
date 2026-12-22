"""Presentation-only source curation for public daily reports."""

from __future__ import annotations

from dataclasses import replace

from research_radar.compose.source_groups import source_group_for_candidate
from research_radar.config import TopicConfig
from research_radar.discovery.relevance import score_source
from research_radar.discovery.source_selection import (
    RESEARCH_BRIEF,
    RESEARCH_BRIEF_LOW_CENTRALITY_FLOOR,
    source_centrality_score,
    source_selection_key,
)
from research_radar.models import SourceCandidate, SourceType
from research_radar.storage.source_history import source_family_keys

PUBLIC_SOURCE_CAPS = {
    "research_papers": 8,
    "benchmarks": 8,
    "implementation_repos": 3,
    "web_blog_context": 5,
    "other": 3,
}


def select_public_report_sources(
    sources: list[SourceCandidate],
    selected_sources: list[SourceCandidate],
    *,
    topic: TopicConfig,
) -> list[SourceCandidate]:
    """Return curated sources for public reports without changing audit artifacts."""

    if topic.source_intent != RESEARCH_BRIEF:
        return sources

    selected_urls = {source.url for source in selected_sources}
    selected: list[SourceCandidate] = []
    paper_keys: set[str] = set()
    group_counts: dict[str, int] = {}
    for source in sorted(
        sources,
        key=lambda item: (
            item.url in selected_urls,
            source_selection_key(item, source_intent=topic.source_intent),
        ),
        reverse=True,
    ):
        group = source_group_for_candidate(source, _role(source))
        is_selected = source.url in selected_urls
        if not is_selected and group_counts.get(group, 0) >= PUBLIC_SOURCE_CAPS[group]:
            continue
        if source.source_type == SourceType.PAPER:
            # Selection metadata only covers papers eligible for deep reading.
            keys = source_family_keys(source)
            if not is_selected and (paper_keys.intersection(keys) or not _on_topic(source, topic)):
                continue
            paper_keys.update(keys)
        selected.append(source)
        group_counts[group] = group_counts.get(group, 0) + 1
    return selected


def _on_topic(source: SourceCandidate, topic: TopicConfig) -> bool:
    if source_centrality_score(source) >= RESEARCH_BRIEF_LOW_CENTRALITY_FLOOR:
        return True
    if source.metadata.get("source_centrality", {}).get("negative_signals"):
        return False
    # Scattered query words in an abstract alone are weak evidence for a reading list.
    relevance = source.metadata["relevance"]
    if (relevance.get("matched_phrases") or relevance.get("required_phrase_matches")
            or relevance.get("concept_gate", {}).get("passed")):
        return True
    title = score_source(replace(source, summary=""), topic)
    return title.metadata["relevance"]["status"] == "relevant"


def _role(source: SourceCandidate) -> str:
    role = source.metadata.get("source_role", {}).get("role")
    return str(role) if role is not None else source.source_type.value
