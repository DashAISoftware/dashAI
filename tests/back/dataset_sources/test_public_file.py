"""Downloads of datasets come from the internet and never from a private network."""

import socket
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import httpx
import pytest

from DashAI.back.dataset_sources import (
    openml_dataset_source,
    public_file,
    zenodo_dataset_source,
)
from DashAI.back.dataset_sources.openml_dataset_source import OpenMLDatasetSource
from DashAI.back.dataset_sources.zenodo_dataset_source import ZenodoDatasetSource

CONTENT = b"a,b\n1,2\n"
SOURCES = pytest.mark.parametrize("source", [OpenMLDatasetSource, ZenodoDatasetSource])


@contextmanager
def _serve(asked, location=None):
    """Serve a file, or a redirect that also sets a cookie."""

    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            """Keep quiet."""

        def do_GET(self):
            asked.append((self.path, self.headers["Host"], self.headers["Cookie"]))
            is_redirect = location and not self.path.endswith("/stored.csv")
            self.send_response(302 if is_redirect else 200)
            if is_redirect:
                self.send_header("Location", location)
                self.send_header("Set-Cookie", "visit=1; Path=/")
            self.end_headers()
            self.wfile.write(b"" if is_redirect else CONTENT)

    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
    thread.start()
    try:
        yield server.server_port
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.fixture(autouse=True)
def _without_proxies(monkeypatch):
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY"):
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.lower(), raising=False)
    monkeypatch.setenv("NO_PROXY", "*")


@pytest.fixture(name="names")
def _names(monkeypatch):
    """Choose the addresses that each made up name leads to."""
    names = {}
    look_up = socket.getaddrinfo

    def _look_up(host, port, *args, **values):
        if not str(host).endswith(".example.org"):
            return look_up(host, port, *args, **values)
        if not names.get(host):
            raise socket.gaierror(11001, "getaddrinfo failed")
        found = names[host]
        addresses = found.pop(0) if len(found) > 1 else found[0]
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 0, "", (address, port))
            for address in addresses
        ]

    monkeypatch.setattr(socket, "getaddrinfo", _look_up)
    return names


@pytest.fixture(name="public")
def _public(monkeypatch):
    """Treat one address of this computer as one of the internet."""
    monkeypatch.setattr(public_file, "_is_public", lambda text: text == "127.0.0.1")


def _download(source, url, folder, monkeypatch):
    """Download a dataset whose file is at the given address."""
    if source is OpenMLDatasetSource:
        monkeypatch.setattr(
            openml_dataset_source.openml.datasets,
            "get_dataset",
            lambda *args, **values: SimpleNamespace(url=url),
        )
    else:
        entry = {"key": "openml_61.csv", "links": {"content": url}}
        get = httpx.get

        def _get(address, **values):
            if not address.startswith(zenodo_dataset_source._ZENODO_API):
                return get(address, **values)
            request = httpx.Request("GET", address)
            return httpx.Response(200, json={"entries": [entry]}, request=request)

        monkeypatch.setattr(zenodo_dataset_source.httpx, "get", _get)
    source().download_dataset("61", str(folder))
    return (folder / "openml_61.csv").read_bytes()


@pytest.mark.parametrize(
    ("address", "is_public"),
    [
        ("8.8.8.8", True),
        ("2606:4700::1111", True),
        ("64:ff9b::8.8.8.8", True),
        ("127.0.0.1", False),
        ("0.0.0.0", False),
        ("10.0.0.5", False),
        ("100.64.0.1", False),
        ("169.254.1.1", False),
        ("224.0.0.1", False),
        ("::1", False),
        ("::ffff:10.0.0.5", False),
        ("::ffff:0:10.0.0.5", False),
        ("::10.0.0.5", False),
        ("64:ff9b::10.0.0.5", False),
        ("fd00::1", False),
        ("fe80::1%4", False),
        ("fec0::1", False),
        ("ff02::1", False),
    ],
)
def test_the_addresses_of_the_internet_are_known(address, is_public):
    assert public_file._is_public(address) is is_public


