"""Tests for BaseDatasetSource and DatasetEntry."""

from unittest.mock import MagicMock, patch

import httpx
import pandas as pd
import pytest
from huggingface_hub.utils import HfHubHTTPError

from DashAI.back.dataset_sources import huggingface_dataset_source
from DashAI.back.dataset_sources.base_dataset_source import (
    SHORT_DESCRIPTION_LENGTH,
    BaseDatasetSource,
    DatasetEntry,
    SearchPage,
    shorten_description,
)
from DashAI.back.dataset_sources.huggingface_dataset_source import (
    HuggingFaceDatasetSource,
)
from DashAI.back.dataset_sources.openml_dataset_source import OpenMLDatasetSource


class ConcreteSource(BaseDatasetSource):
    DISPLAY_NAME = "Test Source"
    DESCRIPTION = "A test source"

    def search(self, query, limit=20, cursor=None, **filters):
        return SearchPage(
            entries=[
                DatasetEntry(
                    id="test/dataset",
                    name="Test Dataset",
                    description="A test dataset",
                    tags=["tabular"],
                    size_bytes=1024,
                    url="https://example.com/test",
                    source="ConcreteSource",
                )
            ],
            next_cursor=None,
        )

    def download_dataset(self, dataset_id, temp_path):
        return "/tmp/file.csv"


def test_dataset_entry_fields():
    entry = DatasetEntry(
        id="owner/name",
        name="My Dataset",
        description="desc",
        tags=["nlp"],
        size_bytes=2048,
        url="https://example.com",
        source="HuggingFaceDatasetSource",
    )
    assert entry.id == "owner/name"
    assert entry.name == "My Dataset"
    assert entry.tags == ["nlp"]
    assert entry.source == "HuggingFaceDatasetSource"


def test_dataset_entry_optional_fields():
    entry = DatasetEntry(
        id="x",
        name="x",
        description="",
        tags=[],
        size_bytes=None,
        url="",
        source="",
    )
    assert entry.size_bytes is None


def test_concrete_source_has_type():
    assert ConcreteSource.TYPE == "DatasetSource"


def test_concrete_source_search_returns_entries():
    source = ConcreteSource()
    page = source.search("test")
    assert isinstance(page, SearchPage)
    assert len(page.entries) == 1
    assert isinstance(page.entries[0], DatasetEntry)
    assert page.entries[0].id == "test/dataset"
    assert page.next_cursor is None


def test_concrete_source_download_dataset_returns_path():
    source = ConcreteSource()
    path = source.download_dataset("test/dataset", "/tmp")
    assert path == "/tmp/file.csv"


def test_a_source_without_get_info_still_works():
    assert ConcreteSource().get_info("test/dataset") is None


@pytest.mark.parametrize("text", [None, "", " \n\t "])
def test_shorten_description_without_text(text):
    assert shorten_description(text) == ""


def test_shorten_description_keeps_a_short_text_in_one_line():
    assert shorten_description("\n\tIris\n\n flowers ") == "Iris flowers"


@pytest.mark.parametrize("text", ["word " * 200, "\u6570" * 900, "a " + "b" * 900])
def test_shorten_description_cuts_a_long_text(text):
    short = shorten_description(text)
    assert SHORT_DESCRIPTION_LENGTH // 2 < len(short) <= SHORT_DESCRIPTION_LENGTH
    assert short.endswith("\u2026")


def test_incomplete_subclass_cannot_be_instantiated():
    from abc import ABC

    class Incomplete(BaseDatasetSource, ABC):
        pass

    with pytest.raises(TypeError):
        Incomplete()


def test_hf_source_has_correct_type():
    assert HuggingFaceDatasetSource.TYPE == "DatasetSource"


@pytest.fixture(name="hub")
def _hub(monkeypatch):
    """Answer as HuggingFace Hub, with an error for what has no answer."""
    answers, asked = {}, []

    def _get(path, params=None):
        asked.append((path, params))
        request = httpx.Request("GET", f"https://huggingface.co{path}")
        if path not in answers:
            raise HfHubHTTPError("no", response=httpx.Response(404, request=request))
        return httpx.Response(200, request=request, **answers[path])

    monkeypatch.setattr(huggingface_dataset_source, "_get", _get)
    return answers, asked


def test_hf_search_returns_dataset_entries(hub):
    item = {
        "id": "stanfordnlp/imdb",
        "description": "IMDB movie review sentiment",
        "tags": ["text-classification"],
        "mainSize": 83455823,
    }
    hub[0]["/api/datasets"] = {"json": [item, {"id": "owner/bare"}]}
    page = HuggingFaceDatasetSource().search("imdb", limit=5)

    assert [entry.id for entry in page.entries] == ["stanfordnlp/imdb", "owner/bare"]
    assert page.entries[0].name == "imdb"
    assert page.entries[0].description == "IMDB movie review sentiment"
    assert page.entries[0].tags == ["text-classification"]
    assert page.entries[0].size_bytes == 83455823
    assert page.entries[0].source == "HuggingFaceDatasetSource"
    assert page.entries[0].url == "https://huggingface.co/datasets/stanfordnlp/imdb"
    assert page.entries[1].description == ""
    assert page.entries[1].size_bytes is None
    assert page.next_cursor is None


