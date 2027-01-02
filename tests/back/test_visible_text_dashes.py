"""Visible text keeps a hyphen only where the term is spelled with one.

Display names, field and option labels, metadata labels and descriptions carry
no em or en dashes, no middle dots and no numeric ranges written with a hyphen.
A hyphenated word in a label is either a term whose standard spelling has the
hyphen (``STANDARD_TERMS``: Cross-Validation, K-Fold, Shapiro-Wilk, t-test,
TF-IDF, Feature-Engineering, ...) or an official model, package or checkpoint
name (``PRODUCT_NAMES``). The spellings that were cleaned (``CLEANED``) do not
come back in their language.
"""

import re
from typing import Any, Dict, Iterator, List, Tuple

import pytest

from DashAI.back.core.schema_fields.enum_labels import SHARED_ENUM_LABELS
from DashAI.back.core.utils import MultilingualString
from DashAI.back.initial_components import get_initial_components
from DashAI.back.statistical_tests.base_statistical_test import BaseStatisticalTest

LANGUAGES = ("en", "es", "pt", "de", "zh")

DASH_PUNCTUATION = re.compile("[‒–—―·‧∙⋅・⸺⸻]")
NUMERIC_RANGE = re.compile(r"(?<![\w.\-])\d+(?:[.,]\d+)?-\d+(?:[.,]\d+)?(?![\w\-])")
CODES = ("ISO 639-1",)
HYPHENATED = re.compile(
    r"[^\s()\[\]{}（），、。：；,;:\"'“”!?]*[^\W_]-[^\s()\[\]{}（），、。：；,;:\"'“”!?]+"
)
CJK = re.compile(r"[一-鿿]")

