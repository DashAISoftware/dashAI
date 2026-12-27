"""Cluster labels as the clustering explorers read them.

The clustering explorers take the label of each row from a column the user
chooses in their ``cluster_column`` parameter (``ClusterLabelsSchema``), such
as the one the ``Clustering`` converter adds, or one the dataset already had.
The integer label ``-1`` marks noise, as DBSCAN and HDBSCAN write it: the
explorers show it as its own "Noise" group and leave it out of the
per-cluster summaries. Only the integer is noise: a category written ``"-1"``
or ``"Noise"`` is a cluster like any other.
"""

import numbers
from typing import Any, List

import pandas as pd

from DashAI.back.core.schema_fields import column_field, schema_field
from DashAI.back.core.utils import MultilingualString
from DashAI.back.exploration.base_explorer import BaseExplorerSchema
from DashAI.back.types.categorical import Categorical
from DashAI.back.types.value_types import Integer

NOISE_LABEL = "Noise"
NOISE_COLOR = "#AAAAAA"
CLUSTER_COLORS = [
    "#4472C4",
    "#ED7D31",
    "#A9D18E",
    "#E00000",
    "#7030A0",
    "#00B0F0",
    "#FFC000",
    "#70AD47",
    "#FF7F50",
    "#9DC3E6",
]


class ClusterLabelsSchema(BaseExplorerSchema):
    """Schema of the explorers that read the cluster of each row from a column.

    ``cluster_column`` comes first in their forms: the column with the
    labels, of type Integer or Categorical, and not one of the selected
    columns, which hold the features.
    """

    cluster_column: schema_field(
        column_field(allowed_types=(Integer, Categorical)),
        None,
        description=MultilingualString(
            en=(
                "The column with the cluster of each row, such as the one the "
                "Clustering converter adds. A label of -1 marks noise."
            ),
            es=(
                "La columna con el clúster de cada fila, como la que agrega el "
                "convertidor Clustering. La etiqueta -1 marca ruido."
            ),
            pt=(
                "A coluna com o cluster de cada linha, como a que o conversor de "
                "Clustering adiciona. O rótulo -1 marca ruído."
            ),
            de=(
                "Die Spalte mit dem Cluster jeder Zeile, etwa die, die der "
                "Clustering-Konverter hinzufügt. Das Label -1 kennzeichnet Rauschen."
            ),
            zh="包含每行所属聚类的列，例如聚类转换器添加的列。标签 -1 表示噪声。",
        ),
        alias=MultilingualString(
            en="Cluster labels",
            es="Etiquetas de clúster",
            pt="Rótulos de cluster",
            de="Clusterzuordnung",
            zh="聚类标签",
        ),
    )  # type: ignore


def labelled_rows(frame: pd.DataFrame, labels: str) -> pd.DataFrame:
    """Keep the rows that have a label.

    A row whose label is missing belongs to no cluster, not even the noise,
    so the explorers leave it out. The ``Clustering`` converter labels every
    row; a label column the dataset brings may not.

    Parameters
    ----------
    frame : pd.DataFrame
        The rows, with the label column.
    labels : str
        Name of the label column.

    Returns
    -------
    pd.DataFrame
        The rows whose label is not missing, with their original index.
    """
    return frame[frame[labels].notna()]


def is_noise(value: Any) -> bool:
    """Say whether a label marks noise: the integer ``-1``, and nothing else.

    A float ``-1.0`` counts, because an integer column with a missing value
    reaches pandas as floats. A boolean, or a text such as ``"-1"``, does not.

    Parameters
    ----------
    value : Any
        One label.

    Returns
    -------
    bool
        Whether the label is the integer ``-1``.
    """
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        return False
    return value == -1


