"""Load platform-neutral article drafts from run artifacts."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from research_radar.analysis.research_outcome import parse_research_outcome
from research_radar.exceptions import PublishError
from research_radar.models import (
    ArticleDraft,
    ArticleSection,
    Claim,
    ClaimStatus,
    EvidenceAnchor,
)
from research_radar.storage.files import read_json


def load_publication_draft(run_dir: Path) -> ArticleDraft:
    """Admit ordinary publication drafts, including legacy drafts without an outcome."""
    draft = load_article_draft(run_dir / "article_draft.json")
    if draft.metadata.get("draft_type") == "paper":
        raise PublishError("Single-paper reports are local only.")
    if draft.metadata.get("partial"):
        raise PublishError("Partial reports require explicit email confirmation.")
    if "research_outcome" in draft.metadata:
        try:
            outcome = parse_research_outcome(draft.metadata["research_outcome"])
        except ValueError as exc:
            raise PublishError("Invalid research outcome.") from exc
        if outcome["status"] != "ready":
            raise PublishError("Daily report is not ready for publication.")
    return draft


def load_article_draft(path: Path) -> ArticleDraft:
    """Load an ArticleDraft JSON artifact."""

    if not path.exists():
        raise PublishError(f"Article draft not found: {path}")
    data = read_json(path)
    if not isinstance(data, dict):
        raise PublishError("Article draft artifact must be a JSON object.")
    try:
        return ArticleDraft(
            title=_required_string(data, "title"),
            topic_id=_required_string(data, "topic_id"),
            digest=_required_string(data, "digest"),
            lede=_required_string(data, "lede"),
            sections=[_section(item) for item in _list(data.get("sections"))],
            claims=[claim_from_dict(item) for item in _list(data.get("claims"))],
            created_at=_created_at(data.get("created_at")),
            metadata=_dict(data.get("metadata")),
        )
    except KeyError as exc:
        raise PublishError(f"Article draft is missing required field: {exc.args[0]}") from exc


def _section(data: object) -> ArticleSection:
    if not isinstance(data, dict):
        raise PublishError("Article draft section must be a JSON object.")
    return ArticleSection(
        title=str(data.get("title", "")),
        body=str(data.get("body", "")),
        claims=[claim_from_dict(item) for item in _list(data.get("claims"))],
        metadata=_dict(data.get("metadata")),
    )


def claim_from_dict(data: object) -> Claim:
    """Restore a saved claim with its evidence and review metadata."""
    if not isinstance(data, dict):
        raise PublishError("Article draft claim must be a JSON object.")
    return Claim(
        text=str(data.get("text", "")),
        status=_claim_status(data.get("status")),
        evidence=[_evidence(item) for item in _list(data.get("evidence"))],
        rationale=_optional_string(data.get("rationale")),
        metadata=_dict(data.get("metadata")),
    )


def _evidence(data: object) -> EvidenceAnchor:
    if not isinstance(data, dict):
        raise PublishError("Article draft evidence anchor must be a JSON object.")
    return EvidenceAnchor(
        source_url=str(data.get("source_url", "")),
        quote=str(data.get("quote", "")),
        location=_optional_string(data.get("location")),
        source_title=_optional_string(data.get("source_title")),
        confidence=_confidence(data.get("confidence", 1.0)),
    )


def _claim_status(value: object) -> ClaimStatus:
    try:
        return ClaimStatus(str(value or ClaimStatus.NEEDS_REVIEW.value))
    except ValueError as exc:
        raise PublishError(f"Unsupported claim status in article draft: {value}") from exc


def _created_at(value: object) -> datetime:
    if isinstance(value, str) and value:
        try:
            return datetime.fromisoformat(value)
        except ValueError as exc:
            raise PublishError(f"Invalid article draft created_at value: {value}") from exc
    return datetime.now().astimezone()


def _confidence(value: object) -> float:
    if value is None or value == "":
        return 1.0
    return float(value)


def _required_string(data: dict[str, Any], field: str) -> str:
    value = data[field]
    if value is None or str(value).strip() == "":
        raise PublishError(f"Article draft is missing required field: {field}")
    return str(value)


def _list(value: object) -> list[object]:
    return value if isinstance(value, list) else []


def _dict(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _optional_string(value: object) -> str | None:
    if value is None:
        return None
    text = str(value)
    return text if text else None
