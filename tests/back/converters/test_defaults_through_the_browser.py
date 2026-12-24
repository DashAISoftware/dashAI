"""The converters' defaults mean the same after a trip through the browser."""

from DashAI.back.converters.drop_source_columns import split_converter_params
from DashAI.back.core.schema_fields.utils import schema_placeholder_defaults
from DashAI.back.dependencies.registry import ComponentRegistry
from DashAI.back.initial_components import get_initial_components
from tests.back.javascript_json import through_javascript


def _library_objects(converter):
    """The converter and the estimators it holds, if a library checks them."""
    return [
        candidate
        for candidate in (converter, *vars(converter).values())
        if hasattr(candidate, "_parameter_constraints")
    ]


def _reads_types_apart(constraints):
    described = " ".join(str(constraint) for constraint in constraints)
    return "an int in" in described and "a float in" in described


def test_no_converter_default_changes_meaning_through_the_browser():
    """A converter is built with the values as they were stored.

    Only the text vectorizers have a decimal field whose library takes an
    integer as something else, and they convert it themselves.
    """
    registry = ComponentRegistry(initial_components=get_initial_components())
    changed, compared = {}, set()
    for entry in registry.get_components_by_types(select="Converter"):
        converter_class = entry["class"]
        if getattr(converter_class, "REQUIRES_DOWNLOAD", False):
            continue
        defaults, _ = split_converter_params(
            schema_placeholder_defaults(converter_class)
        )
        try:
            direct = converter_class(**defaults)
        except ValueError:
            # Its defaults ask the user for a value, such as a pattern.
            continue
        browser = converter_class(**through_javascript(defaults))
        for before, after in zip(
            _library_objects(direct), _library_objects(browser), strict=True
        ):
            after._validate_params()
            for name, constraints in before._parameter_constraints.items():
                if not isinstance(constraints, list):
                    continue
                if not hasattr(before, name) or not _reads_types_apart(constraints):
                    continue
                compared.add((entry["name"], name))
                if repr(getattr(before, name)) != repr(getattr(after, name)):
                    changed[(entry["name"], name)] = getattr(after, name)

    assert changed == {}
    assert ("TFIDFConverter", "max_df") in compared
