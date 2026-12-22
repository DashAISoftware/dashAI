"""Contract tests for the unit that prepares a dataset for a task with no target.

Built on a hand-made ``ExecutionContext`` rather than through a job, so what the
unit reads, promises and refuses is visible on its own.

A session's scaling is its preprocessing, fitted on every row by
``PreprocessingJob`` and left as ``final.pkl``, and the unit applies it; the
scaling tests are expressed through such a file, fitted below the way the job
fits it. The unit scales by itself only when ``standardise`` is set, which the
job does for a session stored before strategies had options, so its runs keep
training as they did. That the job hands the unit the right one is pinned end
to end by the clustering regression nets, which check the stored metrics
against the scaled features.
"""

import os
import pickle

import numpy as np
import pandas as pd
import pytest
from kink import di

from DashAI.back.converters.scikit_learn.min_max_scaler import MinMaxScaler
from DashAI.back.converters.scikit_learn.standard_scaler import StandardScaler
from DashAI.back.dataloaders.classes.dashai_dataset import (
    to_dashai_dataset,
    transform_dataset_with_schema,
)
from DashAI.back.job.base_job import JobError
from DashAI.back.models.scikit_learn.dbscan_clustering import DBSCANClustering
from DashAI.back.preprocessing.column_ref import ConverterSequence
from DashAI.back.preprocessing.session_preprocessor import SessionPreprocessor
from DashAI.back.tasks.clustering_task import ClusteringTask
from DashAI.back.units.context import ExecutionContext, UnitContractError
from DashAI.back.units.prepare_without_target_unit import (
    PrepareWithoutTargetUnit,
    standardise_features,
)

ROWS = 60
INPUTS = ["hours", "score", "constant"]
STANDARD = ("StandardScaler", {"with_mean": True, "with_std": True})


@pytest.fixture(name="registry", autouse=True)
def fixture_registry():
    registry = {
        "ClusteringTask": {"class": ClusteringTask},
        "StandardScaler": {"class": StandardScaler},
        "MinMaxScaler": {"class": MinMaxScaler},
    }
    di["component_registry"] = registry
    yield registry
    del di["component_registry"]


def _mixed_scales(rows=ROWS, seed=0, extra=None):
    """Columns whose units are as far apart as a real tabular dataset's.

    ``score`` spans sixty units while ``hours`` spans ten, which is enough for
    the wider column to dominate every distance the models measure.
    """
    rng = np.random.default_rng(seed)
    frame = pd.DataFrame(
        {
            "hours": rng.uniform(1.0, 11.0, rows),
            "score": rng.uniform(40.0, 100.0, rows),
            "constant": np.ones(rows),
        }
    )
    schema = {name: {"type": "Float", "dtype": "float64"} for name in frame.columns}
    if extra:
        for name, (values, kind) in extra.items():
            frame[name] = values
            schema[name] = kind
    # Spelled out rather than inferred: a dataset built without a schema
    # carries no DashAI types, and the task refuses to prepare one.
    return transform_dataset_with_schema(to_dashai_dataset(frame), schema)


def _context(dataset=None):
    ctx = ExecutionContext()
    ctx.put("dataset", dataset if dataset is not None else _mixed_scales())
    ctx.put_ref("dataset_id", 7)
    return ctx


def _unit(**config):
    return PrepareWithoutTargetUnit(
        **{
            "task_name": "ClusteringTask",
            "input_columns": INPUTS,
            **config,
        }
    )


def _refs(columns=INPUTS):
    return [{"kind": "raw", "name": name} for name in columns]


