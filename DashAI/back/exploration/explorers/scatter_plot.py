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
from DashAI.back.exploration.scatter_groups import (
    animate,
    animation_names,
    finish_panels,
    panel_arguments,
)
from DashAI.back.types.categorical import Categorical
from DashAI.back.types.value_types import Date, Float, Integer

if TYPE_CHECKING:
    from pathlib import Path

    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset


class ScatterPlotSchema(BaseExplorerSchema):
    """Schema for ScatterPlotExplorer hyperparameters.

    Configures the two axis columns plus optional visual channels, each a
    column field: ``color_column`` for colour encoding, ``symbol_column`` for
    marker-shape encoding, and ``size_column`` for size encoding by a third
    numeric variable.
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
    size_column: schema_field(
        column_field(allowed_types=(Float, Integer), required=False, scope="any"),
        None,
        description=MultilingualString(
            en=(
                "Optional. A numeric column that sets the size of each point. It may "
                "also be one of the selected columns."
            ),
            es=(
                "Opcional. Una columna numérica que define el tamaño de cada punto. "
                "Puede ser también una de las columnas seleccionadas."
            ),
            pt=(
                "Opcional. Uma coluna numérica que define o tamanho de cada ponto. "
                "Também pode ser uma das colunas selecionadas."
            ),
            de=(
                "Optional. Eine numerische Spalte, die die Größe jedes Punkts "
                "festlegt. Sie kann auch eine der ausgewählten Spalten sein."
            ),
            zh="可选。设置每个数据点大小的数值列。它也可以是所选列之一。",
        ),
        alias=MultilingualString(
            en="Point size",
            es="Tamaño de los puntos",
            pt="Tamanho dos pontos",
            de="Punktgröße",
            zh="点大小",
        ),
    )  # type: ignore
    panel_column: schema_field(
        column_field(allowed_types=(Categorical, Integer), required=False, scope="any"),
        None,
        description=MultilingualString(
            en=(
                "Optional. The column that splits the plot into panels: one panel per "
                "value, all with the same axes. It takes up to 12 different values, "
                "and empty values get their own panel."
            ),
            es=(
                "Opcional. La columna que divide el gráfico en paneles: un panel por "
                "valor, todos con los mismos ejes. Admite hasta 12 valores distintos, "
                "y los valores vacíos tienen su propio panel."
            ),
            pt=(
                "Opcional. A coluna que divide o gráfico em painéis: um painel por "
                "valor, todos com os mesmos eixos. Aceita até 12 valores distintos, e "
                "os valores vazios têm o seu próprio painel."
            ),
            de=(
                "Optional. Die Spalte, die das Diagramm in Felder aufteilt: ein Feld "
                "pro Wert, alle mit denselben Achsen. Sie darf bis zu 12 verschiedene "
                "Werte haben, und leere Werte erhalten ein eigenes Feld."
            ),
            zh=(
                "可选。将图表拆分为多个面板的列：每个值一个面板，所有面板使用相同的坐标"
                "轴。最多支持 12 个不同的值，空值有自己的面板。"
            ),
        ),
        alias=MultilingualString(
            en="Split into panels by",
            es="Dividir en paneles por",
            pt="Dividir em painéis por",
            de="In Felder aufteilen nach",
            zh="面板拆分列",
        ),
    )  # type: ignore
    animation_column: schema_field(
        column_field(
            allowed_types=(Categorical, Integer, Float, Date),
            required=False,
            scope="any",
        ),
        None,
        description=MultilingualString(
            en=(
                "Optional. The column that animates the plot: one step per value, with "
                "a play button and a slider. Numbers and dates go from lowest to "
                "highest, and other values keep the order of the data. It takes from 2 "
                "to 60 different values."
            ),
            es=(
                "Opcional. La columna que anima el gráfico: un paso por valor, con un "
                "botón para reproducir y un control deslizante. Los números y las "
                "fechas van de menor a mayor, y los demás valores mantienen el orden "
                "de los datos. Admite de 2 a 60 valores distintos."
            ),
            pt=(
                "Opcional. A coluna que anima o gráfico: um passo por valor, com um "
                "botão para reproduzir e um controle deslizante. Os números e as datas "
                "vão do menor ao maior, e os outros valores mantêm a ordem dos dados. "
                "Aceita de 2 a 60 valores distintos."
            ),
            de=(
                "Optional. Die Spalte, die das Diagramm animiert: ein Schritt pro "
                "Wert, mit einer Wiedergabetaste und einem Schieberegler. Zahlen und "
                "Daten laufen vom niedrigsten zum höchsten Wert, andere Werte behalten "
                "die Reihenfolge der Daten. Sie muss 2 bis 60 verschiedene Werte haben."
            ),
            zh=(
                "可选。使图表产生动画的列：每个值一步，并带有播放按钮和滑块。数字和日期"
                "从小到大排列，其他值保持数据中的顺序。需要 2 到 60 个不同的值。"
            ),
        ),
        alias=MultilingualString(
            en="Animate by",
            es="Animar por",
            pt="Animar por",
            de="Animieren nach",
            zh="动画列",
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
        "allowed_types": [Float, Integer, Categorical],
        "allowed_dtypes": [],
        "non_allowed_dtypes": NON_NUMERIC_DTYPES,
        "input_cardinality": {"exact": 2},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the ScatterPlotExplorer with optional grouping columns.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments. Recognized keys:
            color_column (str, optional): Name of the column that colours
            the points. Defaults to None.
            symbol_column (str, optional): Name of the column that gives
            the points their symbol. Defaults to None.
            size_column (str, optional): Name of the numeric column that
            sets the size of each point. Defaults to None.
            panel_column (str, optional): Name of the column with one panel
            per value. Defaults to None.
            animation_column (str, optional): Name of the column with one
            step of animation per value. Defaults to None.
        """
        self.color_column = kwargs.get("color_column")
        self.symbol_column = kwargs.get("symbol_column")
        self.size_column = kwargs.get("size_column")
        self.panel_column = kwargs.get("panel_column")
        self.animation_column = kwargs.get("animation_column")
        super().__init__(**kwargs)

    def launch_exploration(self, dataset: "DashAIDataset", explorer_info: Explorer):
        """Generate a Plotly scatter plot for two selected columns.

        Parameters
        ----------
        dataset : DashAIDataset
            The prepared dataset with the required columns.
        explorer_info : Explorer
            Explorer record with column names and optional
            display name.

        Returns
        -------
        plotly.graph_objects.Figure
            An interactive scatter plot figure.

        Raises
        ------
        ValueError
            If the panels or the animation would have too many parts, or the
            animation a single one.
        """
        import plotly.express as px

        _df = dataset.to_pandas()
        cols = [col["columnName"] for col in explorer_info.columns]

        colorColumn = self.color_column if self.color_column in _df.columns else None
        symbolColumn = self.symbol_column if self.symbol_column in _df.columns else None
        sizeColumn = self.size_column if self.size_column in _df.columns else None

        options, steps = {}, []
        if self.panel_column is not None:
            options.update(panel_arguments(_df, dataset, self.panel_column))
        if self.animation_column is not None:
            carried, steps = animation_names(_df, dataset, self.animation_column)
            options.update(carried)

        fig = px.scatter(
            _df,
            x=cols[0],
            y=cols[1],
            color=colorColumn,
            **options,
            symbol=symbolColumn,
            size=sizeColumn,
            title=f"Scatter Plot of {cols[0]} vs {cols[1]}",
        )

        if self.panel_column is not None:
            finish_panels(fig)
        if self.animation_column is not None:
            animate(fig, self.animation_column, steps)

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
