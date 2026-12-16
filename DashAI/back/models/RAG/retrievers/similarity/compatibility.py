"""Capabilities that tell which vector databases a distance metric works with.

A vector database ranks vectors with a distance metric, but not every database
can compute every metric: FAISS ships a fixed set of native distances, while the
in-memory database delegates to scikit-learn. A metric opts into a database by
inheriting that database's capability, and the database declares the capability
as the parent of its ``similarity_metric`` schema field. The component registry
resolves that parent by walking the class MRO, so the metrics a database offers
are decided by the class hierarchy and never by a list of names: a new metric
that inherits a capability shows up in every database that requires it.

Adding a database that needs its own metric contract means adding one ABC here,
inheriting it in the metrics that satisfy the contract, and naming it as the
parent of that database's ``similarity_metric`` field.
"""

from abc import ABC
from enum import Enum
from typing import ClassVar

import numpy as np


class InMemoryVectorDBCompatibleMetric(ABC):  # noqa: B024
    """Capability: the metric can rank the vectors of an in-memory database.

    The in-memory database computes ``BaseSimilarityMetric.distances`` over the
    whole stored matrix, so any metric that implements it qualifies. The class
    carries no contract of its own and only marks that the metric qualifies.
    """


class FAISSMetricKind(str, Enum):
    """Native FAISS distance a metric is computed with."""

    INNER_PRODUCT = "inner_product"
    L2 = "l2"
    L1 = "l1"


class FAISSCompatibleMetric(ABC):
    """Capability: the metric can be computed by a FAISS index.

    FAISS indexes compute one of a few native distances. A metric maps onto one
    of them through :attr:`FAISS_METRIC`, may transform the vectors before they
    are added to the index or searched (:meth:`faiss_prepare`), and converts the
    raw FAISS output back to the distance its own ``distances`` would return
    (:meth:`faiss_to_distance`), so the ranking and the reported distances agree
    with the in-memory database.

    Attributes
    ----------
    FAISS_METRIC : FAISSMetricKind
        The native FAISS distance this metric is computed with.
    """

    FAISS_METRIC: ClassVar[FAISSMetricKind]

    def faiss_prepare(self, vectors: np.ndarray) -> np.ndarray:
        """Return the vectors as they must be stored in, or searched against, FAISS.

        Parameters
        ----------
        vectors : np.ndarray
            A ``(n, dim)`` matrix.

        Returns
        -------
        np.ndarray
            The matrix to hand to the index. The default returns it unchanged.
        """
        return vectors

    def faiss_to_distance(self, raw: np.ndarray) -> np.ndarray:
        """Convert the raw FAISS output into this metric's distance.

        Parameters
        ----------
        raw : np.ndarray
            Values the index returned for the metric's native distance.

        Returns
        -------
        np.ndarray
            Distances where lower means more relevant. The default returns the
            raw values, for metrics whose native distance already is the
            distance.
        """
        return raw
