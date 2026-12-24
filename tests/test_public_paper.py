"""Public download boundaries and desktop PDF ingestion (no network)."""

import hashlib
import socket
from io import BytesIO
from pathlib import Path
from unittest.mock import MagicMock
from urllib.request import proxy_bypass_environment

import pytest

from research_radar.exceptions import IngestionError
from research_radar.ingestion import download, pdf, public_pdf
from research_radar.ingestion.router import ingest_source
from research_radar.models import SourceCandidate, SourceType
from research_radar.pipeline.paper import build_direct_paper_source
from research_radar.storage.paper_ledger import (
    paper_id_for_url,
    paper_identity,
    paper_source_reference,
)


@pytest.fixture(autouse=True)
def proxies(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    """Keep the developer's network settings out of these tests."""
    settings: dict[str, str] = {}
    monkeypatch.setattr(download, "getproxies", lambda: settings)
    monkeypatch.setattr(download, "proxy_bypass", lambda host: False)
    return settings


@pytest.mark.parametrize("path", ["abs/2401.12345v2", "pdf/2401.12345v2.pdf#page=4"])
def test_versioned_arxiv_links_share_pdf(path: str) -> None:
    assert public_pdf.public_paper_url(f"https://arxiv.org/{path}") == (
        "https://arxiv.org/pdf/2401.12345v2"
    )


@pytest.mark.parametrize("url", [
    "https://openreview.net/pdf?id=A&key=secret",
    "https://openreview.net/forum?id=A&id=B",
    "https://notopenreview.net/pdf?id=A",
    "file:///paper.pdf", "https://example.org/abstract",
    "http://localhost/a.pdf", "https://[::1]/a.pdf", "http://192.168.1.1/a.pdf",
    "https://198.18.0.33/a.pdf", "http://127.1/a.pdf",
    "https://localhost\u3002/a.pdf", "https://\uff11\uff12\uff17.0.0.1/a.pdf",
    "https://secret@example.org/a.pdf", "https://example.org/a.pdf?key=secret",
])
def test_invalid_paper_url_is_redacted(url: str) -> None:
    with pytest.raises(IngestionError) as error:
        public_pdf.public_paper_url(url)
    assert "secret" not in str(error.value)


def test_distinct_files_in_one_repo_are_not_one_paper() -> None:
    root = "https://github.com/user/repo/raw/main/"
    assert paper_id_for_url(root + "a.pdf") != paper_id_for_url(root + "b.pdf")


def test_legacy_arxiv_versions_share_a_family_but_not_a_version() -> None:
    family, version = paper_identity("https://arxiv.org/abs/hep-th/9711200v1")
    assert version == "v1"
    assert paper_identity("https://arxiv.org/pdf/hep-th/9711200v2.pdf") == (family, "v2")
    assert paper_identity("https://arxiv.org/abs/hep-th/9711200") == (family, None)


def test_direct_pdf_filename_is_not_an_arxiv_id() -> None:
    source = build_direct_paper_source("https://example.org/2401.12345v2.pdf")
    assert source.title == "2401.12345v2.pdf"
    assert source.canonical_id is None


def test_openreview_identity_is_not_a_version() -> None:
    forum = "https://openreview.net/forum?id=Ab-c_9"
    pdf = "https://openreview.net/pdf?id=Ab-c_9"
    assert public_pdf.public_paper_url(forum) == public_pdf.public_paper_url(pdf) == pdf
    assert build_direct_paper_source(pdf).canonical_id == "OpenReview:Ab-c_9"
    assert paper_id_for_url(forum) == paper_id_for_url(pdf)
    assert paper_id_for_url(forum) != paper_id_for_url(pdf.lower())


def test_signed_redirect_is_used_only_for_download(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    client = MagicMock()
    monkeypatch.setattr(download, "HTTPSConnection", client)
    redirect, document = MagicMock(), MagicMock()
    client.return_value.getresponse.return_value.__enter__.side_effect = [redirect, document]
    redirect.status = 302
    redirect.getheader.return_value = "https://cdn.example.org/file?sig=secret%2B&part=2#page=4"
    document.status = 200
    document.length = None
    document.read.return_value = b"%PDF-1.4"
    url = "https://openreview.net/pdf?id=Abc"
    assert pdf.download_pdf(url) == b"%PDF-1.4"
    assert [c.args[1] for c in client.return_value.request.call_args_list] == [
        "/pdf?id=Abc", "/file?sig=secret%2B&part=2",
    ]
    client.return_value.getresponse.return_value.__enter__.side_effect = [redirect, document]
    document.status = 403
    source = build_direct_paper_source(url)
    with pytest.raises(IngestionError, match="HTTP 403") as error:
        public_pdf.ingest_public_pdf(source, tmp_path)
    assert source.url == url and "secret" not in str(error.value)


@pytest.mark.parametrize(("bypass", "address"), [
    (None, "127.0.0.1"), (None, "198.18.0.33"), (None, "::1"),
    ("example.org", "10.0.0.4"), ("example.org:8443", "198.18.0.33"),
])
def test_dns_cannot_switch_to_private_network(
    monkeypatch: pytest.MonkeyPatch, proxies: dict[str, str], tmp_path: Path,
    bypass: str | None, address: str,
) -> None:
    if bypass:
        proxies["https"] = "http://127.0.0.1:8080"
        monkeypatch.setattr(download, "proxy_bypass", lambda host: host == bypass)
    make_socket = MagicMock()
    monkeypatch.setattr(socket, "socket", make_socket)
    family = socket.AF_INET6 if ":" in address else socket.AF_INET
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **kw: [
        (family, socket.SOCK_STREAM, 6, "", (address, 8443))
    ])
    source = build_direct_paper_source("https://EXAMPLE.ORG:8443/a.pdf")
    with pytest.raises(IngestionError, match="non-public address") as error:
        public_pdf.ingest_public_pdf(source, tmp_path)
    make_socket.assert_not_called()
    assert address not in str(error.value)


@pytest.mark.parametrize(("redirect_ip", "blocked"), [
    ("93.184.216.35", False), ("198.18.0.166", True),
])
def test_download_pins_public_address_and_rechecks_redirect(
    monkeypatch: pytest.MonkeyPatch, redirect_ip: str, blocked: bool,
) -> None:
    dns = MagicMock(side_effect=[
        [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 80))]
        for ip in ("93.184.216.34", redirect_ip)
    ])
    monkeypatch.setattr(socket, "getaddrinfo", dns)
    origin, cdn = MagicMock(), MagicMock()
    origin.makefile.return_value = BytesIO(
        b"HTTP/1.1 302 Found\r\nLocation: http://cdn.example.org/a.pdf?sig=secret\r\n\r\n"
    )
    cdn.makefile.return_value = BytesIO(b"HTTP/1.1 200 OK\r\nContent-Length: 8\r\n\r\n%PDF-1.4")
    monkeypatch.setattr(socket, "socket", MagicMock(side_effect=[origin, cdn]))
    url = "http://example.org/a.pdf"
    if blocked:
        with pytest.raises(IngestionError, match="non-public address") as error:
            pdf.download_pdf(url)
        assert "secret" not in str(error.value)
        cdn.connect.assert_not_called()
    else:
        assert pdf.download_pdf(url) == b"%PDF-1.4"
        cdn.connect.assert_called_once_with((redirect_ip, 80))
    origin.connect.assert_called_once_with(("93.184.216.34", 80))
    assert [call.args[0] for call in dns.call_args_list] == ["example.org", "cdn.example.org"]


