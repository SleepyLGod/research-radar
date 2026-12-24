"""Bounded HTTP downloads of public research materials, without credentials."""

from __future__ import annotations

import ipaddress
import socket
import ssl
from contextlib import closing
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from typing import BinaryIO
from urllib.parse import SplitResult, urljoin, urlsplit

from research_radar.exceptions import IngestionError

MAX_BYTES = 64 * 1024 * 1024


def public_url_parts(url: str) -> SplitResult:
    """Validate destinations independently of source-specific URL policies."""
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").rstrip(".")
        if (parts.scheme not in {"http", "https"} or not host or parts.username is not None
                or "\\" in url or "%" in host or parts.port == 0
                or host.endswith((".local", ".localhost")) or host == "localhost"):
            raise ValueError
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address is not None and (not address.is_global or address.is_multicast):
            raise ValueError
    except ValueError:
        raise IngestionError("Expected a public HTTP(S) URL without credentials.") from None
    return parts


def _public_socket(address: tuple[str, int], timeout: float, *_: object) -> socket.socket:
    # Pin the connection to the address we checked. HTTPS still uses the hostname for TLS.
    last_error = None
    for family, kind, proto, _, peer in socket.getaddrinfo(*address, type=socket.SOCK_STREAM):
        ip = ipaddress.ip_address(peer[0])
        if not ip.is_global or ip.is_multicast:
            raise IngestionError("DNS resolved to a non-public address; connection blocked")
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
    raise IngestionError("DNS returned no addresses")


def read_limited(stream: BinaryIO) -> bytes:
    """Reject oversized material instead of returning a truncated source."""
    data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise IngestionError("Material exceeds size limit.")
    return data


def download_public(url: str, *, timeout: int = 60, accept: str = "*/*") -> bytes:
    """Fetch only checked destinations; keep signed URLs and transport details out of errors."""
    try:
        return _download(public_url_parts(url), timeout, accept)
    except socket.gaierror:
        raise IngestionError("DNS lookup failed") from None
    except ssl.SSLError:
        raise IngestionError("TLS negotiation failed") from None
    except TimeoutError:
        raise IngestionError("Download timed out") from None
    except (OSError, HTTPException, ValueError):
        raise IngestionError("Network or HTTP transport failure") from None


def _download(parts: SplitResult, timeout: int, accept: str) -> bytes:
    for _ in range(6):
        connection = HTTPSConnection if parts.scheme == "https" else HTTPConnection
        with closing(connection(parts.netloc, timeout=timeout)) as client:
            client._create_connection = _public_socket
            # Preserve signed URLs exactly on the wire, never as the saved source.
            target = parts.path or "/"
            if parts.query:
                target += "?" + parts.query
            client.request("GET", target, headers={"User-Agent": "ResearchRadar", "Accept": accept})
            with client.getresponse() as response:
                location = response.getheader("Location")
                if response.status in (301, 302, 303, 307, 308) and location:
                    try:
                        parts = public_url_parts(urljoin(parts.geturl(), location))
                    except (ValueError, IngestionError):
                        raise IngestionError("redirect target rejected") from None
                    continue
                if response.status != 200:
                    raise IngestionError(f"HTTP {response.status}")
                # HTTPResponse.read(n) can return early without raising IncompleteRead.
                expected = response.length
                data = read_limited(response)
                if expected is not None and len(data) != expected:
                    raise IngestionError("Incomplete download.")
                return data
    raise IngestionError("Redirect limit reached")
