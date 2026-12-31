"""Production command handlers for the macOS engine bridge."""

from __future__ import annotations

import json
import os
import shlex
import sys
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from threading import Event
from typing import cast

from research_radar import __version__
from research_radar.analysis.research_outcome import parse_research_outcome
from research_radar.analysis.routing import (
    TaskModelRoute,
    resolve_task_route,
    resolve_task_route_preview,
)
from research_radar.app_bridge.configuration import LoadedAppConfigurationV1
from research_radar.app_bridge.events import EventWriter, PaperProgressV1
from research_radar.app_bridge.knowledge_projection import (
    project_knowledge as _knowledge_projection,
)
from research_radar.app_bridge.pdf_helper import (
    PDFHelperClient,
    app_figure_extractor,
    app_table_reader,
)
from research_radar.app_bridge.protocol import (
    BootstrapTopicPayloadV1,
    EngineRequestV1,
    OrganizeTopicPayloadV1,
    PreflightPayloadV1,
    ReadPaperLedgerPayloadV1,
    ReadTopicKnowledgePayloadV1,
    RetryDeliveryPayloadV1,
    RunDailyPayloadV1,
    RunPaperPayloadV1,
    UploadWeChatCoverPayloadV1,
)
from research_radar.app_bridge.runner import BridgeExecutionError
from research_radar.application.daily import DailyRunOptions, run_daily_application
from research_radar.application.email import EmailDeliveryOptions, publish_email_application
from research_radar.application.knowledge_coverage import knowledge_coverage
from research_radar.application.paper import run_paper_application
from research_radar.application.provider_probe import probe_excerpt, probe_provider
from research_radar.application.search_probe import probe_web_search
from research_radar.application.topic_knowledge import (
    list_studies,
    load_current_knowledge,
    load_study,
    organize_topic,
)
from research_radar.application.wechat import WeChatDraftOptions, publish_wechat_draft
from research_radar.application.wechat_cover import upload_wechat_cover
from research_radar.compose.draft_io import load_article_draft
from research_radar.config import TaskRouteConfig
from research_radar.discovery.dedupe import local_pdf_digest
from research_radar.exceptions import IngestionError, ResearchRadarError
from research_radar.ingestion.public_pdf import public_paper_url
from research_radar.model_options import MODEL_OPTIONS
from research_radar.pipeline.progress import ProgressListener
from research_radar.publishers.wechat.client import WeChatDraftClient
from research_radar.security.secrets import SecretBackend, SecretManager
from research_radar.storage.files import read_json
from research_radar.storage.paper_ledger import (
    build_paper_ledger,
    paper_identity,
    read_paper_versions,
)
from research_radar.storage.runs import reading_draft_path
from research_radar.topic_bootstrap import bootstrap_topic_draft, lint_topic_draft


def handle_organize_topic(
    request: EngineRequestV1, *, config: LoadedAppConfigurationV1 | None,
    secrets: object, events: EventWriter, pdf_helper_path: Path | None,
    cancellation_event: Event | None = None,
) -> dict[str, object]:
    """Resolve a one-run study choice through the existing reader route."""
    payload = cast(OrganizeTopicPayloadV1, request.payload)
    _require_knowledge_topic(config, payload.topic_id)
    assert config is not None
    events.write("stage_changed", stage="knowledge", message="Organizing saved public deep reads.")
    research = config.research
    study = payload.study
    if study:
        routes = research.models.task_routes
        choice = TaskRouteConfig(study.provider, study.model, study.effort)
        reader = routes["deep_reading"]
        if (choice.provider, choice.model) != (reader.provider, reader.model) and not any(
            (option.provider_id, option.model) == (choice.provider, choice.model)
            for option in MODEL_OPTIONS
        ):
            raise ValueError("Unavailable study model.")
        models = replace(research.models, task_routes={**routes, "deep_reading": choice})
        research = replace(research, models=models)
    route = resolve_task_route(research, cast(SecretManager, secrets), "deep_reading",
                               cancellation_event=cancellation_event)
    if route.provider is None or route.model is None:
        raise ValueError("Organization requires a configured model route.")
    result = organize_topic(config.workspace_root, payload.topic_id, payload.reports,
                           research_question=payload.research_question, language=payload.language,
                           paper_keys=study.papers if study else None,
                           provider=route.provider, model=route.model,
                           cancelled=(cancellation_event.is_set
                                      if cancellation_event else lambda: False))
    return _knowledge_projection(payload.topic_id, result.snapshot,
                                 studies=list_studies(config.workspace_root, payload.topic_id))


