"""A Dummy Classifier run stored before ``random_state`` existed still builds.

The model validates its parameters against its schema when it is built, and
``random_state`` is a schema field since the defaults follow scikit-learn. Runs
stored earlier, and the runs of packages exported then, hold only ``strategy``.
"""

import numpy as np
import pandas as pd

from DashAI.back.models.scikit_learn.dummy_classifier import DummyClassifier


def test_a_run_without_random_state_builds_with_the_library_default():
    model = DummyClassifier(strategy="prior")

    assert model.get_params()["random_state"] is None
    assert model.get_params()["strategy"] == "prior"


def test_a_run_without_random_state_trains():
    x = pd.DataFrame({"a": np.arange(10.0)})
    y = pd.Series([0, 1] * 5)

    model = DummyClassifier(strategy="stratified")
    model.fit(x, y)

    assert list(model.classes_) == [0, 1]


def test_a_given_random_state_is_kept():
    assert DummyClassifier(strategy="uniform", random_state=7).random_state == 7