@pytest.mark.parametrize(("url", "direct"), [
    ("https://example.org/a.pdf", True),
    ("https://example.org:443/a.pdf", True),
    ("https://example.org:8443/a.pdf", False),
    ("http://example.org/a.pdf", True),
    ("http://example.org:8080/a.pdf", False),
    ("https://[2606:4700:4700::1111]/a.pdf", True),
])
def test_proxy_bypass_matches_effective_port(
    monkeypatch: pytest.MonkeyPatch, proxies: dict[str, str], url: str, direct: bool,
) -> None:
    parts = download.public_url_parts(url)
    proxies[parts.scheme] = "http://proxy.example:3128"
    proxies["no"] = "example.org:443,example.org:80,[2606:4700:4700::1111]:443"
    monkeypatch.setattr(
        download, "proxy_bypass", lambda host: proxy_bypass_environment(host, proxies)
    )
    client, _ = download._connection(parts, timeout=60)
    assert client.host == (parts.hostname if direct else "proxy.example")


def test_proxy_keeps_origin_and_reselects_route_on_redirect(
    monkeypatch: pytest.MonkeyPatch, proxies: dict[str, str],
) -> None:
    proxies.update(http="http://127.0.0.1:8080", https="http://127.0.0.1:8081")
    dns = MagicMock(side_effect=socket.gaierror())
    monkeypatch.setattr(socket, "getaddrinfo", dns)
    first, second = MagicMock(), MagicMock()
    monkeypatch.setattr(download, "HTTPConnection", first)
    monkeypatch.setattr(download, "HTTPSConnection", second)
    redirect = first.return_value.getresponse.return_value.__enter__.return_value
    redirect.status = 302
    redirect.getheader.return_value = "https://files.example.org/a.pdf?sig=a%2Bb#page=1"
    document = second.return_value.getresponse.return_value.__enter__.return_value
    document.status, document.length = 200, 8
    document.read.return_value = b"%PDF-1.4"
    url = "http://example.org/a.pdf"
    assert pdf.download_pdf(url) == b"%PDF-1.4"
    dns.assert_not_called()
    first.assert_called_once_with("127.0.0.1", 8080, timeout=60)
    assert first.return_value.request.call_args.args[1] == url
    second.assert_called_once_with("127.0.0.1", 8081, timeout=60)
    assert second.return_value.set_tunnel.call_args.args == ("files.example.org", 443)
    assert second.return_value.request.call_args.args[1] == "/a.pdf?sig=a%2Bb"