def test_hf_search_passes_the_cursor_that_the_hub_gave(hub):
    link = '<https://huggingface.co/api/datasets?limit=3&cursor=ab%3D%3D>; rel="next"'
    hub[0]["/api/datasets"] = {"json": [], "headers": {"link": link}}
    source = HuggingFaceDatasetSource()
    page = source.search("repo", limit=3, tags=["a", "b"])
    source.search("repo", limit=3, cursor=page.next_cursor)

    assert page.next_cursor == "ab=="
    assert "cursor" not in hub[1][0][1]
    assert hub[1][0][1]["search"] == "repo"
    assert hub[1][0][1]["filter"] == ["a", "b"]
    assert hub[1][1][1]["cursor"] == "ab=="


def test_hf_search_handles_api_error(hub):
    page = HuggingFaceDatasetSource().search("anything")

    assert page.entries == []
    assert page.next_cursor is None


def test_hf_get_info_returns_the_card_without_its_metadata(hub):
    card = "---\r\nlicense: mit\r\n---\r\n# IMDB\r\n\r\nReviews\r\n\r\n---\r\nEnd"
    hub[0]["/datasets/stanfordnlp/imdb/raw/main/README.md"] = {"text": card}
    entry = HuggingFaceDatasetSource().get_info("stanfordnlp/imdb")

    assert entry.id == "stanfordnlp/imdb"
    assert entry.description == "# IMDB\n\nReviews\n\n---\nEnd"


@pytest.mark.parametrize("card", [None, "---\nlicense: mit\n---\n"])
def test_hf_get_info_without_a_card_uses_what_the_hub_says(hub, card):
    if card is not None:
        hub[0]["/datasets/owner/repo/raw/main/README.md"] = {"text": card}
    item = MagicMock(description="Short", tags=["nlp"], used_storage=7)
    with patch("huggingface_hub.HfApi") as api:
        api.return_value.dataset_info.return_value = item
        entry = HuggingFaceDatasetSource().get_info("owner/repo")

    assert (entry.description, entry.tags, entry.size_bytes) == ("Short", ["nlp"], 7)


def test_hf_get_info_returns_none_on_error(hub):
    with patch("huggingface_hub.HfApi") as api:
        api.return_value.dataset_info.side_effect = Exception("not found")
        assert HuggingFaceDatasetSource().get_info("owner/repo") is None


@pytest.mark.parametrize("name", ["../../api/whoami-v2", "a/b/c", "owner/repo?x=1"])
def test_hf_get_info_only_asks_for_the_name_of_a_dataset(hub, name):
    assert HuggingFaceDatasetSource().get_info(name) is None
    assert hub[1] == []


def test_openml_source_has_correct_type():
    assert OpenMLDatasetSource.TYPE == "DatasetSource"


def _openml_list_result(rows):
    result = MagicMock()
    result.to_dict.return_value = rows
    return result


def test_openml_search_returns_dataset_entries():
    list_result = _openml_list_result([{"did": 61, "name": "iris"}])

    with patch(
        "DashAI.back.dataset_sources.openml_dataset_source.openml.datasets.list_datasets",
        return_value=list_result,
    ):
        source = OpenMLDatasetSource()
        page = source.search("iris", limit=5)

    assert isinstance(page, SearchPage)
    assert len(page.entries) == 1
    assert page.entries[0].id == "61"
    assert page.entries[0].name == "iris"
    assert page.entries[0].size_bytes is None
    assert page.entries[0].description == ""
    assert page.entries[0].tags == []
    assert page.entries[0].source == "OpenMLDatasetSource"
    assert page.entries[0].url == "https://www.openml.org/d/61"
    assert page.next_cursor is None


def _openml_sizes(rows):
    with patch(
        "DashAI.back.dataset_sources.openml_dataset_source.openml.datasets.list_datasets",
        return_value=pd.DataFrame(rows),
    ):
        entries = OpenMLDatasetSource().search("", limit=5).entries
    return [(entry.rows, entry.columns, entry.classes) for entry in entries]


def test_openml_search_leaves_out_the_sizes_that_openml_does_not_send():
    sizes = {"NumberOfInstances": 345, "NumberOfFeatures": 7}
    rows = [
        {"did": 61, "name": "iris", **sizes, "NumberOfClasses": 3},
        {"did": 8, "name": "liver", **sizes, "NumberOfClasses": 0},
        {"did": 471, "name": "draft", **sizes},
        {"did": 1594, "name": "news20"},
    ]
    assert _openml_sizes(rows) == [
        (345, 7, 3),
        (345, 7, None),
        (345, 7, None),
        (None, None, None),
    ]


