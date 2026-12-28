"""The migration rewrites the run parameters scikit-learn now rejects."""

import copy
import importlib.util
import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest
import sqlalchemy as sa
from alembic import command
from sklearn.datasets import load_iris
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

from DashAI.back.models.scikit_learn.legacy_parameters import (
    normalize_legacy_parameters,
)
from tests.back.migrations.test_add_column_roles_to_model_session import (
    _alembic_config,
)

REVISION = "6ac09b35144b"
BASE_REVISION = "c7d2e4f6a8b1"
NOW = datetime(2026, 12, 21, 10, 0, 0)


def _filler(column) -> object:
    kind = column["type"].__class__.__name__.upper()
    if "INT" in kind:
        return 1
    if "DATE" in kind:
        return NOW
    if "JSON" in kind:
        return "{}"
    return "x"


def _insert_run(engine, run_id, model_name, parameters) -> None:
    columns = sa.inspect(engine).get_columns("run")
    values = {
        column["name"]: _filler(column)
        for column in columns
        if not column["nullable"] and column["default"] is None
    }
    values.update(
        {
            "id": run_id,
            "status": "FINISHED",
            "model_name": model_name,
            "parameters": json.dumps(parameters),
        }
    )
    names = ", ".join(values)
    params = ", ".join(f":{name}" for name in values)
    with engine.begin() as conn:
        conn.execute(sa.text(f"INSERT INTO run ({names}) VALUES ({params})"), values)


def _parameters(engine):
    with engine.connect() as conn:
        rows = conn.execute(sa.text("SELECT id, parameters FROM run")).all()
    return {
        row_id: json.loads(raw) if isinstance(raw, str) else raw for row_id, raw in rows
    }


def _envelope(fixed, low, high, optimize=False):
    return {
        "optimize": optimize,
        "fixed_value": fixed,
        "lower_bound": low,
        "upper_bound": high,
    }


def test_upgrade_rewrites_the_rejected_values(tmp_path):
    db_path = tmp_path / "test.db"
    cfg = _alembic_config(db_path)
    command.upgrade(cfg, BASE_REVISION)
    engine = sa.create_engine(f"sqlite:///{db_path}")

    tree = {
        "criterion": "entropy",
        "min_samples_split": _envelope(1, 1, 5, optimize=True),
        "min_samples_leaf": 1,
    }
    svc = {"degree": _envelope(2.7, 1.0, 10.0), "C": 1.0, "tol": 1.0}
    bag_of_words = {
        "tabular_classifier": {
            "component": "TabularClassificationModel",
            "params": {"comp": {"component": "SVC", "params": {"degree": 1.0}}},
        },
        "ngram_min_n": 1,
    }
    untouched = {
        # Already valid, or of another model.
        1: ("DecisionTreeClassifier", {"min_samples_split": 3}),
        2: ("DecisionTreeClassifier", {"min_samples_split": 1.0}),
        3: ("SVC", {"degree": 3}),
        4: ("RandomForestClassifier", {"min_samples_split": 1, "degree": 1.0}),
    }
    for run_id, (model_name, parameters) in untouched.items():
        _insert_run(engine, run_id, model_name, parameters)
    _insert_run(engine, 5, "DecisionTreeClassifier", tree)
    _insert_run(engine, 6, "SVC", svc)
    _insert_run(engine, 7, "BagOfWordsTextClassificationModel", bag_of_words)
    _insert_run(engine, 8, "DecisionTreeClassifier", {"min_samples_split": 1})

    command.upgrade(cfg, REVISION)

    stored = _parameters(engine)
    for run_id, (_, parameters) in untouched.items():
        assert stored[run_id] == parameters
    assert stored[5]["min_samples_split"] == _envelope(2, 2, 5, optimize=True)
    assert stored[5]["criterion"] == "entropy"
    assert stored[6] == {"degree": _envelope(2, 1, 10), "C": 1.0, "tol": 1.0}
    assert type(stored[6]["degree"]["fixed_value"]) is int
    nested = stored[7]["tabular_classifier"]["params"]["comp"]["params"]
    assert nested == {"degree": 1}
    assert type(nested["degree"]) is int
    assert stored[8] == {"min_samples_split": 2}

    command.downgrade(cfg, BASE_REVISION)
    assert _parameters(engine)[8] == {"min_samples_split": 2}


def test_the_rewritten_values_train_the_same_models():
    """What the migration claims: each rewrite gives the same fitted model."""
    x, y = load_iris(return_X_y=True)

    def unchecked(estimator):
        # How the wrappers fitted before: scikit-learn's check skipped.
        estimator._validate_params = lambda: None
        return estimator.fit(x, y)

    old_tree = unchecked(DecisionTreeClassifier(min_samples_split=1, random_state=0))
    new_tree = DecisionTreeClassifier(min_samples_split=2, random_state=0).fit(x, y)
    assert np.array_equal(old_tree.tree_.feature, new_tree.tree_.feature)
    assert np.array_equal(old_tree.tree_.threshold, new_tree.tree_.threshold)

    old_svc = unchecked(SVC(kernel="poly", degree=2.7))
    new_svc = SVC(kernel="poly", degree=2).fit(x, y)
    assert np.allclose(old_svc.decision_function(x), new_svc.decision_function(x))


def _migration():
    path = (
        Path(__file__).resolve().parents[3]
        / "DashAI"
        / "alembic"
        / "versions"
        / f"{REVISION}_normalize_parameters_sklearn_rejects.py"
    )
    spec = importlib.util.spec_from_file_location("normalize_rejects", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("model_name", "parameters"),
    [
        ("DecisionTreeClassifier", {"min_samples_split": 1}),
        ("DecisionTreeClassifier", {"min_samples_split": _envelope(1, 1, 5)}),
        ("DecisionTreeClassifier", {"min_samples_split": 1.0}),
        ("SVC", {"degree": _envelope(2.7, 1.0, 10.0)}),
        (
            "BagOfWordsTextClassificationModel",
            {"tabular_classifier": {"component": "SVC", "params": {"degree": 1.0}}},
        ),
        ("RandomForestClassifier", {"min_samples_split": 1}),
    ],
)
def test_the_import_rewrites_as_the_migration_does(model_name, parameters):
    """The session import keeps its own copy of the rules; they must agree."""
    expected = _migration().normalized_run_parameters(
        model_name, copy.deepcopy(parameters)
    )

    assert normalize_legacy_parameters(model_name, parameters) == expected
