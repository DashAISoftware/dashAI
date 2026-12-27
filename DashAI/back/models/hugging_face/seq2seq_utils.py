"""Tokenization and batching shared by the translation transformers.

The four translation wrappers (Opus-MT, M2M100, NLLB and T5) used to tokenize
their training targets as if they were source text: ``tokenizer(target)``
instead of ``tokenizer(text_target=target)``. For Marian that picks the source
language's sentencepiece model, so a Spanish target was split into English
pieces; for M2M100 and NLLB the labels started with the source language token
while generation forced the target one. Every sample was also padded to 512
tokens with the pad id, which the loss does not ignore (it ignores ``-100``),
so most of what the model learned was to predict padding.

Targets are now tokenized with ``text_target`` and nothing is padded here:
``DataCollatorForSeq2Seq`` pads each batch to its longest sample and fills the
label padding with ``-100``.
"""

from typing import TYPE_CHECKING, Any, List, Optional, Sequence

if TYPE_CHECKING:
    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset

#: Longest source or target sequence, in tokens, a translation model sees.
MAX_TOKEN_LENGTH = 512

#: Label value the seq2seq losses skip.
LABEL_PAD_TOKEN_ID = -100


def first_column(dataset: "DashAIDataset") -> List[str]:
    """The values of a dataset's first column, in row order.

    The translation datasets carry the source or the target texts in their
    only column.
    """
    return list(dataset[dataset.column_names[0]])


def tokenize_translation_pairs(
    tokenizer: Any,
    sources: Sequence[str],
    targets: Optional[Sequence[str]] = None,
) -> "DashAIDataset":
    """Tokenize source texts and, when given, their target translations.

    Parameters
    ----------
    tokenizer : transformers.PreTrainedTokenizerBase
        The model's tokenizer, already set to the language pair (``src_lang``
        and ``tgt_lang`` for the multilingual models).
    sources : sequence of str
        Source texts, with any prefix the model needs already prepended.
    targets : sequence of str, optional
        Target texts, one per source. When given they become ``labels``,
        tokenized as targets.

    Returns
    -------
    DashAIDataset
        One row per source with ``input_ids`` and ``attention_mask``, plus
        ``labels`` when ``targets`` is given. Rows are not padded.
    """
    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset

    rows: List[dict] = []
    for i, source in enumerate(sources):
        encoded = tokenizer(source, truncation=True, max_length=MAX_TOKEN_LENGTH)
        row = {
            "input_ids": list(encoded["input_ids"]),
            "attention_mask": list(encoded["attention_mask"]),
        }
        if targets is not None:
            labels = tokenizer(
                text_target=targets[i],
                truncation=True,
                max_length=MAX_TOKEN_LENGTH,
            )
            row["labels"] = list(labels["input_ids"])
        rows.append(row)
    return DashAIDataset.from_list(rows)


def seq2seq_collator(tokenizer: Any, model: Any):
    """Batch collator that pads per batch and masks label padding.

    Parameters
    ----------
    tokenizer : transformers.PreTrainedTokenizerBase
        Tokenizer whose pad token pads the inputs.
    model : transformers.PreTrainedModel
        The seq2seq model, used to build ``decoder_input_ids`` from the
        labels.

    Returns
    -------
    transformers.DataCollatorForSeq2Seq
        Collator that pads labels with ``-100``.
    """
    from transformers import DataCollatorForSeq2Seq

    return DataCollatorForSeq2Seq(
        tokenizer, model=model, label_pad_token_id=LABEL_PAD_TOKEN_ID
    )
