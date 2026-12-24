"""Tiny Hugging Face checkpoints built offline, for tests that need a real model.

Each builder writes a randomly initialised model and its tokenizer to a
directory, in the layout ``from_pretrained`` reads. The wrappers accept that
directory as ``pretrained_dir``, so a test exercises the real training and
prediction code without the network, the Hugging Face cache or a download.
The models have one layer of width 16 and train in well under a second.

The translation builders use the real architecture and tokenizer class of each
wrapper's checkpoint (Marian, M2M100, NLLB and T5), so source and target
tokenization, language codes and decoder start tokens behave as in the real
models. Their tokenizers know whole words only: any word outside the
vocabulary is ``<unk>``.
"""

import json
from pathlib import Path
from typing import Iterable, List, Union

#: Width-16, one-layer sizes shared by the BART-style translation configs.
_TINY_SEQ2SEQ = {
    "d_model": 16,
    "encoder_layers": 1,
    "decoder_layers": 1,
    "encoder_attention_heads": 2,
    "decoder_attention_heads": 2,
    "encoder_ffn_dim": 32,
    "decoder_ffn_dim": 32,
    "max_position_embeddings": 512,
}

#: Fairseq special tokens, at the ids M2M100 and NLLB give them.
_FAIRSEQ_SPECIALS = ["<s>", "<pad>", "</s>", "<unk>"]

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


def _words(texts: Iterable[str]) -> List[str]:
    """The distinct words of ``texts``, sorted."""
    return sorted({word for text in texts for word in text.split()})


def _train_sentencepiece(path: Path, texts: Iterable[str], model_type: str) -> Path:
    """Train a sentencepiece model on ``texts`` and write it to ``path``.

    ``model_type="word"`` keeps every word as one piece (``▁hola``);
    ``model_type="char"`` splits text into characters (``▁ h o l a``).
    """
    import sentencepiece as spm

    texts = list(texts)
    spm.SentencePieceTrainer.train(
        sentence_iterator=iter(texts),
        model_prefix=str(path.with_suffix("")),
        model_type=model_type,
        vocab_size=len(_words(texts)) + 64,
        hard_vocab_limit=False,
        unk_id=0,
        bos_id=-1,
        eos_id=-1,
        pad_id=-1,
        minloglevel=2,
    )
    path.with_suffix(".model").rename(path)
    path.with_suffix(".vocab").unlink()
    return path


def _sentencepiece_pieces(model_file: Path) -> List[str]:
    """Every piece of a sentencepiece model, unknown token excluded."""
    import sentencepiece as spm

    processor = spm.SentencePieceProcessor(model_file=str(model_file))
    return [
        processor.id_to_piece(i)
        for i in range(processor.get_piece_size())
        if not processor.is_unknown(i)
    ]


def _save_seq2seq(directory: Path, model) -> Path:
    model.generation_config.max_length = 16
    model.save_pretrained(str(directory))
    return directory


def build_tiny_marian(
    directory: Union[str, Path],
    sources: Iterable[str],
    targets: Iterable[str],
    language_tokens: Iterable[str] = (),
) -> Path:
    """Write a one-layer Marian model and a Marian tokenizer.

    The source sentencepiece model splits text into characters and the target
    one keeps whole words, so a target tokenized with the source model (the
    old bug) gives different pieces than one tokenized as a target.

    Parameters
    ----------
    directory : str or Path
        Where to write the checkpoint. Created if missing.
    sources, targets : iterable of str
        Texts the source and target sentencepiece models are trained on.
    language_tokens : iterable of str
        Target language tokens such as ``>>spa<<``, for multi-target models.

    Returns
    -------
    Path
        The checkpoint directory.
    """
    import torch
    from transformers import MarianConfig, MarianMTModel, MarianTokenizer

    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    work = directory / "build"
    work.mkdir()
    source_spm = _train_sentencepiece(work / "source.spm", sources, "char")
    target_spm = _train_sentencepiece(work / "target.spm", targets, "word")

    pieces = _sentencepiece_pieces(source_spm) + _sentencepiece_pieces(target_spm)
    vocab = ["</s>", "<unk>", *language_tokens, *dict.fromkeys(pieces), "<pad>"]
    vocab_file = work / "vocab.json"
    vocab_file.write_text(json.dumps({token: i for i, token in enumerate(vocab)}))

    tokenizer = MarianTokenizer(
        source_spm=str(source_spm), target_spm=str(target_spm), vocab=str(vocab_file)
    )
    tokenizer.save_pretrained(str(directory))
    for file in work.iterdir():
        file.unlink()
    work.rmdir()

    config = MarianConfig(
        vocab_size=len(vocab),
        **_TINY_SEQ2SEQ,
        pad_token_id=tokenizer.pad_token_id,
        eos_token_id=tokenizer.eos_token_id,
        decoder_start_token_id=tokenizer.pad_token_id,
        forced_eos_token_id=tokenizer.eos_token_id,
    )
    torch.manual_seed(0)
    return _save_seq2seq(directory, MarianMTModel(config))


