"""Every field a component form shows has a title in each language the app ships.

A field declared without a ``MultilingualString`` alias falls back to its name
title cased in English, so Character Replacer showed "Char To Replace" and PCA
showed "N Components" in every language.

Two guards. The served schema of every registered component is walked: top
level fields, the fields of nested objects, union branches, array items and
conditional schemas. A component field (one with a ``parent``) is not walked
into, because its ``component`` and ``params`` keys are never rendered: the
form shows the chosen component's own schema, which is checked as a component
of its own. The source is also parsed, so a schema that is not registered yet
cannot declare a field without a translated alias either.
"""

import ast
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest

import DashAI.back as backend_package
from DashAI.back.converters.scikit_learn.pca import PCA
from DashAI.back.converters.simple_converters.character_replacer import (
    CharacterReplacer,
)
from DashAI.back.core.utils import MultilingualString, localize
from DashAI.back.initial_components import get_initial_components

LANGUAGES = ("en", "es", "pt", "de", "zh")
BACKEND = Path(backend_package.__file__).parent
FIELD_FACTORIES = ("schema_field", "search_space")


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


def _untitled(properties: Any, path: str) -> List[str]:
    missing = []
    for field, subschema in (properties or {}).items():
        if not isinstance(subschema, dict):
            continue
        where = f"{path}{field}"
        if not _is_translated(subschema.get("title")):
            missing.append(where)
        missing.extend(_untitled_inside(subschema, f"{where}."))
    return missing


def _untitled_inside(subschema: Dict[str, Any], path: str) -> List[str]:
    if "parent" in subschema:
        return []
    missing = _untitled(subschema.get("properties"), path)
    for key in ("anyOf", "oneOf", "allOf"):
        for branch in subschema.get(key) or []:
            if isinstance(branch, dict):
                missing.extend(_untitled_inside(branch, path))
    items = subschema.get("items")
    if isinstance(items, dict):
        missing.extend(_untitled_inside(items, path))
    for name, conditional in (subschema.get("conditionalSchemas") or {}).items():
        if isinstance(conditional, dict):
            missing.extend(_untitled_inside(conditional, f"{path}{name}."))
    return missing


def _callee(node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


def _declared_fields() -> List[Tuple[str, ast.Call]]:
    rows = []
    for path in sorted(BACKEND.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        module = path.relative_to(BACKEND.parent).as_posix()
        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue
            for statement in node.body:
                if not isinstance(statement, ast.AnnAssign):
                    continue
                if not isinstance(statement.target, ast.Name):
                    continue
                call = statement.annotation
                if isinstance(call, ast.Call) and _callee(call.func) in FIELD_FACTORIES:
                    where = f"{module}::{node.name}.{statement.target.id}"
                    rows.append((where, call))
    return rows


DECLARED_FIELDS = _declared_fields()


def _alias_problem(call: ast.Call) -> str:
    alias = next((kw.value for kw in call.keywords if kw.arg == "alias"), None)
    if alias is None:
        return "no alias"
    if isinstance(alias, (ast.Constant, ast.JoinedStr)):
        return "a plain string alias"
    if isinstance(alias, ast.Call) and _callee(alias.func) == "MultilingualString":
        given = {kw.arg for kw in alias.keywords}
        absent = [lang for lang in LANGUAGES if lang not in given]
        if absent:
            return f"an alias without {', '.join(absent)}"
    return ""


def test_there_are_schemas_to_check():
    assert len(SCHEMAS) > 300, len(SCHEMAS)


@pytest.mark.parametrize(("name", "schema"), SCHEMAS, ids=[n for n, _ in SCHEMAS])
def test_every_field_title_is_translated(name: str, schema: Dict[str, Any]):
    untranslated = _untitled(schema.get("properties"), "")
    assert not untranslated, f"{name} shows English only titles for {untranslated}"


def test_there_are_declared_fields_to_check():
    assert len(DECLARED_FIELDS) > 800, len(DECLARED_FIELDS)


def test_every_declared_field_has_a_translated_alias():
    problems = [
        f"{where} has {problem}"
        for where, call in DECLARED_FIELDS
        if (problem := _alias_problem(call))
    ]
    assert not problems, "\n".join(problems)


def test_a_field_without_alias_falls_back_to_an_english_only_title():
    schema = {"properties": {"n_components": {"title": MultilingualString(en="N")}}}
    assert _untitled(schema["properties"], "") == ["n_components"]


def test_a_nested_field_without_title_is_found():
    schema = {
        "properties": {
            "outer": {
                "title": MultilingualString(
                    en="Outer", es="Exterior", pt="Externo", de="Außen", zh="外部"
                ),
                "anyOf": [{"properties": {"inner": {"title": None}}}],
            }
        }
    }
    assert _untitled(schema["properties"], "") == ["outer.inner"]


def test_component_field_internals_are_not_walked():
    schema = {
        "properties": {
            "vector_database": {
                "title": MultilingualString(
                    en="Vector database",
                    es="Base de datos vectorial",
                    pt="Banco de dados vetorial",
                    de="Vektordatenbank",
                    zh="向量数据库",
                ),
                "parent": "BaseVectorDatabase",
                "properties": {"component": {"title": "Component"}},
            }
        }
    }
    assert _untitled(schema["properties"], "") == []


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


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("en", "Number of components"),
        ("es", "Número de componentes"),
        ("pt", "Número de componentes"),
        ("de", "Anzahl der Komponenten"),
        ("zh", "成分数"),
    ],
)
def test_pca_components_title_follows_the_language(language: str, expected: str):
    properties = localize(PCA.get_schema(), language)["properties"]
    assert properties["n_components"]["title"] == expected
