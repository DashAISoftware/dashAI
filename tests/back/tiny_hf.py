"""Tiny Hugging Face checkpoints built offline, for tests that need a real model.

Each builder writes a randomly initialised model and a word-level tokenizer to
a directory, in the layout ``from_pretrained`` reads. The wrappers accept that
directory as ``pretrained_dir``, so a test exercises the real training and
prediction code without the network, the Hugging Face cache or a download.
The models have one layer of width 16 and train in well under a second.
"""

from pathlib import Path
from typing import Iterable, Union

#: Special tokens first, so their ids are fixed: [PAD]=0, [UNK]=1, [CLS]=2,
#: [SEP]=3, [MASK]=4.
SPECIAL_TOKENS = ["[PAD]", "[UNK]", "[CLS]", "[SEP]", "[MASK]"]


def _write_tokenizer(directory: Path, words: Iterable[str]):
    from transformers import BertTokenizerFast

    vocab = SPECIAL_TOKENS + sorted(set(words))
    vocab_file = directory / "vocab.txt"
    vocab_file.write_text("\n".join(vocab), encoding="utf-8")
    tokenizer = BertTokenizerFast(vocab_file=str(vocab_file))
    tokenizer.save_pretrained(str(directory))
    return tokenizer


def build_tiny_text_classifier(
    directory: Union[str, Path], words: Iterable[str], num_labels: int = 2
) -> Path:
    """Write a one-layer BERT sequence classifier and its tokenizer.

    Parameters
    ----------
    directory : str or Path
        Where to write the checkpoint. Created if missing.
    words : iterable of str
        Vocabulary; any other word is ``[UNK]``.
    num_labels : int
        Number of output classes.

    Returns
    -------
    Path
        The checkpoint directory.
    """
    import torch
    from transformers import BertConfig, BertForSequenceClassification

    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    tokenizer = _write_tokenizer(directory, words)
    config = BertConfig(
        vocab_size=len(tokenizer),
        hidden_size=16,
        num_hidden_layers=1,
        num_attention_heads=2,
        intermediate_size=32,
        max_position_embeddings=64,
        num_labels=num_labels,
    )
    torch.manual_seed(0)
    BertForSequenceClassification(config).save_pretrained(str(directory))
    return directory


def build_tiny_seq2seq(directory: Union[str, Path], words: Iterable[str]) -> Path:
    """Write a one-layer BART encoder-decoder and its tokenizer.

    Parameters
    ----------
    directory : str or Path
        Where to write the checkpoint. Created if missing.
    words : iterable of str
        Vocabulary shared by sources and targets.

    Returns
    -------
    Path
        The checkpoint directory.
    """
    import torch
    from transformers import BartConfig, BartForConditionalGeneration

    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    tokenizer = _write_tokenizer(directory, words)
    config = BartConfig(
        vocab_size=len(tokenizer),
        d_model=16,
        encoder_layers=1,
        decoder_layers=1,
        encoder_attention_heads=2,
        decoder_attention_heads=2,
        encoder_ffn_dim=32,
        decoder_ffn_dim=32,
        max_position_embeddings=64,
        pad_token_id=tokenizer.pad_token_id,
        bos_token_id=tokenizer.cls_token_id,
        eos_token_id=tokenizer.sep_token_id,
        decoder_start_token_id=tokenizer.cls_token_id,
        forced_eos_token_id=tokenizer.sep_token_id,
    )
    torch.manual_seed(0)
    BartForConditionalGeneration(config).save_pretrained(str(directory))
    return directory