def handle_read_topic_knowledge(
    request: EngineRequestV1, *, config: LoadedAppConfigurationV1 | None,
    secrets: object, events: EventWriter, pdf_helper_path: Path | None,
    cancellation_event: Event | None = None,
) -> dict[str, object]:
    """Open the requested study but always compare coverage with the topic snapshot."""
    payload = cast(ReadTopicKnowledgePayloadV1, request.payload)
    _require_knowledge_topic(config, payload.topic_id)
    assert config is not None
    current = load_current_knowledge(config.workspace_root, payload.topic_id)
    snapshot = (load_study(config.workspace_root, payload.topic_id, payload.study_id)
                if payload.study_id else current)
    result = _knowledge_projection(payload.topic_id, snapshot,
                                   studies=list_studies(config.workspace_root, payload.topic_id))
    if payload.reports is not None:
        result["coverage"] = knowledge_coverage(
            config.workspace_root, payload.topic_id, payload.reports, current,
            cancelled=cancellation_event.is_set if cancellation_event else lambda: False,
        )
    return result


def _require_knowledge_topic(config: LoadedAppConfigurationV1 | None, topic_id: str) -> None:
    if config is None or topic_id not in {topic.id for topic in config.research.topics}:
        raise ValueError("Knowledge topic is not configured.")


def handle_read_paper_ledger(
    request: EngineRequestV1, *, config: LoadedAppConfigurationV1 | None,
    secrets: object, events: EventWriter, pdf_helper_path: Path | None,
    cancellation_event: Event | None = None,
) -> dict[str, object]:
    """Project saved public report metadata without credentials or research calls."""

    if config is None:
        raise ValueError("read_paper_ledger requires App configuration.")
    payload = cast(ReadPaperLedgerPayloadV1, request.payload)
    if payload.topic_id not in {topic.id for topic in config.research.topics}:
        raise ValueError("Paper ledger topic is not configured.")
    ledger = build_paper_ledger(
        config.workspace_root, payload.topic_id, payload.reports,
        cancelled=cancellation_event.is_set if cancellation_event else lambda: False,
    )
    if payload.paper_url:
        url = _paper_url(payload.paper_url)
        paper_id, version = paper_identity(url)
        ledger["lookup"] = {"url": url, "paper_id": paper_id, "version": version}
    return ledger


def _paper_url(url: str) -> str:
    if local_pdf_digest(url):
        return url
    try:
        return public_paper_url(url)
    except IngestionError as exc:
        raise BridgeExecutionError("paper_url_invalid", "preflight", str(exc)) from exc