@pytest.mark.parametrize(("host", "authority"), [
    ("b\u00fccher.example", "xn--bcher-kva.example:443"),
    ("[2606:4700:4700::1111]:8443", "[2606:4700:4700::1111]:8443"),
])
def test_proxy_tunnel_uses_checked_authority(
    monkeypatch: pytest.MonkeyPatch, proxies: dict[str, str], host: str, authority: str,
) -> None:
    proxies["https"] = "http://127.0.0.1:8080"
    bypass = MagicMock(return_value=False)
    monkeypatch.setattr(download, "proxy_bypass", bypass)
    proxy = MagicMock()
    proxy.makefile.return_value = BytesIO(b"HTTP/1.1 403 Forbidden\r\n\r\n")
    monkeypatch.setattr(socket, "create_connection", lambda *args: proxy)
    with pytest.raises(IngestionError, match="transport failure"):
        pdf.download_pdf(f"https://{host}/a.pdf")
    bypass.assert_any_call(authority.removesuffix(":443"))
    request = proxy.sendall.call_args.args[0].decode("ascii").splitlines()
    assert request[0].split()[:2] == ["CONNECT", authority]
    assert f"Host: {authority}" in request


def test_proxy_failure_never_falls_back_to_direct(
    monkeypatch: pytest.MonkeyPatch, proxies: dict[str, str],
) -> None:
    proxies["https"] = "http://127.0.0.1:8080"
    connect = MagicMock(side_effect=ConnectionRefusedError("secret"))
    monkeypatch.setattr(socket, "create_connection", connect)
    direct = MagicMock()
    monkeypatch.setattr(download, "_public_socket", direct)
    with pytest.raises(IngestionError, match="transport failure") as error:
        pdf.download_pdf("https://example.org/a.pdf?sig=secret")
    assert "secret" not in str(error.value)
    assert connect.call_args.args[0] == ("127.0.0.1", 8080)
    direct.assert_not_called()