STANDARD_TERMS = frozenset(
    (
        "16-bit",
        "2-bit",
        "3-bit",
        "32-Bit-Ganzzahl",
        "32-bit",
        "3D-Oberflächendiagramm",
        "3D-Streudiagramm",
        "4-bit",
        "5-bit",
        "6-bit",
        "64-Bit-Ganzzahl",
        "64-bit",
        "8-bit",
        "A-priori-Klassenwahrscheinlichkeit",
        "Achsenabschnitt-Skalierung",
        "AdaBoost-Klassifikator",
        "BM25-Retriever",
        "Bag-of-Words-Textklassifikator",
        "Bagging-Klassifikator",
        "Ball-Baum",
        "Bartlett-Test",
        "Base-2",
        "Batch-Größe",
        "Bootstrap-Merkmale",
        "CAM-Methode",
        "CLS-Token",
        "CNN-Bildklassifikator",
        "Calinski-Harabasz",
        "Calinski-Harabasz-Index",
        "Chi²-Stichprobennehmer",
        "Chunk-Größe",
        "Chunk-Überlappung",
        "Clustering-Profil",
        "Clustering-Streudiagramm",
        "Column-major",
        "ControlNet-Konditionierungsskala",
        "Cross-Encoder",
        "Cross-Validation",
        "Davies-Bouldin",
        "Davies-Bouldin-Index",
        "Delta-Freiheitsgrade",
        "Dense-Embedding-Retriever",
        "Dense-Retriever",
        "DiCE-Kontrafaktuale",
        "Dichte-Heatmap",
        "Dropout-Rate",
        "Dummy-Klassifikator",
        "E-Mail-Adressen",
        "ECDF-Normalisierung",
        "Einzel-Retriever",
        "ElasticNet-Regression",
        "En-De",
        "En-Es",
        "En-Fr",
        "En-Roa",
        "Ensemble-Retriever",
        "Entscheidungsbaum-Regression",
        "Epsilon-insensitiv",
        "Epsilon-insensitive",
        "Es-En",
        "Extra-Trees",
        "Extra-Trees-Klassifikator",
        "Extra-Trees-Regression",
        "F1-Score",
        "FAISS-HNSW-Vektordatenbank",
        "FAISS-IVF-Vektordatenbank",
        "FAISS-Vektordatenbank",
        "FDR-Auswahl",
        "FPR-Auswahl",
        "FWE-Auswahl",
        "Falsch-Positiv-Rate",
        "Falsch-Werte",
        "False-Discovery-Rate",
        "Family-wise",
        "Feature-Engineering",
        "Fit-Parameter",
        "Foil-Klasse",
        "Fr-En",
        "Friedman-Test",
        "GPU-Speichermodus",
        "Gini-Unreinheit",
        "Grad-CAM",
        "Gradient-Boosting-Klassifikator",
        "Gradient-Boosting-Regression",
        "Gruppen-K-Fold",
        "Hamming-Distanz",
        "Hinge-Verlust",
        "Histogram-based",
        "Histogramm-Gradient-Boosting-Regression",
        "Hub-Download",
        "HyperOpt-Optimierer",
        "In-Memory",
        "K-Fold",
        "K-Means",
        "K-Nearest",
        "K-Nächste-Nachbarn",
        "K-Nächste-Nachbarn-Regression",
        "K-Vizinhos",
        "K-均值",
        "KNN-Imputierer",
        "Kernel-Methoden",
        "Kosinus-Distanz",
        "Kosinus-Ähnlichkeit",
        "L-BFGS",
        "L1-Verhältnis",
        "L2-Regularisierung",
        "LLM-Abfrage-Erweiterer",
        "LLM-Abfrage-Umschreiber",
        "LLM-Abfrage-Zerleger",
        "LLM-Retriever",
        "LU-Zerlegung",
        "Lasso-Regression",
        "Leave-One-Out",
        "Levene-Test",
        "MLP-Bildklassifikator",
        "MLP-Klassifikator",
        "MMR-Reranker",
        "Manhattan-Distanz",
        "Matthews-Korrelationskoeffizient",
        "Max-Abs-Skalierer",
        "Min-Max",
        "Min-Max-Skalierer",
        "Min-p",
        "Mindest-Unreinheitsverringerung",
        "N-Gramm",
        "N-gram",
        "N-grama",
        "NA-Werte",
        "NaN-Entferner",
        "Nemenyi-Test",
        "Nyström-Approximation",
        "OOB-Wertung",
        "One-Hot",
        "One-Hot-Kodierer",
        "Optuna-Optimierer",
        "Poisson-Abweichung",
        "Precision-Recall-Kurve",
        "Precisión-Exhaustividad",
        "Precisão-Revocação",
        "Pré-processamento",
        "Pré-treinado",
        "QR-Zerlegung",
        "RAG-Generierung",
        "RAG-Pipeline",
        "RBF-Stichprobennehmer",
        "ROC-Kurve",
        "Random-Forest-Regression",
        "Reranker-Retriever",
        "Retrieval-Augmented",
        "Ridge-Regression",
        "Roa-En",
        "Row-major",
        "SGD-Klassifikator",
        "SMOTE-ENN",
        "Sankey-Diagramm",
        "Segment-Scores",
        "SentenceTransformer-Cross-Encoder",
        "Shapiro-Wilk",
        "Shapiro-Wilk-Test",
        "Signed-Rank",
        "Standard-NA",
        "Standard-QA-RAG-Generierungs-Prompt",
        "Standard-RAG-Generierungs-Prompt",
        "Stichwort-Retriever",
        "Streudiagramm-Matrix",
        "Sunburst-Diagramm",
        "TF-IDF",
        "TF-IDF-Retriever",
        "Theta-Methode",
        "Tiefen-ControlNet",
        "Token-Ablation",
        "Top-k",
        "Top-p",
        "Tukey-HSD-Test",
        "Under-Sampler",
        "Wahr-Werte",
        "Wilcoxon-Vorzeichen-Rang-Test",
        "X-Achse",
        "Y-Achse",
        "Z-Score-Normalisierung",
        "Z-score",
        "Z-score标准化",
        "epsilon-insensitiv",
        "epsilon-insensitive",
        "k-d",
        "k-d-Baum",
        "k-means++",
        "n-gram",
        "p-Wert-Schwelle",
        "p-valor",
        "p-value",
        "palavras-chave",
        "segundas-feiras",
        "straight-line",
        "t-Test",
        "t-test",
        "top-k",
        "z-score",
        "最小-最大缩放器",
    )
)

