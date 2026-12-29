"""Version-scoped, source-addressable knowledge inputs from saved public deep reads."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from research_radar.analysis.review import fact_is_reviewed
from research_radar.compose.draft import public_claim_entry
from research_radar.compose.draft_io import claim_from_dict
from research_radar.exceptions import AnalysisError, OperationCancelled, PublishError
from research_radar.storage.paper_ledger import (
    LedgerReport,
    paper_identity,
    paper_source_reference,
    read_saved_draft,
)


class KnowledgeError(AnalysisError):
    """Saved knowledge materials, model result or storage violated its contract."""


def fingerprint(value: object) -> str:
    """Hash a deterministic JSON representation, independent of mapping insertion order."""
    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    ).hexdigest()


@dataclass(frozen=True)
class KnowledgeInput:
    """Public organization scope; private input paths never enter the model payload."""

    topic_id: str
    papers: list[dict[str, Any]]
    references: list[dict[str, Any]]
    reports: list[dict[str, str]]
    coverage: dict[str, int]

    def to_payload(self) -> dict[str, Any]:
        """Return the exact material set available for organization and later source lookup."""
        return {
            "topic_id": self.topic_id,
            "papers": self.papers,
            "references": self.references,
            "reports": self.reports,
            "coverage": self.coverage,
        }

    @property
    def fingerprint(self) -> str:
        """Identify all material dependencies, including coverage and report dates."""
        return fingerprint(self.to_payload())


def build_knowledge_input(
    workspace: Path,
    topic_id: str,
    reports: list[LedgerReport],
    *,
    paper_keys: frozenset[str] | None = None,
    cancelled: Callable[[], bool] = lambda: False,
) -> KnowledgeInput:
    """Adapt admitted public claims; never promote raw reader prose or title-only papers."""
    if not isinstance(topic_id, str) or not topic_id.strip():
        raise KnowledgeError("Knowledge topic must be non-empty.")
    selected: dict[str, LedgerReport] = {}
    for report in reports:
        if report.report_id in selected and selected[report.report_id] != report:
            raise KnowledgeError("Conflicting knowledge report references.")
        selected[report.report_id] = report
    papers: dict[str, dict[str, Any]] = {}
    references: list[dict[str, Any]] = []
    manifests: list[dict[str, str]] = []
    coverage = {
        "deep_reads": 0,
        "excluded_claims": 0,
        "readings_without_public_claims": 0,
    }
    try:
        root = workspace.resolve(strict=bool(selected))
        for report in sorted(selected.values(), key=lambda r: (r.report_date, r.report_id)):
            if cancelled():
                raise OperationCancelled("Knowledge input read cancelled.")
            draft, digest = read_saved_draft(root, report.run_dir)
            if draft.get("topic_id") != topic_id or not isinstance(draft.get("sections"), list):
                raise KnowledgeError("Knowledge report topic or sections do not match.")
            gaps = _report_gaps(report.run_dir, draft)
            reviewed = _reviewed_facts(draft)
            start = len(references)
            for si, section in enumerate(draft["sections"]):
                metadata = section.get("metadata") if isinstance(section, dict) else None
                if not isinstance(metadata, dict) or metadata.get("kind") != "deep_reads":
                    continue
                entries = metadata.get("deep_reads")
                if not isinstance(entries, list):
                    raise KnowledgeError("Knowledge deep reads must be a list.")
                for ei, entry in enumerate(entries):
                    _include_entry(entry, si, ei, report, digest, papers, references, coverage,
                                   paper_keys, gaps, reviewed)
            if paper_keys is None or len(references) > start:
                manifests.append(
                    {"report_id": report.report_id, "report_date": report.report_date,
                     "sha256": digest}
                )
    except (OSError, ValueError, PublishError) as exc:
        raise KnowledgeError("Could not read a safe knowledge report.") from exc
    if paper_keys is not None and (not paper_keys or papers.keys() != paper_keys):
        raise KnowledgeError("Selected paper versions no longer have usable evidence.")
    coverage["reports"] = len(manifests)
    return KnowledgeInput(
        topic_id,
        sorted(papers.values(), key=lambda p: p["paper_key"]),
        references,
        manifests,
        coverage,
    )


def _source_identity(source: dict[str, Any]) -> tuple[str, str | None, str]:
    url = paper_source_reference(source.get("url"))
    if not url:
        raise KnowledgeError("Knowledge paper must have a safe public source URL.")
    explicit = source.get("version")
    if explicit is not None and (not isinstance(explicit, str) or not explicit.strip()):
        raise KnowledgeError("Knowledge paper version must be a non-empty string or null.")
    family, inferred = paper_identity(url)
    if explicit and inferred and explicit != inferred:
        raise KnowledgeError("Knowledge paper version conflicts with its URL.")
    return family, explicit or inferred, url


def _report_gaps(run: Path, draft: dict[str, Any]) -> dict[str, Any] | None:
    """None denotes a partial report without attributable paper-level details."""
    path = run / "publication_gaps.json"
    if not path.is_symlink() and path.is_file():
        gaps = json.loads(path.read_bytes())
        if isinstance(gaps, dict) and gaps and all(isinstance(v, dict) for v in gaps.values()):
            return gaps
    metadata = draft.get("metadata")
    return None if isinstance(metadata, dict) and metadata.get("partial") else {}


def _fact_key(text: str, evidence: list[dict[str, Any]]) -> str:
    """Match public facts by content and ordered anchors, not by position or rationale."""
    return fingerprint([text, [(e["source_url"], e["location"], e["quote"]) for e in evidence]])


def _reviewed_facts(draft: dict[str, Any]) -> set[str]:
    """Use the original fact receipt; the public reading alone is not a review."""
    metadata = draft.get("metadata")
    language = metadata.get("language") if isinstance(metadata, dict) else None
    reviewed = set()
    claims = draft.get("claims", [])
    if not isinstance(claims, list):
        raise KnowledgeError("Knowledge report claims must be a list.")
    for row in claims:
        claim = claim_from_dict(row)
        if isinstance(claim.metadata.get("fact_review"), dict) and fact_is_reviewed(claim):
            public = public_claim_entry(claim, language=language or "en")
            reviewed.add(_fact_key(public["text"], public["evidence"]))
    return reviewed


def _include_entry(
    entry: object,
    section: int,
    index: int,
    report: LedgerReport,
    digest: str,
    papers: dict[str, dict[str, Any]],
    references: list[dict[str, Any]],
    coverage: dict[str, int],
    paper_keys: frozenset[str] | None,
    gaps: dict[str, Any] | None,
    reviewed: set[str],
) -> None:
    if not isinstance(entry, dict) or not isinstance(entry.get("source"), dict):
        raise KnowledgeError("Knowledge reading must identify its paper.")
    family, version, url = _source_identity(entry["source"])
    key = fingerprint(["paper-version:1", family, version])
    if paper_keys is not None and key not in paper_keys:
        return
    coverage["deep_reads"] += 1
    title = entry.get("title") or entry["source"].get("title")
    if not isinstance(title, str) or not title.strip():
        raise KnowledgeError("Knowledge paper title is missing.")
    claims = entry.get("claims")
    if not isinstance(claims, list):
        raise KnowledgeError("Knowledge public claims must be a list.")
    ids = []
    for ci, claim in enumerate(claims):
        if not isinstance(claim, dict):
            raise KnowledgeError("Knowledge public claim must be an object.")
        if claim.get("status", "supported") != "supported":
            coverage["excluded_claims"] += 1
            continue
        text, evidence = claim.get("text"), claim.get("evidence")
        if not isinstance(text, str) or not text.strip() or not evidence:
            coverage["excluded_claims"] += 1
            continue
        if not isinstance(evidence, list):
            raise KnowledgeError("Knowledge evidence must be a list.")
        public_evidence = []
        for item in evidence:
            if not isinstance(item, dict):
                raise KnowledgeError("Knowledge evidence must be an object.")
            efamily, eversion, _ = _source_identity({"url": item.get("source_url")})
            quote, location = item.get("quote"), item.get("location")
            if (
                efamily != family
                or (version and eversion and version != eversion)
                or not isinstance(quote, str)
                or not quote.strip()
                or not isinstance(location, str)
                or not location.strip()
            ):
                raise KnowledgeError("Knowledge evidence must belong to the paper and be anchored.")
            public_evidence.append(
                {"source_url": item["source_url"], "quote": quote, "location": location}
            )
        if _fact_key(text, public_evidence) not in reviewed:
            coverage["excluded_claims"] += 1
            continue
        pointer = f"/sections/{section}/metadata/deep_reads/{index}/claims/{ci}"
        ref_id = fingerprint([report.report_id, digest, pointer])
        references.append(
            {
                "ref_id": ref_id,
                "paper_key": key,
                "report_id": report.report_id,
                "report_sha256": digest,
                "json_pointer": pointer,
                "text": text,
                "admission": "saved_public_claim",
                "evidence": public_evidence,
            }
        )
        ids.append(ref_id)
    if not ids:
        coverage["readings_without_public_claims"] += 1
        return
    paper = papers.setdefault(
        key,
        {
            "paper_key": key,
            "paper_id": family,
            "version": version,
            "title": title,
            "source_urls": [],
            "ref_ids": [],
        },
    )
    if url not in paper["source_urls"]:
        paper["source_urls"].append(url)
    paper["ref_ids"].extend(ids)
    # Keep only public categories, never internal IDs or reviewer messages.
    if gaps is None:
        limits = {"partial_report"}
    else:
        detail = gaps.get(url, {})
        limits = {kind for kind, fields in (
            ("comparison", ("missing_result_ids", "invalid_result_bindings")),
            ("evaluation", ("unscoped_evaluation_claim_ids",)),
            ("method", ("method_flow",)),
            ("explanation", ("uncovered_claim_ids", "final_prose_sections")),
        ) if any(detail.get(field) for field in fields)}
    if limits:
        paper["limitations"] = sorted(limits.union(paper.get("limitations", [])))