def handle_preflight(
    request: EngineRequestV1,
    *,
    config: LoadedAppConfigurationV1 | None,
    secrets: object,
    events: EventWriter,
    pdf_helper_path: Path | None,
    cancellation_event: Event | None = None,
) -> dict[str, object]:
    """Check the local engine and configured capabilities without exposing secrets."""

    from research_radar.app_bridge.runner import dependency_report

    payload = cast(PreflightPayloadV1, request.payload)
    checks = [
        {
            "id": "engine",
            "status": "ready",
            "message": (
                f"ResearchRadar {__version__} on Python "
                f"{sys.version_info.major}.{sys.version_info.minor}."
            ),
            "provider": None,
            "model": None,
        }
    ]
    dependencies = dependency_report()
    if not all(item.get("available") for item in dependencies.values()):
        checks[0]["status"] = "unavailable"
    if payload.live_probe and config is not None:
        checks.extend(_configured_route_checks(
            config, cast(SecretManager, secrets), cancellation_event,
        ))
        search = config.research.discovery.web_search
        search_status = "optional"
        search_message = "Search not checked: this connectivity probe supports Tavily only."
        if search.provider == "tavily":
            try:
                probe_web_search(search, cast(SecretManager, secrets),
                                 cancellation_event=cancellation_event)
                search_message = "Search connectivity check succeeded."
                search_status = "ready"
            except ResearchRadarError as exc:
                search_message = probe_excerpt(str(exc)) or "Search connectivity check failed."
                search_status = "action_required"
        checks.append({
            "id": "web_search",
            "status": search_status,
            "message": search_message,
            "provider": search.provider,
            "model": None,
        })
    return {
        "ready": all(item["status"] in {"ready", "optional"} for item in checks),
        "checks": checks,
        "model_options": [{
            "provider_id": option.provider_id, "model": option.model, "title": option.title,
            "efforts": option.efforts, "default_effort": option.default_effort,
            "budget_preset": {
                "contextWindowTokens": option.budget.context_window_tokens,
                "outputReserveTokens": option.budget.output_reserve_tokens,
                "overheadReserveTokens": option.budget.overhead_reserve_tokens,
            },
        } for option in MODEL_OPTIONS],
    }


def handle_bootstrap_topic(
    request: EngineRequestV1,
    *,
    config: LoadedAppConfigurationV1 | None,
    secrets: object,
    events: EventWriter,
    pdf_helper_path: Path | None,
    cancellation_event: Event | None = None,
) -> dict[str, object]:
    """Generate a reviewable topic profile without writing YAML."""

    if config is None:
        raise ValueError("bootstrap_topic requires App configuration.")
    payload = cast(BootstrapTopicPayloadV1, request.payload)
    events.write(
        "stage_changed",
        stage="topic_bootstrap",
        message="Drafting topic profile.",
    )
    route = resolve_task_route(
        config.research, cast(SecretManager, secrets), "topic_bootstrap",
        cancellation_event=cancellation_event,
    )
    topic = bootstrap_topic_draft(
        payload.description, language=payload.language, provider=route.provider, model=route.model,
    )
    return {
        "id": topic.id,
        "display_name": topic.id.replace("-", " ").title(),
        "research_focus": payload.description,
        "queries": topic.queries,
        "paper_queries": topic.paper_queries,
        "web_queries": topic.web_queries,
        "exclusion_terms": topic.exclusion_terms,
        "required_phrases": topic.required_phrases,
        "concept_groups": topic.concept_groups,
        "negative_phrases": topic.negative_phrases,
        "priority_sources": topic.priority_sources,
        "source_intent": topic.source_intent,
        "report_language": topic.report_language,
        "warnings": lint_topic_draft(topic),
    }


def _check_codex(config: LoadedAppConfigurationV1, tasks: set[str]) -> None:
    for task, route in config.research.models.task_routes.items():
        if task not in tasks:
            continue
        provider = config.research.model_providers[route.provider]
        if provider.kind != "codex_cli":
            continue
        try:
            parts = shlex.split(provider.command) if provider.command else []
        except ValueError:
            parts = []
        command = Path(parts[0]) if len(parts) == 1 else None
        if (
            command is None
            or not command.is_absolute()
            or not command.is_file()
            or not os.access(command, os.X_OK)
        ):
            raise BridgeExecutionError(
                code="codex_not_configured",
                stage="preflight",
                message="Configure an available Codex executable in Settings before research.",
            )


