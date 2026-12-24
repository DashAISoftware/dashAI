"""Wrappers defined outside DashAI, as a plugin's are, expose their parameters.

A plugin wraps a scikit-learn estimator with DashAI's wrapper bases, or extends
one of DashAI's wrappers, and may declare its own ``__init__(self, **kwargs)``
like the wrappers in the package do. Its module is not DashAI's, so finding the
wrapped estimator must skip it by its bases, not by its module.
"""

import numpy as np
import pandas as pd
import pytest
from sklearn.base import clone
from sklearn.ensemble import ExtraTreesClassifier as LibraryExtraTrees

from DashAI.back.models.scikit_learn.library_params import library_estimator
from DashAI.back.models.scikit_learn.random_forest_classifier import (
    RandomForestClassifier,
)
from DashAI.back.models.scikit_learn.sklearn_like_classifier import (
    SklearnLikeClassifier,
)
from DashAI.back.models.tabular_classification_model import (
    TabularClassificationModel,
)


class PluginExtraTrees(
    TabularClassificationModel, SklearnLikeClassifier, LibraryExtraTrees
):
    """A plugin's wrapper of a library estimator, with its own ``__init__``."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)


class PluginRandomForest(RandomForestClassifier):
    """A plugin's extension of a DashAI wrapper, with its own ``__init__``."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)


@pytest.mark.parametrize("wrapper", [PluginExtraTrees, PluginRandomForest])
def test_a_plugin_wrapper_exposes_the_library_parameters(wrapper):
    assert library_estimator(wrapper).__module__.startswith("sklearn.")
    model = wrapper(n_estimators=5, max_depth=3)

    params = model.get_params()

    assert params["n_estimators"] == 5
    assert params["max_depth"] == 3
    assert clone(model).get_params()["max_depth"] == 3


@pytest.mark.parametrize("wrapper", [PluginExtraTrees, PluginRandomForest])
def test_a_plugin_wrapper_trains(wrapper):
    rng = np.random.RandomState(0)
    x = pd.DataFrame(rng.rand(30, 3), columns=["a", "b", "c"])
    y = pd.Series([0, 1] * 15)

    model = wrapper(n_estimators=5)
    model.fit(x, y)

    assert len(model.estimators_) == 5
