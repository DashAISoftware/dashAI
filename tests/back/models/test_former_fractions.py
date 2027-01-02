"""Which stored searches are drawn as fractions, and which as integers."""

import pytest

from DashAI.back.models.model_factory import ModelFactory
from DashAI.back.models.scikit_learn.decision_tree_classifier import (
    DecisionTreeClassifier,
)
from DashAI.back.models.scikit_learn.gradient_boosting_regression import (
    GradientBoostingR,
)


@pytest.mark.parametrize(
    ("model", "key", "bounds", "expected"),
    [
        (GradientBoostingR, "min_samples_split", (0.1, 1), ((0.1, 1), "number")),
        # Both ends came back whole from the browser.
        (GradientBoostingR, "min_samples_split", (1, 1), ((1, 1), "number")),
        (GradientBoostingR, "min_samples_split", (2, 20), ((2, 20), "integer")),
        (GradientBoostingR, "min_samples_leaf", (1, 1), ((1, 1), "integer")),
        (GradientBoostingR, "max_depth", (1.5, 6.5), ((1.5, 6.5), "integer")),
        (DecisionTreeClassifier, "max_depth", (1.5, 6.5), ((1.5, 6.5), "integer")),
        (
            DecisionTreeClassifier,
            "min_samples_split",
            (2.5, 5),
            ((2.5, 5), "integer"),
        ),
    ],
)
def test_only_a_former_fraction_is_searched_as_a_decimal(model, key, bounds, expected):
    low, high = bounds
    stored = {
        "optimize": True,
        "fixed_value": 2,
        "lower_bound": low,
        "upper_bound": high,
    }

    ((_, name, space, dtype),) = ModelFactory(
        model, {key: stored}
    ).optimizable_parameters

    assert name == key
    assert (space, dtype) == expected