def handle_run_paper(
    request: EngineRequestV1, *, config: LoadedAppConfigurationV1 | None,
    secrets: object, events: EventWriter, pdf_helper_path: Path | None,
    cancellation_event: Event | None = None, task_routes: dict[str, TaskModelRoute] | None = None,
) -> dict[str, object]:
    """Read a public paper without discovery or delivery."""
    if config is None:
        raise ValueError("run_paper requires App configuration.")
    payload = cast(RunPaperPayloadV1, request.payload)
    url = _paper_url(payload.url)
    language = config.research.topic(payload.topic_id).report_language
    if task_routes is None:
        tasks = {"deep_reading", "anchor_repair", "verifier"}
        if language == "zh":
            tasks.add("report_localization")
        _check_codex(config, tasks)
        task_routes = {
            task: resolve_task_route(
                config.research, cast(SecretManager, secrets), task, default_local=False,
                cancellation_event=cancellation_event,
            ) for task in tasks
        }
    try:
        helper = PDFHelperClient(pdf_helper_path) if pdf_helper_path else None
        run_dir = run_paper_application(
            config.workspace_root, config.research, payload.topic_id, url,
            routes=task_routes, language=language, app_report=True,
            page_reader=app_table_reader(helper, allowed_root=config.workspace_root)
            if helper else None,
            figure_extractor=app_figure_extractor(
                helper, allowed_root=config.workspace_root, local_only=True,
            ) if helper else None,
            model_cache=payload.model_cache,
            model_cache_limit_bytes=payload.model_cache_limit_bytes,
            progress_listener=_progress_listener(events),
        )
    except IngestionError as exc:
        raise BridgeExecutionError("paper_pdf_unavailable", "acquisition", str(exc)) from exc
    return _report_summary(run_dir, payload.report_date)


def handle_run_daily(
    request: EngineRequestV1,
    *,
    config: LoadedAppConfigurationV1 | None,
    secrets: object,
    events: EventWriter,
    pdf_helper_path: Path | None,
    cancellation_event: Event | None = None,
    daily_runner: Callable[..., Path] = run_daily_application,
) -> dict[str, object]:
    """Run the existing daily application service and summarize its public result."""

    if config is None:
        raise ValueError("run_daily requires App configuration.")
    payload = cast(RunDailyPayloadV1, request.payload)
    tasks = set(config.research.models.task_routes) - {"topic_bootstrap"}
    if payload.language != "zh":
        tasks.discard("report_localization")
    _check_codex(config, tasks)
    if (
        pdf_helper_path is None
        or not pdf_helper_path.is_file()
        or not pdf_helper_path.stat().st_mode & 0o111
    ):
        raise ValueError("run_daily requires an executable PDF helper.")
    helper = PDFHelperClient(pdf_helper_path)
    read_versions = frozenset()
    listed_versions: set[tuple[str, str | None]] = set()
    listed_titles: set[str] = set()
    pdf_digests: set[str] = set()
    if payload.reports:
        ledger = build_paper_ledger(
            config.workspace_root, payload.topic_id, payload.reports,
            group_sources=False,
            listed_versions=listed_versions,
            listed_titles=listed_titles,
            pdf_digests=pdf_digests if payload.deep_limit else None,
            cancelled=cancellation_event.is_set if cancellation_event else lambda: False,
        )
        read_versions = read_paper_versions(ledger)
    run_dir = daily_runner(
        DailyRunOptions(
            root=config.workspace_root,
            read_versions=read_versions,
            listed_versions=frozenset(listed_versions),
            listed_titles=frozenset(listed_titles),
            read_pdf_digests=frozenset(pdf_digests),
            allow_local_partial=True,
            topic_id=payload.topic_id,
            limit=payload.limit,
            deep_limit=payload.deep_limit,
            language=payload.language,
            model_cache=payload.model_cache,
            model_cache_limit_bytes=payload.model_cache_limit_bytes,
        ),
        config.research,
        cast(SecretManager, secrets),
        progress_listener=_progress_listener(events),
        cancellation_event=cancellation_event,
        figure_extractor=app_figure_extractor(helper, allowed_root=config.workspace_root),
        page_reader=app_table_reader(helper, allowed_root=config.workspace_root),
    )
    return _report_summary(run_dir, payload.report_date)


