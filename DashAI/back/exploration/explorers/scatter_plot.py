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


#: What an axis of the scatter plot takes: a numeric column, or a categorical
#: one stored as numbers.
_AXIS_COLUMN = column_field(
    allowed_types=(Float, Integer, Categorical),
    non_allowed_dtypes=NON_NUMERIC_DTYPES,
    scope="any",
)


class ScatterPlotSchema(BaseExplorerSchema):
    """Schema for ScatterPlotExplorer hyperparameters.

    Configures the two axis columns plus optional visual channels, each a
    column field: ``x_column`` and ``y_column`` for the axes, ``color_column``
    for colour encoding, ``symbol_column`` for marker-shape encoding, and
    ``size_column`` for size encoding by a third numeric variable.
    """

    x_column: schema_field(
        _AXIS_COLUMN,
        None,
        description=MultilingualString(
            en="The numeric column drawn on the horizontal axis.",
            es="La columna numérica que se dibuja en el eje horizontal.",
            pt="A coluna numérica desenhada no eixo horizontal.",
            de="Die numerische Spalte auf der horizontalen Achse.",
            zh="绘制在横轴上的数值列。",
        ),
        alias=MultilingualString(
            en="X axis",
            es="Eje X",
            pt="Eixo X",
            de="X-Achse",
            zh="X 轴",
        ),
    )  # type: ignore
    y_column: schema_field(
        _AXIS_COLUMN,
        None,
        description=MultilingualString(
            en="The numeric column drawn on the vertical axis.",
            es="La columna numérica que se dibuja en el eje vertical.",
            pt="A coluna numérica desenhada no eixo vertical.",
            de="Die numerische Spalte auf der vertikalen Achse.",
            zh="绘制在纵轴上的数值列。",
        ),
        alias=MultilingualString(
            en="Y axis",
            es="Eje Y",
            pt="Eixo Y",
            de="Y-Achse",
            zh="Y 轴",
        ),
    )  # type: ignore
    color_column: schema_field(
        column_field(required=False, scope="any"),
        None,
        description=MultilingualString(
            en=(
                "Optional. The column that colors the points: one color per value for "
                "a categorical column, a color scale for a numeric one. It may also be "
                "the column of an axis."
            ),
            es=(
                "Opcional. La columna que colorea los puntos: un color por valor si es "
                "categórica, una escala de color si es numérica. Puede ser también la "
                "columna de un eje."
            ),
            pt=(
                "Opcional. A coluna que colore os pontos: uma cor por valor se for "
                "categórica, uma escala de cor se for numérica. Também pode ser a "
                "coluna de um eixo."
            ),
            de=(
                "Optional. Die Spalte, die die Punkte einfärbt: eine Farbe pro Wert "
                "bei einer kategorischen Spalte, eine Farbskala bei einer numerischen. "
                "Sie kann auch die Spalte einer Achse sein."
            ),
            zh="可选。为数据点着色的列：类别列每个值一种颜色，数值列使用色阶。它也可以是某个坐标轴的列。",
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
                "per value. It may also be the column of an axis."
            ),
            es=(
                "Opcional. La columna que da a los puntos su símbolo: un símbolo por "
                "valor. Puede ser también la columna de un eje."
            ),
            pt=(
                "Opcional. A coluna que dá aos pontos o seu símbolo: um símbolo por "
                "valor. Também pode ser a coluna de um eixo."
            ),
            de=(
                "Optional. Die Spalte, die den Punkten ihr Symbol gibt: ein Symbol pro "
                "Wert. Sie kann auch die Spalte einer Achse sein."
            ),
            zh="可选。决定数据点符号的列：每个值一个符号。它也可以是某个坐标轴的列。",
        ),
        alias=MultilingualString(
            en="Point symbol",
            es="Símbolo de los puntos",
            pt="Símbolo dos pontos",
            de="Punktsymbol",
            zh="点符号",
        ),
    )  # type: ignore
    size_column: schema_field(
        column_field(
            allowed_types=(Float, Integer, Categorical),
            non_allowed_dtypes=NON_NUMERIC_DTYPES,
            required=False,
            scope="any",
        ),
        None,
        description=MultilingualString(
            en=(
                "Optional. A column of numbers, numeric or categorical, that sets the "
                "size of each point. It may also be the column of an axis."
            ),
            es=(
                "Opcional. Una columna de números, numérica o categórica, que define "
                "el tamaño de cada punto. Puede ser también la columna de un eje."
            ),
            pt=(
                "Opcional. Uma coluna de números, numérica ou categórica, que define "
                "o tamanho de cada ponto. Também pode ser a coluna de um eixo."
            ),
            de=(
                "Optional. Eine Spalte mit Zahlen, numerisch oder kategorisch, die "
                "die Größe jedes Punkts festlegt. Sie kann auch die Spalte einer "
                "Achse sein."
            ),
            zh=(
                "可选。取值为数字的列（数值或类别），设置每个数据点的大小。"
                "它也可以是某个坐标轴的列。"
            ),
        ),
        alias=MultilingualString(
            en="Point size",
            es="Tamaño de los puntos",
            pt="Tamanho dos pontos",
            de="Punktgröße",
            zh="点大小",
        ),
    )  # type: ignore


