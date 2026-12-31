"""Platform-neutral research article draft construction."""

from __future__ import annotations

import re
from dataclasses import replace
from typing import Any

from research_radar.analysis.explanation_policy import (
    claim_section_text,
    public_explanation,
)
from research_radar.analysis.paper_reading import ReaderExplanation
from research_radar.analysis.research_outcome import ResearchOutcome
from research_radar.analysis.source_gist import sanitize_source_gist
from research_radar.compose.diagrams import build_mechanism_diagram
from research_radar.compose.reading import reader_attachments, unique_figures
from research_radar.compose.source_groups import source_group_for_candidate
from research_radar.evidence.policy import publishable_claims
from research_radar.exceptions import AnalysisError
from research_radar.models import ArticleDraft, ArticleSection, Claim, SourceCandidate
from research_radar.storage.paper_ledger import paper_identity
from research_radar.storage.source_history import paper_family_key


def build_paper_draft(
    topic_id: str, source: SourceCandidate, reading: Any, claims: list[Claim],
    *, language: str, gap_note: str,
    figures_by_source_url: dict[str, list[dict[str, Any]]] | None = None,
) -> ArticleDraft:
    """Project only reviewed prose and the corresponding evidence into a local report."""
    verified = publishable_claims(claims)
    entry, = _deep_read_entries(
        [reading], [source], verified, language=language,
        figures_by_source_url=figures_by_source_url or {},
        reviewed_prose_only=True,
    )
    if not entry["claims"] or not any(entry["reader_explanation"].values()):
        raise AnalysisError("No verified paper text is available.")
    _, entry["source"]["version"] = paper_identity(source.url)
    title = entry["title"]
    return ArticleDraft(
        title=title, topic_id=topic_id, digest=title[:120],
        lede=gap_note or next(text for text in entry["reader_explanation"].values() if text)[:240],
        claims=verified, sections=[ArticleSection(
            title="论文精读" if language == "zh" else "Paper reading", body="", claims=verified,
            metadata={"kind": "deep_reads", "deep_reads": [entry]},
        )],
        metadata={"source_count": 1, "deep_read_count": 1, "draft_type": "paper",
                  "figure_count": len(entry["figures"]),
                  "language": language, "partial": bool(gap_note)},
    )


def build_daily_draft(
    topic_id: str,
    sources: list[SourceCandidate],
    claims: list[Claim],
    *,
    language: str = "en",
    readings: list[Any] | None = None,
    deep_read_sources: list[SourceCandidate] | None = None,
    pdf_digests_by_url: dict[str, str] | None = None,
    seen_sources: list[dict[str, Any]] | None = None,
    figures_by_source_url: dict[str, list[dict[str, Any]]] | None = None,
    reviewed_prose_only: bool = False,
) -> ArticleDraft:
    """Build a platform-neutral daily monitoring draft."""

    verified = publishable_claims(claims)
    if readings is not None or deep_read_sources is not None or seen_sources is not None:
        return _build_long_form_daily_draft(
            topic_id,
            sources,
            verified,
            language=language,
            readings=readings or [],
            deep_read_sources=deep_read_sources or [],
            pdf_digests_by_url=pdf_digests_by_url or {},
            seen_sources=seen_sources or [],
            figures_by_source_url=figures_by_source_url or {},
            reviewed_prose_only=reviewed_prose_only,
        )

    source_entries = [_source_entry(source, language=language) for source in sources]

    observation_lines = [_localized_claim_text(claim.text, language=language) for claim in verified]
    lede = _lede(verified, language=language)
    labels = _daily_labels(language)
    return ArticleDraft(
        title=labels["title"].format(topic_id=topic_id),
        topic_id=topic_id,
        digest=lede[:120],
        lede=lede,
        claims=verified,
        sections=[
            ArticleSection(
                title=labels["sources"],
                body=(
                    labels["no_sources"]
                    if not source_entries
                    else ""
                ),
                metadata={"kind": "new_updated_sources", "sources": source_entries},
            ),
            ArticleSection(
                title=labels["observations"],
                body="\n".join(observation_lines) or labels["no_observations"],
                claims=verified,
                metadata={"kind": "verified_observations"},
            ),
            ArticleSection(
                title=labels["evidence"],
                body=_evidence_text(verified, language=language),
                claims=verified,
                metadata={"kind": "evidence_trail"},
            ),
        ],
        metadata={"source_count": len(sources), "draft_type": "daily", "language": language},
    )


