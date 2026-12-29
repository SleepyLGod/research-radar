"""Semantic Scholar discovery connector."""

from __future__ import annotations

import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from research_radar.discovery.base import DiscoveryContext
from research_radar.discovery.dedupe import priority_score
from research_radar.discovery.optional_credential import OptionalCredential
from research_radar.discovery.paper_search import REQUEST_TIMEOUT, search_papers
from research_radar.discovery.query_diagnostics import QueryDiagnostics
from research_radar.exceptions import DiscoveryError
from research_radar.models import SourceCandidate, SourceType
from research_radar.security.secrets import SecretManager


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

        queries = context.topic.queries
        diagnostics = QueryDiagnostics(self.name, len(queries))
        self.diagnostics = diagnostics.snapshot(0)
        headers = {"User-Agent": "ResearchRadar/0.0.0"}
        credential = self._credential.get() if queries else None
        if credential:
            headers["x-api-key"] = credential

        def fetch(query: str) -> list[SourceCandidate]:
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
            with urlopen(request, timeout=REQUEST_TIMEOUT) as response:
                payload = json.loads(response.read().decode("utf-8"))
            return self._parse(payload, context)

        # Standard API keys allow one request per second.
        candidates = search_papers(queries, fetch, diagnostics, min_interval=1 if credential else 0)
        self.diagnostics = diagnostics.snapshot(len(candidates), self._credential.warnings())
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