PRODUCT_NAMES = frozenset(
    (
        "CMA-ES",
        "DeBERTa-v3",
        "E5-Mistral-7B-Instruct",
        "EfficientNet-B0",
        "Eigen-CAM",
        "Grad-CAM++",
        "ISO-8859-1",
        "Latin-1",
        "LeNet-5",
        "M2M-100",
        "NSGA-II",
        "PixArt-Sigma",
        "Qwen3-Embedding-0.6B",
        "ResNet-18",
        "ResNet-50",
        "T5-Small",
        "UTF-8",
        "Windows-1252",
        "XLM-RoBERTa",
        "Z-Image",
        "all-MiniLM-L6-v2",
        "all-mpnet-base-v2",
        "bert-base-uncased",
        "bert-large-uncased",
        "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1",
        "cross-encoder/ms-marco-MiniLM-L-12-v2",
        "cross-encoder/ms-marco-MiniLM-L-4-v2",
        "cross-encoder/ms-marco-MiniLM-L-6-v2",
        "cross-encoder/ms-marco-TinyBERT-L-2-v2",
        "cross-encoder/ms-marco-electra-base",
        "cross-encoder/nli-MiniLM2-L6-H768",
        "cross-encoder/nli-deberta-v3-base",
        "cross-encoder/nli-deberta-v3-xsmall",
        "cross-encoder/nli-distilroberta-base",
        "cross-encoder/nli-roberta-base",
        "cross-encoder/quora-distilroberta-base",
        "cross-encoder/quora-roberta-base",
        "cross-encoder/stsb-TinyBERT-L-4",
        "cross-encoder/stsb-distilroberta-base",
        "cross-encoder/stsb-roberta-base",
        "cross-encoder/stsb-roberta-large",
        "dccuchile/bert-base-spanish-wwm-uncased",
        "distilbert-base-uncased",
        "distilroberta-base",
        "harrier-oss-v1-0.6b",
        "harrier-oss-v1-270m",
        "instructor-large",
        "intfloat/e5-mistral-7b-instruct",
        "multi-qa-MiniLM-L6-cos-v1",
        "multi-qa-mpnet-base-cos-v1",
        "multilingual-e5-base",
        "multilingual-e5-large",
        "multilingual-e5-small",
        "paraphrase-multilingual-MiniLM-L12-v2",
        "paraphrase-multilingual-mpnet-base-v2",
        "python-docx",
        "roberta-base",
        "roberta-large",
        "sentence-transformers/all-MiniLM-L6-v2",
        "sentence-transformers/all-mpnet-base-v2",
        "t-SNE",
        "unsloth/Phi-4-mini-instruct-GGUF",
    )
)

CLEANED = {
    "en": (
        "FAISS-DBSCAN",
        "Log-Loss",
        "Multi-Layer",
        "Multi-layer",
        "Non-parametric",
        "Post-hoc",
        "Pre-trained",
        "Pseudo-random",
        "Re-download",
        "Re-ranks",
        "Re-run",
        "Re-scores",
        "arbitrary-variance",
        "as-is",
        "different-class",
        "equally-spaced",
        "evenly-spaced",
        "fully-connected",
        "max-pooling",
        "mis-assignment",
        "most-cited",
        "multi-column",
        "non-convolutional",
        "non-empty",
        "non-finite",
        "non-linear",
        "non-numeric",
        "non-parametric",
        "non-zero",
        "offset-capable",
        "post-hoc",
        "pre-trained",
        "pre-training",
        "pseudo-random",
        "re-download",
        "re-indexed",
        "re-ranked",
        "re-ranker",
        "re-ranking",
        "re-ranks",
        "re-run",
        "re-weighted",
        "re-weighting",
        "same-class",
        "size-encoding",
        "sub-queries",
        "sub-query",
        "unit-variance",
    ),
    "es": (
        "K-Vecinos",
        "Sobre-muestreo",
        "alfa-cuantil",
        "k-Vecinos",
        "k-d",
        "neg-entropía",
        "post-hoc",
        "pre-entrenado",
        "re-ponderación",
        "tubo-epsilon",
    ),
    "pt": (
        "Qui-2",
        "Sub-amostrador",
        "Super-amostragem",
        "neg-entropia",
        "não-paramétrica",
        "não-paramétrico",
        "post-hoc",
        "re-ponderação",
        "tubo-epsilon",
    ),
    "de": (
        "Abfrage-Transformation",
        "Basis-Klassifikator",
        "Basis-Schätzer",
        "Basis-Schätzers",
        "Blatt-Antwort",
        "Cluster-Merkmals-Heatmap",
        "Cluster-Merkmalsverteilung",
        "Cluster-Stabilität",
        "Clustering-Analyse",
        "Datei-Kopfzeilen",
        "Datensatz-Kennung",
        "Datensatz-Lader",
        "Dimensionsreduktions-technik",
        "Dokument-Extraktor",
        "Drift-Prognose",
        "Echtzeit-Anwendungen",
        "Farbgruppen-Spalte",
        "Fehlender-Wert-Indikator",
        "Gauß-Mischmodell",
        "Histogramm-basiertes",
        "Hyperparameter-Optimierung",
        "Hyperparameter-Raums",
        "Init-Methode",
        "K-Beste",
        "Makro-Durchschnitt",
        "Mittelwert-Prognose",
        "Mustergruppen-Spalte",
        "Neg-Entropie",
        "Nicht-parametrische",
        "Nicht-parametrisches",
        "Okklusions-Salienz",
        "Permutations-Merkmalswichtigkeit",
        "Perzentil-Auswahl",
        "Pseudo-Zufallszahlengenerators",
        "Punktgröße-Spalte",
        "Regressions-Schätzer",
        "Residuen-Autokorrelation",
        "Residuen-Histogramm",
        "Silhouette-Diagramm",
        "Spalten-Arithmetik",
        "Spalten-Entferner",
        "Spalten-Verkettung",
        "Standard-Abfrage-Erweiterungs-Prompt",
        "Standard-Abfrage-Umschreibungs-Prompt",
        "Standard-Abfrage-Zerlegungs-Prompt",
        "Standard-Prompt",
        "Standard-Verzögerungen",
        "Stützvektor-Klassifikator",
        "Stützvektor-Regression",
        "Support-Vektor-Maschine",
        "Symbolgruppen-Spalte",
        "Text-Spalten",
        "Token-basiertes",
        "Varianz-Schwellenwert",
        "Zeichen-Chunking-Modell",
        "Zielgrößen-Kodierer",
        "Zufalls-Seed",
        "falsch-negative",
        "falsch-positive",
        "k-nächsten",
        "nicht-lineare",
        "nicht-nativer",
        "nicht-null",
        "Übersetzungs-Transformer",
    ),
    "zh": (
        "罗曼语-英语翻译",
        "英语-罗曼语翻译",
    ),
}