@SOURCES
def test_a_file_in_a_private_network_is_not_asked_for(source, tmp_path, monkeypatch):
    asked = []
    with (
        _serve(asked) as port,
        pytest.raises(ValueError, match="is in a private network"),
    ):
        _download(source, f"http://127.0.0.1:{port}/a.csv", tmp_path, monkeypatch)
    assert asked == []
    assert list(tmp_path.iterdir()) == []


@SOURCES
def test_a_redirect_to_a_private_network_is_not_followed(
    source, tmp_path, monkeypatch, public
):
    asked = []
    with (
        _serve(asked, "http://[::1]:9/a.csv") as port,
        pytest.raises(ValueError, match="is in a private network"),
    ):
        _download(source, f"http://127.0.0.1:{port}/a.csv", tmp_path, monkeypatch)
    assert len(asked) == 1
    assert list(tmp_path.iterdir()) == []


@SOURCES
def test_the_connection_goes_to_the_address_that_was_checked(
    source, tmp_path, monkeypatch, public, names
):
    names["data.example.org"] = [["::1", "127.0.0.1"], ["::1"]]
    asked = []
    with _serve(asked) as port:
        url = f"http://data.example.org:{port}/a.csv"
        assert _download(source, url, tmp_path, monkeypatch) == CONTENT
    assert asked == [("/a.csv", f"data.example.org:{port}", None)]


@SOURCES
def test_a_redirect_to_the_storage_of_a_service_is_followed(
    source, tmp_path, monkeypatch, public, names
):
    names["data.example.org"] = names["files.data.example.org"] = [["127.0.0.1"]]
    asked, stored = [], []
    with (
        _serve(stored) as storage,
        _serve(asked, f"http://files.data.example.org:{storage}/b.csv?key=1") as port,
    ):
        url = f"http://data.example.org:{port}/a.csv"
        assert _download(source, url, tmp_path, monkeypatch) == CONTENT
    assert [host for _, host, _ in asked] == [f"data.example.org:{port}"]
    assert [each[:2] for each in stored] == [
        ("/b.csv?key=1", f"files.data.example.org:{storage}")
    ]


@SOURCES
def test_a_redirect_in_the_same_server_keeps_its_cookie(
    source, tmp_path, monkeypatch, public, names
):
    names["data.example.org"] = [["127.0.0.1"]]
    asked = []
    with _serve(asked, "/stored.csv") as port:
        url = f"http://data.example.org:{port}/a.csv"
        assert _download(source, url, tmp_path, monkeypatch) == CONTENT
    assert [path for path, *_ in asked] == ["/a.csv", "/stored.csv"]
    assert asked[1][2] == "visit=1"


@SOURCES
def test_the_next_address_is_tried_when_one_does_not_answer(
    source, tmp_path, monkeypatch, names
):
    monkeypatch.setattr(public_file, "_is_public", lambda text: True)
    names["data.example.org"] = [["::1", "127.0.0.1"]]
    asked = []
    with _serve(asked) as port:
        url = f"http://data.example.org:{port}/a.csv"
        assert _download(source, url, tmp_path, monkeypatch) == CONTENT


@SOURCES
def test_a_proxy_of_the_environment_is_used(source, tmp_path, monkeypatch, names):
    asked = []
    with _serve(asked) as port:
        monkeypatch.setenv("HTTP_PROXY", f"127.0.0.1:{port}")
        monkeypatch.setenv("NO_PROXY", "other.example.org")
        url = "http://data.example.org/a.csv"
        assert _download(source, url, tmp_path, monkeypatch) == CONTENT
        with pytest.raises(ValueError, match="is in a private network"):
            _download(source, "http://[::1]/a.csv", tmp_path, monkeypatch)
        with pytest.raises(ValueError, match="other.example.org was not found"):
            _download(source, "http://other.example.org/", tmp_path, monkeypatch)
    assert [(path, host) for path, host, _ in asked] == [(url, "data.example.org")]


@SOURCES
def test_a_file_that_is_not_on_the_web_is_refused(source, tmp_path, monkeypatch):
    with pytest.raises(httpx.UnsupportedProtocol):
        _download(source, "ftp://data.example.org/a.csv", tmp_path, monkeypatch)
