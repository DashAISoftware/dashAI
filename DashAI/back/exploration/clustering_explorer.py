from typing import Final

from DashAI.back.core.utils import MultilingualString
from DashAI.back.exploration.base_explorer import BaseExplorer
from DashAI.back.static.icons import Icon


class ClusteringExplorer(BaseExplorer):
    """Base class for explorers that interpret clustering results.

    Gives the clustering explorers their category, icon and colour. Most of
    them read the cluster of each row from the column the user chooses in
    their ``cluster_column`` parameter (``clustering_labels.ClusterLabelsSchema``);
    the scope holds the features.

    Subclass this and implement `launch_exploration`, `save_notebook`, and
    `get_results` to create a new clustering explorer.
    """

    CATEGORY: Final[str] = MultilingualString(
        en="Clustering Analysis",
        es="Análisis de Agrupamiento",
        pt="Análise de Agrupamento",
        de="Clusteranalyse",
        zh="聚类分析",
    )
    ICON: Final[str] = Icon.ScatterPlot.value
    COLOR: Final[str] = "rgb(72, 149, 239)"
