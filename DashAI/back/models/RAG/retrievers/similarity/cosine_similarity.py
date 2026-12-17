"""Cosine distance between two vectors."""

from typing import ClassVar

import numpy as np

from DashAI.back.core.schema_fields import BaseSchema
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.retrievers.similarity.base_similarity_metric import (
    BaseSimilarityMetric,
)
from DashAI.back.models.RAG.retrievers.similarity.compatibility import (
    FAISSCompatibleMetric,
    FAISSMetricKind,
    InMemoryVectorDBCompatibleMetric,
)


# Takes no parameters. A docstring here would become the schema description
# the frontend shows, so the class carries none.
class CosineSimilaritySchema(BaseSchema):
    pass


class CosineSimilarity(
    BaseSimilarityMetric, InMemoryVectorDBCompatibleMetric, FAISSCompatibleMetric
):
    """Cosine distance: one minus the cosine of the angle between two vectors.

    The distance compares only the direction of the vectors, so their length
    does not change the ranking.
    """

    SCHEMA = CosineSimilaritySchema
    SKLEARN_METRIC: ClassVar[str] = "cosine"
    FAISS_METRIC: ClassVar[FAISSMetricKind] = FAISSMetricKind.INNER_PRODUCT
    DISPLAY_NAME: MultilingualString = MultilingualString(
        en="Cosine distance",
        es="Distancia del coseno",
        pt="Distância do cosseno",
        de="Kosinus-Distanz",
        zh="余弦距离",
    )
    DESCRIPTION: MultilingualString = MultilingualString(
        en="Cosine distance: compares the direction of the vectors, not their length.",
        es="Distancia del coseno: compara solo la dirección de los vectores.",
        pt="Distância do cosseno: compara a direção dos vetores, não o comprimento.",
        de="Kosinus-Distanz: vergleicht die Richtung der Vektoren, nicht ihre Länge.",
        zh="余弦距离：比较向量的方向并忽略其长度。",
    )

    def faiss_prepare(self, vectors: np.ndarray) -> np.ndarray:
        """Scale every vector to unit length, so the inner product is the cosine.

        A zero vector has no direction and stays zero, which gives it the same
        distance of one that scikit-learn assigns it.

        Parameters
        ----------
        vectors : np.ndarray
            A ``(n, dim)`` matrix.

        Returns
        -------
        np.ndarray
            A new matrix of unit-length rows.
        """
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms[norms == 0.0] = 1.0
        return vectors / norms

    def faiss_to_distance(self, raw: np.ndarray) -> np.ndarray:
        """Turn the inner product of unit vectors into the cosine distance.

        Parameters
        ----------
        raw : np.ndarray
            Inner products the index returned.

        Returns
        -------
        np.ndarray
            ``1 - inner product``.
        """
        return 1.0 - raw
