"""Translation targets are tokenized as targets and their padding is masked.

The wrappers used to tokenize a target with ``tokenizer(target)``: for Marian
that is the source language's sentencepiece model, and for M2M100 and NLLB the
labels began with the source language token. Every sample was padded to 512
with the pad id, which the loss does not skip. These tests pin the fix: labels
go through ``text_target`` with the target language set, rows are left
unpadded, and the collator pads labels with ``-100``.
"""

import pandas as pd
import pytest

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
from tests.back.tiny_hf import build_tiny_seq2seq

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


class RecordingTokenizer:
    """Tells source from target tokenization and records how it was called."""

    lang_code_to_id = {"en": 1, "es": 2, "spa_Latn": 100, "eng_Latn": 200}
    unk_token_id = 0

    def __init__(self):
        self.src_lang = None
        self.tgt_lang = None
        self.sources = []
        self.targets = []

    def __call__(self, text=None, text_target=None, **kwargs):
        assert "padding" not in kwargs, "rows must be left unpadded"
        assert kwargs.get("truncation") is True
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


def test_t5_prefixes_the_sources_it_translates(monkeypatch):
    tokenizer = RecordingTokenizer()
    _patch_hub(monkeypatch, tokenizer)
    model = T5SmallTransformer(**COMMON_PARAMS, target_language="French")
    x, _ = _pairs()

    dataset = model.tokenize_data(x)

    assert [text for text, _ in tokenizer.sources] == [
        "translate English to French: Hello",
        "translate English to French: Good morning",
    ]
    assert tokenizer.targets == []
    assert "labels" not in dataset.column_names


def test_collator_pads_labels_with_the_ignore_index(tmp_path):
    from transformers import AutoTokenizer

    checkpoint = build_tiny_seq2seq(tmp_path, ["hello", "hola", "buenos", "dias"])
    tokenizer = AutoTokenizer.from_pretrained(str(checkpoint))
    collator = seq2seq_collator(tokenizer, model=None)

    batch = collator(
        [
            {"input_ids": [2, 5, 3], "attention_mask": [1, 1, 1], "labels": [2, 6, 3]},
            {"input_ids": [2, 3], "attention_mask": [1, 1], "labels": [2, 7, 8, 3]},
        ]
    )

    assert batch["labels"].tolist() == [
        [2, 6, 3, LABEL_PAD_TOKEN_ID],
        [2, 7, 8, 3],
    ]
    assert batch["input_ids"].tolist() == [[2, 5, 3], [2, 3, tokenizer.pad_token_id]]


def test_a_translation_model_trains_and_translates(tmp_path, monkeypatch):
    monkeypatch.setenv("DASHAI_LOCAL_PATH", str(tmp_path / "local"))
    checkpoint = build_tiny_seq2seq(
        tmp_path / "checkpoint", ["hello", "good", "morning", "hola", "buenos", "dias"]
    )
    model = OpusMtEnESTransformer(pretrained_dir=str(checkpoint), **COMMON_PARAMS)
    x = to_dashai_dataset(pd.DataFrame({"source": ["hello", "good morning"] * 2}))
    y = to_dashai_dataset(pd.DataFrame({"target": ["hola", "buenos dias"] * 2}))

    model.train(x, y)
    translations = model.predict(x)

    assert len(translations) == len(x)
    assert all(isinstance(text, str) for text in translations)
