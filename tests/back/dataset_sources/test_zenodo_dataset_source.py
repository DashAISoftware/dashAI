"""Downloads of the files of a Zenodo record."""

import os

import httpx
import pytest

from DashAI.back.dataset_sources import zenodo_dataset_source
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

    def _save(url, path):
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
