"""Bounded HTTP downloads of public research materials, without credentials."""

from __future__ import annotations

import ipaddress
import socket
import ssl
from contextlib import closing
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from typing import BinaryIO
from urllib.parse import SplitResult, urljoin, urlsplit
from urllib.request import getproxies, proxy_bypass

from research_radar.exceptions import IngestionError

MAX_BYTES = 64 * 1024 * 1024


def public_url_parts(url: str) -> SplitResult:
    """Validate destinations independently of source-specific URL policies."""
    try:
        parts = urlsplit(url)
        if parts.scheme not in {"http", "https"} or parts.username is not None or "\\" in url:
            raise ValueError
        # Check the same IDNA hostname used on the wire, including for proxy bypass.
        host = parts.hostname or ""
        if not host.isascii():
            host = host.encode("idna").decode("ascii").lower()
            parts = parts._replace(netloc=host if parts.port is None else f"{host}:{parts.port}")
        host = host.rstrip(".")
        if (not host or not host.isprintable() or " " in host or "%" in host or parts.port == 0
                or host.endswith((".local", ".localhost")) or host == "localhost"):
            raise ValueError
        try:
            # Include numeric IPv4 aliases understood by the system resolver (e.g. 127.1).
            address = ipaddress.ip_address(host if ":" in host else socket.inet_aton(host))
        except OSError:
            address = None
        if address is not None and (not address.is_global or address.is_multicast):
            raise ValueError
    except ValueError:
        raise IngestionError("Expected a public HTTP(S) URL without credentials.") from None
    return parts


def _public_socket(address: tuple[str, int], timeout: float, *_: object) -> socket.socket:
    # Direct connections must use the same addresses we checked.
    peers = socket.getaddrinfo(*address, type=socket.SOCK_STREAM)
    if not peers:
        raise IngestionError("DNS returned no addresses")
    for *_, peer in peers:
        ip = ipaddress.ip_address(peer[0])
        if not ip.is_global or ip.is_multicast:
            raise IngestionError("DNS resolved to a non-public address; connection blocked")

    last_error = None
    for family, kind, proto, _, peer in peers:
        sock = socket.socket(family, kind, proto)
        try:
            sock.settimeout(timeout)
            sock.connect(peer)
            return sock
        except OSError as exc:
            sock.close()
            last_error = exc
    raise last_error


def _connection(parts: SplitResult, timeout: int) -> tuple[HTTPConnection, str]:
    secure = parts.scheme == "https"
    connection = HTTPSConnection if secure else HTTPConnection
    target = parts.path or "/"
    if parts.query:
        target += "?" + parts.query
    proxy = getproxies().get(parts.scheme)
    host, port = parts.hostname, parts.port or (443 if secure else 80)
    authority = f"[{host}]:{port}" if ":" in host else f"{host}:{port}"
    # NO_PROXY can name a port; macOS exceptions may match only the bare hostname.
    if (not proxy or proxy_bypass(parts.netloc.lower())
            or proxy_bypass(host if parts.port is not None else authority)):
        client = connection(parts.netloc, timeout=timeout)
        client._create_connection = _public_socket
        return client, target

    endpoint = urlsplit(proxy if "://" in proxy else "http://" + proxy)
    if (endpoint.scheme != "http" or not endpoint.hostname or endpoint.username is not None
            or endpoint.port == 0):
        raise IngestionError("Expected an HTTP proxy without credentials.")
    # The proxy resolves the origin. A separate local lookup cannot pin its destination.
    client = connection(endpoint.hostname, endpoint.port or 80, timeout=timeout)
    if secure:
        client.set_tunnel(host, port, headers={"Host": authority})
    else:
        target = parts._replace(fragment="").geturl()
    return client, target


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
        client, target = _connection(parts, timeout)
        with closing(client):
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
