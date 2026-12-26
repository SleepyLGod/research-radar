"""Presentation-only source curation for public daily reports."""

from __future__ import annotations

from research_radar.compose.source_groups import source_group_for_candidate
from research_radar.config import TopicConfig
from research_radar.discovery.source_selection import (
    RESEARCH_BRIEF,
    paper_on_topic,
    source_selection_key,
)
from research_radar.models import SourceCandidate, SourceType
from research_radar.storage.source_history import SourceFamilies, source_family_keys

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

    selected_by_url = {source.url: source for source in selected_sources}
    selected: list[SourceCandidate] = []
    papers = SourceFamilies()
    group_counts: dict[str, int] = {}
    for source in sorted(
        sources,
        key=lambda item: (
            item.url in selected_by_url,
            source_selection_key(item, source_intent=topic.source_intent),
        ),
        reverse=True,
    ):
        group = source_group_for_candidate(source, _role(source))
        is_selected = source.url in selected_by_url
        if not is_selected and group_counts.get(group, 0) >= PUBLIC_SOURCE_CAPS[group]:
            continue
        if source.source_type == SourceType.PAPER:
            if is_selected:
                # Keep the selected families even when a paper has no public claims.
                papers.add(source, source_family_keys(selected_by_url[source.url]))
            elif not paper_on_topic(source, topic) or papers.register(
                source, source_family_keys(source)
            ):
                continue
        selected.append(source)
        group_counts[group] = group_counts.get(group, 0) + 1
    return [papers.resolved(source) for source in selected]


def _role(source: SourceCandidate) -> str:
    role = source.metadata.get("source_role", {}).get("role")
    return str(role) if role is not None else source.source_type.value