def build_tiny_m2m100(directory: Union[str, Path], texts: Iterable[str]) -> Path:
    """Write a one-layer M2M100 model and an M2M100 tokenizer.

    The tokenizer carries the 100 ``__xx__`` language tokens of the real one.

    Parameters
    ----------
    directory : str or Path
        Where to write the checkpoint. Created if missing.
    texts : iterable of str
        Source and target texts; the vocabulary is their words.

    Returns
    -------
    Path
        The checkpoint directory.
    """
    import torch
    from transformers import (
        M2M100Config,
        M2M100ForConditionalGeneration,
        M2M100Tokenizer,
    )

    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    work = directory / "build"
    work.mkdir()
    spm_file = _train_sentencepiece(work / "sentencepiece.bpe.model", texts, "word")
    vocab = _FAIRSEQ_SPECIALS + _sentencepiece_pieces(spm_file)
    vocab_file = work / "vocab.json"
    vocab_file.write_text(json.dumps({token: i for i, token in enumerate(vocab)}))

    tokenizer = M2M100Tokenizer(vocab_file=str(vocab_file), spm_file=str(spm_file))
    tokenizer.save_pretrained(str(directory))
    for file in work.iterdir():
        file.unlink()
    work.rmdir()

    # The language tokens get ids after the vocabulary and are not counted by
    # len(tokenizer).
    language_ids = [
        tokenizer.get_lang_id(code) for code in tokenizer.lang_code_to_token
    ]
    config = M2M100Config(
        vocab_size=max(language_ids) + 1,
        **_TINY_SEQ2SEQ,
        pad_token_id=tokenizer.pad_token_id,
        bos_token_id=tokenizer.bos_token_id,
        eos_token_id=tokenizer.eos_token_id,
        decoder_start_token_id=tokenizer.eos_token_id,
    )
    torch.manual_seed(0)
    return _save_seq2seq(directory, M2M100ForConditionalGeneration(config))


def build_tiny_nllb(directory: Union[str, Path], texts: Iterable[str]) -> Path:
    """Write a one-layer NLLB (M2M100 architecture) model and an NLLB tokenizer.

    The tokenizer carries the 200 ``xxx_Xxxx`` language tokens of the real one.

    Parameters
    ----------
    directory : str or Path
        Where to write the checkpoint. Created if missing.
    texts : iterable of str
        Source and target texts; the vocabulary is their words.

    Returns
    -------
    Path
        The checkpoint directory.
    """
    import torch
    from transformers import M2M100Config, M2M100ForConditionalGeneration, NllbTokenizer

    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    # NLLB's tokenizer is BPE: each word is built from its characters by one
    # merge per character, so the vocabulary holds every prefix of every word.
    vocab = list(_FAIRSEQ_SPECIALS)
    merges = []
    for word in _words(texts):
        piece = "\u2581"
        vocab.append(piece)
        for char in word:
            vocab.append(char)
            merges.append((piece, char))
            piece += char
            vocab.append(piece)
    vocab = list(dict.fromkeys(vocab))
    tokenizer = NllbTokenizer(
        vocab={token: i for i, token in enumerate(vocab)},
        merges=list(dict.fromkeys(merges)),
    )
    tokenizer.save_pretrained(str(directory))

    config = M2M100Config(
        vocab_size=len(tokenizer),
        **_TINY_SEQ2SEQ,
        pad_token_id=tokenizer.pad_token_id,
        bos_token_id=tokenizer.bos_token_id,
        eos_token_id=tokenizer.eos_token_id,
        decoder_start_token_id=tokenizer.eos_token_id,
    )
    torch.manual_seed(0)
    return _save_seq2seq(directory, M2M100ForConditionalGeneration(config))


def build_tiny_t5(directory: Union[str, Path], texts: Iterable[str]) -> Path:
    """Write a one-layer T5 model and a T5 tokenizer.

    Parameters
    ----------
    directory : str or Path
        Where to write the checkpoint. Created if missing.
    texts : iterable of str
        Source and target texts, task prefix included; the vocabulary is their
        words, plus ``:`` so the prefix ``to German:`` splits off its colon.

    Returns
    -------
    Path
        The checkpoint directory.
    """
    import torch
    from transformers import T5Config, T5ForConditionalGeneration, T5Tokenizer

    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    words = _words(text.replace(":", " ") for text in texts)
    pieces = ["<pad>", "</s>", "<unk>", ":"] + ["\u2581" + word for word in words]
    tokenizer = T5Tokenizer(vocab=[(piece, -1.0) for piece in pieces], extra_ids=0)
    tokenizer.save_pretrained(str(directory))

    config = T5Config(
        vocab_size=len(tokenizer),
        d_model=16,
        d_kv=8,
        d_ff=32,
        num_layers=1,
        num_decoder_layers=1,
        num_heads=2,
        pad_token_id=tokenizer.pad_token_id,
        eos_token_id=tokenizer.eos_token_id,
        decoder_start_token_id=tokenizer.pad_token_id,
    )
    torch.manual_seed(0)
    return _save_seq2seq(directory, T5ForConditionalGeneration(config))
