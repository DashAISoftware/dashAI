"""Every choice a component's form offers has a name the user can read.

The forms are generated from the components' JSON Schemas, and the browser only
shows what the schema declares. Two shapes used to reach the user raw:

* **Enums.** Without ``enumNames`` a dropdown lists the library's own values
  ("k-means++", "covariance_eigh", "pacf") in every language.
* **Unions.** ``union_type`` emitted bare ``anyOf`` branches, and the form named
  them by their JSON type: chips reading "Int", "Float" and "Null" above PCA's
  number of components, which says nothing about what a count or a fraction of
  the variance is.

So every enum names its options, and every branch of a union that is not an
enum carries a ``title``, with no exceptions: a new component, or a plugin
added to the initial components, fails here instead of shipping an unlabelled
control.

Those names are ``MultilingualString`` in the five languages, and they are the
only thing a text may quote with “…”: a description that sends the reader to
“N estimators” when the field is titled "Number of estimators" names something
that is not on the screen.
"""

import re
from typing import Any, Dict, Iterator, List, Set, Tuple

import pytest

from DashAI.back.core.schema_fields import NONE_LABEL_KEY
from DashAI.back.core.schema_fields.base_schema import RULES_KEY
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.config_builder import get_initial_components

LANGUAGES = ("en", "es", "pt", "de", "zh")

#: A component whose text quotes the fields of the components it holds, and one
#: of those to take the names from.
QUOTES_THE_FIELDS_OF = {"AgenticEnsembleRetriever": "BM25Retriever"}

#: What a text quotes with typographic marks, German ones included.
QUOTED = re.compile("[“„]([^“”„]+)[”“]")


def _walk(schema: Any, path: str) -> Iterator[Tuple[str, Dict[str, Any]]]:
    """Every sub-schema of a component schema, with its path.

    Paths read ``.field`` for a property, ``|i`` for the i-th ``anyOf`` branch,
    ``[]`` for list items and ``{choice}`` for a conditional schema.
    """
    if not isinstance(schema, dict):
        return
    yield path, schema
    for index, branch in enumerate(schema.get("anyOf") or ()):
        yield from _walk(branch, f"{path}|{index}")
    for key, sub in (schema.get("properties") or {}).items():
        yield from _walk(sub, f"{path}.{key}")
    if "items" in schema:
        yield from _walk(schema["items"], f"{path}[]")
    for choice, sub in (schema.get("conditionalSchemas") or {}).items():
        yield from _walk(sub, f"{path}{{{choice}}}")


def _schemas() -> List[Tuple[str, str, Dict[str, Any]]]:
    rows = []
    for component in get_initial_components():
        if not hasattr(component, "get_schema"):
            continue
        rows.append(
            (component.__name__, getattr(component, "TYPE", ""), component.get_schema())
        )
    return rows


SCHEMAS = _schemas()


def _enums() -> List[Tuple[str, str, Dict[str, Any]]]:
    """(component type, "Component path", sub-schema) for every enum."""
    return [
        (kind, f"{name} {path}", sub)
        for name, kind, schema in SCHEMAS
        for path, sub in _walk(schema, "")
        if isinstance(sub.get("enum"), list)
    ]


ENUMS = _enums()


def _unions() -> List[Tuple[str, Dict[str, Any]]]:
    """("Component path", sub-schema) for every anyOf that is not a column."""
    return [
        (f"{name} {path}", sub)
        for name, _, schema in SCHEMAS
        for path, sub in _walk(schema, "")
        if isinstance(sub.get("anyOf"), list) and "x-dashai-column" not in sub
    ]


UNIONS = _unions()