class ScatterPlotExplorer(RelationshipExplorer):
    """Display a two-dimensional scatter plot to explore relationships between columns.

    Renders each dataset row as a point in a 2-D plane defined by two selected
    numeric columns. Additional visual channels (colour, marker symbol, point size)
    can be mapped to further columns to reveal clustering, class separation, or a
    third quantitative dimension without requiring a higher-dimensional plot.

    A scatter plot is the primary tool for detecting linear and nonlinear
    correlations between two variables and for spotting outliers, heteroscedasticity,
    or discrete groupings in the joint distribution.
    """

    DISPLAY_NAME = MultilingualString(
        en="Scatter Plot",
        es="Gráfico de Dispersión",
        pt="Gráfico de Dispersão",
        de="Streudiagramm",
        zh="散点图",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Displays a scatter plot for two selected columns to explore their "
            "relationship."
        ),
        es=(
            "Muestra un gráfico de dispersión para dos columnas seleccionadas "
            "a fin de explorar su relación."
        ),
        pt=(
            "Exibe um gráfico de dispersão para duas colunas selecionadas "
            "para explorar sua relação."
        ),
        de=(
            "Zeigt ein Streudiagramm für zwei ausgewählte Spalten zur Erkundung "
            "ihrer Beziehung an."
        ),
        zh="显示两个所选列的散点图，以探索它们之间的关系。",
    )
    IMAGE_PREVIEW = "scatter_plot.png"

    SCHEMA = ScatterPlotSchema
    metadata: Dict[str, Any] = {
        "allowed_dtypes": [],
        # No scope: the axes are the column fields x_column and y_column,
        # which declare the types and dtypes they take.
        "input_cardinality": {"exact": 0},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the ScatterPlotExplorer with optional grouping columns.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments. Recognized keys:
            x_column (str): Name of the column on the horizontal axis.
            y_column (str): Name of the column on the vertical axis.
            color_column (str, optional): Name of the column that colours
            the points. Defaults to None.
            symbol_column (str, optional): Name of the column that gives
            the points their symbol. Defaults to None.
            size_column (str, optional): Name of the numeric column that
            sets the size of each point. Defaults to None.
        """
        self.x_column = kwargs.get("x_column")
        self.y_column = kwargs.get("y_column")
        self.color_column = kwargs.get("color_column")
        self.symbol_column = kwargs.get("symbol_column")
        self.size_column = kwargs.get("size_column")
        super().__init__(**kwargs)

    def launch_exploration(self, dataset: "DashAIDataset", explorer_info: Explorer):
        """Generate a Plotly scatter plot of the two axis columns.

        Parameters
        ----------
        dataset : DashAIDataset
            The prepared dataset with the required columns.
        explorer_info : Explorer
            Explorer record with the optional display name.

        Returns
        -------
        plotly.graph_objects.Figure
            An interactive scatter plot figure.
        """
        import plotly.express as px

        _df = dataset.to_pandas()

        colorColumn = self.color_column if self.color_column in _df.columns else None
        symbolColumn = self.symbol_column if self.symbol_column in _df.columns else None
        sizeColumn = self.size_column if self.size_column in _df.columns else None

        fig = px.scatter(
            _df,
            x=self.x_column,
            y=self.y_column,
            color=colorColumn,
            symbol=symbolColumn,
            size=sizeColumn,
            title=f"Scatter Plot of {self.x_column} vs {self.y_column}",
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
        """Save the scatter plot figure to disk (JSON content, ``.pickle`` extension).

        Notes
        -----
        Despite the ``.pickle`` file extension, the file is written using
        ``write_json`` and contains JSON-serialized Plotly figure data.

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
            The path of the saved file as a POSIX string.
        """
        import os
        from pathlib import Path

        filename = f"{explorer_info.id}.pickle"
        path = Path(os.path.join(save_path, filename))

        result.write_json(path.as_posix())
        return path.as_posix()

    def get_results(
        self, exploration_path: str, options: Dict[str, Any]
    ) -> List[Artifact]:
        """Load and return the saved scatter plot for the frontend.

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
