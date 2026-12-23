from typing import TYPE_CHECKING, Any, Dict, List

from DashAI.back.core.artifacts import Artifact, PlotlyArtifact
from DashAI.back.core.schema_fields import (
    column_field,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer, Notebook
from DashAI.back.exploration.base_explorer import (
    NON_NUMERIC_DTYPES,
    BaseExplorerSchema,
)
from DashAI.back.exploration.relationship_explorer import RelationshipExplorer
from DashAI.back.types.categorical import Categorical
from DashAI.back.types.value_types import Float, Integer

if TYPE_CHECKING:
    from pathlib import Path

    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset


class ScatterMatrixSchema(BaseExplorerSchema):
    """Schema for ScatterMatrixExplorer hyperparameters.

    Configures the optional colour and symbol columns, both column fields,
    used to differentiate sample clusters in the pairwise scatter matrix. All numeric
    columns to display on the axes are selected via the base schema.
    """

    color_column: schema_field(
        column_field(required=False, scope="any"),
        None,
        description=MultilingualString(
            en=(
                "Optional. The column that colors the points: one color per value for "
                "a categorical column, a color scale for a numeric one. It may also be "
                "one of the selected columns."
            ),
            es=(
                "Opcional. La columna que colorea los puntos: un color por valor si es "
                "categórica, una escala de color si es numérica. Puede ser también una "
                "de las columnas seleccionadas."
            ),
            pt=(
                "Opcional. A coluna que colore os pontos: uma cor por valor se for "
                "categórica, uma escala de cor se for numérica. Também pode ser uma "
                "das colunas selecionadas."
            ),
            de=(
                "Optional. Die Spalte, die die Punkte einfärbt: eine Farbe pro Wert "
                "bei einer kategorischen Spalte, eine Farbskala bei einer numerischen. "
                "Sie kann auch eine der ausgewählten Spalten sein."
            ),
            zh="可选。为数据点着色的列：类别列每个值一种颜色，数值列使用色阶。它也可以是所选列之一。",
        ),
        alias=MultilingualString(
            en="Point color",
            es="Color de los puntos",
            pt="Cor dos pontos",
            de="Punktfarbe",
            zh="点颜色",
        ),
    )  # type: ignore
    symbol_column: schema_field(
        column_field(required=False, scope="any"),
        None,
        description=MultilingualString(
            en=(
                "Optional. The column that gives the points their symbol: one symbol "
                "per value. It may also be one of the selected columns."
            ),
            es=(
                "Opcional. La columna que da a los puntos su símbolo: un símbolo por "
                "valor. Puede ser también una de las columnas seleccionadas."
            ),
            pt=(
                "Opcional. A coluna que dá aos pontos o seu símbolo: um símbolo por "
                "valor. Também pode ser uma das colunas selecionadas."
            ),
            de=(
                "Optional. Die Spalte, die den Punkten ihr Symbol gibt: ein Symbol pro "
                "Wert. Sie kann auch eine der ausgewählten Spalten sein."
            ),
            zh="可选。决定数据点符号的列：每个值一个符号。它也可以是所选列之一。",
        ),
        alias=MultilingualString(
            en="Point symbol",
            es="Símbolo de los puntos",
            pt="Símbolo dos pontos",
            de="Punktsymbol",
            zh="点符号",
        ),
    )  # type: ignore


class ScatterMatrixExplorer(RelationshipExplorer):
    """Display pairwise scatter plots for all selected numeric columns.

    Generates a grid of scatter plots (also known as a SPLOM, short for Scatter
    PLOt Matrix) where each cell shows the relationship between one pair of numeric
    columns. The diagonal cells can optionally show the distribution of a single
    variable. Colour and symbol encodings can be mapped to a grouping column to
    reveal class separation or cluster structure across all feature pairs at once.

    This explorer is the standard first step for discovering linear and nonlinear
    pairwise correlations in tabular datasets before applying feature selection or
    dimensionality reduction.
    """

    DISPLAY_NAME = MultilingualString(
        en="Multiple Scatter Plot",
        es="Matriz de Dispersión",
        pt="Matriz de Dispersão",
        de="Streudiagramm-Matrix",
        zh="散点矩阵",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Returns a scatter matrix for selected columns. Multiple scatter plots "
            "are generated for each pair, with histograms on the diagonal."
        ),
        es=(
            "Devuelve una matriz de dispersión para columnas seleccionadas. Se "
            "generan gráficos de dispersión por cada par, con histogramas en la "
            "diagonal."
        ),
        pt=(
            "Retorna uma matriz de dispersão para colunas selecionadas. São "
            "gerados gráficos de dispersão para cada par, com histogramas na "
            "diagonal."
        ),
        de=(
            "Gibt eine Streudiagramm-Matrix für ausgewählte Spalten zurück. Für "
            "jedes Paar werden Streudiagramme erzeugt, mit Histogrammen auf der "
            "Diagonale."
        ),
        zh=("返回所选列的散点矩阵。为每对列生成散点图，对角线为直方图。"),
    )
    IMAGE_PREVIEW = "scatter_matrix.png"

    SHORT_DESCRIPTION = MultilingualString(
        en="Display a scatter matrix plot of selected columns.",
        es="Muestra una matriz de dispersión de columnas seleccionadas.",
        pt="Exibe uma matriz de dispersão das colunas selecionadas.",
        de="Zeigt eine Streudiagramm-Matrix der ausgewählten Spalten an.",
        zh="显示所选列的散点矩阵图。",
    )

    SCHEMA = ScatterMatrixSchema
    metadata: Dict[str, Any] = {
        "allowed_types": [Float, Integer, Categorical],
        "allowed_dtypes": [],
        "non_allowed_dtypes": NON_NUMERIC_DTYPES,
        "input_cardinality": {"min": 2},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the ScatterMatrixExplorer with optional grouping columns.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments. Recognized keys:
            color_column (str, optional): Name of the column that colours
            the points. Defaults to None.
            symbol_column (str, optional): Name of the column that gives
            the points their symbol. Defaults to None.
        """
        self.color_column = kwargs.get("color_column")
        self.symbol_column = kwargs.get("symbol_column")
        super().__init__(**kwargs)

    def launch_exploration(self, dataset: "DashAIDataset", explorer_info: Explorer):
        """Generate a Plotly scatter matrix for N selected columns.

        Produces pairwise scatter plots for all selected columns, with
        histograms on the diagonal.

        Parameters
        ----------
        dataset : DashAIDataset
            The prepared dataset with at least two columns.
        explorer_info : Explorer
            Explorer record with column names and optional
            display name.

        Returns
        -------
        plotly.graph_objects.Figure
            An interactive scatter matrix figure.
        """
        import plotly.express as px

        _df = dataset.to_pandas()
        dimensions = [col["columnName"] for col in explorer_info.columns]

        colorColumn = self.color_column if self.color_column in _df.columns else None
        symbolColumn = self.symbol_column if self.symbol_column in _df.columns else None

        fig = px.scatter_matrix(
            _df,
            dimensions=dimensions,
            color=colorColumn,
            symbol=symbolColumn,
            title=f"Scatter Matrix of {len(dimensions)} columns",
        )

        if explorer_info.name is not None and explorer_info.name != "":
            fig.update_layout(title=f"{explorer_info.name}")

        return fig

    def save_notebook(
        self,
        __notebook_info__: Notebook,
        explorer_info: Explorer,
        save_path: "Path",
        result: Any,
    ) -> str:
        """Save the scatter matrix figure to a JSON file on disk.

        Parameters
        ----------
        __notebook_info__ : Notebook
            The notebook database record (unused).
        explorer_info : Explorer
            The explorer record used for filename generation.
        save_path : Path
            Directory where the file will be saved.
        result : Any
            The Plotly figure returned by `launch_exploration`.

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
    ) -> List[Artifact]:
        """Load and return the saved scatter matrix for the frontend.

        Parameters
        ----------
        exploration_path : str
            Path to the JSON file saved by `save_notebook`.
        options : Dict[str, Any]
            Rendering options from the frontend (unused).

        Returns
        -------
        List[Artifact]
            A single-element list with the plotly artifact of the saved
            figure.
        """
        with open(exploration_path, "r", encoding="utf-8") as f:
            result = f.read()

        return [PlotlyArtifact(payload=result)]
