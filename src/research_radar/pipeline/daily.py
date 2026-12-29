"""Daily monitoring pipeline."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from research_radar.analysis.anchor_repair import AnchorRepairAttempt
from research_radar.analysis.deep_reading import run_artifact_deep_reading
from research_radar.analysis.explanation_policy import public_explanation
from research_radar.analysis.fact_revision import revise_publication_facts
from research_radar.analysis.figures import (
    FigureExtractionError,
    FigureExtractor,
    PdfPageBboxReader,
    extract_paper_figures,
)
from research_radar.analysis.localization import (
    localization_failed,
    localization_status_from_attempts,
    localize_report_content,
)
from research_radar.analysis.model_cache import (
    merge_cache_deltas,
    provider_cache_delta,
    provider_cache_stats,
)
from research_radar.analysis.paper_reading import (
    ReaderAttempt,
    reading_to_dict,
    render_deep_reading_report,
)
from research_radar.analysis.paper_sections import build_reading_packet
from research_radar.analysis.providers import LLMProvider
from research_radar.analysis.public_style import audit_public_writing_text
from research_radar.analysis.reader_input import ReaderInputError
from research_radar.analysis.reading_review import plan_publication_reading, scope_paper_publication
from research_radar.analysis.research_outcome import assess_research_outcome
from research_radar.analysis.research_plan import build_research_plan, research_plan_to_dict
from research_radar.analysis.review import (
    fact_is_reviewed,
    model_review_publishable_claims,
    review_publication_facts,
    reviewed_analysis_claims,
    rule_based_review,
)
from research_radar.analysis.source_gist import attach_source_gists
from research_radar.analysis.triage import heuristic_claims
from research_radar.compose.draft import apply_research_outcome, build_daily_draft
from research_radar.compose.markdown import render_markdown
from research_radar.compose.synthesis import render_synthesis_outline
from research_radar.compose.wechat import render_wechat_html
from research_radar.config import AppConfig, TopicConfig
from research_radar.discovery.base import DiscoveryConnector
from research_radar.discovery.orchestrator import DiscoveryOrchestrator
from research_radar.discovery.relevance import gate_relevant_sources, score_source
from research_radar.discovery.source_centrality import score_source_centrality
from research_radar.discovery.source_quality import (
    paper_coverage_diagnostics,
    score_source_quality,
)
from research_radar.discovery.source_role import classify_source_role
from research_radar.discovery.source_selection import (
    annotate_deep_selection_dedupe,
    paper_on_topic,
    ranked_deep_candidates,
    source_selection_score,
)
from research_radar.discovery.wide_scan import (
    build_source_selection_report,
    build_wide_scan,
)
from research_radar.evidence.ledger import write_claims, write_evidence
from research_radar.exceptions import AnalysisError, IngestionError, ResearchRadarError
from research_radar.ingestion.paper_quality import paper_text_quality
from research_radar.ingestion.pdf import has_pdf_signal, ingest_web_pdf, pdf_digest
from research_radar.ingestion.router import ingest_source
from research_radar.models import (
    ArticleDraft,
    Artifact,
    Claim,
    ClaimStatus,
    ReviewFinding,
    RunManifest,
    SourceCandidate,
    SourceType,
    dataclass_to_dict,
)
from research_radar.pipeline.progress import ProgressListener, ProgressWriter
from research_radar.pipeline.public_sources import select_public_report_sources
from research_radar.pipeline.reporting import failure_route, render_review_report, write_failed_run
from research_radar.pipeline.runtime import build_runtime_summary
from research_radar.security.redaction import redact_text
from research_radar.storage.files import write_json, write_jsonl, write_text
from research_radar.storage.paper_ledger import candidate_paper_identity
from research_radar.storage.runs import create_run_dir, update_manifest
from research_radar.storage.source_history import (
    FAILED_READ_STATUSES,
    SourceFamilies,
    annotate_source_history,
    append_source_history_outcomes,
    is_deep_read_eligible,
    is_reportable_source,
    latest_versions,
    source_family_keys,
)

ANALYSIS_LANGUAGE = "en"


def _classify(source: SourceCandidate, topic: TopicConfig) -> SourceCandidate:
    return score_source_centrality(score_source_quality(classify_source_role(source)), topic)


def _rank_for_reading(
    sources: list[SourceCandidate], topic: TopicConfig,
) -> list[SourceCandidate]:
    ranked = ranked_deep_candidates(
        [source for source in sources if paper_on_topic(source, topic)],
        source_intent=topic.source_intent,
    )
    # Stable sort preserves the quality ranking within each group.
    return sorted(ranked, key=lambda source: not is_reportable_source(source))


def _web_paper_candidates(
    sources: list[SourceCandidate], topic: TopicConfig,
) -> dict[str, SourceCandidate]:
    """Rank possible papers without changing discovery records before full-text checks."""
    if topic.source_intent != "research_brief":
        return {}
    papers = [
        _classify(score_source(replace(source, source_type=SourceType.PAPER), topic), topic)
        for source in sources if source.source_type == SourceType.WEB
    ]
    return {paper.url: paper for paper in _rank_for_reading(papers, topic)}


def run_daily(
    root: Path,
    config: AppConfig,
    topic_id: str,
    connectors: list[DiscoveryConnector],
    *,
    verifier: LLMProvider | None = None,
    verifier_model: str | None = None,
    gist_provider: LLMProvider | None = None,
    gist_model: str | None = None,
    limit: int = 10,
    deep_reader: LLMProvider | None = None,
    deep_model: str | None = None,
    deep_limit: int = 0,
    anchor_repair_provider: LLMProvider | None = None,
    anchor_repair_model: str | None = None,
    localizer: LLMProvider | None = None,
    localization_model: str | None = None,
    language: str | None = None,
    progress_listener: ProgressListener | None = None,
    figure_extractor: FigureExtractor | None = None,
    page_reader: PdfPageBboxReader | None = None,
    allow_local_partial: bool = False,
    read_versions: frozenset[tuple[str, str | None]] = frozenset(),
    listed_versions: frozenset[tuple[str, str | None]] = frozenset(),
    listed_titles: frozenset[str] = frozenset(),
    read_pdf_digests: frozenset[str] = frozenset(),
) -> Path:
    """Run the daily monitoring pipeline and return the run directory."""

    topic = config.topic(topic_id)
    report_language = language or topic.report_language
    if report_language == "zh" and (localizer is None or localization_model is None):
        raise ResearchRadarError(
            "Chinese report localization requires a localization provider and model."
        )
    run_dir, manifest = create_run_dir(root, topic_id, "daily")
    progress = ProgressWriter(
        run_dir / "run_progress.jsonl",
        listener=progress_listener,
    )
    progress.record("run", "created", topic_id=topic_id, mode="daily")
    findings: list[ReviewFinding] = []
    research_plan = build_research_plan(topic, trusted_domains=config.discovery.trusted_domains)
    progress.record(
        "discovery",
        "started",
        paper_query_count=len(research_plan.paper_queries),
        web_query_count=len(research_plan.web_queries),
    )
    try:
        discovery = DiscoveryOrchestrator(connectors).discover(
            topic,
            limit=limit,
            trusted_domains=config.discovery.trusted_domains,
            research_plan=research_plan,
        )
    except ResearchRadarError as exc:
        progress.record(
            "discovery",
            "failed",
            error_type=type(exc).__name__,
            error=str(exc),
        )
        raise
    candidates = discovery.candidates
    findings.extend(discovery.findings)
    discovery_warning_count = sum(
        1 for finding in discovery.findings if finding.severity == "warning"
    )
    discovery_error_count = sum(
        1 for finding in discovery.findings if finding.severity == "error"
    )
    progress.record(
        "discovery",
        "completed",
        candidate_count=len(candidates),
        duplicate_count=discovery.duplicate_count,
        provider_counts=discovery.provider_counts,
        finding_count=len(discovery.findings),
        warning_count=discovery_warning_count,
        error_count=discovery_error_count,
    )
    progress.record("relevance", "started", candidate_count=len(candidates))
    candidates, relevant_candidates, relevance_findings = gate_relevant_sources(candidates, topic)
    candidates = [_classify(candidate, topic) for candidate in candidates]
    progress.record(
        "relevance",
        "completed",
        relevant_count=len(relevant_candidates),
        needs_review_count=_relevance_count(candidates, "needs_review"),
        irrelevant_count=_relevance_count(candidates, "irrelevant"),
    )
    # Local previews count as previously shown, never as a successful publication.
    report_history = {}
    known = latest_versions(listed_versions | read_versions)
    if known:
        for source in relevant_candidates:
            key = candidate_paper_identity(source)
            if key[0] in known:
                report_history[source.url] = (known[key[0]], key in read_versions)
    candidates, history_report = annotate_source_history(
        root,
        topic.id,
        candidates,
        run_id=manifest.run_id,
        report_history=report_history,
    )
    progress.record("history", "completed", counts=history_report["counts"])
    candidates, daily_report_findings = _apply_daily_report_gate(candidates, topic)
    findings.extend(daily_report_findings)
    relevant_candidates = [
        candidate
        for candidate in candidates
        if candidate.metadata.get("relevance", {}).get("status") == "relevant"
    ]
    reportable_candidates = [
        candidate
        for candidate in relevant_candidates
        if is_reportable_source(candidate) and _passes_daily_report_gate(candidate)
    ]
    progress.record(
        "reportable_sources",
        "completed",
        reportable_count=len(reportable_candidates),
    )
    selection_candidates = [
        candidate for candidate in relevant_candidates
        if _passes_daily_report_gate(candidate) and is_deep_read_eligible(candidate)
    ]
    deep_candidate_pool = _rank_for_reading(selection_candidates, topic)
    findings.extend(relevance_findings)
    summary_artifacts = [
        Artifact(
            source=candidate,
            text=candidate.summary or candidate.title,
            content_type="discovery-summary",
        )
        for candidate in reportable_candidates
    ]
    deep_artifacts: list[Artifact] = []
    readings = []
    deep_claims = []
    anchor_resolutions = []
    anchor_repairs = []
    reader_attempts = []
    reading_inputs = []
    selected_deep_candidates: list[SourceCandidate] = []
    pdf_digests_by_url: dict[str, str] = {}
    deep_reading_status_by_url: dict[str, str] = {}
    deep_required = deep_reader is not None and deep_limit > 0
    if deep_required:
        progress.record(
            "deep_selection",
            "started",
            reportable_count=len(reportable_candidates),
            deep_limit=deep_limit,
        )
        progress.record(
            "deep_selection",
            "ranked",
            candidate_count=len(deep_candidate_pool),
        )
        selected_families = SourceFamilies()
        web_papers = _web_paper_candidates(selection_candidates, topic)
        for candidate in [*deep_candidate_pool, *web_papers.values()]:
            if len(selected_deep_candidates) >= deep_limit:
                break
            family_keys = source_family_keys(candidate)
            if selected_families.match(family_keys):
                deep_reading_status_by_url[candidate.url] = "deduped_duplicate"
                continue
            # Pending content checks are not yet reading attempts in the desktop UI.
            probe = candidate.url in web_papers
            title = None if probe else candidate.title
            checking_pdf = (
                bool(read_pdf_digests or pdf_digests_by_url) and has_pdf_signal(candidate)
            )
            progress.record(
                "ingestion",
                "started",
                source_title=None if checking_pdf else title,
                source_url=candidate.url,
            )
            try:
                ingest = ingest_web_pdf if probe else ingest_source
                artifact = ingest(candidate, run_dir / "artifacts")
                if artifact is None:
                    progress.record("ingestion", "skipped", source_url=candidate.url,
                                    reason="not_pdf")
                    continue
            except IngestionError as exc:
                progress.record(
                    "ingestion",
                    "failed",
                    source_title=title,
                    source_url=candidate.url,
                    error_type=type(exc).__name__,
                    error=str(exc),
                )
                if probe:
                    continue
                deep_reading_status_by_url[candidate.url] = "ingestion_failed"
                findings.append(
                    ReviewFinding(
                        severity="warning",
                        message=f"Deep ingestion failed: {exc}",
                        claim_text=candidate.title,
                        metadata={"kind": "deep_ingestion_failed", "source_url": candidate.url},
                    )
                )
                continue
            digest = None
            if artifact.content_type == "application/pdf" and artifact.artifact_path:
                digest = pdf_digest(Path(artifact.artifact_path))
            if digest and (digest in read_pdf_digests or digest in pdf_digests_by_url.values()):
                deep_reading_status_by_url[candidate.url] = "deduped_duplicate"
                progress.record(
                    "ingestion", "skipped", source_title=title,
                    source_url=candidate.url, reason="already_read_pdf",
                )
                continue
            progress.record(
                "ingestion",
                "succeeded",
                source_title=title,
                source_url=candidate.url,
                content_type=artifact.content_type,
            )
            text_quality = paper_text_quality(artifact)
            if topic.source_intent == "research_brief" and text_quality["status"] != "pass":
                if probe:
                    progress.record("paper_text_quality", "skipped", source_url=candidate.url,
                                    reason=text_quality["reason"])
                    continue
                deep_artifacts.append(artifact)
                deep_reading_status_by_url[candidate.url] = "insufficient_full_text"
                progress.record(
                    "paper_text_quality",
                    "failed",
                    source_title=candidate.title,
                    source_url=candidate.url,
                    reason=str(text_quality.get("reason")),
                    text_chars=text_quality.get("text_chars"),
                    page_count=text_quality.get("page_count"),
                    acquisition_kind=text_quality.get("acquisition_kind"),
                )
                findings.append(
                    ReviewFinding(
                        severity="warning",
                        message=(
                            "Deep reading skipped because the ingested artifact was not "
                            f"full-paper complete: {text_quality.get('reason')}"
                        ),
                        claim_text=candidate.title,
                        metadata={
                            "kind": "paper_text_quality_failed",
                            "source_url": candidate.url,
                            "paper_text_quality": text_quality,
                        },
                    )
                )
                continue
            if probe:
                deep_candidate_pool.append(candidate)
            deep_artifacts.append(artifact)
            progress.record(
                "paper_text_quality",
                "passed",
                source_title=candidate.title,
                source_url=candidate.url,
                text_chars=text_quality.get("text_chars"),
                page_count=text_quality.get("page_count"),
                acquisition_kind=text_quality.get("acquisition_kind"),
            )
            progress.record(
                "reader",
                "started",
                source_title=candidate.title,
                source_url=candidate.url,
                provider=deep_reader.name,
                model=deep_model or config.models.analyst,
                analysis_language=ANALYSIS_LANGUAGE,
                report_language=report_language,
            )
            reader_cache_before = provider_cache_stats(deep_reader)
            repair_cache_before = provider_cache_stats(anchor_repair_provider)
            reading_packet = build_reading_packet(artifact)
            reading_inputs.append({"source_url": candidate.url,
                                   **dataclass_to_dict(reading_packet)})
            write_jsonl(run_dir / "paper_reading_inputs.jsonl", reading_inputs)
            try:
                deep_result = run_artifact_deep_reading(
                    artifact,
                    deep_reader,
                    page_reader=page_reader,
                    model=deep_model or config.models.analyst,
                    language=ANALYSIS_LANGUAGE,
                    packet=reading_packet,
                    anchor_repair_provider=anchor_repair_provider,
                    anchor_repair_model=anchor_repair_model,
                    facts_only=report_language == "zh",
                )
            except AnalysisError as exc:
                deep_reading_status_by_url[candidate.url] = "reading_failed"
                progress.record(
                    "reader",
                    "failed",
                    source_title=candidate.title,
                    source_url=candidate.url,
                    provider=deep_reader.name,
                    model=deep_model or config.models.analyst,
                    error_type=type(exc).__name__,
                    error=str(exc),
                )
                if isinstance(exc, ReaderInputError):
                    reading_inputs[-1]["input_budget"] = exc.audit
                    write_jsonl(run_dir / "paper_reading_inputs.jsonl", reading_inputs)
                    write_jsonl(run_dir / "reader_attempts.jsonl", [
                        *reader_attempts, *exc.reader_attempts,
                    ])
                    manifest.metadata["failure"] = {
                        "stage": "reader", "code": exc.code, "message": str(exc),
                        "reader_attempt_count": len(reader_attempts) + len(exc.reader_attempts),
                    }
                    update_manifest(run_dir, manifest)
                    write_json(run_dir / "run_error.json", manifest.metadata["failure"])
                    raise
                reader_attempts.extend(
                    ReaderAttempt(**a) for a in getattr(exc, "reader_attempts", [])
                )
                findings.append(
                    ReviewFinding(
                        severity="error",
                        message=f"Deep reading failed: {exc}",
                        claim_text=candidate.title,
                        metadata={"kind": "deep_reading_failed", "source_url": candidate.url},
                    )
                )
                continue
            reader_cache_delta = merge_cache_deltas(
                provider_cache_delta(reader_cache_before, deep_reader),
                provider_cache_delta(repair_cache_before, anchor_repair_provider),
            )
            progress.record(
                "reader",
                "succeeded",
                source_title=candidate.title,
                source_url=candidate.url,
                provider=deep_reader.name,
                model=deep_model or config.models.analyst,
                analysis_language=ANALYSIS_LANGUAGE,
                report_language=report_language,
                claim_count=len(deep_result.claims),
                anchor_repair_target_count=_anchor_repair_target_count(
                    deep_result.anchor_repairs
                ),
                anchor_repair_skipped_count=_anchor_repair_skipped_count(
                    deep_result.anchor_repairs
                ),
                **reader_cache_delta,
            )
            selected_deep_candidates.append(candidate)
            deep_reading_status_by_url[candidate.url] = "succeeded"
            selected_families.add(candidate, family_keys)
            if digest:
                pdf_digests_by_url[candidate.url] = digest
            readings.append(deep_result.reading)
            if deep_result.artifact is not None:
                deep_artifacts = [deep_result.artifact if a is artifact else a
                                  for a in deep_artifacts]
            deep_claims.extend(deep_result.claims)
            findings.extend(deep_result.findings)
            anchor_resolutions.extend(deep_result.anchor_resolutions)
            anchor_repairs.extend(deep_result.anchor_repairs)
            reader_attempts.extend(deep_result.reader_attempts)
    deep_candidate_pool = annotate_deep_selection_dedupe(deep_candidate_pool)
    selection_candidates = _replace_candidates(selection_candidates, deep_candidate_pool)
    candidates = _replace_candidates(candidates, deep_candidate_pool)
    if deep_required:
        _mark_successful_duplicate_statuses(
            selection_candidates,
            selected_families,
            deep_reading_status_by_url,
        )
        selected_deep_candidates = [
            selected_families.resolved(source)
            for source in _replace_candidates(selected_deep_candidates, deep_candidate_pool)
        ]
        findings.extend(
            _deep_selection_findings(
                selection_candidates,
                selected_deep_candidates,
                source_intent=topic.source_intent,
                deep_reading_status_by_url=deep_reading_status_by_url,
            )
        )

    write_jsonl(run_dir / "reader_attempts.jsonl", reader_attempts)
    write_jsonl(run_dir / "sources.jsonl", candidates)
    write_json(
        run_dir / "source_selection.json",
        build_source_selection_report(
            selection_candidates,
            selected_deep_candidates,
            eligible=deep_candidate_pool,
            source_intent=topic.source_intent,
            deep_reading_status_by_url=deep_reading_status_by_url,
        ),
    )
    paper_coverage = paper_coverage_diagnostics(
        candidates, eligible=deep_candidate_pool, source_intent=topic.source_intent,
    )
    findings.extend(_quality_gate_findings(paper_coverage))
    claims, fallback_findings = _daily_claims(
        deep_required=deep_required,
        selected_deep_candidates=selected_deep_candidates,
        readings=readings,
        deep_claims=deep_claims,
        summary_artifacts=summary_artifacts,
    )
    findings.extend(fallback_findings)
    claims, policy_findings = rule_based_review(claims)
    findings.extend(policy_findings)

    verified_facts = report_language == "zh" and any(r.claim_units for r in readings)
    required_coverage = None
    gaps_by_url = {}
    excluded = set()
    if verified_facts:
        if verifier is None:
            exc = AnalysisError("Chinese factual composition requires a Verifier before writing.")
            progress.record("verifier", "failed", scope="facts", error=str(exc))
            write_failed_run(run_dir, manifest, "verifier", None,
                              verifier_model or config.models.verifier, exc)
            raise exc
        write_jsonl(run_dir / "readings.jsonl", [reading_to_dict(r) for r in readings])
        progress.record("verifier", "started", scope="facts", provider=verifier.name,
                        model=verifier_model or config.models.verifier)
        write_claims(run_dir / "reader_claims.jsonl", claims)
        try:
            fact_review = review_publication_facts(claims, verifier,
                model=verifier_model or config.models.verifier, readings=readings,
                artifacts=deep_artifacts, topic_id=topic.id, queries=topic.queries)
            if deep_reader is not None:
                fact_review = revise_publication_facts(fact_review, deep_reader,
                    model=deep_model or config.models.analyst, verifier=verifier,
                    verifier_model=verifier_model or config.models.verifier,
                    artifacts=deep_artifacts, topic_id=topic.id, queries=topic.queries)
            if fact_review.revision_audit is not None:
                write_json(run_dir / "fact_revision.json", fact_review.revision_audit)
        except AnalysisError as exc:
            stage, failed_provider, failed_model = failure_route(
                exc, "verifier", verifier.name, verifier_model or config.models.verifier)
            progress.record(stage, "failed", scope="facts", provider=failed_provider,
                            model=failed_model, error=str(exc))
            write_failed_run(run_dir, manifest, stage, failed_provider, failed_model, exc)
            raise
        claims = fact_review.claims
        readings = fact_review.readings
        findings.extend(fact_review.findings)
        write_claims(run_dir / "fact_claims.jsonl", claims)
        write_text(run_dir / "fact_review.json", fact_review.raw_feedback or "{}")
        progress.record("verifier", "succeeded", scope="facts",
                        reviewed_count=fact_review.reviewed_count)
        reviewed = [claim for claim in claims if fact_is_reviewed(claim)]
        required_coverage = {}
        retained = []
        scoped_claims = []
        for reading in readings:
            url = reading.source_url
            plan = plan_publication_reading(reviewed, reading, source_claims=claims,
                unconfirmed_results=fact_review.unconfirmed_results.get(url))
            gaps = plan.gaps
            coverage = plan.required
            if allow_local_partial:
                reading, facts, coverage = scope_paper_publication(
                    reading, reviewed, plan, gaps, table_facts=fact_review.table_facts)
                scoped_claims.extend(facts)
            if gaps:
                gaps_by_url[url] = gaps
                if not allow_local_partial or not facts:
                    excluded.add(url)
                    continue
            retained.append(reading)
            required_coverage[url] = coverage
        if gaps_by_url:
            write_json(run_dir / "publication_gaps.json", gaps_by_url)
            readings = retained
            claims = (scoped_claims if allow_local_partial else
                      [c for c in claims if not any(a.source_url in excluded for a in c.evidence)])
            if not readings:
                exc = AnalysisError("No complete deep read remained; see publication_gaps.json.")
                progress.record("artifacts", "failed", scope="publication_coverage", error=str(exc))
                write_failed_run(run_dir, manifest, "compose", None, None, exc)
                raise exc

    if deep_required and verifier is None and any(c.is_publishable() for c in claims):
        # Preserve the Reader's local matches in deep_claims, not as reviewed facts.
        reason = "No Verifier configured; local evidence matches remain unreviewed."
        claims = [
            replace(c, status=ClaimStatus.NEEDS_REVIEW, rationale=reason)
            if c.is_publishable() else c
            for c in claims
        ]
        findings.append(ReviewFinding(
            severity="warning", message=reason, metadata={"kind": "verifier_not_configured"},
        ))

    display_readings = readings
    display_claims = claims
    localization_attempts = []
    if report_language == "zh":
        write_jsonl(run_dir / "readings.jsonl", [reading_to_dict(item) for item in readings])
        write_claims(run_dir / "claims.jsonl", claims)
        progress.record(
            "localization",
            "started",
            provider=localizer.name if localizer is not None else "local",
            model=localization_model or "local",
            reading_count=len(readings),
            claim_count=sum(1 for claim in claims if claim.is_publishable()),
        )
        localization_cache_before = provider_cache_stats(localizer)
        localization = localize_report_content(
            readings=readings,
            claims=claims,
            sources=[],
            provider=localizer,
            model=localization_model,
            language=report_language,
            verified_facts=verified_facts,
            required_coverage=required_coverage,
        )
        display_readings = localization.readings
        display_claims = localization.claims
        localization_attempts = localization.attempts
        write_jsonl(run_dir / "publication_candidates.jsonl",
                    [reading_to_dict(item) for item in localization.readings])
        write_claims(run_dir / "publication_claims.jsonl", display_claims)
        findings.extend(localization.findings)
        status = localization.status
        if localization_failed(localization):
            _write_localization_failed_daily(
                run_dir,
                manifest,
                progress,
                localization_attempts,
                status=status,
            )
            raise AnalysisError(
                "Chinese report localization failed for at least one display chunk; "
                "no zh public article was generated."
            )
        progress.record(
            "localization",
            "completed",
            provider=localizer.name if localizer is not None else "local",
            model=localization_model or "local",
            status_detail=status,
            **provider_cache_delta(localization_cache_before, localizer),
        )
    model_feedback = None
    verification_actions = []
    verifier_reviewed_count = 0
    if verifier is not None and claims:
        progress.record(
            "verifier",
            "started",
            provider=verifier.name,
            model=verifier_model or config.models.verifier,
            claim_count=len(claims),
            verifier_input_count=sum(1 for claim in claims if claim.is_publishable()),
            verifier_skipped_claim_count=sum(1 for claim in claims if not claim.is_publishable()),
        )
        verifier_cache_before = provider_cache_stats(verifier)
        try:
            review_result = model_review_publishable_claims(
                display_claims,
                verifier,
                model=verifier_model or config.models.verifier,
                topic_id=topic.id,
                queries=topic.queries,
                readings=display_readings,
                artifacts=deep_artifacts,
                analysis_claims=claims,
                fact_review=fact_review if verified_facts else None,
                require_fact_receipts=report_language == "zh",
                required_coverage=required_coverage,
                allow_partial_prose=allow_local_partial and verified_facts,
            )
            display_claims = review_result.claims
            display_readings = review_result.readings
            claims = reviewed_analysis_claims(claims, display_claims)
            if report_language != "zh":
                readings = display_readings
            model_findings = review_result.findings
            model_feedback = review_result.raw_feedback
            verification_actions = review_result.actions
            verifier_reviewed_count = review_result.reviewed_count
            if review_result.missing_coverage or review_result.unconfirmed_results:
                write_text(run_dir / "final_review.json", review_result.raw_feedback or "{}")
                for reading in display_readings:
                    url = reading.source_url
                    if blocked := review_result.unconfirmed_results.get(url):
                        gaps = gaps_by_url.setdefault(url, {})
                        gaps["missing_result_ids"] = gaps.get("missing_result_ids", ()) + tuple(
                            sorted(blocked))
                    if url not in review_result.missing_coverage:
                        continue
                    gaps = gaps_by_url.setdefault(url, {})
                    if ids := review_result.missing_coverage[url]:
                        gaps["uncovered_claim_ids"] = tuple(ids)
                    prose, _ = public_explanation(reading.reader_explanation, display_claims,
                                                  source_url=url, include_fallbacks=False)
                    if not any(prose.values()):
                        excluded.add(url)
                        gaps["final_prose_sections"] = tuple(review_result.omitted_sections[url])
                write_json(run_dir / "publication_gaps.json", gaps_by_url)
                display_readings = [r for r in display_readings if r.source_url not in excluded]
                display_claims = [c for c in display_claims
                                  if not any(a.source_url in excluded for a in c.evidence)]
        except AnalysisError as exc:
            progress.record(
                "verifier",
                "failed",
                provider=verifier.name,
                model=verifier_model or config.models.verifier,
                error_type=type(exc).__name__,
                error=str(exc),
            )
            write_failed_run(run_dir, manifest, "verifier", verifier.name,
                              verifier_model or config.models.verifier, exc)
            raise
        findings.extend(model_findings)
        claims, post_model_policy_findings = rule_based_review(claims)
        findings.extend(post_model_policy_findings)
        progress.record(
            "verifier",
            "succeeded",
            provider=verifier.name,
            model=verifier_model or config.models.verifier,
            publishable_claim_count=sum(1 for claim in claims if claim.is_publishable()),
            action_count=len(verification_actions),
            verifier_input_count=review_result.reviewed_count,
            verifier_skipped_claim_count=review_result.skipped_count,
            **provider_cache_delta(verifier_cache_before, verifier),
        )

    # Curate the same reviewed source pool for both local previews and complete reports.
    public_claim_counts = _publishable_claim_counts_by_url(display_claims)
    public_deep_sources = [
        source for source in selected_deep_candidates if public_claim_counts.get(source.url, 0)
    ]
    report_source_pool = {
        source.url: source for source in [*reportable_candidates, *public_deep_sources]
        if source.url not in excluded
    }
    duplicate_urls = frozenset(
        url for url, status in deep_reading_status_by_url.items() if status == "deduped_duplicate"
    )
    public_reportable_candidates = select_public_report_sources(
        list(report_source_pool.values()), selected_deep_candidates, topic=topic,
        listed_titles=listed_titles, duplicate_urls=duplicate_urls,
    )
    # Reviewed prose replaces the gist. Generate the rest directly in the report language.
    reviewed_urls = {source.url for source in public_deep_sources} if verified_facts else set()
    gist_sources = [s for s in public_reportable_candidates if s.url not in reviewed_urls]
    if gist_sources:
        progress.record(
            "source_gist",
            "started",
            source_count=len(gist_sources),
            provider=gist_provider.name if gist_provider is not None else "local",
            model=gist_model or config.models.scout,
        )
        gist_cache_before = provider_cache_stats(gist_provider)
        try:
            gist_sources = attach_source_gists(
                gist_sources,
                provider=gist_provider,
                model=gist_model or config.models.scout,
                language=report_language,
            )
        except AnalysisError as exc:
            progress.record(
                "source_gist",
                "failed",
                provider=gist_provider.name if gist_provider is not None else "local",
                model=gist_model or config.models.scout,
                error_type=type(exc).__name__,
                error=str(exc),
            )
            raise
        gist_cache_delta = provider_cache_delta(gist_cache_before, gist_provider)
        progress.record(
            "source_gist",
            "completed",
            source_count=len(gist_sources),
            **gist_cache_delta,
        )
    display_sources = _replace_candidates(public_reportable_candidates, gist_sources)
    display_deep_sources = _replace_candidates(selected_deep_candidates, gist_sources)

    if gaps_by_url:
        by_url = {source.url: source for source in selected_deep_candidates}
        preview = build_daily_draft(topic_id, display_sources, display_claims,
            language=report_language, readings=display_readings,
            deep_read_sources=[by_url[r.source_url] for r in display_readings],
            pdf_digests_by_url=pdf_digests_by_url,
            reviewed_prose_only=True)
        filename = "publication_gaps.json"
        if preview.metadata.get("deep_read_count", 0):
            filename = "local_review_preview.md"
            reasons = {
                "method_flow": "方法流程未完整核实",
                "missing_result_ids": "实验比较依据不足",
                "invalid_result_bindings": "实验比较的事实引用无效",
                "unscoped_evaluation_claim_ids": "实验口径未核实",
                "uncovered_claim_ids": "终审通过的正文未完整交代必要条件",
                "final_prose_sections": "没有正文通过终审",
            }
            notices = {
                url: ("未纳入精读" if url in excluded else "部分保留")
                + f"：{by_url[url].title or url}（{'、'.join(reasons[k] for k in gaps)}）"
                for url, gaps in gaps_by_url.items()
            }
            notes = "\n".join(f"- {title}：{url}" for url, title in notices.items())
            write_text(run_dir / filename, "# 本地核验预览（不可投递）\n\n"
                + render_markdown(preview) + "\n\n## 核验缺口\n\n" + notes + "\n")
            if allow_local_partial:
                manifest.metadata["discovery"] = discovery.summary()
                _write_partial_daily(run_dir, manifest, preview, list(notices.values()))
                progress.record("artifacts", "completed", partial=True)
                return run_dir
        message = f"Incomplete experimental evidence or evaluation scope; see {filename}."
        exc = AnalysisError(message)
        progress.record("artifacts", "failed", scope="publication_coverage", error=message)
        write_failed_run(run_dir, manifest, "compose", None, None, exc)
        raise exc

    figures_by_source_url, figure_findings = _extract_deep_read_figures(
        deep_artifacts,
        claims,
        run_dir / "figures",
        figure_extractor=figure_extractor or extract_paper_figures,
    )
    findings.extend(figure_findings)
    web_search_summary = _web_search_summary(
        candidates,
        selected_deep_candidates,
        duplicate_count=discovery.duplicate_count,
        diagnostics=discovery.connector_diagnostics.get("web_search"),
    )
    public_deep_families = SourceFamilies()
    for source in public_deep_sources:
        public_deep_families.add(source, source_family_keys(source))
    seen_sources = [
        source for source in history_report["omitted_seen_sources"]
        if not public_deep_families.match(source["family_keys"])
    ]

    manifest = replace(
        manifest,
        source_count=len(candidates),
        claim_count=len(claims),
        publishable_claim_count=sum(1 for claim in claims if claim.is_publishable()),
        metadata={
            **manifest.metadata,
            "query_expansion": discovery.query_expansions,
            "research_plan": {
                "paper_query_count": len(research_plan.paper_queries),
                "web_query_count": len(research_plan.web_queries),
            },
            "discovery": {
                "stage_counts": discovery.stage_counts,
                "provider_counts": discovery.provider_counts,
                "duplicate_count": discovery.duplicate_count,
                "connector_diagnostics": discovery.connector_diagnostics,
                "trusted_domains": config.discovery.trusted_domains,
            },
            "web_search": web_search_summary,
            "relevance": {
                "relevant_count": len(relevant_candidates),
                "needs_review_count": _relevance_count(candidates, "needs_review"),
                "irrelevant_count": _relevance_count(candidates, "irrelevant"),
            },
            "source_history": {
                "counts": history_report["counts"],
                "reportable_count": len(reportable_candidates),
                "public_reportable_count": len(public_reportable_candidates),
                "omitted_seen_count": len(history_report["omitted_seen_sources"]),
            },
            "quality_gate": paper_coverage,
            "deep_reading": {
                "source_intent": topic.source_intent,
                "selected_count": len(selected_deep_candidates),
                "reading_count": len(readings),
                "deep_claim_count": len(deep_claims),
            },
            "anchor_repair": {
                "resolution_count": len(anchor_resolutions),
                "repair_attempt_count": len(anchor_repairs),
                "accepted_count": sum(
                    1 for repair in anchor_repairs if repair.status == "accepted"
                ),
            },
            "figures": {
                "selected_count": sum(len(value) for value in figures_by_source_url.values()),
            },
            "analysis_language": ANALYSIS_LANGUAGE,
            "report_language": report_language,
            "localization": {
                "attempt_count": len(localization_attempts),
                "status": localization_status_from_attempts(localization_attempts),
            },
        },
    )
    progress.record("artifacts", "started")
    try:
        update_manifest(run_dir, manifest)
        write_json(run_dir / "research_plan.json", research_plan_to_dict(research_plan))
        write_json(run_dir / "web_search_summary.json", web_search_summary)
        write_json(run_dir / "wide_scan.json", build_wide_scan(candidates))
        artifacts = _merge_artifacts(summary_artifacts, deep_artifacts)
        write_jsonl(
            run_dir / "artifacts.jsonl",
            [dataclass_to_dict(artifact) for artifact in artifacts],
        )
        write_jsonl(
            run_dir / "readings.jsonl",
            [reading_to_dict(reading) for reading in readings],
        )
        write_jsonl(run_dir / "anchor_resolution.jsonl", anchor_resolutions)
        write_jsonl(run_dir / "anchor_repair.jsonl", anchor_repairs)
        write_claims(run_dir / "deep_claims.jsonl", deep_claims)
        write_claims(run_dir / "claims.jsonl", claims)
        write_evidence(run_dir / "evidence.jsonl", claims)
        write_jsonl(run_dir / "review_findings.jsonl", findings)
        write_jsonl(run_dir / "verification_actions.jsonl", verification_actions)
        write_jsonl(
            run_dir / "figures.jsonl",
            [
                figure
                for figures in figures_by_source_url.values()
                for figure in figures
            ],
        )
        if report_language == "zh":
            write_jsonl(
                run_dir / "localized_readings.jsonl",
                [reading_to_dict(reading) for reading in display_readings],
            )
            write_jsonl(run_dir / "localization_attempts.jsonl", localization_attempts)
        draft = build_daily_draft(
            topic_id,
            display_sources,
            display_claims,
            language=report_language,
            readings=display_readings,
            deep_read_sources=display_deep_sources,
            pdf_digests_by_url=pdf_digests_by_url,
            seen_sources=seen_sources,
            figures_by_source_url=figures_by_source_url,
            reviewed_prose_only=verified_facts,
        )
        outcome_fields = {}
        if deep_required:
            outcome = assess_research_outcome(
                eligible_count=sum(s.url not in duplicate_urls for s in deep_candidate_pool),
                deep_read_count=int(draft.metadata["deep_read_count"]),
                publishable_claim_count=sum(1 for claim in claims if claim.is_publishable()),
                discovery_failed=any(
                    finding.metadata.get("kind") in {"discovery_failed", "web_search_query_failed"}
                    for finding in discovery.findings
                ) or any(
                    isinstance(details, dict) and bool(details.get("failed_query_count"))
                    for details in discovery.connector_diagnostics.values()
                ),
                reading_statuses=deep_reading_status_by_url.values(),
                verifier_reviewed_count=verifier_reviewed_count,
            )
            draft = apply_research_outcome(draft, outcome)
            outcome_fields = {"research_outcome": outcome}
            manifest = replace(manifest, metadata={**manifest.metadata, **outcome_fields})
            update_manifest(run_dir, manifest)
        explanation_audit = draft.metadata.get("explanation_audit", {})
        if isinstance(explanation_audit, dict):
            dropped_count = int(explanation_audit.get("dropped_count", 0) or 0)
            fallback_count = int(
                explanation_audit.get("fallback_section_count", 0) or 0
            )
            progress.record(
                "explanation_policy",
                "warning" if dropped_count else "passed",
                **explanation_audit,
            )
            if dropped_count or fallback_count:
                findings.append(
                    ReviewFinding(
                        severity="warning" if dropped_count else "info",
                        message="Public explanation policy filtered reader prose."
                        + (" Verified atomic-claim fallbacks were used." if fallback_count else ""),
                        metadata={
                            "kind": "public_explanation_policy",
                            **explanation_audit,
                        },
                    )
                )
                write_jsonl(run_dir / "review_findings.jsonl", findings)
        write_json(run_dir / "article_draft.json", dataclass_to_dict(draft))
        write_text(
            run_dir / "synthesis_outline.md",
            render_synthesis_outline(topic_id, reportable_candidates, claims, readings),
        )
        daily_markdown = render_markdown(draft)
        wechat_html = render_wechat_html(draft)
        style_findings = [
            *audit_public_writing_text(
                daily_markdown,
                target="daily.md",
                language=report_language,
            ),
            *audit_public_writing_text(
                wechat_html,
                target="wechat.html",
                language=report_language,
            ),
        ]
        if style_findings:
            findings.extend(style_findings)
            write_jsonl(run_dir / "review_findings.jsonl", findings)
            progress.record(
                "public_style",
                "warning",
                warning_count=len(style_findings),
                language=report_language,
            )
        else:
            progress.record("public_style", "passed", language=report_language)
        write_text(run_dir / "daily.md", daily_markdown)
        write_text(run_dir / "wechat.html", wechat_html)
        if verified_facts:
            deep_reads = [s for s in draft.sections if s.metadata.get("kind") == "deep_reads"]
            deep_reading_report = render_markdown(replace(
                draft, title="深度阅读报告", lede="", sections=deep_reads,
            ))
        else:
            deep_reading_report = render_deep_reading_report(
                display_readings, display_claims, language=report_language,
            )
        write_text(run_dir / "deep_reading.md", deep_reading_report)
        write_text(
            run_dir / "review_report.md",
            render_review_report(
                findings,
                model_feedback=model_feedback,
                verification_actions=verification_actions,
                reader_attempts=reader_attempts,
            ),
        )
        # Curation can hide a failed attempt behind a same-title source.
        included = {source.url for source in public_reportable_candidates}
        history_sources = public_reportable_candidates + [
            source for source in deep_candidate_pool
            if source.url not in included
            and deep_reading_status_by_url.get(source.url) in FAILED_READ_STATUSES
        ]
        try:
            daily_outcome_report = append_source_history_outcomes(
                root,
                topic.id,
                history_sources,
                run_id=manifest.run_id,
                event="daily_outcome",
                outcome_by_url=_daily_outcomes_by_url(
                    history_sources,
                    selected_deep_candidates,
                    deep_reading_status_by_url,
                    included=included,
                    publishable_claim_count_by_url=_publishable_claim_counts_by_url(claims),
                ),
            )
        except OSError as exc:
            message = (
                "The report completed, but source history could not be updated; "
                "a source may be reported again on the next run."
            )
            findings.append(
                ReviewFinding(
                    severity="warning",
                    message=message,
                    metadata={
                        "kind": "source_history_write",
                        "error_type": type(exc).__name__,
                    },
                )
            )
            daily_outcome_report = {
                "status": "failed",
                "error_type": type(exc).__name__,
                "error": redact_text(str(exc))[:300],
            }
            progress.record(
                "history",
                "warning",
                error_type=type(exc).__name__,
                error=str(exc),
            )
            write_jsonl(run_dir / "review_findings.jsonl", findings)
            write_text(
                run_dir / "review_report.md",
                render_review_report(
                    findings,
                    model_feedback=model_feedback,
                    verification_actions=verification_actions,
                    reader_attempts=reader_attempts,
                ),
            )
        history_report = {
            **history_report,
            "daily_outcome": daily_outcome_report,
        }
        write_json(run_dir / "source_history_report.json", history_report)
        write_json(
            run_dir / "summary.json",
            {
                "run_dir": str(run_dir),
                "source_count": len(candidates),
                "relevant_source_count": len(relevant_candidates),
                "reportable_source_count": len(reportable_candidates),
                "public_reportable_source_count": len(public_reportable_candidates),
                "publishable_claim_count": sum(
                    1 for claim in claims if claim.is_publishable()
                ),
                **outcome_fields,
            },
        )
        progress.record(
            "artifacts",
            "completed",
            source_count=len(candidates),
            publishable_claim_count=sum(1 for claim in claims if claim.is_publishable()),
        )
        progress.record("run", "completed")
        write_json(run_dir / "runtime_summary.json", {
            **build_runtime_summary(progress.events), **outcome_fields,
        })
    except (OSError, TypeError, ValueError, ResearchRadarError) as exc:
        progress.record(
            "artifacts",
            "failed",
            error_type=type(exc).__name__,
            error=str(exc),
        )
        raise
    return run_dir


def _write_partial_daily(
    run_dir: Path, manifest: RunManifest, preview: ArticleDraft, notices: list[str],
) -> None:
    """Save the reviewed subset without a publishing draft or source-history update."""
    note = f"部分完成。{'；'.join(notices)}"
    draft = replace(preview, lede=note, digest=note[:120],
                    metadata={**preview.metadata, "partial": True})
    write_text(run_dir / "local_review_preview.html", render_wechat_html(draft))
    write_json(run_dir / "local_review_preview.json", draft)
    update_manifest(run_dir, replace(
        manifest, metadata={**manifest.metadata, "partial": True},
        source_count=draft.metadata["source_count"], claim_count=len(draft.claims),
        publishable_claim_count=len(draft.claims),
    ))


def _relevance_count(candidates: list[SourceCandidate], status: str) -> int:
    return sum(
        1
        for candidate in candidates
        if candidate.metadata.get("relevance", {}).get("status") == status
    )


def _daily_outcomes_by_url(
    candidates: list[SourceCandidate],
    selected_deep_candidates: list[SourceCandidate],
    deep_reading_status_by_url: dict[str, str],
    *,
    included: set[str],
    publishable_claim_count_by_url: dict[str, int],
) -> dict[str, dict[str, object]]:
    selected_urls = {candidate.url for candidate in selected_deep_candidates}
    return {
        candidate.url: {
            "daily_included": candidate.url in included,
            "selected_for_deep_reading": candidate.url in selected_urls,
            "deep_reading_status": deep_reading_status_by_url.get(
                candidate.url,
                "not_selected",
            ),
            "publishable_claim_count": publishable_claim_count_by_url.get(candidate.url, 0),
        }
        for candidate in candidates
    }


def _publishable_claim_counts_by_url(claims: list[Claim]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for claim in claims:
        if not claim.is_publishable():
            continue
        source_urls = {anchor.source_url for anchor in claim.evidence if anchor.source_url}
        for source_url in source_urls:
            counts[source_url] = counts.get(source_url, 0) + 1
    return counts


def _write_localization_failed_daily(
    run_dir: Path,
    manifest: RunManifest,
    progress: ProgressWriter,
    attempts: list[object],
    *,
    status: str,
) -> None:
    message = (
        "Chinese report localization failed for at least one display chunk; "
        "public zh artifacts were not written."
    )
    progress.record(
        "localization",
        "failed",
        status_detail=status,
        error_type="AnalysisError",
        error=message,
    )
    failure = {
        "stage": "localization",
        "error_type": "AnalysisError",
        "message": message,
        "status": status,
    }
    update_manifest(
        run_dir,
        replace(
            manifest,
            metadata={
                **manifest.metadata,
                "localization": {
                    "attempt_count": len(attempts),
                    "status": status,
                },
                "failure": failure,
            },
        ),
    )
    write_jsonl(run_dir / "localization_attempts.jsonl", attempts)
    write_json(run_dir / "localization_error.json", failure)
    write_json(run_dir / "runtime_summary.json", build_runtime_summary(progress.events))


def _web_search_summary(
    candidates: list[SourceCandidate],
    selected_deep_candidates: list[SourceCandidate],
    *,
    duplicate_count: int,
    diagnostics: object = None,
) -> dict[str, object]:
    web_candidates = [
        candidate
        for candidate in candidates
        if candidate.source_name == "web_search" or candidate.metadata.get("search_provider")
    ]
    provider_counts: dict[str, int] = {}
    for candidate in web_candidates:
        provider = str(candidate.metadata.get("search_provider") or candidate.source_name)
        provider_counts[provider] = provider_counts.get(provider, 0) + 1
    selected_urls = {candidate.url for candidate in selected_deep_candidates}
    summary: dict[str, object] = {
        "candidate_count": len(web_candidates),
        "provider_counts": provider_counts,
        "canonical_paper_count": sum(
            1 for candidate in web_candidates if candidate.source_type == SourceType.PAPER
        ),
        "canonical_repository_count": sum(
            1 for candidate in web_candidates if candidate.source_type == SourceType.REPOSITORY
        ),
        "generic_web_count": sum(
            1 for candidate in web_candidates if candidate.source_type == SourceType.WEB
        ),
        "discovery_duplicate_count": duplicate_count,
        "selected_deep_sources": [
            {
                "title": candidate.title,
                "url": candidate.url,
                "source_type": candidate.source_type.value,
            }
            for candidate in web_candidates
            if candidate.url in selected_urls
        ],
        "filtered_web_noise_examples": _filtered_web_noise_examples(web_candidates),
    }
    if isinstance(diagnostics, dict):
        summary.update(
            {
                "query_count": diagnostics.get("query_count", 0),
                "successful_query_count": diagnostics.get("successful_query_count", 0),
                "failed_query_count": diagnostics.get("failed_query_count", 0),
                "slow_query_count": diagnostics.get("slow_query_count", 0),
                "timeout_seconds": diagnostics.get("timeout_seconds"),
                "elapsed_seconds": diagnostics.get("elapsed_seconds"),
                "query_diagnostics": diagnostics.get("queries", []),
            }
        )
    return summary


def _filtered_web_noise_examples(candidates: list[SourceCandidate]) -> list[dict[str, str]]:
    examples: list[dict[str, str]] = []
    for candidate in candidates:
        relevance = candidate.metadata.get("relevance", {})
        status = str(relevance.get("status", "unknown"))
        if status == "relevant":
            continue
        examples.append(
            {
                "title": candidate.title,
                "url": candidate.url,
                "status": status,
                "reason": str(relevance.get("reason") or ""),
            }
        )
        if len(examples) >= 5:
            break
    return examples


def _apply_daily_report_gate(
    candidates: list[SourceCandidate],
    topic: TopicConfig,
) -> tuple[list[SourceCandidate], list[ReviewFinding]]:
    gated: list[SourceCandidate] = []
    findings: list[ReviewFinding] = []
    for candidate in candidates:
        reason = _daily_report_suppression_reason(candidate, topic)
        if reason is None:
            gated.append(candidate)
            continue
        gated_candidate = replace(
            candidate,
            metadata={
                **candidate.metadata,
                "daily_report_gate": {
                    "status": "suppressed",
                    "reason": reason,
                },
            },
        )
        gated.append(gated_candidate)
        if (
            candidate.metadata.get("relevance", {}).get("status") == "relevant"
            and is_reportable_source(candidate)
        ):
            findings.append(
                ReviewFinding(
                    severity="info",
                    message=f"Daily report gate suppressed source: {reason}",
                    claim_text=candidate.title,
                    metadata={
                        "kind": "daily_report_gate",
                        "source_url": candidate.url,
                        "reason": reason,
                    },
                )
            )
    return gated, findings


def _daily_report_suppression_reason(
    candidate: SourceCandidate,
    topic: TopicConfig,
) -> str | None:
    if topic.source_intent != "research_brief":
        return None
    role = candidate.metadata.get("source_role", {}).get("role")
    if candidate.source_type.value == "repository" and role == "survey_or_list":
        return "research brief excludes repository resource lists"
    return None


def _passes_daily_report_gate(candidate: SourceCandidate) -> bool:
    return candidate.metadata.get("daily_report_gate", {}).get("status") != "suppressed"


def _deep_selection_findings(
    candidates: list[SourceCandidate],
    selected: list[SourceCandidate],
    *,
    source_intent: str,
    deep_reading_status_by_url: dict[str, str] | None = None,
) -> list[ReviewFinding]:
    selected_urls = {candidate.url for candidate in selected}
    status_map = deep_reading_status_by_url or {}
    findings: list[ReviewFinding] = []
    for candidate in candidates:
        source_role = candidate.metadata.get("source_role", {})
        centrality = candidate.metadata.get("source_centrality", {})
        dedupe = candidate.metadata.get("deep_selection_dedupe", {})
        selected_text = "selected" if candidate.url in selected_urls else "not selected"
        deep_status = status_map.get(candidate.url, "not_attempted")
        severity = "info"
        if selected_text == "selected" and source_role.get("role") == "survey_or_list":
            severity = "warning"
        findings.append(
            ReviewFinding(
                severity=severity,
                message=(
                    "Deep-read source selection "
                    f"{selected_text}: role={source_role.get('role')}, "
                    f"priority={source_role.get('deep_read_priority')}, "
                    f"score={source_selection_score(candidate, source_intent=source_intent):.3f}, "
                    f"centrality={centrality.get('score')}, "
                    f"dedupe={dedupe.get('status')}, "
                    f"intent={source_intent}, "
                    f"deep_status={deep_status}, "
                    f"reason={source_role.get('reason')}; "
                    f"centrality_reason={centrality.get('reason')}"
                ),
                claim_text=candidate.title,
                metadata={
                    "kind": "deep_source_selection",
                    "source_url": candidate.url,
                    "selected": candidate.url in selected_urls,
                    "role": source_role.get("role"),
                    "deep_read_priority": source_role.get("deep_read_priority"),
                    "centrality_score": centrality.get("score"),
                    "centrality_reason": centrality.get("reason"),
                    "selection_score": source_selection_score(
                        candidate,
                        source_intent=source_intent,
                    ),
                    "source_intent": source_intent,
                    "attempted_for_deep_reading": deep_status
                    not in {"not_attempted", "deduped_duplicate"},
                    "deep_reading_status": deep_status,
                    "deep_selection_family_key": dedupe.get("family_key"),
                    "deep_selection_family_keys": dedupe.get("family_keys", []),
                    "deep_selection_dedupe_status": dedupe.get("status"),
                    "deduped_as_url": dedupe.get("deduped_as_url"),
                    "deduped_as_title": dedupe.get("deduped_as_title"),
                    "skip_reason": dedupe.get("skip_reason"),
                },
            )
        )
    return findings


def _mark_successful_duplicate_statuses(
    candidates: list[SourceCandidate],
    selected: SourceFamilies,
    statuses: dict[str, str],
) -> None:
    for candidate in candidates:
        if candidate.url in statuses:
            continue
        dedupe = candidate.metadata.get("deep_selection_dedupe", {})
        if dedupe.get("status") == "duplicate" and selected.match(source_family_keys(candidate)):
            statuses[candidate.url] = "deduped_duplicate"


def _quality_gate_findings(paper_coverage: dict[str, object]) -> list[ReviewFinding]:
    if paper_coverage.get("status") == "pass":
        return []
    return [
        ReviewFinding(
            severity="warning",
            message=f"Research quality gate degraded run: {paper_coverage.get('reason')}",
            metadata={
                "kind": "research_quality_gate",
                "status": paper_coverage.get("status"),
                "reason": paper_coverage.get("reason"),
            },
        )
    ]


def _replace_candidates(
    candidates: list[SourceCandidate],
    replacements: list[SourceCandidate],
) -> list[SourceCandidate]:
    by_url = {candidate.url: candidate for candidate in replacements}
    return [by_url.get(candidate.url, candidate) for candidate in candidates]


def _daily_claims(
    *,
    deep_required: bool,
    selected_deep_candidates: list[SourceCandidate],
    readings: list[object],
    deep_claims: list[Claim],
    summary_artifacts: list[Artifact],
) -> tuple[list[Claim], list[ReviewFinding]]:
    if not deep_required:
        return heuristic_claims(summary_artifacts), []
    if deep_claims:
        return deep_claims, []
    return [], [
        ReviewFinding(
            severity="error",
            message=(
                "Deep reading was required, but no validated deep-reading claims were "
                "produced; heuristic fallback is disabled for this run."
            ),
            metadata={
                "kind": "deep_reading_required_but_missing",
                "selected_count": len(selected_deep_candidates),
                "reading_count": len(readings),
                "deep_claim_count": len(deep_claims),
            },
        )
    ]


def _extract_deep_read_figures(
    deep_artifacts: list[Artifact],
    claims: list[Claim],
    figure_dir: Path,
    *,
    figure_extractor: FigureExtractor | None = None,
) -> tuple[dict[str, list[dict[str, object]]], list[ReviewFinding]]:
    figures_by_source_url: dict[str, list[dict[str, object]]] = {}
    findings: list[ReviewFinding] = []
    for artifact in deep_artifacts:
        if not artifact.artifact_path:
            continue
        try:
            figures = (figure_extractor or extract_paper_figures)(artifact, figure_dir, claims)
        except FigureExtractionError as exc:
            findings.append(
                ReviewFinding(
                    severity="info",
                    message=f"Figure extraction skipped: {exc}",
                    claim_text=artifact.source.title,
                    metadata={
                        "kind": "figure_extraction_skipped",
                        "source_url": artifact.source.url,
                    },
                )
            )
            continue
        if figures:
            figures_by_source_url[artifact.source.url] = [
                figure.to_dict() for figure in figures
            ]
    return figures_by_source_url, findings


def _merge_artifacts(
    summary_artifacts: list[Artifact],
    deep_artifacts: list[Artifact],
) -> list[Artifact]:
    deep_urls = {artifact.source.url for artifact in deep_artifacts}
    return [
        *deep_artifacts,
        *[artifact for artifact in summary_artifacts if artifact.source.url not in deep_urls],
    ]


def _anchor_repair_target_count(repairs: list[AnchorRepairAttempt]) -> int:
    return sum(1 for repair in repairs if repair.status != "skipped")


def _anchor_repair_skipped_count(repairs: list[AnchorRepairAttempt]) -> int:
    return sum(1 for repair in repairs if repair.status == "skipped")