def label_names(labels: pd.Series) -> pd.Series:
    """Name each label as the explorers show it.

    An integer column with a missing value reaches pandas as floats; a whole
    number is named as the integer it was (``2.0`` is ``"2"``). Only the
    integer ``-1`` is named ``"Noise"``: a category whose text is ``Noise``
    is quoted, so it is drawn and summarised as the cluster it is.

    Parameters
    ----------
    labels : pd.Series
        The label of each row, as integers or categories, none missing.

    Returns
    -------
    pd.Series
        The labels as strings, with the integer ``-1`` named ``"Noise"``.
    """

    def name(value) -> str:
        if is_noise(value):
            return NOISE_LABEL
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        text = str(value)
        return f'"{text}"' if text == NOISE_LABEL else text

    return labels.map(name)


def ordered_names(names: pd.Series) -> List[str]:
    """Order the distinct label names for drawing.

    Numeric labels go in numeric order, any other label after them in text
    order, and noise last.

    Parameters
    ----------
    names : pd.Series
        Label names from :func:`label_names`.

    Returns
    -------
    List[str]
        Each distinct name once, in drawing order.
    """

    def key(name: str):
        if name == NOISE_LABEL:
            return (2, 0, name)
        try:
            return (0, int(name), name)
        except ValueError:
            return (1, 0, name)

    return sorted(names.unique(), key=key)


def cluster_color(position: int) -> str:
    """Colour of the cluster drawn in the given position.

    Parameters
    ----------
    position : int
        Position of the cluster among the clusters drawn, noise excluded.

    Returns
    -------
    str
        A colour of the palette, which repeats after ten clusters.
    """
    return CLUSTER_COLORS[position % len(CLUSTER_COLORS)]


def cluster_means(
    frame: pd.DataFrame, features: List[str], labels: str
) -> pd.DataFrame:
    """Mean of each feature within each cluster, noise left out.

    Parameters
    ----------
    frame : pd.DataFrame
        The rows, with the feature columns and the label column.
    features : List[str]
        The feature columns to average.
    labels : str
        Name of the label column.

    Returns
    -------
    pd.DataFrame
        One row per cluster, indexed by label name in drawing order, and one
        column per feature.
    """
    frame = labelled_rows(frame, labels)
    names = label_names(frame[labels])
    clusters = names != NOISE_LABEL
    means = frame.loc[clusters, features].groupby(names[clusters]).mean()
    return means.loc[ordered_names(names[clusters])]


def cluster_profiles(
    frame: pd.DataFrame, features: List[str], labels: str, top: int = 3
) -> List[dict]:
    """Size and most distinctive features of each cluster, then of the noise.

    A feature is distinctive for a cluster when the cluster's mean lies far
    from the mean of every row, in standard deviations of every row (the
    absolute z-score). The global mean and deviation include the noise, as
    the ``Clustering`` converter computed them.

    Parameters
    ----------
    frame : pd.DataFrame
        The rows, with the feature columns and the label column.
    features : List[str]
        The feature columns to compare.
    labels : str
        Name of the label column.
    top : int
        How many distinctive features to keep per cluster.

    Returns
    -------
    List[dict]
        One entry per cluster in drawing order, and one for the noise if
        there is any, last. Each has ``name``, ``size`` and ``distinctive``:
        a list of ``(feature, cluster_mean, global_mean, z_score)``, empty for
        the noise.
    """
    frame = labelled_rows(frame, labels)
    names = label_names(frame[labels])
    values = frame[features]
    global_mean = values.mean()
    global_std = values.std().replace(0, 1)

    profiles = []
    for name in ordered_names(names):
        rows = values[names == name]
        distinctive = []
        if name != NOISE_LABEL:
            cluster_mean = rows.mean()
            z_scores = ((cluster_mean - global_mean) / global_std).abs()
            distinctive = [
                (
                    feature,
                    float(cluster_mean[feature]),
                    float(global_mean[feature]),
                    float(z_scores[feature]),
                )
                for feature in z_scores.nlargest(min(top, len(features))).index
                if not pd.isna(cluster_mean[feature])
            ]
        profiles.append(
            {"name": name, "size": int(len(rows)), "distinctive": distinctive}
        )
    return profiles