@pytest.mark.parametrize("status", [200, 302])
def test_html_and_private_redirect_never_reach_reader(
    status: int, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, proxies: dict[str, str],
) -> None:
    proxies["https"] = "http://127.0.0.1:8080"
    client = MagicMock()
    monkeypatch.setattr(download, "HTTPSConnection", client)
    response = client.return_value.getresponse.return_value.__enter__.return_value
    response.status = status
    response.length = None
    response.getheader.return_value = "https://127.0.0.1/file.pdf?sig=secret"
    response.read.return_value = b"<html>Abstract</html>"
    source = build_direct_paper_source("https://example.org/paper.pdf")
    reason = "not a PDF" if status == 200 else "redirect target rejected"
    with pytest.raises(IngestionError, match=reason) as error:
        public_pdf.ingest_public_pdf(source, tmp_path)
    assert "secret" not in str(error.value)
    assert client.call_count == 1
    assert not (tmp_path / "paper.pdf").exists()


def test_daily_checks_the_actual_pdf_location(tmp_path: Path) -> None:
    source = SourceCandidate("Paper", "https://example.org/paper", SourceType.PAPER,
                             "offline", metadata={"pdf_url": "file:///paper.pdf"})
    with pytest.raises(IngestionError, match="public HTTP"):
        ingest_source(source, tmp_path)
    assert not list(tmp_path.iterdir())


def test_web_material_is_complete_or_rejected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    client = MagicMock()
    monkeypatch.setattr(download, "HTTPSConnection", client)
    response = client.return_value.getresponse.return_value.__enter__.return_value
    response.status = 200
    body = b"<p>Paper</p>"
    monkeypatch.setattr(download, "MAX_BYTES", len(body))
    response.read.return_value = body
    response.length = len(body)
    source = build_direct_paper_source("https://example.org/article?format=html")
    assert ingest_source(source, tmp_path).text == "Paper"
    response.read.assert_called_once_with(len(body) + 1)
    response.read.return_value = body[:-1]
    with pytest.raises(IngestionError, match="Incomplete"):
        ingest_source(source, tmp_path)
    response.length = None
    response.read.return_value = body + b"!"
    with pytest.raises(IngestionError, match="size limit"):
        ingest_source(source, tmp_path)


def test_corrupt_pdf_cannot_fall_back_to_abstract(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    monkeypatch.setattr(pdf, "download_public", lambda url: b"%PDF-1.4\ninvalid document")
    source = build_direct_paper_source("https://arxiv.org/pdf/2401.12345")
    with pytest.raises(IngestionError, match="PDF text extraction failed"):
        public_pdf.ingest_public_pdf(source, tmp_path)


def test_local_pdf_is_bound_to_bytes_before_parsing(tmp_path: Path) -> None:
    digest = hashlib.sha256(b"%PDF-1.4").hexdigest()
    urn = f"urn:sha256:{digest}"
    source = SourceCandidate("PDF", urn, SourceType.PAPER, "local_pdf")
    assert paper_source_reference(urn) == urn
    assert paper_source_reference("urn:sha256:../secret") is None
    assert paper_source_reference("file:///secret.pdf") is None
    with pytest.raises(IngestionError, match="local PDF missing"):
        public_pdf.ingest_local_pdf(source, tmp_path)
    path = tmp_path / "imports" / f"{digest}.pdf"
    path.parent.mkdir()
    path.write_bytes(b"%PDF-1.5")
    with pytest.raises(IngestionError, match="changed local PDF") as error:
        public_pdf.ingest_local_pdf(source, tmp_path)
    assert str(tmp_path) not in str(error.value)
    path.write_bytes(b"%PDF-1.4")
    with pytest.raises(IngestionError, match="text extraction failed"):
        public_pdf.ingest_local_pdf(source, tmp_path)
