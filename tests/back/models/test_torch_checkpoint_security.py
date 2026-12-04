"""Image classifiers load their checkpoints with torch's weights-only loader.

That loader rebuilds tensors and plain values only, so a checkpoint that
names any other class or function is refused instead of run.
"""

import pickle

import pytest
import torch

from DashAI.back.models.base_torchvision_image_classifier import (
    TorchvisionImageClassifier,
)
from DashAI.back.models.cnn_image_classifier import CNNImageClassifier
from DashAI.back.models.lenet5_image_classifier import LeNet5ImageClassifier
from DashAI.back.models.mlp_image_classifier import MLPImageClassifier

CALLED = []


def _record_call():
    CALLED.append(True)


class _Trap:
    """Pickles as a call to ``_record_call``, which a full unpickle would run."""

    def __reduce__(self):
        return (_record_call, ())


@pytest.mark.parametrize(
    "model_class",
    [
        CNNImageClassifier,
        LeNet5ImageClassifier,
        MLPImageClassifier,
        TorchvisionImageClassifier,
    ],
)
def test_a_checkpoint_that_names_a_function_is_refused(model_class, tmp_path):
    path = tmp_path / "model.pt"
    torch.save({"epochs": 1, "extra": _Trap()}, path)
    CALLED.clear()

    with pytest.raises(pickle.UnpicklingError):
        model_class.load(str(path))

    assert CALLED == []
