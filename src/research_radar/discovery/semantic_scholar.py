"""Semantic Scholar discovery connector."""

from __future__ import annotations

import json
from email.utils import parsedate_to_datetime
from time import monotonic, sleep, time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from research_radar.discovery.base import DiscoveryContext
from research_radar.discovery.dedupe import priority_score
from research_radar.discovery.optional_credential import OptionalCredential
from research_radar.discovery.query_diagnostics import QueryDiagnostics
from research_radar.exceptions import DiscoveryError
from research_radar.models import SourceCandidate, SourceType
from research_radar.security.secrets import SecretManager

REQUEST_TIMEOUT = 20


def _retry_after(error: HTTPError) -> float:
    """Accept a server delay in seconds or an HTTP date, never a guessed backoff."""
    value = (error.headers or {}).get("Retry-After", "").strip()
    if not value:
        return 0
    try:
        if value.isdecimal():
            return int(value)
        return parsedate_to_datetime(value).timestamp() - time()
    except (ValueError, OverflowError, OSError):
        return 0


class SemanticScholarConnector:
    """Discover papers through Semantic Scholar Graph API."""

    name = "semantic_scholar"
    endpoint = "https://api.semanticscholar.org/graph/v1/paper/search"

    def __init__(self, secrets: SecretManager | None = None) -> None:
        self._credential = OptionalCredential(
            secrets.get_semantic_scholar_api_key if secrets is not None else None
        )
        self.diagnostics: dict[str, object] = {}

    def discover(self, context: DiscoveryContext) -> list[SourceCandidate]:
        """Return Semantic Scholar paper candidates."""

        candidates: list[SourceCandidate] = []
        queries = context.topic.queries
        diagnostics = QueryDiagnostics(self.name, len(queries))
        self.diagnostics = diagnostics.snapshot(0)
        headers = {"User-Agent": "ResearchRadar/0.0.0"}
        credential = self._credential.get() if queries else None
        if credential:
            headers["x-api-key"] = credential
        next_start = 0.0
        waited = False
        for query in queries:
            params = urlencode(
                {
                    "query": query,
                    "limit": str(context.limit),
                    "fields": (
                        "title,url,abstract,authors,year,publicationDate,"
                        "externalIds,openAccessPdf"
                    ),
                }
            )
            request = Request(f"{self.endpoint}?{params}", headers=headers)
            if (delay := next_start - monotonic()) > 0:
                sleep(delay)
            if credential:
                next_start = monotonic() + 1  # Standard API keys allow one request per second.
            try:
                with urlopen(request, timeout=REQUEST_TIMEOUT) as response:
                    payload = json.loads(response.read().decode("utf-8"))
            except OSError as exc:
                diagnostics.failure(exc)
                if isinstance(exc, HTTPError) and exc.code == 429:
                    # Allow one short cooldown before the next distinct query, not a retry.
                    delay = _retry_after(exc)
                    if waited or not 0 < delay <= REQUEST_TIMEOUT:
                        break
                    next_start = max(next_start, monotonic() + delay)
                    waited = True
                continue
            candidates.extend(self._parse(payload, context))
            diagnostics.succeeded += 1
        self.diagnostics = diagnostics.snapshot(
            len(candidates), self._credential.warnings(),
        )
        self.diagnostics["skipped_query_count"] = (
            len(queries) - diagnostics.succeeded - diagnostics.failed
        )
        if diagnostics.failed and not diagnostics.succeeded:
            raise DiscoveryError(
                f"Semantic Scholar discovery failed ({diagnostics.failed} requests failed)."
            ) from None
        return candidates

    def _parse(
        self,
        payload: dict[str, object],
        context: DiscoveryContext,
    ) -> list[SourceCandidate]:
        rows = payload.get("data", [])
        if not isinstance(rows, list):
            return []
        candidates: list[SourceCandidate] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            title = row.get("title")
            url = row.get("url")
            if not isinstance(title, str) or not isinstance(url, str):
                continue
            authors = []
            for author in row.get("authors", []):
                if isinstance(author, dict) and isinstance(author.get("name"), str):
                    authors.append(author["name"])
            candidates.append(
                SourceCandidate(
                    title=title,
                    url=url,
                    canonical_id=_semantic_id(row),
                    source_type=SourceType.PAPER,
                    source_name=self.name,
                    authors=authors,
                    published_at=str(row.get("publicationDate") or row.get("year") or ""),
                    summary=row.get("abstract") if isinstance(row.get("abstract"), str) else None,
                    score=0.75 + priority_score(url, context.topic.priority_sources),
                    metadata={
                        "external_ids": row.get("externalIds", {}),
                        "pdf_url": _open_access_pdf_url(row),
                    },
                )
            )
        return candidates


def _semantic_id(row: dict[str, object]) -> str | None:
    external_ids = row.get("externalIds")
    if isinstance(external_ids, dict):
        for key in ["DOI", "ArXiv", "CorpusId"]:
            value = external_ids.get(key)
            if isinstance(value, str):
                return f"{key}:{value}"
            if isinstance(value, int):
                return f"{key}:{value}"
    return None


def _open_access_pdf_url(row: dict[str, object]) -> str | None:
    open_access_pdf = row.get("openAccessPdf")
    if not isinstance(open_access_pdf, dict):
        return None
    url = open_access_pdf.get("url")
    if isinstance(url, str) and url:
        return url
    return None
