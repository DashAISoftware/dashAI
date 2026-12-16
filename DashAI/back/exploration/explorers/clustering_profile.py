import json
from typing import TYPE_CHECKING, Any, Dict, List

from DashAI.back.core.artifacts import TableArtifact, TablePayload, TextArtifact
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer, Notebook
from DashAI.back.exploration.base_explorer import BaseExplorerSchema
from DashAI.back.exploration.clustering_explorer import ClusteringExplorer
from DashAI.back.exploration.clustering_labels import (
    CLUSTER_LABELS,
    cluster_profiles,
    labelled_rows,
)
from DashAI.back.types.value_types import Float, Integer

if TYPE_CHECKING:
    from pathlib import Path

    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset

COLUMNS = ["Cluster", "Size", "Share (%)", "Distinctive features"]


class ClusteringProfileSchema(BaseExplorerSchema):
    """Schema for ClusteringProfileExplorer, which needs no parameters."""


class ClusteringProfileExplorer(ClusteringExplorer):
    """Table of the clusters: size, share and most distinctive features.

    One row per cluster, from the selected numeric features and the cluster
    labels column, and one for the noise (label ``-1``) if there is any. A
    feature is distinctive for a cluster when the cluster's mean lies far
    from the global mean, in global standard deviations.
    """

    DISPLAY_NAME = MultilingualString(
        en="Clustering Profile",
        es="Perfil de Agrupamiento",
        pt="Perfil de Agrupamento",
        de="Clustering-Profil",
        zh="聚类概况",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Table of the clusters: the size and share of each one, and its most "
            "distinctive features, ranked by distance from the global mean in "
            "standard deviations."
        ),
        es=(
            "Tabla de los clústeres: el tamaño y la proporción de cada uno, y sus "
            "características más distintivas, ordenadas por distancia a la media "
            "global en desviaciones estándar."
        ),
        pt=(
            "Tabela dos clusters: o tamanho e a proporção de cada um, e suas "
            "características mais distintivas, ordenadas por distância à média "
            "global em desvios padrão."
        ),
        de=(
            "Tabelle der Cluster: Größe und Anteil jedes Clusters und seine "
            "markantesten Merkmale, geordnet nach Abstand vom globalen Mittelwert "
            "in Standardabweichungen."
        ),
        zh=(
            "聚类表：每个聚类的大小和占比，以及按与全局均值的距离（以标准差计）"
            "排序的最具代表性的特征。"
        ),
    )
    SHORT_DESCRIPTION = MultilingualString(
        en="Cluster sizes and their most distinctive features.",
        es="Tamaños de clúster y sus características más distintivas.",
        pt="Tamanhos de cluster e suas características mais distintivas.",
        de="Clustergrößen und ihre markantesten Merkmale.",
        zh="聚类大小及其最具代表性的特征。",
    )
    IMAGE_PREVIEW = "clustering_profile.png"

    SCHEMA = ClusteringProfileSchema
    TARGET_COLUMN = CLUSTER_LABELS
    metadata: Dict[str, Any] = {
        "allowed_types": [Float, Integer],
        "allowed_dtypes": [],
        "input_cardinality": {"min": 1},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize ClusteringProfileExplorer.

        Parameters
        ----------
        **kwargs
            No schema parameters are defined for this explorer.
        """
        super().__init__(**kwargs)

    def launch_exploration(
        self, dataset: "DashAIDataset", explorer_info: Explorer
    ) -> Dict[str, Any]:
        """Build the table of the clusters.

        Parameters
        ----------
        dataset : DashAIDataset
            Dataset with the selected feature columns and the cluster label
            column (added by ``prepare_dataset``).
        explorer_info : Explorer
            Explorer record with the column descriptors.

        Returns
        -------
        Dict[str, Any]
            The table as a ``TablePayload`` dump: ``columns`` and ``rows``.
        """
        frame = labelled_rows(dataset.to_pandas(), self.declared_column)
        features = [c["columnName"] for c in explorer_info.columns]
        total = len(frame)

        rows: List[List[Any]] = []
        for profile in cluster_profiles(frame, features, self.declared_column):
            distinctive = "; ".join(
                f"{feature} {'above' if mean > global_mean else 'below'} average "
                f"(z = {z_score:.2f})"
                for feature, mean, global_mean, z_score in profile["distinctive"]
            )
            rows.append(
                [
                    profile["name"],
                    profile["size"],
                    round(100 * profile["size"] / total, 1) if total else 0.0,
                    distinctive,
                ]
            )
        return TablePayload(columns=COLUMNS, rows=rows).model_dump()

    def save_notebook(
        self,
        __notebook_info__: Notebook,
        explorer_info: Explorer,
        save_path: "Path",
        result: Any,
    ) -> str:
        """Save the profile result to a JSON file on disk.

        Parameters
        ----------
        __notebook_info__ : Notebook
            The notebook database record (unused).
        explorer_info : Explorer
            The explorer record used for filename generation.
        save_path : Path
            Directory where the file will be saved.
        result : Any
            The dict returned by ``launch_exploration``.

        Returns
        -------
        str
            The path of the saved JSON file as a POSIX string.
        """
        import os
        from pathlib import Path as _Path

        filename = f"{explorer_info.id}.json"
        path = _Path(os.path.join(save_path, filename))

        with open(path, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, default=str)
        return path.as_posix()

    def get_results(self, exploration_path: str, options: Dict[str, Any]) -> List[Any]:
        """Load the saved table.

        Parameters
        ----------
        exploration_path : str
            Path to the JSON file saved by ``save_notebook``.
        options : Dict[str, Any]
            Rendering options from the frontend (unused).

        Returns
        -------
        List[Any]
            One ``TableArtifact``. A profile saved before the table, which
            held the converter report, gives a ``TextArtifact`` saying to
            create the exploration again.
        """
        with open(exploration_path, "r", encoding="utf-8") as f:
            result = json.load(f)
        if "rows" not in result:
            return [
                TextArtifact(
                    payload=(
                        "This profile was saved before clustering profiles "
                        "became a table. Create the exploration again to see it."
                    )
                )
            ]
        return [TableArtifact(payload=TablePayload(**result))]
