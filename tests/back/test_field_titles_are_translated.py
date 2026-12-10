"""Every field a component form shows has a title in each language the app ships.

A field declared without a ``MultilingualString`` alias falls back to its name
title cased in English, so Character Replacer showed "Char To Replace" in every
language.
"""

from typing import Any, Dict, List, Tuple

import pytest

from DashAI.back.converters.simple_converters.character_replacer import (
    CharacterReplacer,
)
from DashAI.back.core.utils import MultilingualString, localize
from DashAI.back.initial_components import get_initial_components

LANGUAGES = ("en", "es", "pt", "de", "zh")


def _schemas() -> List[Tuple[str, Dict[str, Any]]]:
    rows = []
    for component in get_initial_components():
        if not component.__module__.startswith("DashAI."):
            continue
        if not callable(getattr(component, "get_schema", None)):
            continue
        rows.append((component.__name__, component.get_schema()))
    return rows


SCHEMAS = _schemas()


def _is_translated(title: Any) -> bool:
    return isinstance(title, MultilingualString) and all(
        getattr(title, lang) for lang in LANGUAGES
    )


def test_there_are_schemas_to_check():
    assert len(SCHEMAS) > 300, len(SCHEMAS)


@pytest.mark.parametrize(("name", "schema"), SCHEMAS, ids=[n for n, _ in SCHEMAS])
def test_every_field_title_is_translated(name: str, schema: Dict[str, Any]):
    untranslated = [
        field
        for field, subschema in (schema.get("properties") or {}).items()
        if not _is_translated(subschema.get("title"))
    ]
    assert not untranslated, f"{name} shows English only titles for {untranslated}"


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("en", ("Character to replace", "Replacement character")),
        ("es", ("Carácter a reemplazar", "Carácter de reemplazo")),
        ("pt", ("Caractere a substituir", "Caractere de substituição")),
        ("de", ("Zu ersetzendes Zeichen", "Ersatzzeichen")),
        ("zh", ("要替换的字符", "替换字符")),
    ],
)
def test_character_replacer_titles_follow_the_language(
    language: str, expected: Tuple[str, str]
):
    properties = localize(CharacterReplacer.get_schema(), language)["properties"]
    titles = (
        properties["char_to_replace"]["title"],
        properties["replacement_char"]["title"],
    )
    assert titles == expected