def _report_summary(run_dir: Path, report_date: str) -> dict[str, object]:
    draft_path = reading_draft_path(run_dir)
    draft = load_article_draft(draft_path)
    local_preview = draft_path.name == "local_review_preview.json"
    summary = _optional_json(run_dir / "summary.json")
    outcome_fields: dict[str, object] = {}
    titles = [
        entry["title"].strip()
        for section in draft.sections if section.metadata.get("kind") == "deep_reads"
        for entry in section.metadata["deep_reads"] if entry.get("title", "").strip()
    ]
    if titles:
        outcome_fields["paper_titles"] = titles
    if draft.metadata.get("partial"):
        outcome_fields["partial"] = True
    if "research_outcome" in draft.metadata:
        outcome_fields["research_outcome"] = parse_research_outcome(
            draft.metadata["research_outcome"],
        )
    return {
        "run_dir": str(run_dir),
        "report_date": report_date,
        "article_draft_path": str(draft_path),
        "report_html_path": str(draft_path.with_suffix(".html") if local_preview
                                else run_dir / "wechat.html"),
        "title": draft.title,
        "summary": draft.lede,
        "source_count": _metadata_count(draft.metadata, "source_count"),
        "deep_read_count": _metadata_count(draft.metadata, "deep_read_count"),
        "publishable_claim_count": (
            len(draft.claims) if local_preview or draft.metadata.get("draft_type") == "paper"
            else _metadata_count(summary, "publishable_claim_count")
        ),
        **outcome_fields,
    }


def handle_upload_wechat_cover(
    request: EngineRequestV1,
    *,
    config: LoadedAppConfigurationV1 | None,
    secrets: object,
    events: EventWriter,
    pdf_helper_path: Path | None,
    cancellation_event: Event | None = None,
    wechat_client_factory: type[WeChatDraftClient] = WeChatDraftClient,
) -> dict[str, object]:
    """Upload one confirmed cover, never creating a draft or modifying App settings."""
    if config is None:
        raise ValueError("Cover upload requires App configuration.")
    from research_radar.exceptions import OperationCancelled

    if cancellation_event is not None and cancellation_event.is_set():
        raise OperationCancelled()
    payload = cast(UploadWeChatCoverPayloadV1, request.payload)
    events.write("stage_changed", stage="wechat_cover", message="Uploading the selected cover.")
    return dict(upload_wechat_cover(payload.image_path, payload.image_sha256,
        _wechat_secret_manager(cast(SecretManager, secrets), config),
        client_factory=wechat_client_factory, cancellation_event=cancellation_event))


def handle_retry_delivery(
    request: EngineRequestV1,
    *,
    config: LoadedAppConfigurationV1 | None,
    secrets: object,
    events: EventWriter,
    pdf_helper_path: Path | None,
    cancellation_event: Event | None = None,
    wechat_client_factory: type[WeChatDraftClient] = WeChatDraftClient,
) -> dict[str, object]:
    """Retry exactly one configured delivery channel."""

    if config is None:
        raise ValueError("retry_delivery requires App configuration.")
    payload = cast(RetryDeliveryPayloadV1, request.payload)
    manager = cast(SecretManager, secrets)
    if payload.channel == "wechat":
        if not config.wechat.enabled:
            raise ValueError("WeChat delivery is not enabled.")
        draft = load_article_draft(payload.run_dir / "article_draft.json")
        publish_wechat_draft(
            WeChatDraftOptions(
                run_dir=payload.run_dir,
                title=draft.title,
                digest=draft.lede,
                thumb_media_id=config.wechat.thumb_media_id,
                author=config.wechat.author or "ResearchRadar",
            ),
            secret_manager=_wechat_secret_manager(manager, config),
            client_factory=wechat_client_factory,
        )
        status = "created"
    else:
        if not config.email_enabled:
            raise ValueError("Email delivery is not enabled.")
        publish_email_application(
            EmailDeliveryOptions(
                run_dir=payload.run_dir,
                allow_resend=payload.allow_resend,
                confirmed_partial_email=payload.confirmed_partial_email,
            ),
            config.research.email,
            manager,
        )
        status = "sent"
    return {
        "run_dir": str(payload.run_dir),
        "channel": payload.channel,
        "status": status,
    }