def _build_long_form_daily_draft(
    topic_id: str,
    sources: list[SourceCandidate],
    verified: list[Claim],
    *,
    language: str,
    readings: list[Any],
    deep_read_sources: list[SourceCandidate],
    pdf_digests_by_url: dict[str, str],
    seen_sources: list[dict[str, Any]],
    figures_by_source_url: dict[str, list[dict[str, Any]]],
    reviewed_prose_only: bool,
) -> ArticleDraft:
    labels = _long_form_labels(language)
    deep_read_entries = _deep_read_entries(
        readings,
        deep_read_sources,
        verified,
        language=language,
        figures_by_source_url=figures_by_source_url,
        reviewed_prose_only=reviewed_prose_only,
    )
    explanation_audit = _explanation_audit(deep_read_entries)
    deep_read_entries = [
        entry for entry in deep_read_entries if entry["claims"]
        and (not reviewed_prose_only or any(entry["reader_explanation"].values()))
    ]
    figures = [f for entry in deep_read_entries for f in entry["figures"]]
    for entry in deep_read_entries:
        if entry["source"] and (digest := pdf_digests_by_url.get(entry["source"]["url"])):
            entry["pdf_sha256"] = digest
    deep_urls = ({entry["source"]["url"] for entry in deep_read_entries if entry["source"]}
                 if reviewed_prose_only else {source.url for source in deep_read_sources})
    source_entries = [
        _source_entry(source, language=language, deep_read=source.url in deep_urls)
        for source in sources
    ]
    other_source_entries = [entry for entry in source_entries if not entry.get("deep_read")]
    seen_entries = _seen_source_entries(seen_sources)
    lede = _long_form_lede(verified, deep_read_entries, source_entries, seen_entries, language)
    sections = [
        ArticleSection(
            title=labels["summary"],
            body=_summary_body(verified, deep_read_entries, source_entries, seen_entries, language),
            claims=verified[:3],
            metadata={"kind": "today_summary"},
        ),
        ArticleSection(
            title=labels["deep_reads"],
            body=labels["no_deep_reads"] if not deep_read_entries else "",
            claims=verified,
            metadata={"kind": "deep_reads", "deep_reads": deep_read_entries},
        ),
        ArticleSection(
            title=labels["other_sources"],
            body=labels["no_other_sources"] if not other_source_entries else "",
            metadata={"kind": "new_updated_sources", "sources": other_source_entries},
        ),
        ArticleSection(
            title=labels["seen_before"],
            body=labels["no_seen_sources"] if not seen_entries else "",
            metadata={"kind": "seen_before", "sources": seen_entries},
        ),
        ArticleSection(
            title=labels["evidence_notes"],
            body=_evidence_text(verified, language=language),
            claims=verified,
            metadata={
                "kind": "references",
                "sources": source_entries,
                "figures": figures,
            },
        ),
    ]
    return ArticleDraft(
        title=labels["title"].format(topic_id=topic_id),
        topic_id=topic_id,
        digest=lede[:120],
        lede=lede,
        claims=verified,
        sections=sections,
        metadata={
            "source_count": len(sources),
            "deep_read_count": len(deep_read_entries),
            "figure_count": len(figures),
            "seen_source_count": len(seen_entries),
            "draft_type": "daily_long_form",
            "language": language,
            "explanation_audit": explanation_audit,
        },
    )