DEGENERATE_SCORES = [
    {},
    {"a": [0.9] * 5},
    {"a": [0.8, 0.9]},
    {"a": [0.8], "b": [0.9]},
    {"a": [0.1, 0.2, 0.3], "b": [0.1, 0.2]},
    {"a": [0.9] * 5, "b": [0.9] * 5},
    {"a": [0.9] * 5, "b": [0.9] * 5, "c": [0.9] * 5},
]


def _texts(value: Any) -> Iterator[Tuple[str, str]]:
    if isinstance(value, MultilingualString):
        for lang in LANGUAGES:
            text = getattr(value, lang, None)
            if isinstance(text, str):
                yield lang, text
    elif isinstance(value, str):
        yield "en", value


def _schema_texts(node: Any) -> Iterator[Tuple[str, Any]]:
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "title":
                yield "label", value
            elif key == "description":
                yield "description", value
            elif key == "enumNames" and isinstance(value, list):
                for item in value:
                    yield "label", item
            else:
                yield from _schema_texts(value)
    elif isinstance(node, list):
        for item in node:
            yield from _schema_texts(item)


def _metadata_texts(node: Any, key: str = "") -> Iterator[Tuple[str, Any]]:
    if isinstance(node, MultilingualString):
        if key in ("description", "short_description", "recommended_for"):
            yield "description", node
        else:
            yield "label", node
    elif isinstance(node, dict):
        for name, value in node.items():
            yield from _metadata_texts(value, str(name))
    elif isinstance(node, (list, tuple)):
        for item in node:
            yield from _metadata_texts(item, key)


def _visible_texts() -> Dict[str, List[Tuple[str, str, str]]]:
    texts: Dict[str, List[Tuple[str, str, str]]] = {}
    for component in get_initial_components():
        if not component.__module__.startswith("DashAI."):
            continue
        found: List[Tuple[str, Any]] = [
            ("label", getattr(component, "DISPLAY_NAME", None)),
            ("description", getattr(component, "DESCRIPTION", None)),
            ("description", getattr(component, "SHORT_DESCRIPTION", None)),
        ]
        if callable(getattr(component, "get_schema", None)):
            found.extend(_schema_texts(component.get_schema()))
        if callable(getattr(component, "get_metadata", None)):
            found.extend(_metadata_texts(component.get_metadata()))
        texts[component.__name__] = [
            (kind, lang, text) for kind, value in found for lang, text in _texts(value)
        ]
    texts["SHARED_ENUM_LABELS"] = [
        ("label", lang, text)
        for labels in SHARED_ENUM_LABELS.values()
        for label in labels.values()
        for lang, text in _texts(label)
    ]
    return texts


VISIBLE_TEXTS = _visible_texts()
OWNERS = sorted(VISIBLE_TEXTS)


