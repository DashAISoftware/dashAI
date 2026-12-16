"""Every core component names itself in every language.

The frontend labels a component with ``display_name`` and falls back to the
class name, so a component without one reads as ``MatthewsCorrCoef`` in the
interface.
"""

from typing import Any, List, Tuple

import pytest

from DashAI.back.core.utils import MultilingualString
from DashAI.back.initial_components import get_initial_components

LANGUAGES = ("en", "es", "pt", "de", "zh")


def _core_components() -> List[Tuple[str, Any]]:
    return [
        (component.__name__, getattr(component, "DISPLAY_NAME", None))
        for component in get_initial_components()
        if component.__module__.startswith("DashAI.")
    ]


COMPONENTS = _core_components()


def test_there_are_components_to_check():
    assert len(COMPONENTS) > 400, len(COMPONENTS)


@pytest.mark.parametrize(
    ("name", "display_name"), COMPONENTS, ids=[name for name, _ in COMPONENTS]
)
def test_every_component_names_itself_in_every_language(name: str, display_name: Any):
    assert isinstance(display_name, MultilingualString), (
        f"{name} declares no MultilingualString DISPLAY_NAME, so the interface "
        "shows its class name."
    )
    missing = [
        lang for lang in LANGUAGES if not (getattr(display_name, lang) or "").strip()
    ]
    assert not missing, f"{name} has no display name in {missing}."