def apply_research_outcome(draft: ArticleDraft, outcome: ResearchOutcome) -> ArticleDraft:
    """Attach the pipeline result and explain empty reports without blaming a verifier."""
    metadata = {**draft.metadata, "research_outcome": outcome}
    if outcome["status"] == "ready":
        return replace(draft, metadata=metadata)
    zh = metadata.get("language") == "zh"
    messages = {
        "discovery_failed": (
            "部分搜索来源暂时不可用，本轮未形成可公开的精读报告。",
            "Some discovery sources were unavailable; no publishable deep read was produced.",
        ),
        "full_text_unavailable": (
            "未能取得足够完整的论文全文，本轮未完成精读。",
            "Complete paper text was unavailable; deep reading could not finish.",
        ),
        "reading_failed": (
            "论文精读未完成；来源和诊断已保留，可重新运行。",
            "Paper reading did not finish; sources and diagnostics are available for a new run.",
        ),
        "verification_no_public_claims": (
            "已执行证据核验，但本轮没有可公开的精读结论。",
            "Evidence verification ran, but no publishable deep-reading claims remained.",
        ),
        "evidence_insufficient": (
            "精读内容尚未满足公开证据要求，本轮没有可公开的精读结论。",
            "Reading evidence did not meet publication requirements; "
            "no publishable deep read is available.",
        ),
        "no_eligible_papers": (
            "本轮未找到可精读的新候选；已有报告仍可回看。",
            "No eligible new deep-reading candidate was found in this run; "
            "earlier reports remain available.",
        ),
    }
    reasons = set(outcome["reasons"])
    key = next((key for key in messages if key in reasons), "evidence_insufficient")
    text = messages[key][0 if zh else 1]
    sections = [
        replace(section, body=text)
        if section.metadata.get("kind") in {"today_summary", "deep_reads"}
        else section
        for section in draft.sections
    ]
    return replace(draft, lede=text, digest=text[:120], sections=sections, metadata=metadata)


def _lede(claims: list[Claim], *, language: str = "en") -> str:
    if not claims:
        if language == "zh":
            return "没有 claim 通过证据核验，因此这篇草稿会保持为空。"
        return "No claim passed evidence verification, so this draft is intentionally empty."
    return _localized_claim_text(claims[0].text, language=language)


def _daily_labels(language: str) -> dict[str, str]:
    if language == "zh":
        return {
            "title": "ResearchRadar 日报：{topic_id}",
            "sources": "新增 / 更新来源",
            "no_sources": "没有新增或更新来源通过报告门槛。",
            "observations": "已核验观察",
            "no_observations": "暂时没有已核验观察。",
            "evidence": "证据链",
        }
    return {
        "title": "ResearchRadar Daily: {topic_id}",
        "sources": "New / Updated Sources",
        "no_sources": "No new or updated sources passed the report gate.",
        "observations": "Verified observations",
        "no_observations": "No verified observations yet.",
        "evidence": "Evidence trail",
    }


def _long_form_labels(language: str) -> dict[str, str]:
    if language == "zh":
        return {
            "title": "ResearchRadar 日报：{topic_id}",
            "summary": "今日摘要",
            "deep_reads": "今日精读",
            "other_sources": "其他新增 / 更新来源",
            "seen_before": "历史相关来源",
            "evidence_notes": "参考资料",
            "no_deep_reads": "今天没有新论文进入精读。",
            "no_other_sources": "没有其他新增或更新来源通过报告门槛。",
            "no_seen_sources": "没有可展示的历史来源。",
            "no_new": "今天没有新论文或新版本进入精读；下面保留历史相关来源，方便回看。",
            "with_deep": "今天精读了 {count} 篇新论文，并保留其他新增来源供后续跟进。",
            "with_sources": "今天没有精读通过，但有 {count} 个新增或更新来源可供人工查看。",
            "no_verified": "没有 claim 通过证据核验；来源链接会保留在下方供人工查看。",
            "verified_count": "已核验证据点：{count} 条。",
        }
    return {
        "title": "ResearchRadar Daily: {topic_id}",
        "summary": "Today at a Glance",
        "deep_reads": "Today's Deep Reads",
        "other_sources": "Other New / Updated Sources",
        "seen_before": "Seen Before",
        "evidence_notes": "References",
        "no_deep_reads": "No new paper entered deep reading today.",
        "no_other_sources": "No other new or updated sources passed the report gate.",
        "no_seen_sources": "No historical sources are available for display.",
        "no_new": (
            "No new paper or new version entered deep reading today; historical related "
            "sources are kept below for quick review."
        ),
        "with_deep": "Today deep-read {count} new paper(s) and kept other sources for follow-up.",
        "with_sources": (
            "No deep reading passed today, but {count} new or updated source(s) are available "
            "for manual review."
        ),
        "no_verified": (
            "No claim passed evidence verification; source links remain below for manual review."
        ),
        "verified_count": "{count} evidence-backed observation(s) passed verification.",
    }


def _long_form_lede(
    verified: list[Claim],
    deep_read_entries: list[dict[str, Any]],
    source_entries: list[dict[str, Any]],
    seen_entries: list[dict[str, Any]],
    language: str,
) -> str:
    labels = _long_form_labels(language)
    if deep_read_entries:
        return labels["with_deep"].format(count=len(deep_read_entries))
    if source_entries:
        if not verified:
            return labels["no_verified"]
        return labels["with_sources"].format(count=len(source_entries))
    if seen_entries:
        return labels["no_new"]
    return _lede(verified, language=language)


