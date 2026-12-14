from typing import TYPE_CHECKING, Any, Dict, Sequence

import numpy as np

from DashAI.back.core.utils import MultilingualString
from DashAI.back.tasks.unsupervised_task import UnsupervisedTask
from DashAI.back.types.value_types import Float, Integer

if TYPE_CHECKING:
    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset


def unique_column_name(existing_names: Sequence[str], base_name: str) -> str:
    """Return ``base_name``, or the first free ``{base_name}_{n}`` variant.

    Parameters
    ----------
    existing_names : sequence of str
        Column names already taken.
    base_name : str
        The name wanted.

    Returns
    -------
    str
        ``base_name`` if unused, otherwise ``base_name_1``, ``base_name_2``...
    """
    if base_name not in existing_names:
        return base_name
    counter = 1
    while f"{base_name}_{counter}" in existing_names:
        counter += 1
    return f"{base_name}_{counter}"


class ClusteringTask(UnsupervisedTask):
    """Task for grouping samples into clusters without target labels.

    Clustering tasks discover groups directly from numeric input features.
    Unlike supervised tasks, they do not require output columns and are
    evaluated with internal clustering metrics computed from the feature matrix
    and the cluster labels produced by the model.
    """

    DESCRIPTION: str = MultilingualString(
        en="Group similar samples from numeric features without target labels.",
        es="Agrupa muestras similares desde variables numericas sin etiquetas.",
        pt="Agrupa amostras semelhantes a partir de variáveis numéricas sem rótulos.",
        de="Gruppiert ähnliche Stichproben anhand numerischer Merkmale ohne "
        "Zielbezeichnungen.",
        zh="根据数值特征对相似样本进行分组，无需目标标签。",
    )
    DISPLAY_NAME: str = MultilingualString(
        en="Clustering", es="Agrupamiento", pt="Agrupamento", de="Clustering", zh="聚类"
    )

    metadata: dict = {
        "inputs_types": [Float, Integer],
        "outputs_types": [],
        "inputs_cardinality": "n",
        "outputs_cardinality": 0,
    }

    #: The column a prediction writes the cluster of each row to.
    PREDICTION_COLUMN: str = "cluster"

    @classmethod
    def prediction_column(
        cls, input_columns: Sequence[str], output_columns: Sequence[str]
    ) -> str:
        """``cluster``, or ``cluster_1``, ``cluster_2``... if a feature has it.

        The task has no target to name the prediction after, so it declares
        the name. It stays clear of the columns the prediction reads, as the
        ``Clustering`` converter does with the column it adds: the saved rows
        keep every feature next to the cluster they were assigned.

        Parameters
        ----------
        input_columns : sequence of str
            The dataset columns the prediction reads.
        output_columns : sequence of str
            Unused: a clustering session has none.

        Returns
        -------
        str
            The name of the predicted column.
        """
        return unique_column_name(list(input_columns), cls.PREDICTION_COLUMN)

    @classmethod
    def prediction_column_type(cls) -> Dict[str, str]:
        """A cluster is an integer label (``-1`` for noise), saved as int64.

        Returns
        -------
        dict
            An int64 ``Integer``.
        """
        return {"type": "Integer", "dtype": "int64"}

    @classmethod
    def can_predict_with(cls, model_class: type) -> bool:
        """Only a model that assigns rows it was not fitted on can predict.

        K-Means and Gaussian Mixture implement ``AssignsNewRows``: a new row
        goes to the closest centre or most likely component. Density and
        hierarchical models (DBSCAN, Agglomerative...) do not, and are never
        given an approximate assignment.

        Parameters
        ----------
        model_class : type
            The class of the run's model.

        Returns
        -------
        bool
            True when the class implements ``AssignsNewRows``.
        """
        from DashAI.back.models.clustering_model import AssignsNewRows

        return issubclass(model_class, AssignsNewRows)

    @classmethod
    def cannot_predict_with_detail(cls, model_name: str) -> str:
        """A clustering model without ``AssignsNewRows`` only labels its fit."""
        return (
            f"{model_name} only labels the rows it was fitted on, so it cannot "
            "predict new ones."
        )

    def model_output(self, model: Any, x: "DashAIDataset") -> Any:
        """Assign each row to one of the clusters the model found.

        Only a model with the ``AssignsNewRows`` capability can
        (``can_predict_with``); the API refuses a run of any other before it
        gets here, and this says so rather than failing on a missing
        attribute.

        Raises
        ------
        TypeError
            If the model cannot assign rows it was not fitted on.
        """
        from DashAI.back.models.clustering_model import AssignsNewRows

        if not isinstance(model, AssignsNewRows):
            raise TypeError(
                f"{type(model).__name__} cannot assign rows it was not fitted "
                "on to its clusters."
            )
        return model.assign_clusters(x)

    def process_predictions(
        self, dataset: "DashAIDataset", predictions: Any, output_column: Any
    ) -> np.ndarray:
        """Return the cluster labels as integers.

        Parameters
        ----------
        dataset : DashAIDataset
            Unused: a cluster label decodes against no training column.
        predictions : array-like
            The labels the model assigned.
        output_column : str or None
            Unused: a clustering session has no output column.

        Returns
        -------
        numpy.ndarray
            One int64 label per row.
        """
        return np.asarray(predictions).astype(np.int64)