def _fitted(directory, step=STANDARD, dataset=None):
    """Fit a one-step sequence on every row and leave it as ``final.pkl``.

    What ``PreprocessingJob`` does for a full-dataset session: the task
    prepares the raw inputs, and the sequence is fitted under ``train``.
    """
    converter, params = step
    sequence = ConverterSequence(
        steps=[{"converter": converter, "params": params, "scope": _refs()}]
    )
    prepared = ClusteringTask().prepare_for_task(
        dataset if dataset is not None else _mixed_scales(), INPUTS, []
    )
    preprocessor = SessionPreprocessor(sequence, di["component_registry"])
    preprocessor.fit_transform({"train": prepared})
    with open(os.path.join(directory, "final.pkl"), "wb") as file:
        pickle.dump(preprocessor, file)
    return str(directory)


def _preprocessed_unit(directory, step=STANDARD):
    return _unit(
        input_column_refs=_refs(),
        preprocessing_artifacts_path=_fitted(directory, step),
    )


# --------------------------------------------------------------------------- #
# What the unit promises
# --------------------------------------------------------------------------- #


def test_the_unit_publishes_the_features_of_every_row():
    ctx = _context()

    _unit()(ctx)

    features = ctx.require("features").to_pandas()
    assert list(features.columns) == ["hours", "score", "constant"]
    assert len(features) == ROWS


def test_only_the_input_columns_reach_the_features():
    ctx = _context()

    _unit(input_columns=["score", "hours"])(ctx)

    assert set(ctx.require("features").column_names) == {"score", "hours"}


def test_a_task_without_a_target_has_no_label_count():
    ctx = _context()

    _unit()(ctx)

    assert ctx.require("n_labels") is None
    assert ctx.require("task_name") == "ClusteringTask"


def test_nothing_is_partitioned():
    """There is nothing to hold out, so none of the partition keys exist."""
    ctx = _context()

    _unit()(ctx)

    for key in ("x", "y", "x_folds", "y_folds", "split_indexes"):
        assert not ctx.has(key), key


# --------------------------------------------------------------------------- #
# The features the models are handed
# --------------------------------------------------------------------------- #


def test_without_session_preprocessing_the_features_are_the_raw_columns():
    """Unless told to standardise, the unit leaves the columns as they are."""
    ctx = _context()
    raw = _mixed_scales().to_pandas()

    _unit()(ctx)

    pd.testing.assert_frame_equal(
        ctx.require("features").to_pandas(), raw, check_dtype=False
    )


def test_standardise_centres_and_scales_the_columns_with_variance():
    """How a run of a session stored before strategies had options scales."""
    ctx = _context()

    _unit(standardise=True)(ctx)

    features = ctx.require("features").to_pandas()
    for column in ("hours", "score"):
        assert features[column].mean() == pytest.approx(0.0, abs=1e-12)
        assert features[column].std(ddof=0) == pytest.approx(1.0)
    # Dividing it by a zero standard deviation would give NaNs: left alone.
    assert (features["constant"] == 1.0).all()


def test_a_dataset_with_nothing_to_scale_is_returned_unchanged():
    x = to_dashai_dataset(pd.DataFrame({"constant": np.ones(5)}))

    assert standardise_features(x) is x


def test_the_session_scaler_is_applied_to_every_row(tmp_path):
    ctx = _context()

    _preprocessed_unit(tmp_path)(ctx)

    scaled = ctx.require("features").to_pandas()
    assert list(scaled.columns) == INPUTS
    assert len(scaled) == ROWS
    for column in ("hours", "score"):
        assert scaled[column].mean() == pytest.approx(0.0, abs=1e-12)
        assert scaled[column].std(ddof=0) == pytest.approx(1.0)


def test_the_scaler_is_the_one_fitted_on_every_row(tmp_path):
    """The values are sklearn's on the whole dataset: nothing was held out."""
    from sklearn.preprocessing import StandardScaler as SklearnStandardScaler

    ctx = _context()
    raw = _mixed_scales().to_pandas()[INPUTS]

    _preprocessed_unit(tmp_path)(ctx)

    np.testing.assert_allclose(
        ctx.require("features").to_pandas()[INPUTS].to_numpy(),
        SklearnStandardScaler().fit_transform(raw),
    )


