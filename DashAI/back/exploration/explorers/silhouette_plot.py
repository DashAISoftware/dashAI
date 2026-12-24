from typing import TYPE_CHECKING, Any, Dict, List

from DashAI.back.core.artifacts import PlotlyArtifact
from DashAI.back.core.chart_theme import NEGATIVE
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer, Notebook
from DashAI.back.exploration.clustering_explorer import ClusteringExplorer
from DashAI.back.exploration.clustering_labels import (
    NOISE_COLOR,
    NOISE_LABEL,
    ClusterLabelsSchema,
    cluster_color,
    label_names,
    labelled_rows,
    ordered_names,
)
from DashAI.back.types.value_types import Float, Integer

if TYPE_CHECKING:
    from pathlib import Path

    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset


class SilhouettePlotSchema(ClusterLabelsSchema):
    """Schema for SilhouettePlotExplorer.

    Select the same numeric feature columns that were passed to the clustering
    algorithm. No additional parameters are required.
    """


class SilhouettePlotExplorer(ClusteringExplorer):
    """Per-sample silhouette diagram coloured by cluster.

    Recomputes the silhouette coefficient for every sample using
    ``sklearn.metrics.silhouette_samples`` and renders a horizontal silhouette
    plot: each cluster occupies a vertical band, bars extend right (positive)
    or left (negative) according to each sample's score, and a vertical dashed
    line marks the dataset mean silhouette score.

    The plot reveals poorly separated clusters (many samples with low or
    negative silhouette), uneven cluster sizes, and samples that may be
    mis-assigned.

    Noise points produced by density-based algorithms (label ``-1``) are shown
    as a separate "Noise" band but are excluded from the mean score.

    Requires at least two valid (non-noise) clusters. Select the same numeric
    feature columns that were used to fit the clustering algorithm.
    """

    DISPLAY_NAME = MultilingualString(
        en="Silhouette Plot",
        es="Gráfico de Silueta",
        pt="Gráfico de Silhueta",
        de="Silhouettendiagramm",
        zh="轮廓图",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Shows per-sample silhouette coefficients grouped by cluster. "
            "Each bar represents one sample; bars to the right indicate good "
            "cluster assignment, bars to the left indicate possible misassignment."
            " The dashed line marks the dataset mean silhouette score."
        ),
        es=(
            "Muestra los coeficientes de silueta por muestra agrupados por clúster."
            " Cada barra representa una muestra; barras a la derecha indican buena "
            "asignación al clúster, barras a la izquierda indican posible mala "
            "asignación. La línea punteada marca la media del conjunto de datos."
        ),
        pt=(
            "Mostra os coeficientes de silhueta por amostra agrupados por cluster. "
            "Barras à direita indicam boa atribuição ao cluster; à esquerda, "
            "possível atribuição incorreta. A linha tracejada marca a média do "
            "conjunto de dados."
        ),
        de=(
            "Zeigt Pro-Sample-Silhouette-Koeffizienten nach Cluster gruppiert. "
            "Balken nach rechts zeigen gute Clusterzuordnung an; Balken nach links "
            "mögliche Fehlzuordnung. Die gestrichelte Linie markiert den "
            "Datensatzmittelwert."
        ),
        zh=(
            "按聚类分组展示每个样本的轮廓系数。每根柱条代表一个样本；柱条向右表示"
            "聚类分配良好，向左表示可能分配错误。虚线标记数据集的平均轮廓系数。"
        ),
    )
    SHORT_DESCRIPTION = MultilingualString(
        en="Per-sample silhouette coefficients grouped by cluster.",
        es="Coeficientes de silueta por muestra agrupados por clúster.",
        pt="Coeficientes de silhueta por amostra agrupados por cluster.",
        de="Pro-Sample-Silhouette-Koeffizienten nach Cluster.",
        zh="按聚类分组的每个样本的轮廓系数。",
    )
    IMAGE_PREVIEW = "silhouette_plot.png"
    SCHEMA = SilhouettePlotSchema
    metadata: Dict[str, Any] = {
        "allowed_types": [Float, Integer],
        "allowed_dtypes": [],
        "input_cardinality": {"min": 1},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the explorer.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments. Recognized keys:
            cluster_column (str): the column with the cluster of each row.
        """
        self.cluster_column: str = kwargs.get("cluster_column")
        super().__init__(**kwargs)

    def launch_exploration(
        self, dataset: "DashAIDataset", explorer_info: Explorer
    ) -> Any:
        """Compute per-sample silhouette scores and render a horizontal silhouette plot.

        Recomputes silhouette coefficients from scratch using
        ``sklearn.metrics.silhouette_samples``. Each cluster occupies a
        vertical band; samples within a cluster are sorted by their score so
        the filled area reflects the score distribution. Clusters are separated
        by a small gap for readability. Noise points (label ``-1``) are shown
        as a separate band but excluded from the global mean score.

        Parameters
        ----------
        dataset : DashAIDataset
            Dataset with the selected feature columns and the cluster label
            column (added by ``prepare_dataset``). The feature columns
            should be the ones the clustering was fitted on.
        explorer_info : Explorer
            Explorer record with column descriptors and optional custom title.

        Returns
        -------
        plotly.graph_objects.Figure
            A horizontal silhouette diagram.

        Raises
        ------
        ValueError
            If fewer than two valid (non-noise) clusters are present in the
            data after excluding noise points, or if there are as many groups,
            noise included, as rows.
        """
        import numpy as np
        import plotly.graph_objects as go
        from sklearn.metrics import silhouette_samples

        data = labelled_rows(dataset.to_pandas(), self.cluster_column)
        feature_cols = [c["columnName"] for c in explorer_info.columns]

        X = data[feature_cols].dropna()
        names = label_names(data.loc[X.index, self.cluster_column])
        clusters = [c for c in ordered_names(names) if c != NOISE_LABEL]

        if len(clusters) < 2:
            raise ValueError(
                f"Silhouette plot requires at least 2 valid clusters. "
                f"Found {len(clusters)} valid cluster(s) after excluding noise."
            )

        # sklearn takes from 2 to one less than the rows, noise counted as a
        # group: a column with a label per row, such as an identifier, has
        # no silhouette.
        n_groups = names.nunique()
        if n_groups >= len(X):
            raise ValueError(
                f"Silhouette plot needs fewer groups than rows, and the column "
                f"'{self.cluster_column}' puts the {len(X)} rows in {n_groups} "
                "groups. Choose a column with the cluster of each row, such as "
                "the one the Clustering converter adds."
            )

        sample_scores = silhouette_samples(X, names.to_numpy())
        valid_mask = (names != NOISE_LABEL).to_numpy()
        mean_score = float(np.mean(sample_scores[valid_mask]))

        fig = go.Figure()
        y_offset = 0
        cluster_tick_vals: List[float] = []
        cluster_tick_text: List[str] = []

        bands = [(c, f"Cluster {c}", cluster_color(i)) for i, c in enumerate(clusters)]
        if not valid_mask.all():
            bands.append((NOISE_LABEL, NOISE_LABEL, NOISE_COLOR))

        for cluster_label, band_name, color in bands:
            mask = (names == cluster_label).to_numpy()
            cluster_scores = np.sort(sample_scores[mask])
            size = len(cluster_scores)
            y_vals = np.arange(y_offset, y_offset + size, dtype=float)

            fig.add_trace(
                go.Scatter(
                    x=np.concatenate([[0.0], cluster_scores, [0.0]]),
                    y=np.concatenate([[y_vals[0]], y_vals, [y_vals[-1]]]),
                    mode="lines",
                    fill="tozerox",
                    fillcolor=color,
                    line={"color": color, "width": 0.5},
                    name=band_name,
                    showlegend=True,
                )
            )
            cluster_tick_vals.append(y_offset + size / 2)
            cluster_tick_text.append(band_name)
            y_offset += size + 15

        fig.add_vline(
            x=mean_score,
            line_dash="dash",
            line_color=NEGATIVE,
            annotation_text=f"Mean = {mean_score:.3f}",
            annotation_position="top right",
        )

        title = explorer_info.name if explorer_info.name else "Silhouette Plot"
        fig.update_layout(
            title=title,
            xaxis_title="Silhouette Coefficient",
            xaxis={"range": [-1.1, 1.1]},
            yaxis={
                "tickvals": cluster_tick_vals,
                "ticktext": cluster_tick_text,
                "showgrid": False,
            },
            height=max(400, y_offset + 60),
        )

        return fig

    def save_notebook(
        self,
        __notebook_info__: Notebook,
        explorer_info: Explorer,
        save_path: "Path",
        result: Any,
    ) -> str:
        """Save the silhouette figure to disk as a JSON file.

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
    ) -> List[PlotlyArtifact]:
        """Load the saved silhouette figure and return it for the frontend.

        Parameters
        ----------
        exploration_path : str
            Path to the JSON file saved by ``save_notebook``.
        options : Dict[str, Any]
            Rendering options from the frontend (unused).

        Returns
        -------
        List[PlotlyArtifact]
            The saved figure, as the one artifact the card renders.
        """
        from plotly.io import read_json

        fig = read_json(exploration_path)
        return [PlotlyArtifact(payload=fig.to_json())]
