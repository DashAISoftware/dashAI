from pathlib import Path

import pytest

import DashAI.back
from DashAI.back.initial_components import get_initial_components

IMAGES = Path(DashAI.back.__file__).parent / "static" / "images"
TOOLS = [
    component
    for component in get_initial_components()
    if getattr(component, "TYPE", None) in ("Explorer", "Converter")
]


@pytest.mark.parametrize("tool", TOOLS, ids=lambda tool: tool.__name__)
def test_tool_names_an_existing_preview_image(tool):
    """The name must match the file exactly, as Linux tells letter case apart."""
    assert tool.IMAGE_PREVIEW in {path.name for path in IMAGES.iterdir()}


def test_tools_do_not_share_preview_images():
    names = [tool.IMAGE_PREVIEW for tool in TOOLS]
    assert len(names) == len(set(names))
