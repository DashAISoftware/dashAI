"""A cancel ends a llama.cpp chat call at its next token.

llama.cpp runs logits processors inside a native callback that swallows
exceptions, so the processor makes the end of sequence token the only choice
instead of raising. Outside a job's cancel scope nothing changes.
"""

import numpy as np
import pytest

from DashAI.back.models.generation_cancel import (
    GenerationCancelledError,
    cancel_logits_processor,
    cancel_scope,
    raise_if_cancelled,
)
from DashAI.back.models.hugging_face.gguf_text_generation_base import (
    GGUFTextGenerationModel,
)
from DashAI.back.models.hugging_face.phi_4_mini_instruct_model import (
    Phi4MiniInstructModel,
)

EOS = 2


class _FakeLlama:
    def __init__(self, eos=EOS):
        self.eos = eos
        self.calls = []

    def token_eos(self):
        return self.eos

    def create_chat_completion(self, **kwargs):
        self.calls.append(kwargs)
        return {"choices": [{"message": {"content": "hi"}, "finish_reason": "stop"}]}


def _sample(processor):
    return processor(np.array([], dtype=np.intc), np.arange(5, dtype=np.single))


def test_the_processor_leaves_only_the_end_token_once_cancelled():
    cancelled = False
    with cancel_scope(lambda: cancelled, interval=0):
        processor = cancel_logits_processor(_FakeLlama())

        assert list(_sample(processor)) == [0, 1, 2, 3, 4]

        cancelled = True
        scores = _sample(processor)

    assert scores[EOS] == 0
    assert np.isneginf(np.delete(scores, EOS)).all()


def test_the_cancel_state_is_read_at_most_once_per_interval():
    reads = []
    with cancel_scope(lambda: reads.append(1) or False, interval=60):
        processor = cancel_logits_processor(_FakeLlama())
        for _ in range(50):
            _sample(processor)

    assert len(reads) == 1


def test_a_failing_cancel_check_counts_as_no_cancel():
    def broken():
        raise RuntimeError("database is locked")

    with cancel_scope(broken, interval=0):
        processor = cancel_logits_processor(_FakeLlama())
        assert list(_sample(processor)) == [0, 1, 2, 3, 4]
        raise_if_cancelled()


def test_no_processor_outside_a_cancel_scope_or_without_an_end_token():
    assert cancel_logits_processor(_FakeLlama()) is None
    with cancel_scope(lambda: True):
        assert cancel_logits_processor(_FakeLlama(eos=-1)) is None


def test_raise_if_cancelled_raises_only_after_a_cancel():
    cancelled = False
    raise_if_cancelled()
    with cancel_scope(lambda: cancelled, interval=60):
        raise_if_cancelled()
        cancelled = True
        with pytest.raises(GenerationCancelledError):
            raise_if_cancelled()


def _model(cls):
    model = object.__new__(cls)
    model.model = _FakeLlama()
    model.max_tokens = 16
    model.temperature = 0.0
    model.frequency_penalty = 0.0
    return model


@pytest.mark.parametrize("cls", [GGUFTextGenerationModel, Phi4MiniInstructModel])
def test_the_chat_call_gets_the_processor_only_inside_a_cancel_scope(cls):
    model = _model(cls)
    prompt = [{"role": "user", "content": "x"}]

    model.generate_result(prompt)
    with cancel_scope(lambda: False):
        model.generate_result(prompt)

    outside, inside = model.model.calls
    assert outside["logits_processor"] is None
    assert inside["logits_processor"] is not None
