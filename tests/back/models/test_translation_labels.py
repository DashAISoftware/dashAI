"""Translation targets are tokenized as targets and their padding is masked.

The wrappers used to tokenize a target with ``tokenizer(target)``: for Marian
that is the source language's sentencepiece model, and for M2M100 and NLLB the
labels began with the source language token. Every sample was padded to 512
with the pad id, which the loss does not skip. These tests pin the fix: labels
go through ``text_target`` with the target language set, rows are left
unpadded, and the collator pads labels with ``-100``.

Most tests train tiny offline checkpoints of each wrapper's real architecture
and tokenizer class (``tests/back/tiny_hf.py``) and look at the batches the
model is trained on.
"""

import functools

import pandas as pd
import pytest
import torch

from DashAI.back.dataloaders.classes.dashai_dataset import to_dashai_dataset
from DashAI.back.models.hugging_face.m2m100_transformer import M2M100Transformer
from DashAI.back.models.hugging_face.nllb_transformer import NllbTransformer
from DashAI.back.models.hugging_face.opus_mt_en_es_transformer import (
    OpusMtEnESTransformer,
)
from DashAI.back.models.hugging_face.opus_mt_en_roa_transformer import (
    OpusMtEnRoaTransformer,
)
from DashAI.back.models.hugging_face.seq2seq_utils import (
    LABEL_PAD_TOKEN_ID,
    seq2seq_collator,
)
from DashAI.back.models.hugging_face.t5_small_transformer import T5SmallTransformer
from tests.back.tiny_hf import (
    build_tiny_m2m100,
    build_tiny_marian,
    build_tiny_nllb,
    build_tiny_t5,
)

SOURCE_IDS = [11, 12]
TARGET_IDS = [21, 22, 23]

COMMON_PARAMS = {
    "num_train_epochs": 1,
    "batch_size": 2,
    "learning_rate": 2e-5,
    "device": "CPU",
    "weight_decay": 0.01,
    "log_train_every_n_epochs": None,
    "log_train_every_n_steps": None,
    "log_validation_every_n_epochs": None,
    "log_validation_every_n_steps": None,
}


SOURCES = ["hello", "good morning"]
TARGETS = ["hola", "buenos dias"]


class RecordingTokenizer:
    """Tells source from target tokenization and records how it was called."""

    lang_code_to_id = {"en": 1, "es": 2, "spa_Latn": 100, "eng_Latn": 200}
    unk_token_id = 0

    def __init__(self):
        self.src_lang = None
        self.tgt_lang = None
        self.sources = []
        self.targets = []
        self.options = []

    def __call__(self, text=None, text_target=None, **kwargs):
        self.options.append(kwargs)
        if text_target is not None:
            self.targets.append((text_target, self.tgt_lang))
            return {"input_ids": list(TARGET_IDS), "attention_mask": [1, 1, 1]}
        self.sources.append((text, self.src_lang))
        return {"input_ids": list(SOURCE_IDS), "attention_mask": [1, 1]}

    def convert_tokens_to_ids(self, token):
        return self.lang_code_to_id.get(token, self.unk_token_id)

    def get_lang_id(self, language):
        return self.lang_code_to_id[language]


def _patch_hub(monkeypatch, tokenizer):
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    monkeypatch.setattr(
        AutoTokenizer, "from_pretrained", staticmethod(lambda *a, **k: tokenizer)
    )
    monkeypatch.setattr(
        AutoModelForSeq2SeqLM, "from_pretrained", staticmethod(lambda *a, **k: None)
    )


def _pairs():
    x = to_dashai_dataset(pd.DataFrame({"source": ["Hello", "Good morning"]}))
    y = to_dashai_dataset(pd.DataFrame({"target": ["Hola", "Buenos días"]}))
    return x, y


