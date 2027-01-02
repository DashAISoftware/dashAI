"""What a session says when its model cannot train with missing values."""

import pytest

from DashAI.back.core.enums.metrics import SplitEnum
from DashAI.back.dataloaders.classes.arff_dataloader import ARFFDataLoader
from DashAI.back.dataloaders.classes.csv_dataloader import CSVDataLoader
from DashAI.back.dataloaders.classes.dashai_dataset import (
    transform_dataset_with_schema,
)
from DashAI.back.metrics.classification.accuracy import Accuracy
from DashAI.back.models.scikit_learn.k_neighbors_classifier import (
    KNeighborsClassifier,
)
from DashAI.back.models.scikit_learn.random_forest_classifier import (
    RandomForestClassifier,
)
from DashAI.back.units.fit_scope import ModelFitScopeMixin

SCHEMA = {
    "age": {"type": "Float", "dtype": "float64"},
    "height": {"type": "Float", "dtype": "float64"},
    "sex": {"type": "Categorical", "dtype": "string"},
    "label": {"type": "Categorical", "dtype": "string"},
}
ARFF_HEADER = (
    "@relation r\n@attribute age real\n@attribute height real\n"
    "@attribute sex {f,m}\n@attribute label {no,yes}\n@data\n"
)


@pytest.fixture(name="data", params=["csv", "arff"])
def fixture_data(request, tmp_path):
    missing = {"csv": "", "arff": "?"}[request.param]
    rows = [
        f"{missing if i in (1, 4) else i},{missing if i == 4 else 1.5 + i},"
        f"{missing if i == 2 else 'fm'[i % 2]},{['no', 'yes'][i % 2]}\n"
        for i in range(12)
    ]
    header = {"csv": "age,height,sex,label\n", "arff": ARFF_HEADER}[request.param]
    path = tmp_path / f"data.{request.param}"
    path.write_text(header + "".join(rows))
    loader, params = {
        "csv": (CSVDataLoader(), {"separator": ","}),
        "arff": (ARFFDataLoader(), {}),
    }[request.param]
    dataset = transform_dataset_with_schema(
        loader.load_data(str(path), str(tmp_path / "work"), params), SCHEMA
    )
    return (
        {"train": dataset.select_columns(["age", "height", "sex"])},
        {"train": dataset.select_columns(["label"])},
    )


def _fit(model, data):
    x, y = data
    ModelFitScopeMixin()._fit(model, x, y, with_validation=False)


def test_a_model_refusing_missing_values_names_their_columns(data):
    """The category is encoded, so only the numeric columns are at fault."""
    with pytest.raises(ValueError, match=r"age \(2 rows\), height \(1 row\)\.") as e:
        _fit(KNeighborsClassifier(), data)

    assert "sex" not in str(e.value)


def test_a_model_refusing_missing_values_when_scored_names_their_columns(data):
    """The empty rows may all be out of the training partition."""
    x, y = data
    model = KNeighborsClassifier()
    rows = {"train": [0, 2, 3, 5, 6, 7, 8, 9], "validation": [1, 4, 10, 11]}
    model.x_data = {name: x["train"].select(kept) for name, kept in rows.items()}
    model.y_data = {name: y["train"].select(kept) for name, kept in rows.items()}
    model.validation_metrics = [Accuracy]
    ModelFitScopeMixin()._fit(model, model.x_data, model.y_data, with_validation=False)

    with pytest.raises(ValueError, match=r"age \(2 rows\), height \(1 row\)\."):
        model.compute_metrics(split=SplitEnum.VALIDATION)


def test_a_model_that_accepts_missing_values_still_trains(data):
    _fit(RandomForestClassifier(), data)


def test_an_unrelated_failure_keeps_its_own_error(data):
    class _Broken:
        def train(self, *args):
            raise RuntimeError("out of memory")

    with pytest.raises(RuntimeError, match="out of memory"):
        _fit(_Broken(), data)
