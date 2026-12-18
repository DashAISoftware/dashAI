"""An enum option whose value is empty is a real option, and it has a name.

Plotly's ``histnorm`` offers ``""`` as a value of its own: raw counts. The form
draws an enum as a select, and both MUI and Formik take ``""`` for "no value":
MUI showed nothing in the closed select, and Formik handed the value to yup as
undefined, so the required check marked the field empty. The front now treats
``""`` as a value whenever the options offer it (``SelectInput`` shows that
option's name, ``utils/schema.js`` does not count it as missing).

What the front relies on is checked here, over every registered component: an
option whose value is ``""`` or ``None`` comes with a name, since its value
prints as nothing; and the one shipped case, ``histnorm``, stays required with
``""`` as its default, the case the front was fixed for.
"""

from typing import Any, Iterator, List, Tuple

from DashAI.back.core.utils import localize
from DashAI.back.exploration.explorers.histogram_plot import HistogramPlotExplorer
from DashAI.back.initial_components import get_initial_components

EMPTY_VALUES = ("", None)


def _enums(node: Any, path: str) -> Iterator[Tuple[str, dict]]:
    if isinstance(node, dict):
        if isinstance(node.get("enum"), list):
            yield path, node
        for key, sub in node.items():
            yield from _enums(sub, f"{path}/{key}")
    elif isinstance(node, list):
        for index, sub in enumerate(node):
            yield from _enums(sub, f"{path}/{index}")


def _schemas() -> List[Tuple[str, dict]]:
    return [
        (component.__name__, localize(component.get_schema(), "en"))
        for component in get_initial_components()
        if "ConfigObject" in [cls.__name__ for cls in component.__mro__]
    ]


def test_every_empty_enum_option_has_a_name():
    unnamed = []
    for component, schema in _schemas():
        for path, enum in _enums(schema, ""):
            names = enum.get("enumNames")
            for index, value in enumerate(enum["enum"]):
                if value not in EMPTY_VALUES:
                    continue
                if (
                    not isinstance(names, list)
                    or len(names) != len(enum["enum"])
                    or not names[index]
                ):
                    unnamed.append(f"{component}{path}: {value!r}")

    assert unnamed == []


def test_the_histogram_offers_raw_counts_as_an_empty_value():
    schema = localize(HistogramPlotExplorer.get_schema(), "en")
    histnorm = schema["properties"]["histnorm"]

    assert "histnorm" in schema["required"]
    assert histnorm["placeholder"] == ""
    assert histnorm["enum"][0] == ""
    assert histnorm["enumNames"][0] == "Count"