def test_openml_search_works_when_no_dataset_has_sizes():
    assert _openml_sizes([{"did": 1594, "name": "news20"}]) == [(None, None, None)]


def test_openml_search_empty_query_omits_data_name():
    """Empty query must not be passed as data_name filter."""
    list_result = _openml_list_result([])

    with patch(
        "DashAI.back.dataset_sources.openml_dataset_source.openml.datasets.list_datasets",
        return_value=list_result,
    ) as mock_list:
        source = OpenMLDatasetSource()
        source.search("", limit=20)

    kwargs = mock_list.call_args.kwargs
    assert "data_name" not in kwargs


def test_openml_search_uses_cursor_for_pagination():
    """cursor encodes numeric offset passed to list_datasets."""
    list_result = _openml_list_result([])

    with patch(
        "DashAI.back.dataset_sources.openml_dataset_source.openml.datasets.list_datasets",
        return_value=list_result,
    ) as mock_list:
        source = OpenMLDatasetSource()
        source.search("iris", limit=10, cursor="20")

    kwargs = mock_list.call_args.kwargs
    assert kwargs["offset"] == 20
    assert kwargs["size"] == 11  # limit+1 sentinel pattern


def test_openml_search_next_cursor_set_when_full_page():
    """next_cursor is non-null when limit+1 rows are returned (sentinel pattern)."""
    rows = [{"did": i, "name": f"ds{i}"} for i in range(6)]  # limit+1 sentinel
    list_result = _openml_list_result(rows)

    with patch(
        "DashAI.back.dataset_sources.openml_dataset_source.openml.datasets.list_datasets",
        return_value=list_result,
    ):
        source = OpenMLDatasetSource()
        page = source.search("x", limit=5)

    assert page.next_cursor == "5"
    assert len(page.entries) == 5  # sentinel trimmed


def test_openml_search_next_cursor_none_when_partial_page():
    """next_cursor is null when fewer results than limit are returned."""
    list_result = _openml_list_result([{"did": 1, "name": "only"}])

    with patch(
        "DashAI.back.dataset_sources.openml_dataset_source.openml.datasets.list_datasets",
        return_value=list_result,
    ):
        source = OpenMLDatasetSource()
        page = source.search("x", limit=5)

    assert page.next_cursor is None


def test_openml_search_handles_api_error():
    with patch(
        "DashAI.back.dataset_sources.openml_dataset_source.openml.datasets.list_datasets",
        side_effect=Exception("boom"),
    ):
        source = OpenMLDatasetSource()
        page = source.search("iris")

    assert page.entries == []
    assert page.next_cursor is None


@pytest.mark.parametrize(
    ("tag", "tags"),
    [(None, []), ("uci", ["uci"]), (["study_14", "uci"], ["study_14", "uci"])],
)
def test_openml_get_info_returns_description_and_tags(tag, tags):
    dataset = MagicMock(description="Iris flower dataset.", tag=tag)
    dataset.name = "iris"
    with patch(
        "DashAI.back.dataset_sources.openml_dataset_source.openml.datasets.get_dataset",
        return_value=dataset,
    ) as get_dataset:
        entry = OpenMLDatasetSource().get_info("61")

    assert get_dataset.call_args.args == (61,)
    assert get_dataset.call_args.kwargs["download_data"] is False
    assert entry.id == "61"
    assert entry.name == "iris"
    assert entry.description == "Iris flower dataset."
    assert entry.tags == tags


def test_openml_get_info_returns_none_on_error():
    with patch(
        "DashAI.back.dataset_sources.openml_dataset_source.openml.datasets.get_dataset",
        side_effect=Exception("boom"),
    ):
        assert OpenMLDatasetSource().get_info("61") is None


def test_openml_download_dataset_returns_file(tmp_path):
    mock_dataset = MagicMock()
    mock_dataset.url = "https://openml.org/data/v1/download/22044555/iris.arff"

    def _save(url, path):
        assert url == mock_dataset.url
        with open(path, "wb") as fh:
            fh.write(b"@relation iris\n@data\n5.1,Iris-setosa\n")

    with (
        patch(
            "DashAI.back.dataset_sources.openml_dataset_source.openml.datasets.get_dataset",
            return_value=mock_dataset,
        ),
        patch(
            "DashAI.back.dataset_sources.openml_dataset_source.save_public_file",
            _save,
        ),
    ):
        source = OpenMLDatasetSource()
        out_path = source.download_dataset("61", str(tmp_path))

    assert out_path.endswith(".arff")
    with open(out_path, "rb") as fh:
        assert b"@relation iris" in fh.read()
