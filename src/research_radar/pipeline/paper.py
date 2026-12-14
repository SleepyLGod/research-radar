"""Single-paper golden-smoke pipeline."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from urllib.parse import urlparse

from research_radar.analysis.anchor_repair import AnchorRepairAttempt
from research_radar.analysis.deep_reading import run_artifact_deep_reading
from research_radar.analysis.fact_revision import revise_publication_facts
from research_radar.analysis.figures import PdfPageBboxReader
from research_radar.analysis.localization import (
    localization_failed,
    localization_status_from_attempts,
    localize_report_content,
)
from research_radar.analysis.method_flow import MethodFlow, method_claim_ids, reviewed_method_flow
from research_radar.analysis.model_cache import (
    merge_cache_deltas,
    provider_cache_delta,
    provider_cache_stats,
)
from research_radar.analysis.paper_reading import (
    PaperReading,
    reading_to_dict,
    render_deep_reading_report,
)
from research_radar.analysis.paper_sections import (
    build_paper_sections,
    build_reading_packet,
    render_reading_packet,
)
from research_radar.analysis.providers import LLMProvider
from research_radar.analysis.public_style import audit_public_writing_text
from research_radar.analysis.reader_input import ReaderInputError
from research_radar.analysis.reading_review import PublicationReadingPlan, plan_publication_reading
from research_radar.analysis.review import (
    fact_is_reviewed,
    model_review_publishable_claims,
    review_publication_facts,
    reviewed_analysis_claims,
    rule_based_review,
)
from research_radar.compose.draft import build_paper_draft
from research_radar.compose.paper import render_paper_brief
from research_radar.compose.wechat import render_wechat_html
from research_radar.config import AppConfig, TopicConfig
from research_radar.discovery.dedupe import arxiv_paper_id, local_pdf_digest, openreview_id
from research_radar.evidence.ledger import write_claims, write_evidence
from research_radar.exceptions import AnalysisError, ResearchRadarError
from research_radar.ingestion.public_pdf import ingest_local_pdf, ingest_public_pdf
from research_radar.ingestion.router import ingest_source
from research_radar.models import Claim, RunManifest, SourceCandidate, SourceType, dataclass_to_dict
from research_radar.pipeline.progress import ProgressListener, ProgressWriter
from research_radar.pipeline.reporting import failure_route, render_review_report, write_failed_run
from research_radar.pipeline.runtime import build_runtime_summary
from research_radar.storage.files import ensure_dir, write_json, write_jsonl, write_text
from research_radar.storage.runs import make_run_id

ANALYSIS_LANGUAGE = "en"


def run_paper(
    root: Path,
    config: AppConfig,
    topic_id: str,
    url: str,
    reader: LLMProvider,
    *,
    model: str,
    verifier: LLMProvider | None = None,
    verifier_model: str | None = None,
    anchor_repair_provider: LLMProvider | None = None,
    anchor_repair_model: str | None = None,
    localizer: LLMProvider | None = None,
    localization_model: str | None = None,
    language: str | None = None,
    app_report: bool = False,
    page_reader: PdfPageBboxReader | None = None,
    progress_listener: ProgressListener | None = None,
) -> Path:
    """Run the single-paper pipeline and return the run directory."""

    topic = config.topic(topic_id)
    report_language = language or topic.report_language
    if report_language == "zh" and (localizer is None or localization_model is None):
        raise ResearchRadarError(
            "Chinese report localization requires a localization provider and model."
        )
    digest = local_pdf_digest(url) if app_report else None
    source = SourceCandidate(
        url=url, title=f"PDF · {digest[:12]}", source_name="local_pdf",
        source_type=SourceType.PAPER, score=1.0,
    ) if digest else build_direct_paper_source(url)
    run_dir, manifest = _create_paper_run_dir(root, topic, source)
    progress = ProgressWriter(run_dir / "run_progress.jsonl", listener=progress_listener)
    progress.record("run", "created", topic_id=topic_id, mode="paper")
    progress.record("ingestion", "started", source_title=source.title, source_url=source.url)
    try:
        if digest:
            artifact = ingest_local_pdf(source, root)
        else:
            ingest = ingest_public_pdf if app_report else ingest_source
            artifact = ingest(source, run_dir / "artifacts")
    except ResearchRadarError as exc:
        progress.record("ingestion", "failed", error_type=type(exc).__name__, error=str(exc))
        write_failed_run(run_dir, manifest, "ingestion", None, None, exc)
        raise
    progress.record(
        "ingestion",
        "succeeded",
        source_title=source.title,
        source_url=source.url,
        content_type=artifact.content_type,
    )
    paper_sections = build_paper_sections(artifact)
    reading_packet = build_reading_packet(artifact, sections=paper_sections)
    write_jsonl(run_dir / "paper_reading_inputs.jsonl", [
        {"source_url": source.url, **dataclass_to_dict(reading_packet)},
    ])
    progress.record(
        "reader",
        "started",
        source_title=source.title,
        source_url=source.url,
        provider=reader.name,
        model=model,
        analysis_language=ANALYSIS_LANGUAGE,
        report_language=report_language,
    )
    reader_cache_before = provider_cache_stats(reader)
    repair_cache_before = provider_cache_stats(anchor_repair_provider)
    try:
        deep_result = run_artifact_deep_reading(
            artifact,
            reader,
            page_reader=page_reader,
            model=model,
            area_context=_area_context(topic),
            language=ANALYSIS_LANGUAGE,
            packet=reading_packet,
            anchor_repair_provider=anchor_repair_provider,
            anchor_repair_model=anchor_repair_model,
            facts_only=report_language == "zh",
        )
    except ResearchRadarError as exc:
        progress.record(
            "reader",
            "failed",
            source_title=source.title,
            source_url=source.url,
            provider=reader.name,
            model=model,
            error_type=type(exc).__name__,
            error=str(exc),
        )
        if isinstance(exc, ReaderInputError):
            write_jsonl(run_dir / "paper_reading_inputs.jsonl", [{
                "source_url": source.url, **dataclass_to_dict(reading_packet),
                "input_budget": exc.audit,
            }])
        write_failed_run(run_dir, manifest, "reader", reader.name, model, exc)
        raise
    reader_cache_delta = merge_cache_deltas(
        provider_cache_delta(reader_cache_before, reader),
        provider_cache_delta(repair_cache_before, anchor_repair_provider),
    )
    progress.record(
        "reader",
        "succeeded",
        source_title=source.title,
        source_url=source.url,
        provider=reader.name,
        model=model,
        analysis_language=ANALYSIS_LANGUAGE,
        report_language=report_language,
        claim_count=len(deep_result.claims),
        anchor_repair_target_count=_anchor_repair_target_count(deep_result.anchor_repairs),
        anchor_repair_skipped_count=_anchor_repair_skipped_count(deep_result.anchor_repairs),
        **reader_cache_delta,
    )
    artifact = deep_result.artifact or artifact
    reading = deep_result.reading
    claims = deep_result.claims
    findings = deep_result.findings
    review_provider = verifier or reader
    review_model = verifier_model or model
    verified_facts = report_language == "zh" and bool(reading.claim_units)
    required_coverage = None
    gaps: dict[str, tuple[str, ...]] = {}
    if verified_facts:
        write_jsonl(run_dir / "readings.jsonl", [reading_to_dict(reading)])
        progress.record("verifier", "started", scope="facts", provider=review_provider.name,
                        model=review_model)
        write_claims(run_dir / "reader_claims.jsonl", claims)
        try:
            fact_review = review_publication_facts(claims, review_provider, model=review_model,
                readings=[reading], artifacts=[artifact], topic_id=topic.id, queries=topic.queries)
            fact_review = revise_publication_facts(fact_review, reader, model=model,
                verifier=review_provider, verifier_model=review_model, artifacts=[artifact],
                topic_id=topic.id, queries=topic.queries)
            if fact_review.revision_audit is not None:
                write_json(run_dir / "fact_revision.json", fact_review.revision_audit)
        except ResearchRadarError as exc:
            stage, failed_provider, failed_model = failure_route(
                exc, "verifier", review_provider.name, review_model)
            progress.record(stage, "failed", scope="facts", provider=failed_provider,
                            model=failed_model, error=str(exc))
            write_failed_run(run_dir, manifest, stage, failed_provider, failed_model, exc)
            raise
        claims = fact_review.claims
        reading = fact_review.readings[0]
        findings.extend(fact_review.findings)
        write_claims(run_dir / "fact_claims.jsonl", claims)
        write_text(run_dir / "fact_review.json", fact_review.raw_feedback or "{}")
        progress.record("verifier", "succeeded", scope="facts",
                        reviewed_count=fact_review.reviewed_count)
        reviewed = [claim for claim in claims if fact_is_reviewed(claim)]
        plan = plan_publication_reading(reviewed, reading, source_claims=claims)
        gaps = plan.gaps
        scoped_reading, scoped_claims, coverage = _scope_paper_publication(
            reading, reviewed, plan, gaps,
        )
        required_coverage = {reading.source_url: coverage}
        if gaps:
            reading, claims = scoped_reading, scoped_claims
            write_json(run_dir / "publication_gaps.json", {reading.source_url: gaps})
            if not claims:
                exc = AnalysisError("No reviewed content remains; see publication_gaps.json.")
                write_failed_run(run_dir, manifest, "compose", None, None, exc)
                raise exc
    display_reading = reading
    display_claims = claims
    localization_attempts = []
    if report_language == "zh":
        write_jsonl(run_dir / "readings.jsonl", [reading_to_dict(reading)])
        write_claims(run_dir / "claims.jsonl", claims)
        progress.record(
            "localization",
            "started",
            provider=localizer.name if localizer is not None else "local",
            model=localization_model or "local",
            reading_count=1,
            claim_count=sum(1 for claim in claims if claim.is_publishable()),
        )
        localization_cache_before = provider_cache_stats(localizer)
        localization = localize_report_content(
            readings=[reading],
            claims=claims,
            sources=[source],
            provider=localizer,
            model=localization_model,
            language=report_language,
            verified_facts=verified_facts,
            required_coverage=required_coverage,
        )
        display_reading = localization.readings[0] if localization.readings else reading
        display_claims = localization.claims
        localization_attempts = localization.attempts
        write_jsonl(run_dir / "publication_candidates.jsonl",
                    [reading_to_dict(item) for item in localization.readings])
        write_claims(run_dir / "publication_claims.jsonl", display_claims)
        findings.extend(localization.findings)
        status = localization.status
        if localization_failed(localization):
            _write_failed_localization_run(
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
    if claims and review_provider is not None:
        progress.record(
            "verifier",
            "started",
            provider=review_provider.name,
            model=review_model,
            claim_count=len(claims),
            verifier_input_count=sum(1 for claim in claims if claim.is_publishable()),
            verifier_skipped_claim_count=sum(1 for claim in claims if not claim.is_publishable()),
        )
        verifier_cache_before = provider_cache_stats(review_provider)
        try:
            review_result = model_review_publishable_claims(
                display_claims,
                review_provider,
                model=review_model,
                topic_id=topic.id,
                queries=topic.queries,
                readings=[display_reading],
                artifacts=[artifact],
                analysis_claims=claims,
                require_fact_receipts=report_language == "zh",
                required_coverage=required_coverage,
                allow_partial_prose=verified_facts,
            )
            final_reading = review_result.readings[0]
            retained_results = {r.result_id for r in final_reading.experimental_results}
            withheld_results = tuple(r.result_id for r in display_reading.experimental_results
                                     if r.result_id not in retained_results)
            omitted = review_result.omitted_sections.get(reading.source_url)
            uncovered = review_result.missing_coverage.get(reading.source_url)
            if uncovered:
                gaps["uncovered_claim_ids"] = tuple(uncovered)
            if omitted:
                gaps["final_prose_sections"] = tuple(omitted)
            if withheld_results:
                gaps["missing_result_ids"] = gaps.get("missing_result_ids", ()) + withheld_results
            if omitted or withheld_results or uncovered:
                write_json(run_dir / "publication_gaps.json", {reading.source_url: gaps})
            display_claims = review_result.claims
            display_reading = final_reading
            claims = reviewed_analysis_claims(claims, display_claims)
            if report_language != "zh":
                reading = display_reading
            model_findings = review_result.findings
            model_feedback = review_result.raw_feedback
            verification_actions = review_result.actions
        except ResearchRadarError as exc:
            progress.record(
                "verifier",
                "failed",
                provider=review_provider.name,
                model=review_model,
                error_type=type(exc).__name__,
                error=str(exc),
            )
            write_failed_run(
                run_dir,
                manifest,
                "verifier",
                review_provider.name,
                review_model,
                exc,
            )
            raise
        findings.extend(model_findings)
        claims, post_model_findings = rule_based_review(claims)
        findings.extend(post_model_findings)
        progress.record(
            "verifier",
            "succeeded",
            provider=review_provider.name,
            model=review_model,
            publishable_claim_count=sum(1 for claim in claims if claim.is_publishable()),
            action_count=len(verification_actions),
            verifier_input_count=review_result.reviewed_count,
            verifier_skipped_claim_count=review_result.skipped_count,
            **provider_cache_delta(verifier_cache_before, review_provider),
        )
    manifest = RunManifest(
        run_id=manifest.run_id,
        topic_id=topic_id,
        mode="paper",
        created_at=manifest.created_at,
        source_count=1,
        claim_count=len(claims),
        publishable_claim_count=sum(1 for claim in claims if claim.is_publishable()),
        metadata={
            "paper_url": source.url,
            "canonical_id": source.canonical_id,
            "reading_count": 1,
            "analysis_language": ANALYSIS_LANGUAGE,
            "report_language": report_language,
            **({"publication_status": "partial"} if gaps else {}),
            "localization": {
                "attempt_count": len(localization_attempts),
                "status": localization_status_from_attempts(localization_attempts),
            },
            "paper_reading_packet": {
                "chunk_count": len(reading_packet.chunks),
                "warnings": reading_packet.warnings,
                "coverage": reading_packet.coverage,
            },
            "anchor_repair": {
                "resolution_count": len(deep_result.anchor_resolutions),
                "repair_attempt_count": len(deep_result.anchor_repairs),
                "accepted_count": sum(
                    1 for repair in deep_result.anchor_repairs if repair.status == "accepted"
                ),
            },
        },
    )

    progress.record("artifacts", "started")
    write_json(run_dir / "manifest.json", manifest)
    write_jsonl(run_dir / "sources.jsonl", [source])
    write_jsonl(run_dir / "artifacts.jsonl", [artifact])
    write_jsonl(run_dir / "paper_sections.jsonl", paper_sections)
    write_text(run_dir / "paper_reading_input.md", render_reading_packet(reading_packet))
    write_jsonl(run_dir / "reader_attempts.jsonl", deep_result.reader_attempts)
    write_jsonl(run_dir / "readings.jsonl", [reading_to_dict(reading)])
    if report_language == "zh":
        write_jsonl(run_dir / "localized_readings.jsonl", [reading_to_dict(display_reading)])
        write_jsonl(run_dir / "localization_attempts.jsonl", localization_attempts)
    write_jsonl(run_dir / "anchor_resolution.jsonl", deep_result.anchor_resolutions)
    write_jsonl(run_dir / "anchor_repair.jsonl", deep_result.anchor_repairs)
    write_claims(run_dir / "claims.jsonl", claims)
    write_evidence(run_dir / "evidence.jsonl", claims)
    write_jsonl(run_dir / "review_findings.jsonl", findings)
    write_jsonl(run_dir / "verification_actions.jsonl", verification_actions)
    paper_brief = render_paper_brief(
        display_reading,
        display_claims,
        language=report_language,
        reviewed_prose_only=verified_facts,
    )
    note = ""
    if gaps:
        note = "未核实的内容未纳入正文。"
        if missing := gaps.get("missing_result_ids"):
            note += f" 实验核验未完成，已省略 {len(missing)} 组结果。"
        if gaps.get("unscoped_evaluation_claim_ids"):
            note += " 部分实验口径尚未核实。"
        if gaps.get("method_flow"):
            note += " 方法流程还有未核实的步骤或关系。"
        if gaps.get("final_prose_sections"):
            note += " 正文已略去未通过终审的段落。"
        if gaps.get("uncovered_claim_ids"):
            note += " 部分必要信息尚未确认在正文中完整说明。"
        first, _, rest = paper_brief.partition("\n")
        paper_brief = (f"{first}\n\n> **部分完成。** {note} "
                       f"详见 [核验缺口](publication_gaps.json)。\n{rest}")
    deep_reading_report = paper_brief if verified_facts else render_deep_reading_report(
        [display_reading], display_claims, language=report_language,
    )
    style_findings = [
        *audit_public_writing_text(
            paper_brief,
            target="paper.md",
            language=report_language,
        ),
        *audit_public_writing_text(
            deep_reading_report,
            target="deep_reading.md",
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
    if app_report:
        try:
            if gaps:
                note = (f"部分完成。{note}" if report_language == "zh" else
                        "Partial reading. Unverified sections or results have been omitted.")
            draft = build_paper_draft(
                topic_id, source, display_reading, display_claims,
                language=report_language, gap_note=note,
            )
        except AnalysisError as exc:
            write_failed_run(run_dir, manifest, "artifacts", None, None, exc)
            raise
        write_text(run_dir / "wechat.html", render_wechat_html(draft))
        write_json(run_dir / "article_draft.json", dataclass_to_dict(draft))
    write_text(run_dir / "deep_reading.md", deep_reading_report)
    write_text(run_dir / "paper.md", paper_brief)
    write_text(
        run_dir / "review_report.md",
        render_review_report(
            findings,
            model_feedback=model_feedback,
            verification_actions=verification_actions,
            reader_attempts=deep_result.reader_attempts,
        ),
    )
    progress.record(
        "artifacts",
        "completed",
        source_count=1,
        publishable_claim_count=sum(1 for claim in claims if claim.is_publishable()),
    )
    progress.record("run", "completed")
    write_json(run_dir / "runtime_summary.json", build_runtime_summary(progress.events))
    return run_dir


def _scope_paper_publication(
    reading: PaperReading, reviewed: list[Claim], plan: PublicationReadingPlan,
    gaps: dict[str, tuple[str, ...]],
) -> tuple[PaperReading, list[Claim], dict[str, list[str]]]:
    """Remove unsupported result groups from the ordinary writing and final review inputs."""
    results = [r for r in reading.experimental_results if r.result_id not in plan.missing_results]
    shared = {i for result in results for i in result.supporting_claim_ids}
    withheld = {i for result in reading.experimental_results
                if result.result_id in plan.missing_results for i in result.supporting_claim_ids}
    claims = [c for c in reviewed
              if c.metadata.get("paper_reading", {}).get("claim_id") not in withheld - shared]
    flow = reading.method_flow
    if method_claim_ids(flow):
        try:
            reviewed_method_flow(flow, claims, source_url=reading.source_url)
        except AnalysisError as exc:
            # Keep independently verified method facts, not unsupported order or roles.
            gaps["method_flow"] = (str(exc),)
            withheld_links = {claim_id for link in flow.links
                              if not link.review or link.review.status != "supported"
                              for claim_id in link.supporting_claim_ids}
            claims = [c for c in claims
                      if c.metadata.get("paper_reading", {}).get("claim_id") not in withheld_links]
            flow = MethodFlow()
    ids = {c.metadata.get("paper_reading", {}).get("claim_id") for c in claims}
    refs = reading.evaluation_context.claim_references
    context = reading.evaluation_context if refs is None else replace(
        reading.evaluation_context,
        claim_references={key: [claim_id for claim_id in values if claim_id in ids]
                          for key, values in refs.items()},
    )
    coverage = {key: [claim_id for claim_id in values if claim_id in ids]
                for key, values in plan.required.items()
                if key != "solution_walkthrough" or "method_flow" not in gaps}
    return replace(reading, experimental_results=results, evaluation_context=context,
                   method_flow=flow), claims, coverage


def build_direct_paper_source(url: str) -> SourceCandidate:
    """Build a normalized paper candidate from a direct paper URL."""

    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ResearchRadarError("Paper URL must be an absolute http(s) URL.")
    canonical_id = arxiv_paper_id(parsed.hostname, parsed.path)
    if canonical_id:
        title = f"arXiv {canonical_id}"
    elif review_id := openreview_id(url):
        canonical_id = f"OpenReview:{review_id}"
        title = f"OpenReview {review_id}"
    else:
        title = Path(parsed.path).name if parsed.path.lower().endswith(".pdf") else "Direct paper"
    return SourceCandidate(
        title=title,
        url=url,
        canonical_id=canonical_id,
        source_type=SourceType.PAPER,
        source_name="direct",
        summary="Direct paper URL supplied for a single-paper run.",
        score=1.0,
        metadata={"input_url": url},
    )


def _create_paper_run_dir(
    root: Path,
    topic: TopicConfig,
    source: SourceCandidate,
) -> tuple[Path, RunManifest]:
    suffix = source.canonical_id or "direct-paper"
    run_id = make_run_id(f"{topic.id}-paper-{suffix}")
    run_dir = ensure_dir(root / "runs" / run_id)
    manifest = RunManifest(run_id=run_id, topic_id=topic.id, mode="paper")
    write_json(run_dir / "manifest.json", manifest)
    return run_dir, manifest


def _write_failed_localization_run(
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
        "provider": None,
        "model": None,
        "error_type": "AnalysisError",
        "message": message,
        "status": status,
    }
    failed_manifest = RunManifest(
        run_id=manifest.run_id,
        topic_id=manifest.topic_id,
        mode=manifest.mode,
        created_at=manifest.created_at,
        metadata={
            **manifest.metadata,
            "localization": {
                "attempt_count": len(attempts),
                "status": status,
            },
            "failure": failure,
        },
    )
    write_json(run_dir / "manifest.json", failed_manifest)
    write_jsonl(run_dir / "localization_attempts.jsonl", attempts)
    write_json(run_dir / "localization_error.json", failure)
    write_json(run_dir / "runtime_summary.json", build_runtime_summary(progress.events))


def _area_context(topic: TopicConfig) -> str:
    queries = ", ".join(topic.queries)
    return f"Topic: {topic.id}. User queries: {queries}."


def _anchor_repair_target_count(repairs: list[AnchorRepairAttempt]) -> int:
    return sum(1 for repair in repairs if repair.status != "skipped")


def _anchor_repair_skipped_count(repairs: list[AnchorRepairAttempt]) -> int:
    return sum(1 for repair in repairs if repair.status == "skipped")