class _AliasedSecretBackend:
    def __init__(self, backend: SecretBackend, aliases: dict[str, str]) -> None:
        self._backend = backend
        self._aliases = aliases

    def set_secret(self, name: str, value: str) -> None:
        self._backend.set_secret(self._aliases.get(name, name), value)

    def get_secret(self, name: str) -> str:
        return self._backend.get_secret(self._aliases.get(name, name))


def _wechat_secret_manager(
    manager: SecretManager,
    config: LoadedAppConfigurationV1,
) -> SecretManager:
    return SecretManager(
        _AliasedSecretBackend(
            manager.backend,
            {
                "wechat.app_id": config.wechat.app_id_secret,
                "wechat.app_secret": config.wechat.app_secret_secret,
            },
        )
    )


def _configured_route_checks(
    config: LoadedAppConfigurationV1,
    secrets: SecretManager,
    cancellation_event: Event | None = None,
) -> list[dict[str, object]]:
    checks: list[dict[str, object]] = []
    probe_status: dict[tuple[str, str, str | None], str | None] = {}
    for task, route in sorted(config.research.models.task_routes.items()):
        preview = resolve_task_route_preview(config.research, task)
        key = (route.provider, route.model, preview.reasoning_effort)
        provider = config.research.model_providers[route.provider]
        failure = None
        if provider.kind != "local":
            if key not in probe_status:
                try:
                    resolved = resolve_task_route(
                        config.research, secrets, task, cancellation_event=cancellation_event,
                    )
                    if resolved.provider is not None:
                        probe_provider(resolved, probe="small")
                    probe_status[key] = None
                except ResearchRadarError as exc:
                    probe_status[key] = probe_excerpt(str(exc)) or "Provider check failed."
            failure = probe_status[key]
        ready = failure is None
        checks.append(
            {
                "id": task,
                "status": "ready" if ready else "action_required",
                "message": (
                    "Provider route is ready."
                    if ready
                    else failure
                ),
                "provider": route.provider,
                "model": route.model,
            }
        )
    return checks


def _progress_listener(events: EventWriter) -> ProgressListener:
    stage_map = {
        "discovery": "discovery",
        "relevance": "discovery",
        "history": "discovery",
        "source_gist": "source_gist",
        "acquisition": "acquisition",
        "ingestion": "acquisition",
        "paper_text_quality": "acquisition",
        "anchor_repair": "anchor_repair",
        "reader": "deep_reading",
        "verifier": "verifier",
        "localization": "localization",
        "artifacts": "compose",
    }

    def listener(event: dict[str, object]) -> None:
        stage = stage_map.get(str(event.get("stage", "")))
        if stage is None:
            return
        events.write(
            "progress",
            stage=stage,
            message=str(event.get("message") or "Research in progress."),
            paper=_paper_progress(event),
        )

    return listener


def _paper_progress(event: dict[str, object]) -> PaperProgressV1 | None:
    statuses = {
        ("ingestion", "started"): "acquiring",
        ("ingestion", "succeeded"): "acquired",
        ("ingestion", "failed"): "acquisition_failed",
        ("paper_text_quality", "passed"): "acquired",
        ("paper_text_quality", "failed"): "skipped",
        ("reader", "started"): "reading",
        ("reader", "succeeded"): "read",
        ("reader", "failed"): "reading_failed",
    }
    status = statuses.get((str(event.get("stage")), str(event.get("status"))))
    title, source_id = event.get("source_title"), event.get("source_id")
    if status is None or not isinstance(title, str) or not title.strip():
        return None
    if (not isinstance(source_id, str) or len(source_id) != 64
            or any(char not in "0123456789abcdef" for char in source_id)):
        return None
    # A runtime key only: no URL or error body crosses into the progress UI.
    return PaperProgressV1(source_id, title, status)


def _optional_json(path: Path) -> dict[str, object]:
    try:
        value = read_json(path)
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def _metadata_count(metadata: dict[str, object], key: str) -> int:
    value = metadata.get(key, 0)
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0
