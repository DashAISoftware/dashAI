"""Names for union branches and for null that several components share.

``union_type`` needs a title on every branch that is not an enum, and
``none_type`` takes a ``none_label`` saying what null means. Most of those names
belong to one field and are written where it is declared; the ones below mean
the same thing in every component that uses them, so they live here once.
"""

from DashAI.back.core.utils import MultilingualString

__all__ = [
    "ALL_FEATURES",
    "AUTO_NOT_MAJORITY",
    "AUTO_NOT_MINORITY",
    "FRACTION_OF_FEATURES",
    "MIN_FREQUENCY_COUNT",
    "MIN_FREQUENCY_FRACTION",
    "MINORITY_RATIO",
    "NO_MINIMUM",
    "SEED",
]


def _m(en: str, es: str, pt: str, de: str, zh: str) -> MultilingualString:
    return MultilingualString(en=en, es=es, pt=pt, de=de, zh=zh)


#: The integer branch of ``random_state``: a seed that makes runs repeatable.
SEED = _m("Fixed seed", "Semilla fija", "Semente fixa", "Fester Startwert", "固定种子")

#: ``max_features`` given as a share of the columns.
FRACTION_OF_FEATURES = _m(
    "Fraction of the features",
    "Fracción de las características",
    "Fração das características",
    "Anteil der Merkmale",
    "特征比例",
)

#: ``max_features=None``, and feature selectors keeping everything.
ALL_FEATURES = _m(
    "All the features",
    "Todas las características",
    "Todas as características",
    "Alle Merkmale",
    "全部特征",
)

#: ``min_frequency`` of the scikit-learn encoders, as a number of rows.
MIN_FREQUENCY_COUNT = _m(
    "Minimum number of rows",
    "Número mínimo de filas",
    "Número mínimo de linhas",
    "Mindestanzahl an Zeilen",
    "最少行数",
)

#: ``min_frequency`` of the scikit-learn encoders, as a share of the rows.
MIN_FREQUENCY_FRACTION = _m(
    "Minimum fraction of the rows",
    "Fracción mínima de las filas",
    "Fração mínima das linhas",
    "Mindestanteil der Zeilen",
    "最小行比例",
)

#: ``min_frequency=None``: every category counts, however rare.
NO_MINIMUM = _m("No minimum", "Sin mínimo", "Sem mínimo", "Kein Minimum", "无最小值")

#: ``sampling_strategy`` of the imbalanced-learn resamplers, as a number.
MINORITY_RATIO = _m(
    "Ratio of minority to majority",
    "Proporción entre minoritaria y mayoritaria",
    "Proporção entre minoritária e majoritária",
    "Verhältnis Minderheit zu Mehrheit",
    "少数类与多数类之比",
)

#: ``sampling_strategy="auto"`` of an over-sampler: every class gets more rows
#: except the largest.
AUTO_NOT_MAJORITY = _m(
    "Every class except the largest",
    "Todas las clases salvo la más grande",
    "Todas as classes exceto a maior",
    "Alle Klassen außer der größten",
    "除最大类别外的所有类别",
)

#: ``sampling_strategy="auto"`` of an under-sampler: every class loses rows
#: except the smallest.
AUTO_NOT_MINORITY = _m(
    "Every class except the smallest",
    "Todas las clases salvo la más pequeña",
    "Todas as classes exceto a menor",
    "Alle Klassen außer der kleinsten",
    "除最小类别外的所有类别",
)
