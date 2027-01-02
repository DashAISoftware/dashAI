from typing import TYPE_CHECKING, Any, Dict, List

from DashAI.back.core.artifacts import PlotlyArtifact
from DashAI.back.core.chart_theme import MAIN_COLORS
from DashAI.back.core.schema_fields import (
    enum_field,
    int_field,
    none_type,
    schema_field,
)
from DashAI.back.core.schema_fields.rules import Check, Eq, F, Ne, Or
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer, Notebook
from DashAI.back.exploration.base_explorer import BaseExplorerSchema
from DashAI.back.exploration.clustering_explorer import ClusteringExplorer
from DashAI.back.exploration.complexity_measures import DEFAULT_MAX_SAMPLES
from DashAI.back.types.value_types import Float, Integer

if TYPE_CHECKING:
    from pathlib import Path

    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset

#: Rows above which the tree is not built: the distance matrix it needs takes
#: about 450 MB and the linkage about 5 s at 10,000 rows, and grows with the
#: square of the rows.
MAX_SAMPLES_CAP = 10_000

#: Merges drawn, counting from the last one: a tree with more leaves cannot
#: be read, and plotly slows down with thousands of segments.
LAST_MERGES_DRAWN = 50

#: scipy's name of each metric the schema offers.
_SCIPY_METRICS = {
    "euclidean": "euclidean",
    "manhattan": "cityblock",
    "cosine": "cosine",
}


