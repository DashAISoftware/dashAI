from typing import TYPE_CHECKING, Any, Dict

from DashAI.back.core.schema_fields import bool_field, schema_field
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer, Notebook
from DashAI.back.exploration.base_explorer import BaseExplorerSchema
from DashAI.back.exploration.clustering_explorer import ClusteringExplorer
from DashAI.back.exploration.clustering_labels import CLUSTER_LABELS, cluster_means
from DashAI.back.types.value_types import Float, Integer

if TYPE_CHECKING:
    from pathlib import Path

    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset


class ClusteringHeatmapSchema(BaseExplorerSchema):
    """Schema for ClusteringHeatmapExplorer."""

    normalize: schema_field(
        bool_field(),
        True,
        description=MultilingualString(
            en=(
                "When enabled, cell colours represent z-score standardised values "
                "(how many standard deviations each cluster mean is from the global"
                " mean), making clusters with very different feature scales "
                "directly comparable. Raw mean values are always shown as cell "
                "annotations. When disabled, the colour scale uses raw means."
            ),
            es=(
                "Cuando está activado, los colores representan valores z-score "
                "estandarizados (cuántas desviaciones estándar se aleja la media de"
                " cada clúster de la media global), haciendo que los clústeres con "
                "escalas de características muy distintas sean directamente "
                "comparables. Los valores de media cruda siempre se muestran como "
                "anotaciones. Cuando está desactivado, la escala de colores usa las"
                " medias crudas."
            ),
            pt=(
                "Quando habilitado, as cores das células representam valores "
                "z-score padronizados, tornando clusters com escalas de "
                "características muito diferentes diretamente comparáveis. Os "
                "valores médios brutos sempre são mostrados como anotações. Quando "
                "desabilitado, a escala de cores usa as médias brutas."
            ),
            de=(
                "Wenn aktiviert, stellen die Zellenfarben z-score-standardisierte "
                "Werte dar, wodurch Cluster mit sehr unterschiedlichen "
                "Merkmalsskalen direkt vergleichbar werden. Rohe Mittelwerte werden"
                " immer als Zellenbeschriftung angezeigt. Wenn deaktiviert, "
                "verwendet die Farbskala die rohen Mittelwerte."
            ),
            zh=(
                "启用后，单元格颜色表示z-score标准化值（每个聚类均值与全局均值相差"
                "的标准差数），使特征尺度差异很大的聚类可以直接比较。原始均值始终以"
                "单元格标注形式显示。禁用时，颜色刻度使用原始均值。"
            ),
        ),
        alias=MultilingualString(
            en="Z-score normalisation",
            es="Normalización z-score",
            pt="Normalização z-score",
            de="Z-Score-Normalisierung",
            zh="Z-score标准化",
        ),
    )  # type: ignore