def _summary_body(
    verified: list[Claim],
    deep_read_entries: list[dict[str, Any]],
    source_entries: list[dict[str, Any]],
    seen_entries: list[dict[str, Any]],
    language: str,
) -> str:
    labels = _long_form_labels(language)
    lines = [
        _long_form_lede(verified, deep_read_entries, source_entries, seen_entries, language),
        labels["verified_count"].format(count=len(verified)),
    ]
    if not source_entries and seen_entries:
        lines.append(labels["no_new"])
    return "\n".join(lines)


def _evidence_text(claims: list[Claim], *, language: str = "en") -> str:
    blocks = []
    for claim in claims:
        anchors = []
        for anchor in claim.evidence:
            label = anchor.source_title or anchor.source_url
            location = f" ({anchor.location})" if anchor.location else ""
            anchors.append(f"- {label}{location}: {anchor.quote}")
        claim_text = _localized_claim_text(claim.text, language=language)
        blocks.append(f"{claim_text}\n" + "\n".join(anchors))
    return "\n\n".join(blocks) or "No evidence anchors available."


def _localized_claim_text(text: str, *, language: str) -> str:
    if language != "zh":
        return text
    prefix_map = {
        "Problem:": "问题：",
        "Solution:": "方法：",
        "Related work:": "相关工作：",
        "Experiment:": "实验：",
        "Limitations:": "局限：",
        "Critical assessment:": "批判判断：",
        "Essence:": "本质：",
    }
    for prefix, localized in prefix_map.items():
        if text.startswith(prefix):
            return localized + text[len(prefix) :].lstrip()
    return text


def _deep_read_entries(
    readings: list[Any],
    deep_read_sources: list[SourceCandidate],
    verified: list[Claim],
    *,
    language: str,
    figures_by_source_url: dict[str, list[dict[str, Any]]],
    reviewed_prose_only: bool,
) -> list[dict[str, Any]]:
    entries = []
    for index, reading in enumerate(readings):
        source = deep_read_sources[index] if index < len(deep_read_sources) else None
        reading_claims = _claims_for_reading(reading, source, verified)
        citations: dict[str, list[list[int]]] = {}
        reader_explanation, explanation_audit = public_explanation(
            _reading_explanation(reading),
            reading_claims,
            source_url=(source.url if source
                        and getattr(reading, "source_url", "") == source.url else ""),
            include_fallbacks=not reviewed_prose_only,
            citations=citations,
        )
        source_entry = _source_entry(source, language=language, deep_read=True) if source else None
        if reviewed_prose_only and source_entry:
            source_entry.pop("gist")
        entry = {
            "title": str(getattr(reading, "title", "") or getattr(source, "title", "")),
            "source": source_entry,
            "reader_explanation": reader_explanation,
            # The lexical ranking hint is not reviewed prose or a citation.
            "figures": [
                {k: v for k, v in figure.items()
                 if k not in {"matched_claim", "explanation", "localized_caption", "asset_path"}}
                for figure in unique_figures(figures_by_source_url.get(source.url, []))
            ] if source else [],
            "claims": [public_claim_entry(claim, language=language) for claim in reading_claims],
            "explanation_audit": explanation_audit,
        }
        if citations:
            entry["reader_citations"] = citations
            exhibits = reader_attachments(
                getattr(reading, "experimental_results", []), reading_claims,
                citations, entry["figures"],
            )
            if exhibits:
                entry["reader_attachments"] = exhibits
        if not reviewed_prose_only:
            entry.update({
                "essence": reader_explanation.get("core_thesis", ""),
                "problem": {"core": reader_explanation.get("problem_walkthrough", "")},
                "solution": {"core": reader_explanation.get("solution_walkthrough", "")},
                "experiments": {
                    "summary": reader_explanation.get("experiment_interpretation", "")
                },
                "related_work": {
                    "novelty": reader_explanation.get("related_work_context", "")
                },
                "limitations": {
                    "explicit_limitations": [
                        reader_explanation["limitations_discussion"]
                    ]
                    if reader_explanation.get("limitations_discussion")
                    else []
                },
                "critical_assessment": {
                    "bottom_line": claim_section_text(
                        reading_claims,
                        "critical_assessment",
                    )
                },
                "plain_language_example": reader_explanation.get(
                    "plain_language_story", ""
                ),
                "diagram": build_mechanism_diagram(reading_claims, language=language),
            })
        entries.append(entry)
    return entries