class DendrogramSchema(BaseExplorerSchema):
    """Schema for DendrogramExplorer.

    The tree is built with scipy's ``linkage`` on the selected columns, with
    the same linkage criteria and metrics Agglomerative clustering offers.
    ``max_samples`` caps the rows used, drawing a reproducible random sample
    when the dataset is larger.
    """

    linkage: schema_field(
        enum_field(["ward", "complete", "average", "single"]),
        "ward",
        description=MultilingualString(
            en=(
                "How the distance between two groups is measured when they merge: "
                "“Ward (minimum variance)” minimises the variance within groups, "
                "“Complete (farthest pair)” uses the farthest pair of rows, “Average "
                "(mean of all pairs)” the mean of all pairs and “Single (closest "
                "pair)” the closest pair."
            ),
            es=(
                "Cómo se mide la distancia entre dos grupos al fusionarlos: “Ward "
                "(mínima varianza)” minimiza la varianza dentro de los grupos, "
                "“Completo (par más lejano)” usa el par de filas más lejano, “Promedio "
                "(media de todos los pares)” el promedio de todos los pares y “Simple "
                "(par más cercano)” el par más cercano."
            ),
            pt=(
                "Como a distância entre dois grupos é medida ao fundi-los: “Ward "
                "(variância mínima)” minimiza a variância dentro dos grupos, “Completo "
                "(par mais distante)” usa o par de linhas mais distante, “Média (de "
                "todos os pares)” a média de todos os pares e “Simples (par mais "
                "próximo)” o par mais próximo."
            ),
            de=(
                "Wie der Abstand zwischen zwei Gruppen beim Verschmelzen gemessen "
                "wird: “Ward (minimale Varianz)” minimiert die Varianz innerhalb der "
                "Gruppen, “Vollständig (entferntestes Paar)” nutzt das am weitesten "
                "entfernte Zeilenpaar, “Durchschnitt (Mittel aller Paare)” den "
                "Mittelwert aller Paare und “Einfach (nächstes Paar)” das nächste Paar."
            ),
            zh=(
                "合并两个组时如何度量它们之间的距离：“Ward（最小方差）”最小化组内方差，"
                "“全连接（最远点对）”使用最远的一对行，“平均连接（所有点对的均值）”使用"
                "所有行对的平均值，“单连接（最近点对）”使用最近的一对行。"
            ),
        ),
        alias=MultilingualString(
            en="Linkage", es="Enlace", pt="Ligação", de="Linkage", zh="链接方式"
        ),
    )  # type: ignore
    metric: schema_field(
        enum_field(["euclidean", "manhattan", "cosine"]),
        "euclidean",
        description=MultilingualString(
            en=(
                "Distance between two rows. The “Ward (minimum variance)” linkage only "
                "takes “Euclidean, straight-line”."
            ),
            es=(
                "Distancia entre dos filas. El enlace “Ward (mínima varianza)” solo "
                "admite “Euclidiana, en línea recta”."
            ),
            pt=(
                "Distância entre duas linhas. A ligação “Ward (variância mínima)” só "
                "aceita “Euclidiana, em linha reta”."
            ),
            de=(
                "Abstand zwischen zwei Zeilen. Die Linkage “Ward (minimale Varianz)” "
                "akzeptiert nur “Euklidisch, Luftlinie”."
            ),
            zh=(
                "两行之间的距离。“Ward（最小方差）”链接方式只支持“欧几里得距离（直线）”"
                "。"
            ),
        ),
        alias=MultilingualString(
            en="Metric", es="Métrica", pt="Métrica", de="Metrik", zh="度量"
        ),
    )  # type: ignore
    max_samples: schema_field(
        int_field(gt=1, le=MAX_SAMPLES_CAP),
        DEFAULT_MAX_SAMPLES,
        description=MultilingualString(
            en=(
                "Maximum number of rows the tree is built from, at most 10000. "
                "Larger datasets are randomly subsampled."
            ),
            es=(
                "Número máximo de filas con que se construye el árbol, como "
                "mucho 10000. Los datasets más grandes se submuestrean al azar."
            ),
            pt=(
                "Número máximo de linhas usadas para construir a árvore, no "
                "máximo 10000. Conjuntos maiores são subamostrados ao acaso."
            ),
            de=(
                "Maximale Anzahl Zeilen, aus denen der Baum gebaut wird, "
                "höchstens 10000. Größere Datensätze werden zufällig "
                "unterabgetastet."
            ),
            zh="构建树所用的最大行数，最多 10000。更大的数据集将随机子采样。",
        ),
        alias=MultilingualString(
            en="Maximum samples",
            es="Muestras máximas",
            pt="Amostras máximas",
            de="Maximale Stichproben",
            zh="最大样本数",
        ),
    )  # type: ignore
    random_state: schema_field(
        none_type(int_field(ge=0)),
        0,
        description=MultilingualString(
            en="Seed used when the dataset has to be subsampled.",
            es="Semilla usada cuando el dataset debe ser submuestreado.",
            pt="Semente usada quando o conjunto precisa ser subamostrado.",
            de="Startwert für die Unterabtastung des Datensatzes.",
            zh="数据集需要子采样时使用的随机种子。",
        ),
        alias=MultilingualString(
            en="Random state",
            es="Semilla aleatoria",
            pt="Semente aleatória",
            de="Zufallsstartwert",
            zh="随机种子",
        ),
    )  # type: ignore

    # Checked by the form before it is sent and by the API when the
    # exploration is created, with the same message.
    rules = [
        Check(
            Or(Ne(F("linkage"), "ward"), Eq(F("metric"), "euclidean")),
            id="dendrogram.ward_takes_euclidean",
            targets=["metric"],
            message=MultilingualString(
                en=(
                    "The 'ward' linkage only takes the 'euclidean' metric. "
                    "Choose 'euclidean', or another linkage to use this metric."
                ),
                es=(
                    "El enlace 'ward' solo admite la métrica 'euclidean'. Elige "
                    "'euclidean', u otro enlace para usar esta métrica."
                ),
                pt=(
                    "A ligação 'ward' só aceita a métrica 'euclidean'. Escolha "
                    "'euclidean', ou outra ligação para usar esta métrica."
                ),
                de=(
                    "Die Linkage 'ward' akzeptiert nur die Metrik 'euclidean'. "
                    "Wähle 'euclidean' oder eine andere Linkage für diese Metrik."
                ),
                zh=(
                    "'ward' 链接方式只支持 'euclidean' 度量。请选择 'euclidean'，"
                    "或换用其他链接方式以使用此度量。"
                ),
            ),
        ),
    ]


