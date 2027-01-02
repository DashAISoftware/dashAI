"""Training with missing values in categorical columns, from CSV and ARFF."""

import numpy as np
import pytest

from DashAI.back.dataloaders.classes.arff_dataloader import ARFFDataLoader
from DashAI.back.dataloaders.classes.csv_dataloader import CSVDataLoader
from DashAI.back.dataloaders.classes.dashai_dataset import (
    transform_dataset_with_schema,
)
from DashAI.back.models.scikit_learn.decision_tree_classifier import (
    DecisionTreeClassifier,
)

ROWS = [("M", "a"), ("F", "b"), ("", "a"), ("M", "b"), ("F", "a"), ("", "b")]
CSV = "sex,label\n" + "".join(f"{sex},{label}\n" for sex, label in ROWS)
ARFF = "@relation r\n@attribute sex {F,M}\n@attribute label {a,b}\n@data\n" + "".join(
    f"{sex or '?'},{label}\n" for sex, label in ROWS
)


@pytest.fixture(params=["csv", "arff"], name="dataset")
def fixture_dataset(request, tmp_path):
    """The same six rows, two without a sex, read from each format."""
    loader, content, params = {
        "csv": (CSVDataLoader(), CSV, {"separator": ","}),
        "arff": (ARFFDataLoader(), ARFF, {}),
    }[request.param]
    path = tmp_path / f"data.{request.param}"
    path.write_text(content)
    return transform_dataset_with_schema(
        loader.load_data(str(path), str(tmp_path / "work"), params),
        {
            "sex": {"type": "Categorical", "dtype": "string", "encoder": "label"},
            "label": {"type": "Categorical", "dtype": "string", "encoder": "label"},
        },
    )


def test_a_missing_feature_value_is_minus_one_from_training_on(dataset, tmp_path):
    """Training, evaluation and a reloaded model give it the same code."""
    model = DecisionTreeClassifier()
    features = dataset.select_columns(["sex"])

    trained_on = model.prepare_dataset(features, is_fit=True)["sex"]
    assert trained_on == [1, 0, -1, 1, 0, -1]

    model.train(features, dataset.select_columns(["label"]))
    model.save(str(tmp_path / "model"))
    reloaded = DecisionTreeClassifier.load(str(tmp_path / "model"))

    assert reloaded.prepare_dataset(features)["sex"] == trained_on
    assert np.array(reloaded.predict(features)).shape == (6, 2)
    assert reloaded.unseen_categories(features) == []


def test_a_model_trained_before_keeps_refusing_missing_values(dataset):
    """Its stored encoding has no code for them, and it must not get one."""
    model = DecisionTreeClassifier()
    model.encodings = {"sex": {"F": 0, "M": 1}}

    with pytest.raises(ValueError, match="None not found in encoding"):
        model.prepare_dataset(dataset.select_columns(["sex"]))


def test_a_model_trained_with_a_question_mark_category_keeps_it(tmp_path):
    """Datasets imported before still hold "?" as one more category."""
    path = tmp_path / "data.csv"
    path.write_text(CSV.replace("\n,", "\n?,"))
    dataset = transform_dataset_with_schema(
        CSVDataLoader().load_data(
            str(path), str(tmp_path / "work"), {"separator": ","}
        ),
        {"sex": {"type": "Categorical", "dtype": "string", "encoder": "label"}},
    ).select_columns(["sex"])
    model = DecisionTreeClassifier()
    model.encodings = {"sex": {"?": 0, "F": 1, "M": 2}}

    assert model.prepare_dataset(dataset)["sex"] == [2, 1, 0, 2, 1, 0]