def test_a_column_without_variance_is_centred_to_zero(tmp_path):
    """Behaviour change of slice 5: the old in-unit scaling left it at 1.0.

    sklearn's scaler keeps a zero standard deviation as 1, so the column is
    only centred: no NaN, and no distance between rows changes.
    """
    ctx = _context()

    _preprocessed_unit(tmp_path)(ctx)

    assert (ctx.require("features").to_pandas()["constant"] == 0.0).all()


def test_another_scaler_is_applied_as_fitted(tmp_path):
    ctx = _context()

    _preprocessed_unit(
        tmp_path, ("MinMaxScaler", {"min_range": 0, "max_range": 1, "clip": False})
    )(ctx)

    scaled = ctx.require("features").to_pandas()
    for column in ("hours", "score"):
        assert scaled[column].min() == pytest.approx(0.0)
        assert scaled[column].max() == pytest.approx(1.0)


def test_scaling_is_what_lets_dbscan_find_anything_on_mixed_units(tmp_path):
    """Why the default scaling is the standard one: with raw columns the
    default eps is far smaller than the spread of the widest one, so every row
    comes back noise."""
    raw_ctx, scaled_ctx = _context(), _context()
    _unit(input_columns=["hours", "score"])(raw_ctx)
    _preprocessed_unit(tmp_path)(scaled_ctx)
    raw_x = raw_ctx.require("features")
    scaled_x = scaled_ctx.require("features")

    raw = np.asarray(DBSCANClustering().train(raw_x).get_cluster_labels(raw_x))
    scaled = np.asarray(DBSCANClustering().train(scaled_x).get_cluster_labels(scaled_x))

    assert (raw == -1).all()
    assert (scaled != -1).any()


# --------------------------------------------------------------------------- #
# What the unit refuses
# --------------------------------------------------------------------------- #


def test_a_column_the_task_cannot_take_is_a_preparation_error():
    dataset = _mixed_scales(
        extra={
            "group": (
                ["a", "b", "c"] * (ROWS // 3),
                {"type": "Categorical", "dtype": "string"},
            )
        }
    )
    ctx = _context(dataset)

    with pytest.raises(JobError) as raised:
        _unit(input_columns=["hours", "group"])(ctx)

    assert str(raised.value) == "Can not prepare Dataset 7 for Task ClusteringTask"


def test_an_unknown_task_is_reported_by_name():
    ctx = _context()

    with pytest.raises(JobError) as raised:
        _unit(task_name="NoSuchTask")(ctx)

    assert str(raised.value) == "Unable to find Task with name NoSuchTask in registry"


@pytest.mark.parametrize("missing", ["dataset", "dataset_id"])
def test_the_unit_refuses_to_run_before_the_dataset_is_loaded(missing):
    """Absent is not the same as empty: a missing key is a wiring error."""
    ctx = ExecutionContext()
    if missing != "dataset":
        ctx.put("dataset", _mixed_scales())
    if missing != "dataset_id":
        ctx.put_ref("dataset_id", 7)

    with pytest.raises(UnitContractError):
        _unit()(ctx)


def test_two_units_do_not_share_a_resolved_task():
    first, second = _unit(), _unit()

    first(_context())
    second(_context())

    assert first._task is not second._task


@pytest.mark.parametrize(
    "config",
    [
        {"input_column_refs": _refs()},
        {"preprocessing_artifacts_path": "somewhere"},
    ],
    ids=["refs-only", "path-only"],
)
def test_one_half_of_the_preprocessing_pair_is_a_wiring_error(config):
    with pytest.raises(JobError, match="come together"):
        _unit(**config)(_context())


def test_a_missing_artifact_is_reported_with_its_path(tmp_path):
    unit = _unit(input_column_refs=_refs(), preprocessing_artifacts_path=str(tmp_path))

    with pytest.raises(JobError) as raised:
        unit(_context())

    assert str(raised.value).startswith(
        "Error applying the session preprocessing from "
        f"{os.path.join(str(tmp_path), 'final.pkl')}"
    )
