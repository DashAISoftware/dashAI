"""A text transformer predicts in evaluation mode, right after training.

The Trainer leaves the model in training mode, so ``predict`` used to run with
dropout active and with gradients tracked: two calls on the same texts gave
different probabilities, and the run's metrics differed from those of the same
model reloaded from disk. These tests train a tiny offline BERT through the
real wrapper.
"""

import functools

import numpy as np
import pandas as pd
import pyarrow as pa
import pytest
import torch

from DashAI.back.dataloaders.classes.dashai_dataset import (
    DashAIDataset,
    select_columns,
    split_dataset,
    to_dashai_dataset,
)
from DashAI.back.explainability.explainers.lime_text import LimeText
from DashAI.back.models.hugging_face.distilbert_transformer import (
    DistilBertTransformer,
)
from DashAI.back.types.categorical import Categorical
from DashAI.back.types.utils import save_types_in_arrow_metadata
from DashAI.back.types.value_types import Text
from tests.back.tiny_hf import build_tiny_text_classifier

TEXTS = [
    "this movie was good",
    "bad film",
    "great plot",
    "terrible movie",
    "good film indeed",
    "bad plot",
]
LABELS = ["pos", "neg", "pos", "neg", "pos", "neg"]


def _splits():
    frame = pd.DataFrame({"text": TEXTS, "label": LABELS})
    dataset = to_dashai_dataset(frame)
    types = {
        "text": Text(arrow_type=pa.string()),
        "label": Categorical(values=["neg", "pos"]),
    }
    table = save_types_in_arrow_metadata(
        dataset.arrow_table, {name: t.to_string() for name, t in types.items()}
    )
    dataset = DashAIDataset(table, splits={}, types=types)
    dataset = split_dataset(
        dataset, train_indexes=[0, 1, 2, 3], test_indexes=[4], val_indexes=[5]
    )
    x, y = select_columns(dataset, ["text"], ["label"])
    return split_dataset(x), split_dataset(y)


def _tiny_distilbert(checkpoint, **overrides):
    """``DistilBertTransformer`` on a tiny checkpoint, one epoch, no logging."""
    params = {
        "num_train_epochs": 1,
        "batch_size": 16,
        "learning_rate": 5e-5,
        "device": "CPU",
        "weight_decay": 0.01,
        "log_train_every_n_epochs": None,
        "log_train_every_n_steps": None,
        "log_validation_every_n_epochs": None,
        "log_validation_every_n_steps": None,
        **overrides,
    }
    return DistilBertTransformer(pretrained_dir=str(checkpoint), **params)


@pytest.fixture(scope="module")
def trained(tmp_path_factory):
    """A tiny BERT fine-tuned for one epoch, with the splits it saw."""
    root = tmp_path_factory.mktemp("tiny_text")
    monkeypatch = pytest.MonkeyPatch()
    # Training writes checkpoints under the DashAI local path.
    monkeypatch.setenv("DASHAI_LOCAL_PATH", str(root / "local"))
    checkpoint = build_tiny_text_classifier(
        root / "checkpoint", " ".join(TEXTS).split()
    )
    model = _tiny_distilbert(checkpoint)
    x, y = _splits()
    model.train(x["train"], y["train"])
    yield model, x, y
    monkeypatch.undo()


def test_predict_after_training_is_deterministic(trained):
    model, x, _ = trained

    first = model.predict(x["train"])
    second = model.predict(x["train"])

    np.testing.assert_array_equal(first, second)
    assert first.shape == (4, 2)
    np.testing.assert_allclose(first.sum(axis=1), 1.0, rtol=1e-6)


def test_predict_leaves_the_model_in_evaluation_mode(trained):
    model, x, _ = trained
    model.model.train()

    model.predict(x["test"])

    assert model.model.training is False


def test_lime_explanations_of_a_trained_transformer_repeat(trained):
    model, x, y = trained
    explainer = LimeText(model, num_features=5, num_samples=50).fit((x, y))
    instances = pd.DataFrame({"text": ["this movie was good indeed"]})

    first = explainer.explain_instance(instances)
    second = explainer.explain_instance(instances)

    assert first[0]["word_weights"]
    assert first[0]["word_weights"] == second[0]["word_weights"]
    assert first[0]["model_prediction"] == second[0]["model_prediction"]


def test_training_resumes_in_training_mode_after_the_metrics_callback(
    tmp_path, monkeypatch
):
    """``predict`` called by the metrics callback does not leak ``eval()``.

    The callback predicts after every step here. Those predictions must run in
    evaluation mode, and the training steps that follow must still run in
    training mode: the Trainer calls ``model.train()`` at every step.
    """
    from transformers import BertForSequenceClassification

    monkeypatch.setenv("DASHAI_LOCAL_PATH", str(tmp_path / "local"))
    events = []
    forward = BertForSequenceClassification.forward

    @functools.wraps(forward)
    def recording_forward(self, *args, **kwargs):
        step = "train" if torch.is_grad_enabled() else "predict"
        events.append((step, self.training))
        return forward(self, *args, **kwargs)

    monkeypatch.setattr(BertForSequenceClassification, "forward", recording_forward)
    checkpoint = build_tiny_text_classifier(
        tmp_path / "checkpoint", " ".join(TEXTS).split()
    )
    model = _tiny_distilbert(
        checkpoint,
        num_train_epochs=2,
        batch_size=2,
        log_train_every_n_steps=1,
        log_train_every_n_epochs=1,
    )
    # The real callback stores metrics in the database; predicting is enough.
    monkeypatch.setattr(
        model,
        "calculate_metrics",
        lambda x_data, **kwargs: model.predict(x_data),
    )
    x, y = _splits()

    model.train(x["train"], y["train"])

    steps = [step for step, _ in events]
    assert "predict" in steps
    assert "train" in steps[steps.index("predict") :]
    assert all(training for step, training in events if step == "train")
    assert not any(training for step, training in events if step == "predict")
