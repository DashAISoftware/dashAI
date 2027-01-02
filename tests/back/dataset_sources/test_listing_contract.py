"""Requests that each registered dataset source makes to its service.

Listing asks the service once for a whole page, and opening a dataset asks once
for that dataset. The service is faked under the HTTP clients, so requests made
by the client packages are counted too.
"""

import json
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
import requests

from DashAI.back.dataset_sources.base_dataset_source import (
    SHORT_DESCRIPTION_LENGTH,
    BaseDatasetSource,
)
from DashAI.back.initial_components import get_initial_components

LONG = "word " * 1000

SOURCES = {
    component.__name__: component
    for component in get_initial_components()
    if issubclass(component, BaseDatasetSource)
}


def _openml(url, _body):
    if "/data/list/" not in url:
        return (
            '<oml:data_set_description xmlns:oml="http://openml.org/openml">'
            "<oml:id>7</oml:id><oml:name>set7</oml:name><oml:version>1</oml:version>"
            f"<oml:description>{LONG}</oml:description><oml:format>ARFF</oml:format>"
            "<oml:url>https://openml.org/data/7.arff</oml:url><oml:file_id>7</oml:file_id>"
            "<oml:licence>Public</oml:licence>"
            "<oml:tag>uci</oml:tag><oml:status>active</oml:status>"
            "<oml:md5_checksum>0</oml:md5_checksum></oml:data_set_description>"
        )
    parts = url.split("/")
    size = int(parts[parts.index("limit") + 1])
    rows = "".join(
        f"<oml:dataset><oml:did>{number}</oml:did><oml:name>set{number}</oml:name>"
        "<oml:version>1</oml:version><oml:status>active</oml:status>"
        "<oml:format>ARFF</oml:format>"
        '<oml:quality name="NumberOfInstances">3196.0</oml:quality>'
        '<oml:quality name="NumberOfFeatures">37.0</oml:quality>'
        f'<oml:quality name="NumberOfClasses">{number % 2 * 2}.0</oml:quality>'
        "</oml:dataset>"
        for number in range(1, size + 1)
    )
    return f'<oml:data xmlns:oml="http://openml.org/openml">{rows}</oml:data>'


def _huggingface(url, _body):
    if url.endswith("/README.md"):
        return f"---\nlicense: mit\n---\n# Card\n{LONG}"
    size = int(parse_qs(urlsplit(url).query)["limit"][0])
    return [
        {
            "id": f"owner/set{number}",
            "description": LONG[:600],
            "tags": ["license:mit"],
            "mainSize": 10,
        }
        for number in range(size)
    ]


def _kaggle(url, _body):
    if url.endswith("/GetDatasetMetadata"):
        return {
            "info": {
                "title": "Set",
                "description": LONG,
                "keywords": ["biology"],
                "licenses": [{"name": "CC0-1.0"}],
            }
        }
    return {
        "datasets": [
            {
                "ref": f"owner/set{number}",
                "title": "Set",
                "subtitle": "Short text",
                "licenseName": "CC0: Public Domain",
                "currentVersionNumber": 2,
            }
            for number in range(20)
        ]
    }


def _zenodo(url, _body):
    def record(number):
        return {
            "id": number,
            "metadata": {
                "title": "Set",
                "description": f"<p>{LONG}</p>",
                "license": {"id": "cc-by-4.0"},
                "version": "1.2",
            },
            "links": {"self_html": "https://zenodo.org/records/7"},
        }

    address = urlsplit(url)
    if address.path != "/api/records":
        return record(7)
    size = int(parse_qs(address.query)["size"][0])
    return {
        "hits": {"hits": [record(number) for number in range(size)]},
        "links": {"next": "https://zenodo.org/api/records?page=2"},
    }


SERVICES = {
    "OpenMLDatasetSource": (_openml, "7"),
    "HuggingFaceDatasetSource": (_huggingface, "owner/set7"),
    "KaggleDatasetSource": (_kaggle, "owner/set7"),
    "ZenodoDatasetSource": (_zenodo, "7"),
}


