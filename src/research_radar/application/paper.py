"""Single-paper execution shared by the CLI and the desktop bridge."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from research_radar.analysis.figures import FigureExtractor, PdfPageBboxReader
from research_radar.analysis.routing import TaskModelRoute
from research_radar.config import AppConfig
from research_radar.exceptions import ResearchRadarError
from research_radar.pipeline.paper import run_paper
from research_radar.pipeline.progress import ProgressListener


def run_paper_application(
    root: Path, config: AppConfig, topic_id: str, url: str, *,
    routes: Mapping[str, TaskModelRoute], language: str | None,
    model_cache: bool = False, model_cache_limit_bytes: int | None = None,
    app_report: bool = False, progress_listener: ProgressListener | None = None,
    page_reader: PdfPageBboxReader | None = None,
    figure_extractor: FigureExtractor | None = None,
) -> Path:
    """Apply the same route caches and single-paper workflow to both front ends."""
    active = {task: route.cached(root, task, model_cache_limit_bytes) if model_cache else route
              for task, route in routes.items()}
    reader = active["deep_reading"]
    if reader.provider is None or reader.model is None:
        raise ResearchRadarError("Single-paper reading requires a non-local reader provider.")
    verifier = active["verifier"]
    anchor = active["anchor_repair"]
    writer = active.get("report_localization")
    return run_paper(
        root, config, topic_id, url, reader.provider, model=reader.model,
        verifier=verifier.provider, verifier_model=verifier.model,
        anchor_repair_provider=anchor.provider, anchor_repair_model=anchor.model,
        localizer=writer.provider if writer else None,
        localization_model=writer.model if writer else None,
        language=language, app_report=app_report, progress_listener=progress_listener,
        page_reader=page_reader, figure_extractor=figure_extractor,
    )