@pytest.mark.parametrize(
    ("model_class", "params", "source_lang", "target_lang", "source_prefix"),
    [
        (OpusMtEnESTransformer, {}, None, None, ""),
        (
            OpusMtEnRoaTransformer,
            {"target_language": "Spanish"},
            None,
            None,
            ">>spa<< ",
        ),
        (
            M2M100Transformer,
            {"source_language": "en", "target_language": "es"},
            "en",
            "es",
            "",
        ),
        (
            NllbTransformer,
            {"source_language": "eng_Latn", "target_language": "spa_Latn"},
            "eng_Latn",
            "spa_Latn",
            "",
        ),
        (
            T5SmallTransformer,
            {"target_language": "German"},
            None,
            None,
            "translate English to German: ",
        ),
    ],
    ids=["opus", "opus-roa", "m2m100", "nllb", "t5"],
)
def test_labels_are_tokenized_as_targets(
    monkeypatch, model_class, params, source_lang, target_lang, source_prefix
):
    tokenizer = RecordingTokenizer()
    _patch_hub(monkeypatch, tokenizer)
    model = model_class(**COMMON_PARAMS, **params)
    x, y = _pairs()

    dataset = model.tokenize_data(x, y)

    assert tokenizer.sources == [
        (source_prefix + "Hello", source_lang),
        (source_prefix + "Good morning", source_lang),
    ]
    assert tokenizer.targets == [("Hola", target_lang), ("Buenos días", target_lang)]
    assert list(dataset["labels"]) == [TARGET_IDS, TARGET_IDS]
    assert list(dataset["input_ids"]) == [SOURCE_IDS, SOURCE_IDS]
    assert all("padding" not in options for options in tokenizer.options)
    assert all(options.get("truncation") is True for options in tokenizer.options)


def _tokens(tokenizer, rows):
    """Token strings of each row, with the ignored label value as ``-100``."""
    return [
        [
            str(LABEL_PAD_TOKEN_ID)
            if token_id == LABEL_PAD_TOKEN_ID
            else tokenizer.convert_ids_to_tokens(token_id)
            for token_id in row
        ]
        for row in rows
    ]


def _record_training_batches(monkeypatch, model_class):
    """Record the batches ``model_class`` is trained on (forwards with labels)."""
    batches = []
    forward = model_class.forward

    @functools.wraps(forward)
    def recording_forward(self, *args, **kwargs):
        if torch.is_grad_enabled() and kwargs.get("labels") is not None:
            batches.append({k: v.tolist() for k, v in kwargs.items() if v is not None})
        return forward(self, *args, **kwargs)

    monkeypatch.setattr(model_class, "forward", recording_forward)
    return batches


def _opus(directory):
    return OpusMtEnESTransformer(
        pretrained_dir=str(build_tiny_marian(directory, SOURCES, TARGETS)),
        **COMMON_PARAMS,
    )


def _opus_roa(directory):
    checkpoint = build_tiny_marian(directory, SOURCES, TARGETS, [">>spa<<"])
    return OpusMtEnRoaTransformer(
        pretrained_dir=str(checkpoint), target_language="Spanish", **COMMON_PARAMS
    )


def _m2m100(directory):
    return M2M100Transformer(
        pretrained_dir=str(build_tiny_m2m100(directory, SOURCES + TARGETS)),
        source_language="en",
        target_language="es",
        **COMMON_PARAMS,
    )


def _nllb(directory):
    return NllbTransformer(
        pretrained_dir=str(build_tiny_nllb(directory, SOURCES + TARGETS)),
        source_language="eng_Latn",
        target_language="spa_Latn",
        **COMMON_PARAMS,
    )


T5_PREFIX = "translate English to German: "


def _t5(directory):
    texts = [T5_PREFIX + text for text in SOURCES] + TARGETS
    return T5SmallTransformer(
        pretrained_dir=str(build_tiny_t5(directory, texts)),
        target_language="German",
        **COMMON_PARAMS,
    )


T5_PREFIX_TOKENS = ["\u2581translate", "\u2581English", "\u2581to", "\u2581German", ":"]