def _reading_explanation(reading: Any) -> ReaderExplanation:
    explanation = getattr(reading, "reader_explanation", None)
    return explanation if isinstance(explanation, ReaderExplanation) else ReaderExplanation()


def _explanation_audit(entries: list[dict[str, Any]]) -> dict[str, int]:
    keys = (
        "paragraph_count",
        "kept_count",
        "dropped_count",
        "fallback_section_count",
    )
    return {
        key: sum(
            int(entry.get("explanation_audit", {}).get(key, 0))
            for entry in entries
            if isinstance(entry.get("explanation_audit"), dict)
        )
        for key in keys
    }


def _claims_for_reading(
    reading: Any,
    source: SourceCandidate | None,
    verified: list[Claim],
) -> list[Claim]:
    title = str(getattr(reading, "title", ""))
    source_url = source.url if source else ""
    source_title = source.title if source else title
    matches = []
    for claim in verified:
        for anchor in claim.evidence:
            if source_url and anchor.source_url:
                if anchor.source_url == source_url:
                    matches.append(claim)
                    break
                continue
            if source_title and anchor.source_title == source_title:
                matches.append(claim)
                break
            if title and anchor.source_title == title:
                matches.append(claim)
                break
    return matches


def public_claim_entry(claim: Claim, *, language: str) -> dict[str, Any]:
    """Project a claim into the public reading, including its localized section label."""
    return {
        "text": _localized_claim_text(claim.text, language=language),
        "rationale": claim.rationale or "",
        "evidence": [
            {
                "source_url": anchor.source_url,
                "source_title": anchor.source_title,
                "quote": anchor.quote,
                "location": anchor.location,
            }
            for anchor in claim.evidence
        ],
    }


def _seen_source_entries(seen_sources: list[dict[str, Any]]) -> list[dict[str, Any]]:
    entries = []
    for source in seen_sources[:12]:
        title = str(source.get("title") or "").strip()
        url = str(source.get("url") or "").strip()
        if not title or not url:
            continue
        previous_outcome = source.get("previous_outcome")
        if not isinstance(previous_outcome, dict):
            previous_outcome = {}
        entries.append(
            {
                "title": title,
                "url": url,
                "history_status": "seen",
                "version": source.get("version"),
                "family_key": source.get("family_key"),
                "wechat_title": previous_outcome.get("wechat_title"),
                "wechat_created_at": previous_outcome.get("wechat_created_at"),
                "wechat_draft_status": previous_outcome.get("wechat_draft_status"),
                "deep_reading_status": previous_outcome.get("deep_reading_status"),
            }
        )
    return entries


def _source_entry(
    source: SourceCandidate,
    *,
    language: str = "en",
    deep_read: bool = False,
) -> dict[str, Any]:
    history = source.metadata.get("source_history", {})
    role = source.metadata.get("source_role", {})
    gist = source.metadata.get("source_gist", {})
    role_value = str(role.get("role", source.source_type.value))
    family = paper_family_key(source)
    return {
        "title": source.title,
        "url": source.url,
        **({"family_key": family} if family else {}),
        "role": role_value,
        "source_type": source.source_type.value,
        "source_group": _source_group(source, role_value),
        "deep_read": deep_read,
        "history_status": str(history.get("status", "not_tracked")),
        "published_at": source.published_at,
        "version": _display_version(history.get("version")),
        "gist": sanitize_source_gist(str(gist.get("text") or "")) or _fallback_gist(
            source,
            language=language,
        ),
    }


def _display_version(value: object) -> str | None:
    if isinstance(value, str) and value:
        return value
    return None


def _fallback_gist(source: SourceCandidate, *, language: str = "en") -> str:
    title = re.sub(r"\s+", " ", source.title).strip()
    if language == "zh":
        return sanitize_source_gist(f"基于标题和来源元数据，这个来源主要围绕《{title}》。")
    return sanitize_source_gist(
        f"Based on title and source metadata, this source is about {title}."
    )


def _source_group(source: SourceCandidate, role: str) -> str:
    return source_group_for_candidate(source, role)
