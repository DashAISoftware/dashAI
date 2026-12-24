"""Downloads of the files of a Zenodo record."""

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest

from DashAI.back.dataset_sources import public_file, zenodo_dataset_source
from DashAI.back.dataset_sources.zenodo_dataset_source import ZenodoDatasetSource


@pytest.fixture(name="zenodo")
def _zenodo(monkeypatch):
    """Answer as Zenodo with a record whose files have the given names."""
    names, asked = [], []

    def _get(url, **values):
        asked.append(url)
        entries = [
            {"key": name, "links": {"content": "https://zenodo.org/file"}}
            for name in names
        ]
        return httpx.Response(
            200, json={"entries": entries}, request=httpx.Request("GET", url)
        )

    def _save(url, path, headers=None):
        with open(path, "wb") as file:
            file.write(b"a,b")

    monkeypatch.setattr(zenodo_dataset_source.httpx, "get", _get)
    monkeypatch.setattr(zenodo_dataset_source, "save_public_file", _save)
    return names, asked


def _only_in_windows(name):
    mark = pytest.mark.skipif(os.name != "nt", reason="A plain name elsewhere")
    return pytest.param(name, marks=mark)


@pytest.mark.parametrize(
    "name",
    [
        ".",
        "..",
        "../data.csv",
        "../../data.csv",
        "folder/data.csv",
        "/data.csv",
        _only_in_windows("..\\data.csv"),
        _only_in_windows("C:data.csv"),
        _only_in_windows("data.csv:other"),
        _only_in_windows("data.csv."),
        _only_in_windows("data?.csv"),
        _only_in_windows("NUL"),
    ],
)
def test_zenodo_refuses_a_name_that_is_not_plain(zenodo, tmp_path, name):
    folder = tmp_path / "a" / "b" / "c"
    folder.mkdir(parents=True)
    zenodo[0].extend(["good.csv", name])
    with pytest.raises(ValueError, match="cannot be saved"):
        ZenodoDatasetSource().download_dataset("7", str(folder))
    assert [path for path in tmp_path.rglob("*") if path.is_file()] == []


def test_zenodo_keeps_the_names_that_are_plain(zenodo, tmp_path):
    names = ["año 2024 (v1.0).csv", "数据.csv", ".hidden", "a..b.tar.gz", "README"]
    if os.name != "nt":
        names.extend(["10:30.csv", "what?.csv"])
    zenodo[0].extend(names)
    ZenodoDatasetSource().download_dataset("7", str(tmp_path))
    assert {path.name for path in tmp_path.iterdir()} == set(names)
    assert {path.read_bytes() for path in tmp_path.iterdir()} == {b"a,b"}


@pytest.mark.parametrize("record", ["7/other", "..", "", " 7", "7\n", "７", "-7"])
def test_zenodo_only_asks_for_the_number_of_a_record(zenodo, tmp_path, record):
    zenodo[0].append("good.csv")
    source = ZenodoDatasetSource()
    with pytest.raises(ValueError, match="is not the number of a Zenodo record"):
        source.download_dataset(record, str(tmp_path))
    assert source.get_info(record) is None
    assert zenodo[1] == []


@pytest.fixture(name="strict_zenodo")
def _strict_zenodo(monkeypatch):
    """Serve one record and refuse whoever does not say its name."""
    asked = {}
    record = {"id": 7, "metadata": {"title": "Seven"}, "files": [{"size": 3}]}

    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            """Keep quiet."""

        def do_GET(self):
            path = self.path.partition("?")[0]
            address = f"http://{self.headers['Host']}/records/7/files/a.csv/content"
            answers = {
                "/records": {"hits": {"hits": [record]}},
                "/records/7": record,
                "/records/7/files": {
                    "entries": [{"key": "a.csv", "links": {"content": address}}]
                },
                "/records/7/files/a.csv/content": "a,b",
            }
            asked[path] = self.headers["User-Agent"]
            is_refused = not asked[path].startswith("dashAI/")
            self.send_response(403 if is_refused else 200)
            self.end_headers()
            if not is_refused:
                self.wfile.write(json.dumps(answers[path]).encode())

    monkeypatch.setenv("NO_PROXY", "*")
    monkeypatch.setattr(public_file, "_is_public", lambda text: True)
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
    thread.start()
    address = f"http://127.0.0.1:{server.server_port}"
    monkeypatch.setattr(zenodo_dataset_source, "_ZENODO_API", address)
    yield asked
    server.shutdown()
    server.server_close()
    thread.join()


@pytest.mark.parametrize(
    ("version", "agent"),
    [
        ("1.2.3", "dashAI/1.2.3 (+https://dash-ai.com)"),
        ("1.3.0.dev4+g1a2b3c", "dashAI/1.3.0.dev4+g1a2b3c (+https://dash-ai.com)"),
        (None, "dashAI/unknown (+https://dash-ai.com)"),
    ],
)
def test_every_request_to_zenodo_names_the_application(
    strict_zenodo, tmp_path, monkeypatch, version, agent
):
    monkeypatch.setattr(zenodo_dataset_source, "get_installed_version", lambda: version)
    source = ZenodoDatasetSource()
    assert [entry.id for entry in source.search("seven").entries] == ["7"]
    assert source.get_info("7").name == "Seven"
    source.download_dataset("7", str(tmp_path))
    assert (tmp_path / "a.csv").read_bytes() == b'"a,b"'
    assert strict_zenodo == {
        "/records": agent,
        "/records/7": agent,
        "/records/7/files": agent,
        "/records/7/files/a.csv/content": agent,
    }


def test_a_refused_search_is_an_error(strict_zenodo, monkeypatch):
    monkeypatch.setattr(zenodo_dataset_source, "_headers", dict)
    with pytest.raises(ConnectionError, match="answered with the code 403"):
        ZenodoDatasetSource().search("seven")


def test_a_search_without_connection_is_an_error(monkeypatch):
    def _get(url, **values):
        raise httpx.ConnectError("no route")

    monkeypatch.setattr(zenodo_dataset_source.httpx, "get", _get)
    with pytest.raises(ConnectionError, match="could not be reached: no route"):
        ZenodoDatasetSource().search("seven")