def _value_branches(union: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [b for b in union["anyOf"] if b.get("type") != "null"]


def test_there_is_something_to_check():
    assert len(SCHEMAS) > 200, len(SCHEMAS)
    assert len(ENUMS) > 100, len(ENUMS)
    assert len(UNIONS) > 100, len(UNIONS)


def test_every_enum_names_its_options():
    unnamed = sorted(where for _, where, sub in ENUMS if "enumNames" not in sub)
    assert not unnamed, (
        "These enums serve no enumNames, so their dropdowns show raw values. "
        "Pass enum_field(..., labels={...}), or register the option set in "
        "DashAI/back/core/schema_fields/enum_labels.py when it means the same "
        f"everywhere: {unnamed}"
    )


def test_enum_names_line_up_with_the_options():
    misaligned = sorted(
        where
        for _, where, sub in ENUMS
        if "enumNames" in sub and len(sub["enumNames"]) != len(sub["enum"])
    )
    assert not misaligned, (
        f"enumNames is read by index, so it must match enum one to one: {misaligned}"
    )


def test_every_union_branch_is_named():
    """A choice between shapes names each shape.

    Enum branches are named by their options, which the enum tests cover; every
    other branch needs a title, given with ``labeled(t, title)``.
    """
    unnamed = sorted(
        f"{where}|{index}"
        for where, union in UNIONS
        if len(_value_branches(union)) >= 2
        for index, branch in enumerate(union["anyOf"])
        if branch.get("type") != "null"
        and "enum" not in branch
        and not branch.get("title")
    )
    assert not unnamed, (
        "These union branches have no title, so the form can only name them by "
        "their JSON type. Wrap the member in labeled(t, title) inside "
        f"union_type: {unnamed}"
    )


def test_a_none_label_is_only_on_fields_that_admit_null():
    """``x-none-label`` names null, so a field without null cannot carry one."""
    misplaced = sorted(
        f"{name} {path}"
        for name, _, schema in SCHEMAS
        for path, sub in _walk(schema, "")
        if NONE_LABEL_KEY in sub
        and not any(b.get("type") == "null" for b in sub.get("anyOf") or ())
    )
    assert not misplaced, misplaced


@pytest.mark.parametrize(
    "where",
    [
        "PCA .n_components",
        "DecisionTreeClassifier .max_features",
        "OneHotEncoder .min_frequency",
    ],
)
def test_the_unions_this_pass_named_say_what_null_means(where):
    unions = dict(UNIONS)
    assert unions[where].get(NONE_LABEL_KEY), where


def test_random_state_keeps_the_generic_none():
    """What an unset seed means is the seeds work's to word, not this pass's."""
    seeds = [
        (where, union)
        for where, union in UNIONS
        if where.endswith(" .random_state") and len(_value_branches(union)) >= 2
    ]
    assert seeds
    assert all(NONE_LABEL_KEY not in union for _, union in seeds), seeds


def _labels(schema: Dict[str, Any]) -> Iterator[Tuple[str, Any]]:
    """("path key", label) for every name the form shows of a schema.

    The two fields inside a component field are left out: the form draws a
    component selector there and never shows them.
    """
    inside_a_component = {
        f"{path}.{key}"
        for path, sub in _walk(schema, "")
        if "parent" in sub
        for key in sub.get("properties") or ()
    }
    for path, sub in _walk(schema, ""):
        if not path or path in inside_a_component:
            continue
        for key in ("title", NONE_LABEL_KEY):
            if key in sub:
                yield f"{path} {key}", sub[key]
        for index, name in enumerate(sub.get("enumNames") or ()):
            yield f"{path} enumNames[{index}]", name


def test_every_label_is_multilingual():
    """A plain string is the same in every language, translated or not.

    A name that nobody translates says so with ``proper_name``.
    """
    offending = sorted(
        f"{name} {where}: {label!r}"
        for name, _, schema in SCHEMAS
        for where, label in _labels(schema)
        if not isinstance(label, MultilingualString)
        or any(not getattr(label, language) for language in LANGUAGES)
    )
    assert not offending, offending


def test_every_boolean_branch_has_a_title():
    """The form offers its values as options, and "Yes" alone names nothing."""
    unnamed = sorted(
        f"{where}|{index}"
        for where, union in UNIONS
        for index, branch in enumerate(union["anyOf"])
        if branch.get("type") == "boolean" and not branch.get("title")
    )
    assert not unnamed, unnamed


def _texts(component: Any, schema: Dict[str, Any]) -> Iterator[Tuple[str, Any]]:
    """("path key", text) for every text that explains a component."""
    yield "DESCRIPTION", getattr(component, "DESCRIPTION", None)
    for path, sub in _walk(schema, ""):
        yield f"{path} description", sub.get("description")
        for index, text in enumerate(sub.get("optionDescriptions") or ()):
            yield f"{path} optionDescriptions[{index}]", text
        for rule in sub.get(RULES_KEY) or ():
            for key in ("message", "reason"):
                yield f"{path} rule {rule.get('id')} {key}", rule.get(key)


def _names(schema: Dict[str, Any], language: str) -> Set[str]:
    return {
        label.get(language)
        for _, label in _labels(schema)
        if isinstance(label, MultilingualString)
    }


def test_every_quoted_name_is_on_the_form():
    """“…” quotes a field's title or an option's name, letter for letter.

    Example values and sample inputs go in straight quotes, which is what tells
    them apart from something the reader should look for on the form.
    """
    schemas = {name: schema for name, _, schema in SCHEMAS}
    offending, checked = [], 0
    for component in get_initial_components():
        name = component.__name__
        if name not in schemas:
            continue
        sources = [schemas[name]]
        if name in QUOTES_THE_FIELDS_OF:
            sources.append(schemas[QUOTES_THE_FIELDS_OF[name]])
        names = {
            language: set().union(*(_names(s, language) for s in sources))
            for language in LANGUAGES
        }
        for where, text in _texts(component, schemas[name]):
            if not isinstance(text, MultilingualString):
                continue
            for language in LANGUAGES:
                for quoted in QUOTED.findall(getattr(text, language) or ""):
                    checked += 1
                    if quoted not in names[language]:
                        offending.append(f"{name} {where} [{language}] “{quoted}”")
    assert checked > 1000, checked
    assert not offending, (
        "These texts quote a name the form does not show. Use the field's title "
        f"or the option's label as declared: {sorted(offending)}"
    )