class ClusteringHeatmapExplorer(ClusteringExplorer):
    """Annotated heatmap of mean feature values per cluster.

    Averages the selected numeric features within each cluster, as the
    cluster labels column says, and renders an annotated heatmap where rows
    correspond to clusters and columns to the selected features. Noise
    (label ``-1``) is not a cluster and gets no row.

    Each cell shows the raw mean value of a feature within a cluster as a
    number annotation.  The cell colour can optionally be z-score normalised
    (default), which maps how far each cluster mean is from the global feature
    mean in standard deviations — making features with very different scales
    visually comparable and highlighting which clusters are the most distinctive
    for each feature.

    A diverging red–blue colour scale is used: red cells indicate values well
    above the global mean, blue cells indicate values well below it.

    Select the numeric features to average; the cluster labels come from the
    column set apart from the scope (``CLUSTER_LABELS``).
    """

    DISPLAY_NAME = MultilingualString(
        en="Cluster Feature Heatmap",
        es="Mapa de Calor de Características por Clúster",
        pt="Mapa de Calor de Características por Cluster",
        de="Heatmap der Clustermerkmale",
        zh="聚类特征热力图",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Heatmap where rows are clusters and columns are the selected numeric "
            "features. Each cell shows the mean feature value within "
            "that cluster, with optional z-score normalisation so that distinctive "
            "features stand out regardless of their scale."
        ),
        es=(
            "Mapa de calor donde las filas son clústeres y las columnas son las "
            "características numéricas seleccionadas. Cada celda "
            "muestra la media de la característica dentro de ese clúster, con "
            "normalización z-score opcional para que las características "
            "distintivas destaquen independientemente de su escala."
        ),
        pt=(
            "Mapa de calor onde as linhas são clusters e as colunas são as "
            "características numéricas selecionadas. Cada célula "
            "mostra a média da característica dentro daquele cluster, com "
            "normalização z-score opcional."
        ),
        de=(
            "Heatmap, bei der Zeilen Cluster und Spalten die ausgewählten "
            "numerischen Merkmale darstellen. Jede Zelle zeigt den mittleren "
            "Merkmalswert innerhalb dieses Clusters, mit optionaler "
            "z-Score-Normalisierung, damit markante Merkmale unabhängig von "
            "ihrer Skala hervorstechen."
        ),
        zh=(
            "热力图中行代表聚类，列代表所选的数值特征。每个单元格显示该特征在"
            "该聚类内的均值，可选z-score标准化，使具有代表性的特征不受量纲影响而"
            "更加突出。"
        ),
    )
    SHORT_DESCRIPTION = MultilingualString(
        en="Mean feature values per cluster with optional z-score normalisation.",
        es=(
            "Valores medios de características por clúster con normalización "
            "z-score opcional."
        ),
        pt=(
            "Valores médios de características por cluster com normalização "
            "z-score opcional."
        ),
        de="Mittlere Merkmalswerte pro Cluster mit optionaler z-Score-Normalisierung.",
        zh="每个聚类的平均特征值，可选z-score标准化。",
    )
    IMAGE_PREVIEW = "clustering_heatmap.png"

    SCHEMA = ClusteringHeatmapSchema
    TARGET_COLUMN = CLUSTER_LABELS
    metadata: Dict[str, Any] = {
        "allowed_types": [Float, Integer],
        "allowed_dtypes": [],
        "input_cardinality": {"min": 1},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the ClusteringHeatmapExplorer.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments. Recognized keys:
            normalize (bool, optional): When True, cell colours use z-score
            standardised values; raw means are always shown as annotations.
            Defaults to True.
        """
        self.normalize: bool = kwargs.get("normalize", True)
        super().__init__(**kwargs)

    def launch_exploration(
        self, dataset: "DashAIDataset", explorer_info: Explorer
    ) -> Any:
        """Build an annotated heatmap of mean feature values per cluster.

        Averages each selected feature within each cluster, noise left out,
        and constructs a Plotly heatmap where rows are clusters and columns
        are the selected features. Cell annotations always show raw means;
        cell colours use z-score normalised values when ``self.normalize`` is
        True, making features with very different scales visually comparable.

        Parameters
        ----------
        dataset : DashAIDataset
            Dataset with the selected feature columns and the cluster label
            column (added by ``prepare_dataset``).
        explorer_info : Explorer
            Explorer record with column descriptors and optional custom title.

        Returns
        -------
        plotly.graph_objects.Figure
            An annotated heatmap figure.

        Raises
        ------
        ValueError
            If every row is noise, so there is no cluster to average.
        """
        import numpy as np
        import plotly.express as px

        feature_cols = [c["columnName"] for c in explorer_info.columns]
        means_df = cluster_means(dataset.to_pandas(), feature_cols, self.target_column)

        if means_df.empty:
            raise ValueError(
                "The cluster labels column has no cluster other than noise (-1)."
            )

        if self.normalize:
            col_means = means_df.mean()
            col_stds = means_df.std(ddof=0).replace(0, 1)
            color_df = (means_df - col_means) / col_stds
            color_label = "z-score"
        else:
            color_df = means_df.copy()
            color_label = "Mean"

        fig = px.imshow(
            color_df,
            text_auto=False,
            aspect="auto",
            color_continuous_scale="RdBu_r",
            color_continuous_midpoint=0 if self.normalize else None,
            title="Cluster Feature Heatmap",
            labels={"x": "Feature", "y": "Cluster", "color": color_label},
        )

        # Add raw mean annotations manually
        for r_idx, cluster in enumerate(means_df.index):
            for c_idx, feature in enumerate(means_df.columns):
                val = means_df.loc[cluster, feature]
                if val is not None and not np.isnan(val):
                    fig.add_annotation(
                        x=c_idx,
                        y=r_idx,
                        text=f"{val:.2f}",
                        showarrow=False,
                        font={"size": 11, "color": "black"},
                        xref="x",
                        yref="y",
                    )

        fig.update_xaxes(tickangle=45)

        if explorer_info.name:
            fig.update_layout(title=explorer_info.name)

        return fig

    def save_notebook(
        self,
        __notebook_info__: Notebook,
        explorer_info: Explorer,
        save_path: "Path",
        result: Any,
    ) -> str:
        """Save the heatmap figure to disk as a JSON file.

        Parameters
        ----------
        __notebook_info__ : Notebook
            The notebook database record (unused).
        explorer_info : Explorer
            The explorer record used for filename generation.
        save_path : Path
            Directory where the file will be saved.
        result : Any
            The Plotly figure returned by ``launch_exploration``.

        Returns
        -------
        str
            The path of the saved JSON file as a POSIX string.
        """
        import os
        from pathlib import Path

        filename = f"{explorer_info.id}.json"
        path = Path(os.path.join(save_path, filename))

        result.write_json(path.as_posix())
        return path.as_posix()

    def get_results(
        self, exploration_path: str, options: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Load the saved heatmap and return it for the frontend.

        Parameters
        ----------
        exploration_path : str
            Path to the JSON file saved by ``save_notebook``.
        options : Dict[str, Any]
            Rendering options from the frontend (unused).

        Returns
        -------
        Dict[str, Any]
            Dictionary with keys ``"data"`` (JSON-serialised Plotly figure),
            ``"type"`` (``"plotly_json"``), and ``"config"`` (empty dict).
        """
        from plotly.io import read_json

        result = read_json(exploration_path)
        result = result.to_json()

        return {"data": result, "type": "plotly_json", "config": {}}