class DendrogramExplorer(ClusteringExplorer):
    """Hierarchical clustering tree of the selected columns.

    Builds the merge tree with scipy's ``linkage`` on the selected numeric
    columns, with no converter involved: leaves are rows, internal nodes are
    merges, and the height of each merge is the linkage distance at which two
    sub-trees were joined. Reading the dendrogram reveals:

    - The natural number of clusters (large gaps between consecutive merge
      heights suggest a good cut point).
    - Relative similarity between groups.
    - Potential outliers that merge last at very large distances.

    Only the last ``LAST_MERGES_DRAWN`` merges are drawn (``truncate_mode=
    "lastp"``); each leaf then stands for a group of rows. Above
    ``max_samples`` rows, a random sample is used and the axis says so. The
    columns are used as they are: scale them with a converter first if their
    ranges differ.
    """

    DISPLAY_NAME = MultilingualString(
        en="Dendrogram",
        es="Dendrograma",
        pt="Dendrograma",
        de="Dendrogramm",
        zh="树状图",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Builds the hierarchical clustering tree of the selected numeric "
            "columns and draws its last merges. The height of each join is the "
            "linkage distance, making it easy to identify the natural number of "
            "clusters and detect outliers."
        ),
        es=(
            "Construye el árbol de agrupamiento jerárquico de las columnas "
            "numéricas seleccionadas y dibuja sus últimas fusiones. La altura de "
            "cada unión es la distancia de enlace, lo que facilita identificar el "
            "número natural de clústeres y detectar outliers."
        ),
        pt=(
            "Constrói a árvore de agrupamento hierárquico das colunas numéricas "
            "selecionadas e desenha suas últimas fusões. A altura de cada junção é "
            "a distância de ligação, facilitando identificar o número natural de "
            "clusters e detectar outliers."
        ),
        de=(
            "Baut den hierarchischen Clusterbaum der ausgewählten numerischen "
            "Spalten und zeichnet seine letzten Fusionen. Die Höhe jeder "
            "Verbindung ist die Linkage-Distanz und erleichtert die "
            "Identifizierung der natürlichen Clusteranzahl sowie die Erkennung "
            "von Ausreißern."
        ),
        zh=(
            "构建所选数值列的层次聚类树并绘制其最后的合并。每次合并的高度是链接"
            "距离，便于识别自然的聚类数量并检测离群点。"
        ),
    )
    SHORT_DESCRIPTION = MultilingualString(
        en="Hierarchical clustering tree of the selected columns.",
        es="Árbol de agrupamiento jerárquico de las columnas seleccionadas.",
        pt="Árvore de agrupamento hierárquico das colunas selecionadas.",
        de="Hierarchischer Clusterbaum der ausgewählten Spalten.",
        zh="所选列的层次聚类树。",
    )
    IMAGE_PREVIEW = "dendrogram.png"
    SCHEMA = DendrogramSchema
    metadata: Dict[str, Any] = {
        "allowed_types": [Float, Integer],
        "allowed_dtypes": [],
        "input_cardinality": {"min": 1},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the DendrogramExplorer.

        Parameters
        ----------
        **kwargs
            ``linkage``, ``metric``, ``max_samples`` and ``random_state``, as
            ``DendrogramSchema`` declares them.
        """
        self.linkage: str = kwargs.get("linkage", "ward")
        self.metric: str = kwargs.get("metric", "euclidean")
        self.max_samples: int = kwargs.get("max_samples", DEFAULT_MAX_SAMPLES)
        self.random_state = kwargs.get("random_state", 0)
        super().__init__(**kwargs)

    def launch_exploration(
        self, dataset: "DashAIDataset", explorer_info: Explorer
    ) -> Any:
        """Build the tree of the selected columns and draw its last merges.

        Parameters
        ----------
        dataset : DashAIDataset
            Dataset with the selected columns.
        explorer_info : Explorer
            Explorer record with column descriptors and optional custom title.

        Returns
        -------
        plotly.graph_objects.Figure
            A horizontal dendrogram (x-axis = linkage distance), drawn as one
            trace whose segments are separated by gaps.

        Raises
        ------
        ValueError
            If 'ward' linkage gets another metric, if no column is selected,
            which is the case of a dendrogram saved when it drew the
            Clustering converter's tree, if a selected column has missing
            values, if there are fewer than two rows, or if the distance
            between two rows is not a finite number.
        """
        import numpy as np
        import plotly.graph_objects as go
        from scipy.cluster.hierarchy import dendrogram, linkage
        from scipy.spatial.distance import pdist

        if self.linkage == "ward" and self.metric != "euclidean":
            raise ValueError("'ward' linkage only takes the 'euclidean' metric.")

        feature_cols = [c["columnName"] for c in explorer_info.columns]
        # A dendrogram saved when it drew the Clustering converter's tree
        # selected no column: it has nothing to build a tree from.
        if not feature_cols:
            raise ValueError(
                "This dendrogram was created when Dendrogram drew the tree of "
                "the Clustering converter, and it has no selected columns. "
                "Create the exploration again, selecting the columns to build "
                "the tree from."
            )
        frame = dataset.to_pandas()[feature_cols].reset_index(drop=True)
        if frame.isna().to_numpy().any():
            raise ValueError(
                "Dendrogram cannot use rows with missing values in the selected "
                "columns. Remove or fill them first."
            )

        n_rows = len(frame)
        if n_rows < 2:
            raise ValueError("Dendrogram needs at least 2 rows.")
        if n_rows > self.max_samples:
            frame = frame.sample(n=self.max_samples, random_state=self.random_state)

        # The distances are measured here, so one that is not a number gets a
        # message instead of scipy's. With 'ward' they are euclidean, which
        # is what linkage assumes of a condensed matrix.
        distances = pdist(frame.to_numpy(dtype=float), _SCIPY_METRICS[self.metric])
        if not np.isfinite(distances).all():
            hint = (
                "the cosine distance is undefined for a row whose values are "
                "all zero; choose another metric or leave those rows out"
                if self.metric == "cosine"
                else "check the selected columns for infinite values"
            )
            raise ValueError(
                f"Dendrogram cannot measure the {self.metric} distance between "
                f"some rows: {hint}."
            )
        Z = linkage(distances, method=self.linkage)
        tree = dendrogram(
            Z,
            # A leaf names its row of the dataset, also in a sample.
            labels=[str(row) for row in frame.index],
            no_plot=True,
            truncate_mode="lastp",
            p=LAST_MERGES_DRAWN,
            color_threshold=0,
        )

        xs: List[Any] = []
        ys: List[Any] = []
        for heights, positions in zip(tree["dcoord"], tree["icoord"], strict=True):
            xs.extend([*heights, None])
            ys.extend([*positions, None])

        leaf_positions = 5 + 10 * np.arange(len(tree["ivl"]))
        sampled = len(frame) < n_rows
        leaves_title = (
            f"Leaves (random sample of {len(frame)} of {n_rows} rows)"
            if sampled
            else "Leaves (rows, or merged rows in parentheses)"
        )

        fig = go.Figure(
            go.Scatter(
                x=xs,
                y=ys,
                mode="lines",
                line={"color": MAIN_COLORS[0], "width": 1},
                showlegend=False,
                hoverinfo="skip",
                connectgaps=False,
            )
        )
        title = (
            explorer_info.name
            if explorer_info.name
            else f"Dendrogram ({self.linkage}, {self.metric})"
        )
        fig.update_layout(
            title=title,
            xaxis_title="Linkage distance",
            yaxis={
                "title": leaves_title,
                "tickvals": leaf_positions.tolist(),
                "ticktext": tree["ivl"],
            },
            height=600,
        )
        return fig

    def save_notebook(
        self,
        __notebook_info__: Notebook,
        explorer_info: Explorer,
        save_path: "Path",
        result: Any,
    ) -> str:
        """Save the dendrogram figure to disk as a JSON file.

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
        """Load the saved dendrogram and return it for the frontend.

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
