import os
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List

from DashAI.back.core.artifacts import PlotlyArtifact
from DashAI.back.core.chart_theme import SURFACE, TEXT
from DashAI.back.core.schema_fields import enum_field, schema_field
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer, Notebook
from DashAI.back.exploration.clustering_explorer import ClusteringExplorer
from DashAI.back.exploration.clustering_labels import (
    NOISE_COLOR,
    NOISE_LABEL,
    ClusterLabelsSchema,
    cluster_color,
    cluster_means,
    label_names,
    labelled_rows,
    ordered_names,
)
from DashAI.back.types.value_types import Float, Integer

if TYPE_CHECKING:
    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset


class ClusteringScatterSchema(ClusterLabelsSchema):
    """Schema for ClusteringScatterExplorer."""

    reduction_method: schema_field(
        enum_field(
            ["pca", "tsne"],
            labels={
                "pca": MultilingualString(
                    en="PCA (fast, linear)",
                    es="PCA (rápido, lineal)",
                    pt="PCA (rápido, linear)",
                    de="PCA (schnell, linear)",
                    zh="PCA（快速、线性）",
                ),
                "tsne": MultilingualString(
                    en="t-SNE (nonlinear, slower)",
                    es="t-SNE (no lineal, más lento)",
                    pt="t-SNE (não linear, mais lento)",
                    de="t-SNE (nichtlinear, langsamer)",
                    zh="t-SNE（非线性、较慢）",
                ),
            },
        ),
        "pca",
        description=MultilingualString(
            en=(
                "Dimensionality reduction method used to project the selected features "
                "onto two dimensions. “PCA (fast, linear)” is fast and deterministic; "
                "“t-SNE (nonlinear, slower)” can better reveal nonlinear cluster "
                "structure but is slower and stochastic."
            ),
            es=(
                "Método de reducción de dimensionalidad para proyectar las columnas "
                "seleccionadas en dos dimensiones. “PCA (rápido, lineal)” es rápido y "
                "determinista; “t-SNE (no lineal, más lento)” puede revelar mejor la "
                "estructura no lineal pero es más lento."
            ),
            pt=(
                "Método de redução de dimensionalidade para projetar as colunas "
                "selecionadas em duas dimensões. “PCA (rápido, linear)” é rápido e "
                "determinístico; “t-SNE (não linear, mais lento)” pode revelar melhor "
                "a estrutura não linear, mas é mais lento."
            ),
            de=(
                "Dimensionsreduzierungsmethode zur Projektion der ausgewählten "
                "Merkmale auf zwei Dimensionen. “PCA (schnell, linear)” ist schnell "
                "und deterministisch; “t-SNE (nichtlinear, langsamer)” kann "
                "nichtlineare Clusterstrukturen besser aufdecken, ist aber langsamer."
            ),
            zh=(
                "用于将所选特征投影到二维平面的降维方法。“PCA（快速、线性）”速度快且结"
                "果确定；“t-SNE（非线性、较慢）”能更好地揭示非线性聚类结构，但速度较慢"
                "且具有随机性。"
            ),
        ),
        alias=MultilingualString(
            en="Reduction method",
            es="Método de reducción",
            pt="Método de redução",
            de="Reduktionsmethode",
            zh="降维方法",
        ),
    )  # type: ignore