def _cleaned_pattern(term: str) -> re.Pattern:
    if CJK.search(term):
        return re.compile(re.escape(term))
    return re.compile(r"(?<![\w\-])" + re.escape(term) + r"(?![\w\-])")


CLEANED_PATTERNS = {
    lang: [(term, _cleaned_pattern(term)) for term in terms]
    for lang, terms in CLEANED.items()
}


def test_there_is_visible_text_to_check():
    assert len(OWNERS) > 400, len(OWNERS)
    assert sum(len(texts) for texts in VISIBLE_TEXTS.values()) > 10000


@pytest.mark.parametrize("owner", OWNERS)
def test_no_visible_text_uses_dashes_or_middle_dots_as_punctuation(owner: str):
    offending = [
        (lang, text)
        for _, lang, text in VISIBLE_TEXTS[owner]
        if DASH_PUNCTUATION.search(text)
    ]
    assert not offending, f"{owner} shows an em or en dash or a middle dot: {offending}"


@pytest.mark.parametrize("owner", OWNERS)
def test_no_visible_text_writes_a_numeric_range_with_a_hyphen(owner: str):
    offending = []
    for _, lang, text in VISIBLE_TEXTS[owner]:
        stripped = text
        for code in CODES:
            stripped = stripped.replace(code, "")
        offending.extend((lang, match) for match in NUMERIC_RANGE.findall(stripped))
    assert not offending, f"{owner} writes a range with a hyphen: {offending}"


@pytest.mark.parametrize("owner", OWNERS)
def test_every_hyphenated_label_word_is_a_standard_term_or_a_product_name(
    owner: str,
):
    unknown = set()
    for kind, lang, text in VISIBLE_TEXTS[owner]:
        if kind != "label":
            continue
        for match in HYPHENATED.finditer(text):
            word = match.group(0).rstrip(".-")
            if word not in STANDARD_TERMS and word not in PRODUCT_NAMES:
                unknown.add((lang, word))
    assert not unknown, (
        f"{owner} labels use hyphenated words that are not standard terms: "
        f"{sorted(unknown)}"
    )


@pytest.mark.parametrize("owner", OWNERS)
def test_cleaned_spellings_do_not_come_back(owner: str):
    offending = set()
    for _, lang, text in VISIBLE_TEXTS[owner]:
        for term, pattern in CLEANED_PATTERNS.get(lang, []):
            if pattern.search(text):
                offending.add((lang, term))
    assert not offending, f"{owner} shows cleaned spellings: {sorted(offending)}"


@pytest.mark.parametrize(
    ("owner", "expected"),
    [
        ("CrossValidationEvaluationStrategy", "Cross-Validation"),
        ("KFoldSplitter", "K-Fold"),
        ("LeaveOneOutSplitter", "Leave-One-Out"),
        ("ShapiroTest", "Shapiro-Wilk Test"),
        ("PairedTTest", "Paired t-test"),
        ("KMeansClustering", "K-Means"),
        ("TFIDFConverter", "TF-IDF"),
        ("GradCam", "Grad-CAM"),
        ("RAGWorkflow", "Retrieval-Augmented Generation"),
    ],
)
def test_standard_terms_keep_their_hyphen(owner: str, expected: str):
    display_names = {
        component.__name__: getattr(component, "DISPLAY_NAME", None)
        for component in get_initial_components()
    }
    assert display_names[owner].en == expected


STATISTICAL_TESTS = [
    component
    for component in get_initial_components()
    if component.__module__.startswith("DashAI.")
    and isinstance(component, type)
    and issubclass(component, BaseStatisticalTest)
]


@pytest.mark.parametrize(
    "component", STATISTICAL_TESTS, ids=[c.__name__ for c in STATISTICAL_TESTS]
)
def test_no_statistical_test_error_uses_dashes_as_punctuation(component: Any):
    messages = []
    for scores in DEGENERATE_SCORES:
        try:
            component().run(scores)
        except ValueError as error:
            messages.append(str(error))
        except Exception:
            continue
    assert messages, f"{component.__name__} accepted every degenerate score set."
    offending = [message for message in messages if DASH_PUNCTUATION.search(message)]
    assert not offending, f"{component.__name__} reports {offending}."


def test_the_shapiro_wilk_errors_keep_the_hyphen():
    shapiro = next(c for c in STATISTICAL_TESTS if c.__name__ == "ShapiroTest")
    with pytest.raises(ValueError, match="^Shapiro-Wilk Test requires exactly one"):
        shapiro().run({})
