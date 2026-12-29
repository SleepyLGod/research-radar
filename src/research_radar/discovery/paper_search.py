"""Query pacing for paper search connectors."""

from collections.abc import Callable
from email.utils import parsedate_to_datetime
from time import monotonic, sleep, time
from urllib.error import HTTPError

from research_radar.discovery.query_diagnostics import QueryDiagnostics
from research_radar.models import SourceCandidate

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


def search_papers(
    queries: list[str],
    fetch: Callable[[str], list[SourceCandidate]],
    diagnostics: QueryDiagnostics,
    *,
    min_interval: float = 0,
) -> list[SourceCandidate]:
    """Keep successes and allow one bounded cooldown before the next distinct query."""
    candidates = []
    next_start = 0.0
    waited = False
    for query in queries:
        if (delay := next_start - monotonic()) > 0:
            sleep(delay)
        next_start = monotonic() + min_interval
        try:
            candidates.extend(fetch(query))
        except OSError as exc:
            diagnostics.failure(exc)
            if isinstance(exc, HTTPError) and exc.code == 429:
                delay = _retry_after(exc)
                if waited or not 0 < delay <= REQUEST_TIMEOUT:
                    break
                next_start = max(next_start, monotonic() + delay)
                waited = True
        else:
            diagnostics.succeeded += 1
    return candidates