@pytest.fixture(name="asked", params=sorted(SOURCES))
def _asked(request, monkeypatch, tmp_path):
    """Replace the network with the fake service of one source."""
    name = request.param
    assert name in SERVICES, f"Add a fake service for {name}"
    answer, dataset_id = SERVICES[name]
    urls = []

    def _content(url, body):
        urls.append(url)
        content = answer(url, body)
        return (content if isinstance(content, str) else json.dumps(content)).encode()

    def _send(_adapter, prepared, **_values):
        response = requests.Response()
        response.status_code = 200
        response.url = prepared.url
        response.request = prepared
        response._content = _content(prepared.url, prepared.body)
        response.headers["content-type"] = "application/json"
        return response

    def _handle(_transport, asked_request):
        url = str(asked_request.url)
        following = f'<{url}&cursor=next>; rel="next"'
        return httpx.Response(
            200,
            content=_content(url, None),
            headers={"link": following},
            request=asked_request,
        )

    monkeypatch.setenv("KAGGLE_CONFIG_DIR", str(tmp_path))
    monkeypatch.setenv("HF_HUB_DISABLE_TELEMETRY", "1")
    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", _send)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", _handle)
    if name == "OpenMLDatasetSource":
        import openml

        monkeypatch.setattr(openml.config, "_root_cache_directory", tmp_path)
    if name == "HuggingFaceDatasetSource":
        from huggingface_hub.utils import _detect_agent

        monkeypatch.setattr(_detect_agent, "detect_agent", lambda: None)
    return SOURCES[name](), dataset_id, urls


@pytest.mark.parametrize(
    ("query", "tags"), [("", []), ("iris", []), ("", ["uci"]), ("iris", ["uci"])]
)
def test_a_listing_makes_one_request(asked, query, tags):
    source, _, urls = asked
    page = source.search(query, limit=20, tags=tags)
    assert len(page.entries) == 20
    assert len(urls) == 1


def test_each_next_page_makes_one_request(asked):
    source, _, urls = asked
    page = source.search("", limit=20)
    assert page.next_cursor is not None
    urls.clear()
    assert source.search("", limit=20, cursor=page.next_cursor).entries
    assert len(urls) == 1


def test_a_listing_only_carries_short_descriptions(asked):
    source, _, _ = asked
    for entry in source.search("", limit=20).entries:
        assert len(entry.description) <= SHORT_DESCRIPTION_LENGTH


def test_opening_a_dataset_makes_one_request_with_the_full_description(asked):
    source, dataset_id, urls = asked
    info = source.get_info(dataset_id)
    assert len(info.description.strip()) >= len(LONG.strip())
    assert len(urls) == 1


@pytest.mark.parametrize("asked", ["OpenMLDatasetSource"], indirect=True)
def test_the_openml_listing_brings_the_size_of_each_dataset(asked):
    source, _, urls = asked
    first, second = source.search("", limit=20).entries[:2]
    assert (first.rows, first.columns, first.classes) == (3196, 37, 2)
    assert (second.rows, second.columns, second.classes) == (3196, 37, None)
    assert len(urls) == 1


#: What each service already sends in a listing and when a dataset is opened.
LICENCE_AND_VERSION = {
    "OpenMLDatasetSource": ((None, "1"), ("Public", "1")),
    "HuggingFaceDatasetSource": (("mit", None), (None, None)),
    "KaggleDatasetSource": (("CC0: Public Domain", "2"), ("CC0-1.0", None)),
    "ZenodoDatasetSource": (("cc-by-4.0", "1.2"), ("cc-by-4.0", "1.2")),
}


def test_the_licence_and_version_cost_no_request_of_their_own(asked):
    source, dataset_id, urls = asked
    listed, opened = LICENCE_AND_VERSION[type(source).__name__]
    entry = source.search("", limit=20).entries[0]
    assert (entry.license, entry.version) == listed
    assert len(urls) == 1

    urls.clear()
    info = source.get_info(dataset_id)
    assert (info.license, info.version) == opened
    assert len(urls) == 1
