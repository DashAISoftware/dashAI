"""Base adapter for scikit-learn clustering models."""

from typing import TYPE_CHECKING, Any

from DashAI.back.models.clustering_model import ClusteringModel
from DashAI.back.models.scikit_learn.library_params import library_param_names

if TYPE_CHECKING:
    from numpy import ndarray

    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset


class SklearnLikeClusterer(ClusteringModel):
    """Shared behaviour for scikit-learn-style clustering algorithms.

    Concrete subclasses also inherit from the actual sklearn estimator, for
    example ``KMeans`` or ``DBSCAN``. This adapter maps DashAI's clustering
    contract to the sklearn API: models are fitted with input features only and
    cluster assignments are exposed through ``get_cluster_labels``.

    Clustering is intentionally restricted to numeric features by
    ``ClusteringTask`` and the clustering converter. This adapter therefore
    assumes it receives a dataset that has already been validated for the
    clustering task.
    """

    def __init__(self, *args, **kwargs) -> None:
        """Initialize the sklearn clustering adapter.

        Parameters
        ----------
        *args : tuple
            Positional arguments forwarded to the sklearn estimator.
        **kwargs : dict
            Keyword arguments forwarded to the sklearn estimator.
        """
        super().__init__(*args, **kwargs)
        self._labels: "ndarray | None" = None
        self._fitted_feature_names: list[str] = []

    @classmethod
    def _get_param_names(cls):
        """The parameter names of the wrapped scikit-learn estimator.

        The wrapper's own ``__init__`` takes ``**kwargs``, which scikit-learn
        cannot read; see ``library_params``.
        """
        return library_param_names(cls)

    def save(self, filename: str) -> None:
        """Serialise the model to disk using joblib.

        Parameters
        ----------
        filename : str
            Destination file path where the model will be written.
        """
        import joblib

        joblib.dump(self, filename)

    @staticmethod
    def load(filename: str) -> Any:
        """Deserialise a model from disk using joblib.

        Parameters
        ----------
        filename : str
            Path to the file previously written by :meth:`save`.

        Returns
        -------
        Any
            The loaded model instance.
        """
        import joblib

        model = joblib.load(filename)
        return model

    def _prepare_features(self, x: "DashAIDataset", is_fit: bool = False):
        """Return the feature matrix used by sklearn clusterers.

        During fitting, the incoming columns are remembered. During label
        assignment for new samples, the same columns are selected in the same
        order.
        """
        x_pandas = x.to_pandas()

        if is_fit:
            self._fitted_feature_names = list(x_pandas.columns)
            return x_pandas

        missing_columns = [
            name for name in self._fitted_feature_names if name not in x_pandas.columns
        ]
        if missing_columns:
            raise ValueError(
                f"Missing fitted feature columns in dataset: {missing_columns}."
            )
        return x_pandas[self._fitted_feature_names]

    def _predict_new_rows(self, x: "DashAIDataset") -> "ndarray":
        """Label rows with the wrapped estimator's ``predict``.

        Shared by the subclasses with the ``AssignsNewRows`` capability, whose
        estimator implements ``predict``. The fitted columns are selected by
        name and in the order of the fit.

        Parameters
        ----------
        x : DashAIDataset
            Rows to label, with the columns the model was fitted on.

        Returns
        -------
        numpy.ndarray
            One cluster label per row.
        """
        import numpy as np

        x_processed = self._prepare_features(x, is_fit=False)
        return np.asarray(self.predict(x_processed), dtype=np.int64)

    def train(self, x_train: "DashAIDataset") -> "SklearnLikeClusterer":
        """Fit the clustering model using input features only.

        Parameters
        ----------
        x_train : DashAIDataset
            Dataset containing the input columns selected for clustering.

        Returns
        -------
        SklearnLikeClusterer
            The fitted clustering adapter.

        Raises
        ------
        ValueError
            If the wrapped sklearn estimator does not expose labels after
            fitting.
        """
        x_processed = self._prepare_features(x_train, is_fit=True)

        if hasattr(self, "fit_predict"):
            self._labels = self.fit_predict(x_processed)
        else:
            self.fit(x_processed)
            self._labels = getattr(self, "labels_", None)

        if self._labels is None:
            raise ValueError(
                f"{self.__class__.__name__} did not produce cluster labels."
            )

        return self

    def get_cluster_labels(self, x: "DashAIDataset | None" = None) -> "ndarray":
        """Return the labels of the fit, or assign new rows when supported.

        Without ``x``, the labels the model found for the rows it was fitted
        on, which every clustering model has. With ``x``, the rows are
        assigned to clusters, which only a model with the ``AssignsNewRows``
        capability (K-Means, Gaussian Mixture) can do. A model without it
        refuses, whatever the rows: it used to hand back the labels of the
        fit to any rows of the same length, which gave rows that only had
        as many as the fit the labels of other rows.

        Parameters
        ----------
        x : DashAIDataset, optional
            Rows to assign to clusters. If omitted, the labels of the fit are
            returned.

        Returns
        -------
        numpy.ndarray
            Cluster label assigned to each sample.

        Raises
        ------
        ValueError
            If the model has not been fitted, or if rows are given to a model
            that cannot assign rows it was not fitted on.
        """
        from DashAI.back.models.clustering_model import AssignsNewRows

        if x is not None:
            if isinstance(self, AssignsNewRows):
                return self.assign_clusters(x)
            raise ValueError(
                f"{self.__class__.__name__} cannot assign labels to unseen "
                "samples: ask for the labels of its fit with no rows."
            )

        if self._labels is None:
            raise ValueError(
                f"{self.__class__.__name__} must be fitted before returning labels."
            )

        return self._labels
