"""PDF-only acquisition for the desktop reader."""

from __future__ import annotations

import hashlib
import ipaddress
import socket
import ssl
from contextlib import closing
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from research_radar.discovery.dedupe import arxiv_paper_id, local_pdf_digest, openreview_id
from research_radar.exceptions import IngestionError
from research_radar.ingestion.paper_quality import passes_research_brief_text_quality
from research_radar.ingestion.pdf import extract_pdf
from research_radar.models import Artifact, SourceCandidate

_INVALID = "Use a public arXiv, OpenReview or PDF link without credentials or extra parameters."
_MAX_BYTES = 64 * 1024 * 1024


def _unavailable(reason: str) -> IngestionError:
    # Only controlled labels and numeric HTTP status codes may enter run diagnostics.
    return IngestionError(f"Could not obtain readable PDF full text: {reason}.")


def public_paper_url(url: str, *, redirect: bool = False) -> str:
    """Normalize arXiv links without resolving an unspecified version."""
    try:
        parts = urlsplit(url)
        host = parts.hostname
        if (parts.scheme not in {"http", "https"} or not host or parts.username is not None
                or "\\" in url or "%" in host or parts.port == 0
                or host.rstrip(".").endswith((".local", ".localhost")) or host == "localhost"):
            raise ValueError
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address is not None and (not address.is_global or address.is_multicast):
            raise ValueError
    except ValueError:
        raise IngestionError(_INVALID) from None
    if not redirect:
        if parts.query:
            paper_id = openreview_id(url)
            if not paper_id or parts.query != f"id={paper_id}":
                raise IngestionError(_INVALID)
            return f"https://openreview.net/pdf?id={paper_id}"
        if arxiv_id := arxiv_paper_id(host, parts.path):
            return f"https://arxiv.org/pdf/{arxiv_id}"
        if not parts.path.lower().endswith(".pdf"):
            raise IngestionError(_INVALID)
    return parts._replace(fragment="").geturl()


def _public_socket(address: tuple[str, int], timeout: float, *_: object) -> socket.socket:
    # Pin the connection to the address we checked. HTTPS still uses the hostname for TLS.
    last_error = None
    for family, kind, proto, _, peer in socket.getaddrinfo(*address, type=socket.SOCK_STREAM):
        ip = ipaddress.ip_address(peer[0])
        if not ip.is_global or ip.is_multicast:
            raise _unavailable("DNS resolved to a non-public address; connection blocked")
        sock = socket.socket(family, kind, proto)
        try:
            sock.settimeout(timeout)
            sock.connect(peer)
            return sock
        except OSError as exc:
            sock.close()
            last_error = exc
    if last_error is not None:
        raise last_error
    raise _unavailable("DNS returned no addresses")


def _download(url: str) -> bytes:
    for _ in range(6):
        parts = urlsplit(url)
        connection = HTTPSConnection if parts.scheme == "https" else HTTPConnection
        with closing(connection(parts.netloc, timeout=60)) as client:
            client._create_connection = _public_socket
            # Preserve signed URLs exactly on the wire, never as the saved source.
            target = parts.path or "/"
            if parts.query:
                target += "?" + parts.query
            client.request("GET", target, headers={"User-Agent": "ResearchRadar"})
            with client.getresponse() as response:
                if response.status in (301, 302, 303, 307, 308) and response.getheader("Location"):
                    try:
                        target = urljoin(url, response.getheader("Location"))
                        url = public_paper_url(target, redirect=True)
                    except (ValueError, IngestionError):
                        raise _unavailable("redirect target rejected") from None
                    continue
                if response.status != 200:
                    raise _unavailable(f"HTTP {response.status}")
                data = response.read(_MAX_BYTES + 1)
                if len(data) > _MAX_BYTES:
                    raise _unavailable("PDF exceeds size limit")
                if not data.startswith(b"%PDF-"):
                    raise _unavailable("HTTP 200 but not a PDF")
                return data
    raise _unavailable("redirect limit reached")


def ingest_public_pdf(source: SourceCandidate, directory: Path) -> Artifact:
    """Never use the generic web-page or abstract fallback for a desktop paper."""
    try:
        data = _download(public_paper_url(source.url))
    except socket.gaierror:
        raise _unavailable("DNS lookup failed") from None
    except ssl.SSLError:
        raise _unavailable("TLS negotiation failed") from None
    except TimeoutError:
        raise _unavailable("download timed out") from None
    except (OSError, HTTPException, ValueError):
        raise _unavailable("network or HTTP transport failure") from None

    try:
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "paper.pdf"
        path.write_bytes(data)
    except OSError:
        raise _unavailable("PDF could not be saved") from None
    return _read_pdf(source, path)


def ingest_local_pdf(source: SourceCandidate, workspace: Path) -> Artifact:
    """Read the immutable, content-addressed import without resolving any user path."""
    digest = local_pdf_digest(source.url)
    if not digest:
        raise _unavailable("invalid local PDF identity")
    folder = workspace / "imports"
    path = folder / f"{digest}.pdf"
    try:
        if folder.is_symlink() or path.is_symlink() or not path.is_file():
            raise _unavailable("local PDF missing")
        with path.open("rb") as stream:
            data = stream.read(_MAX_BYTES + 1)
    except OSError:
        raise _unavailable("cannot read local PDF") from None
    if (len(data) > _MAX_BYTES or not data.startswith(b"%PDF-")
            or hashlib.sha256(data).hexdigest() != digest):
        raise _unavailable("invalid or changed local PDF")
    return _read_pdf(source, path)


def _read_pdf(source: SourceCandidate, path: Path) -> Artifact:
    try:
        artifact = extract_pdf(source, path)
    except IngestionError:
        raise _unavailable("PDF text extraction failed") from None
    if not passes_research_brief_text_quality(artifact):
        raise _unavailable("insufficient readable text")
    return artifact