class ClusteringScatterExplorer(ClusteringExplorer):
    """2-D scatter plot of clustering results coloured by cluster label.

    Projects the selected numeric feature columns onto a 2-D plane using either
    PCA or t-SNE, then colours each point by its assigned cluster label.

    With PCA, the mean of each cluster in the selected features is projected
    through the same reducer and rendered as a distinct ``×`` marker; for a
    converged K-Means it is the cluster centre. t-SNE does not support
    out-of-sample transforms, so it draws no means.

    Noise points produced by density-based algorithms (DBSCAN / HDBSCAN,
    label ``-1``) receive the dedicated label ``"Noise"`` and a neutral colour.

    Select at least two numeric columns that were used to fit the clustering
    algorithm.  The cluster labels come from the column the ``cluster_column``
    parameter names, not from the selection.
    """

    DISPLAY_NAME = MultilingualString(
        en="Clustering Scatter Plot",
        es="Gráfico de Dispersión de Agrupamiento",
        pt="Gráfico de Dispersão de Agrupamento",
        de="Clustering-Streudiagramm",
        zh="聚类散点图",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Projects the selected numeric features onto 2D using PCA or t-SNE "
            "and colours each point by its cluster assignment. With PCA, the mean "
            "of each cluster is overlaid. Noise points are highlighted."
        ),
        es=(
            "Proyecta las columnas numéricas seleccionadas en 2D usando PCA o t-SNE"
            " y colorea cada punto según su clúster asignado. Con PCA superpone la "
            "media de cada clúster. Los puntos de ruido se destacan."
        ),
        pt=(
            "Projeta as colunas numéricas selecionadas em 2D usando PCA ou t-SNE e "
            "colore cada ponto pelo cluster atribuído. Com PCA, a média de cada "
            "cluster é sobreposta. Pontos de ruído são destacados."
        ),
        de=(
            "Projiziert die ausgewählten numerischen Merkmale mit PCA oder t-SNE in"
            " 2D und färbt jeden Punkt nach seiner Clusterzuordnung. Mit PCA wird "
            "der Mittelwert jedes Clusters überlagert. Rauschpunkte werden "
            "hervorgehoben."
        ),
        zh=(
            "使用PCA或t-SNE将所选数值特征投影到二维平面，并按聚类分配为每个点着色。"
            "使用PCA时会叠加显示每个聚类的均值。噪声点会被高亮标出。"
        ),
    )
    SHORT_DESCRIPTION = MultilingualString(
        en="2D projection of features coloured by cluster label.",
        es="Proyección 2D de características coloreada por etiqueta de clúster.",
        pt="Projeção 2D de características colorida por rótulo de cluster.",
        de="2D-Projektion der Merkmale, eingefärbt nach Clusterzuordnung.",
        zh="按聚类标签着色的特征二维投影。",
    )
    IMAGE_PREVIEW = "clustering_scatter.png"
    SCHEMA = ClusteringScatterSchema
    metadata: Dict[str, Any] = {
        "allowed_types": [Float, Integer],
        "allowed_dtypes": [],
        "input_cardinality": {"min": 2},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the ClusteringScatterExplorer.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments. Recognized keys:
            reduction_method (str, optional): ``"pca"`` for Principal Component
            Analysis (fast, deterministic, supports centroid projection) or
            ``"tsne"`` for t-SNE (better for non-linear structure, slower,
            stochastic). Defaults to ``"pca"``.
        """
        self.reduction_method: str = kwargs.get("reduction_method", "pca")
        self.cluster_column: str = kwargs.get("cluster_column")
        super().__init__(**kwargs)

    def launch_exploration(
        self, dataset: "DashAIDataset", explorer_info: Explorer
    ) -> Any:
        """Project features to 2D and build a scatter plot coloured by cluster.

        Applies PCA or t-SNE to the selected feature columns, then renders a
        Plotly scatter plot where each point is coloured by its cluster label.
        When ``reduction_method`` is ``"pca"``, the mean of each cluster is
        projected through the same reducer and overlaid as an ``×`` marker.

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
            An interactive 2-D scatter plot figure.

        Raises
        ------
        ValueError
            If fewer than two feature columns are selected.
        """
        import pandas as pd
        import plotly.express as px
        import plotly.graph_objects as go
        from sklearn.decomposition import PCA
        from sklearn.manifold import TSNE

        feature_cols = [c["columnName"] for c in explorer_info.columns]

        if len(feature_cols) < 2:
            raise ValueError(
                "At least 2 feature columns are required for dimensionality reduction."
            )

        data = labelled_rows(dataset.to_pandas(), self.cluster_column)

        X = data[feature_cols].dropna()
        cluster_labels = label_names(data.loc[X.index, self.cluster_column])

        if self.reduction_method == "pca":
            reducer = PCA(n_components=2, random_state=42)
            coords = reducer.fit_transform(X)
            x_label = f"PC1 ({reducer.explained_variance_ratio_[0]:.1%})"
            y_label = f"PC2 ({reducer.explained_variance_ratio_[1]:.1%})"
        else:
            perplexity = min(30.0, max(5.0, len(X) / 5.0))
            reducer = TSNE(n_components=2, random_state=42, perplexity=perplexity)
            coords = reducer.fit_transform(X)
            x_label, y_label = "t-SNE 1", "t-SNE 2"

        plot_df = pd.DataFrame(
            {x_label: coords[:, 0], y_label: coords[:, 1], "Cluster": cluster_labels}
        )

        clusters = [c for c in ordered_names(cluster_labels) if c != NOISE_LABEL]
        colors = {c: cluster_color(i) for i, c in enumerate(clusters)}
        colors[NOISE_LABEL] = NOISE_COLOR

        fig = px.scatter(
            plot_df,
            x=x_label,
            y=y_label,
            color="Cluster",
            title=f"Cluster Scatter ({self.reduction_method.upper()})",
            color_discrete_map=colors,
        )

        # Overlay the cluster means only when PCA is used (t-SNE has no
        # transform). Noise is not a cluster and has no mean.
        means = (
            cluster_means(data.loc[X.index], feature_cols, self.cluster_column)
            if self.reduction_method == "pca"
            else None
        )
        # With every row noise there is no cluster, and no mean to draw.
        if means is not None and not means.empty:
            means_2d = reducer.transform(means)
            for name, center in zip(means.index, means_2d, strict=True):
                fig.add_trace(
                    go.Scatter(
                        x=[center[0]],
                        y=[center[1]],
                        mode="markers",
                        marker={
                            "symbol": "x",
                            "size": 14,
                            "color": TEXT,
                            "line": {"width": 2, "color": SURFACE},
                        },
                        name=f"Cluster mean {name}",
                        showlegend=True,
                    )
                )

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
        """Save the scatter plot figure to disk as a JSON file.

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
        from pathlib import Path

        filename = f"{explorer_info.id}.json"
        path = Path(os.path.join(save_path, filename))

        result.write_json(path.as_posix())
        return path.as_posix()

    def get_results(
        self, exploration_path: str, options: Dict[str, Any]
    ) -> List[PlotlyArtifact]:
        """Load the saved scatter plot and return it for the frontend.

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