@pytest.mark.parametrize(
    ("build", "model_class", "source_start", "label_start"),
    [
        (_opus, "MarianMTModel", [], []),
        (_opus_roa, "MarianMTModel", [">>spa<<"], []),
        (_m2m100, "M2M100ForConditionalGeneration", ["__en__"], ["__es__"]),
        (_nllb, "M2M100ForConditionalGeneration", ["eng_Latn"], ["spa_Latn"]),
        (_t5, "T5ForConditionalGeneration", T5_PREFIX_TOKENS, []),
    ],
    ids=["opus", "opus-roa", "m2m100", "nllb", "t5"],
)
def test_translation_models_train_on_target_labels(
    tmp_path, monkeypatch, build, model_class, source_start, label_start
):
    """``train`` feeds the model target-tokenized labels padded with ``-100``.

    The tiny Marian tokenizers split source text into characters and keep
    target words whole, so labels tokenized as source text would show up as
    characters. M2M100 and NLLB labels must start with the target language.
    """
    import transformers

    monkeypatch.setenv("DASHAI_LOCAL_PATH", str(tmp_path / "local"))
    batches = _record_training_batches(monkeypatch, getattr(transformers, model_class))
    model = build(tmp_path / "checkpoint")
    x = to_dashai_dataset(pd.DataFrame({"source": SOURCES}))
    y = to_dashai_dataset(pd.DataFrame({"target": TARGETS}))

    model.train(x, y)

    # One epoch of one batch holding both pairs, in the Trainer's order.
    assert len(batches) == 1
    tokenizer = model.tokenizer
    pad = str(LABEL_PAD_TOKEN_ID)
    assert sorted(_tokens(tokenizer, batches[0]["labels"])) == sorted(
        [
            [*label_start, "\u2581hola", "</s>", pad],
            [*label_start, "\u2581buenos", "\u2581dias", "</s>"],
        ]
    )
    for row in _tokens(tokenizer, batches[0]["input_ids"]):
        assert row[: len(source_start)] == source_start
        assert row[len(source_start)] != tokenizer.pad_token

    translations = model.predict(x)
    assert len(translations) == len(SOURCES)
    assert all(isinstance(text, str) for text in translations)


def test_t5_prefixes_the_sources_it_translates(tmp_path, monkeypatch):
    """``predict`` hands ``generate`` sources that start with the task prefix."""
    monkeypatch.setenv("DASHAI_LOCAL_PATH", str(tmp_path / "local"))
    model = _t5(tmp_path / "checkpoint")
    model.fitted = True
    inputs = []
    generate = model.model.generate

    def recording_generate(*args, **kwargs):
        inputs.append(kwargs["input_ids"][0].tolist())
        return generate(*args, **kwargs)

    monkeypatch.setattr(model.model, "generate", recording_generate)

    model.predict(to_dashai_dataset(pd.DataFrame({"source": SOURCES})))

    assert [model.tokenizer.convert_ids_to_tokens(ids)[:7] for ids in inputs] == [
        [*T5_PREFIX_TOKENS, "\u2581hello", "</s>"],
        [*T5_PREFIX_TOKENS, "\u2581good", "\u2581morning"],
    ]


def test_collator_builds_decoder_inputs_from_padded_labels(tmp_path):
    """Labels pad with ``-100``; decoder inputs are the labels shifted right.

    Marian builds its decoder inputs in the collator: the decoder start token,
    then the labels without their last position, with the pad id where the
    labels hold ``-100``.
    """
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    checkpoint = build_tiny_marian(tmp_path, SOURCES, TARGETS)
    tokenizer = AutoTokenizer.from_pretrained(str(checkpoint))
    model = AutoModelForSeq2SeqLM.from_pretrained(str(checkpoint))
    features = [
        dict(tokenizer(source, text_target=target))
        for source, target in zip(SOURCES, TARGETS, strict=True)
    ]

    batch = seq2seq_collator(tokenizer, model)(features)

    pad = str(LABEL_PAD_TOKEN_ID)
    assert _tokens(tokenizer, batch["labels"].tolist()) == [
        ["\u2581hola", "</s>", pad],
        ["\u2581buenos", "\u2581dias", "</s>"],
    ]
    start = tokenizer.convert_ids_to_tokens(model.config.decoder_start_token_id)
    assert _tokens(tokenizer, batch["decoder_input_ids"].tolist()) == [
        [start, "\u2581hola", "</s>"],
        [start, "\u2581buenos", "\u2581dias"],
    ]
    assert batch["input_ids"].shape == batch["attention_mask"].shape
    assert batch["attention_mask"][0].tolist().count(0) > 0
