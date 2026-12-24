"""Public download boundaries and desktop PDF ingestion (no network)."""

import hashlib
import socket
from pathlib import Path
from unittest.mock import MagicMock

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


@pytest.mark.parametrize("address", ["127.0.0.1", "198.18.0.1"])
def test_dns_cannot_switch_to_private_network(
    monkeypatch: pytest.MonkeyPatch, address: str, tmp_path: Path,
) -> None:
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **kw: [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 443))
    ])
    source = build_direct_paper_source("https://openreview.net/pdf?id=Abc")
    with pytest.raises(IngestionError, match="non-public address") as error:
        public_pdf.ingest_public_pdf(source, tmp_path)
    assert address not in str(error.value)


@pytest.mark.parametrize("status", [200, 302])
def test_html_and_private_redirect_never_reach_reader(
    status: int, monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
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
