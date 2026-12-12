"""Which clustering models assign new rows, and what they assign them.

The ``AssignsNewRows`` capability separates the labels of the fit, which every
clustering model has (``get_cluster_labels()``), from labelling rows the model
was not fitted on, which only some can do (CLUSTERING_CHANGES §8, decision 6).
"""

import numpy as np
import pandas as pd
import pytest

from DashAI.back.dataloaders.classes.dashai_dataset import to_dashai_dataset
from DashAI.back.models.clustering_model import AssignsNewRows
from DashAI.back.models.faiss.faiss_kmeans_clustering import FaissKMeansClustering
from DashAI.back.models.scikit_learn.gaussian_mixture_clustering import (
    GaussianMixtureClustering,
)
from DashAI.back.models.scikit_learn.kmeans_clustering import KMeansClustering
from DashAI.back.models.scikit_learn.logistic_regression import LogisticRegression
from tests.back.models.test_clustering_models import (
    ALL_MODELS,
    ASKED_FOR_THREE,
    CENTRES,
    _blobs,
)

ASSIGNING = {KMeansClustering, GaussianMixtureClustering, FaissKMeansClustering}


def _params(model_class):
    return dict(ASKED_FOR_THREE)[model_class]


@pytest.mark.parametrize("model_class", ALL_MODELS, ids=lambda c: c.__name__)
def test_only_centre_and_mixture_models_predict_new_rows(model_class):
    assigns = model_class in ASSIGNING

    assert model_class.predicts_new_rows() is assigns
    assert issubclass(model_class, AssignsNewRows) is assigns
    assert hasattr(model_class, "assign_clusters") is assigns


def test_a_supervised_model_always_predicts_new_rows():
    assert LogisticRegression.predicts_new_rows() is True


def test_the_capability_adds_no_abstract_method_to_a_clustering_model():
    """A model written without it, a user's included, implements nothing more."""
    for model_class in ALL_MODELS:
        assert "assign_clusters" not in model_class.__abstractmethods__


@pytest.mark.parametrize("model_class", sorted(ASSIGNING, key=lambda c: c.__name__))
def test_rows_of_the_fit_are_assigned_the_labels_of_the_fit(model_class):
    x = _blobs()
    model = model_class(**_params(model_class))
    model.train(x)

    assigned = model.assign_clusters(x)

    assert assigned.dtype == np.int64
    assert list(assigned) == list(np.asarray(model.get_cluster_labels()))


@pytest.mark.parametrize("model_class", sorted(ASSIGNING, key=lambda c: c.__name__))
def test_new_rows_go_to_the_cluster_of_their_blob(model_class, tmp_path):
    x = _blobs()
    model = model_class(**_params(model_class))
    model.train(x)
    labels = np.asarray(model.get_cluster_labels())
    label_of_centre = [labels[i * 100] for i in range(len(CENTRES))]

    # One new row on each centre, in another order and with the columns
    # swapped: the model selects the columns it was fitted on by name.
    new_rows = to_dashai_dataset(
        pd.DataFrame(
            {
                "y": [c[1] + 0.05 for c in reversed(CENTRES)],
                "x": [c[0] - 0.05 for c in reversed(CENTRES)],
            }
        )
    )
    if model_class is FaissKMeansClustering:
        # FAISS reads the numeric columns in the order they come.
        new_rows = new_rows.select_columns(["x", "y"])

    expected = list(reversed(label_of_centre))
    assert list(model.assign_clusters(new_rows)) == expected

    model.save(str(tmp_path / "model"))
    restored = model_class.load(str(tmp_path / "model"))
    assert list(restored.assign_clusters(new_rows)) == expected


def test_an_unfitted_faiss_kmeans_refuses_rows_instead_of_handing_back_labels():
    model = FaissKMeansClustering(**_params(FaissKMeansClustering))
    model._labels = np.zeros(300, dtype=np.int64)

    with pytest.raises(ValueError, match="must be fitted"):
        model.get_cluster_labels(_blobs())
