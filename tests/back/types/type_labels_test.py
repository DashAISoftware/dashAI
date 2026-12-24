import json
from pathlib import Path

import pandas as pd
import pytest

from DashAI.back.core.schema_fields.enum_labels import labels_for
from DashAI.back.types.type_labels import TYPE_LABELS, type_label
from DashAI.back.types.type_validation import validate_type_change

LOCALES = Path(__file__).parents[3] / "DashAI/front/src/utils/i18n/locales"
LANGUAGES = ("en", "es", "pt", "de", "zh")


def _column_types(language):
    text = (LOCALES / language / "datasets.json").read_text(encoding="utf-8")
    return json.loads(text)["columnType"]


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_column_type_has_its_own_name(language):
    names = list(_column_types(language).values())
    assert len(names) == len(set(names))


def test_messages_use_the_names_of_the_tables():
    names = _column_types("en")
    assert {name: type_label(name) for name in names} == names
    assert set(TYPE_LABELS) <= set(names)


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_type_change_options_use_the_names_of_the_tables(language):
    names = _column_types(language)
    options = labels_for(["Integer", "Float", "Text", "Categorical"])
    assert options
    for option, label in options.items():
        assert getattr(label, language) == names[option]


def test_a_failed_type_change_names_the_visible_types():
    values = pd.Series(["a", "1.5"])
    _, message, _ = validate_type_change(values, "Text", "Float")
    assert message == "1 values cannot be converted to Decimal"
    _, message, _ = validate_type_change(values, "Timestamp", "Float")
    assert message == "Conversion from Date and time to Decimal is not supported"
