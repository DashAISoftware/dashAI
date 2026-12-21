"""Tests where the SAM3 converter points its segmenter."""

from unittest.mock import MagicMock

import pytest
from kink import di

from DashAI.back.converters.segmentation.sam3_segment_converter import (
    SAM3SegmentConverter,
)
from DashAI.back.core.schema_fields.utils import schema_placeholder_defaults


@pytest.fixture
def component_root(tmp_path):
    """Point COMPONENT_PATH at a temporary directory."""
    try:
        previous = di["config"]
    except KeyError:
        previous = None
    di["config"] = {"COMPONENT_PATH": str(tmp_path)}
    yield tmp_path
    if previous is None:
        del di["config"]
    else:
        di["config"] = previous


def test_downloaded_weights_need_no_login(
    component_root, untouchable_credential_store, monkeypatch
):
    monkeypatch.setattr(
        "huggingface_hub.login",
        MagicMock(side_effect=AssertionError("huggingface_hub.login was called")),
    )
    repo_dir = component_root / "SAM3SegmentConverter" / "sam3"
    repo_dir.mkdir(parents=True)
    (repo_dir / "config.json").write_text("{}")
    converter = SAM3SegmentConverter(
        **schema_placeholder_defaults(SAM3SegmentConverter)
    )

    segmenter = converter._get_segmenter()

    assert segmenter.model_source == str(repo_dir)
