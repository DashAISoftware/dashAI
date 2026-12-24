from enum import Enum
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple, Union

from DashAI.back.core.artifacts import Artifact, PlotlyArtifact
from DashAI.back.core.schema_fields import (
    bool_field,
    column_field,
    enum_field,
    int_field,
    none_type,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer, Notebook
from DashAI.back.exploration.base_explorer import BaseExplorerSchema
from DashAI.back.exploration.distribution_explorer import DistributionExplorer
from DashAI.back.types.categorical import Categorical
from DashAI.back.types.value_types import Float, Integer

if TYPE_CHECKING:
    from pathlib import Path

    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset


class HistFunc(Enum):
    COUNT = "count"
    SUM = "sum"
    AVG = "avg"
    MIN = "min"
    MAX = "max"


class HistNorm(Enum):
    NONE = ""
    PERCENT = "percent"
    PROBABILITY = "probability"
    DENSITY = "density"
    PROBABILITY_DENSITY = "probability density"


class BarOrder(Enum):
    DATA = "data"
    LARGEST = "largest"
    SMALLEST = "smallest"


AGGREGATE_LABELS = {
    HistFunc.COUNT: "count",
    HistFunc.SUM: "sum",
    HistFunc.AVG: "average",
    HistFunc.MIN: "minimum",
    HistFunc.MAX: "maximum",
}

NORMALIZATION_LABELS = {
    HistNorm.NONE: "{}",
    HistNorm.PERCENT: "percent of {}",
    HistNorm.PROBABILITY: "fraction of {}",
    HistNorm.DENSITY: "density of {}",
    HistNorm.PROBABILITY_DENSITY: "probability density of {}",
}


def weighted_axis_label(histfunc: HistFunc, histnorm: HistNorm, column: str) -> str:
    """Build the y axis label of a histogram aggregated over a weight column.

    Parameters
    ----------
    histfunc : HistFunc
        Binning function applied to the weight column in each bin.
    histnorm : HistNorm
        Normalization applied to the aggregated bar heights.
    column : str
        Name of the weight column.

    Returns
    -------
    str
        A label such as ``"sum of price"`` or ``"percent of average of price"``.
    """
    aggregate = f"{AGGREGATE_LABELS[histfunc]} of {column}"
    return NORMALIZATION_LABELS[histnorm].format(aggregate)


class HistogramPlotSchema(BaseExplorerSchema):
    """Schema for HistogramPlotExplorer configuration.

    Controls the bin count, the aggregation function applied within each bin,
    the normalisation of bar heights, the optional weight column, and optional
    grouping columns.

    ``nbins`` sets the number of equally spaced bins; leaving it as ``None``
    lets Plotly choose automatically.  ``histfunc`` determines what is plotted
    per bin: ``"count"`` (default) counts observations, while ``"sum"``,
    ``"avg"``, ``"min"``, and ``"max"`` aggregate the numeric ``weight_column``
    within each bin.  Without a weight column every binning function draws
    the row count of each bin.  ``histnorm`` rescales the y-axis: ``""``
    shows the raw values; ``"percent"`` and ``"probability"`` normalise to 100
    and 1 respectively; ``"density"`` and ``"probability density"`` divide by
    the bin width so that the area under the histogram integrates to the total
    or 1.
    ``weight_column``, ``color_column`` and ``pattern_column`` are column
    fields. ``color_column`` and ``pattern_column`` split bars by the values of
    an additional column, producing grouped or stacked histograms.
    """

    nbins: schema_field(
        none_type(int_field(ge=1)),
        None,
        description=MultilingualString(
            en=("Number of bins to use for the histogram."),
            es=("Número de bins a usar en el histograma."),
            pt=("Número de bins a usar no histograma."),
            de=("Anzahl der Klassen im Histogramm."),
            zh="直方图使用的分箱数量。",
        ),
        alias=MultilingualString(
            en="Number of bins",
            es="Número de bins",
            pt="Número de bins",
            de="Anzahl der Klassen",
            zh="分箱数量",
        ),
    )  # type: ignore
    histfunc: schema_field(
        enum_field([e.value for e in HistFunc]),
        HistFunc.COUNT.value,
        description=MultilingualString(
            en=("Binning function used for this histogram trace."),
            es=("Función de agrupación usada para este trazo de histograma."),
            pt=("Função de agrupamento usada para este traço de histograma."),
            de=("Klassierungsfunktion für diesen Histogramm-Trace."),
            zh="此直方图轨迹使用的分箱函数。",
        ),
        alias=MultilingualString(
            en="Binning function",
            es="Función de binning",
            pt="Função de agrupamento",
            de="Klassierungsfunktion",
            zh="分箱函数",
        ),
    )  # type: ignore
    histnorm: schema_field(
        # HistNorm.NONE is plotly's empty string, which means "raw counts". Left
        # unlabelled it renders as a blank row in the dropdown, indistinguishable
        # from a null value, and the option nobody can see is also the default.
        enum_field(
            [e.value for e in HistNorm],
            labels={
                HistNorm.NONE.value: MultilingualString(
                    en="Count", es="Conteo", pt="Contagem", de="Anzahl", zh="计数"
                ),
                HistNorm.PERCENT.value: MultilingualString(
                    en="Percent",
                    es="Porcentaje",
                    pt="Porcentagem",
                    de="Prozent",
                    zh="百分比",
                ),
                HistNorm.PROBABILITY.value: MultilingualString(
                    en="Probability",
                    es="Probabilidad",
                    pt="Probabilidade",
                    de="Wahrscheinlichkeit",
                    zh="概率",
                ),
                HistNorm.DENSITY.value: MultilingualString(
                    en="Density", es="Densidad", pt="Densidade", de="Dichte", zh="密度"
                ),
                HistNorm.PROBABILITY_DENSITY.value: MultilingualString(
                    en="Probability density",
                    es="Densidad de probabilidad",
                    pt="Densidade de probabilidade",
                    de="Wahrscheinlichkeitsdichte",
                    zh="概率密度",
                ),
            },
        ),
        HistNorm.NONE.value,
        description=MultilingualString(
            en=("Type of normalization used for this histogram trace."),
            es=("Tipo de normalización usada en este histograma."),
            pt=("Tipo de normalização usada neste histograma."),
            de=("Normalisierungstyp für diesen Histogramm-Trace."),
            zh="此直方图轨迹使用的归一化类型。",
        ),
        alias=MultilingualString(
            en="Normalization",
            es="Normalización",
            pt="Normalização",
            de="Normalisierung",
            zh="归一化",
        ),
    )  # type: ignore
    weight_column: schema_field(
        column_field(allowed_types=(Float, Integer), required=False, scope="any"),
        None,
        description=MultilingualString(
            en=(
                "Optional. A numeric column whose values the binning function "
                "aggregates in each bin. Leave it empty to count the rows in each "
                "bin. It may also be the plotted column."
            ),
            es=(
                "Opcional. Una columna numérica cuyos valores agrega la función de "
                "binning en cada bin. Déjala vacía para contar las filas de cada "
                "bin. Puede ser también la columna graficada."
            ),
            pt=(
                "Opcional. Uma coluna numérica cujos valores a função de "
                "agrupamento agrega em cada bin. Deixe vazia para contar as linhas "
                "de cada bin. Também pode ser a coluna representada."
            ),
            de=(
                "Optional. Eine numerische Spalte, deren Werte die "
                "Klassierungsfunktion in jeder Klasse zusammenfasst. Leer lassen, "
                "um die Zeilen jeder Klasse zu zählen. Sie kann auch die "
                "dargestellte Spalte sein."
            ),
            zh=(
                "可选。数值列，分箱函数会在每个分箱内汇总该列的值。留空则统计每个"
                "分箱的行数。它也可以是所绘制的列。"
            ),
        ),
        alias=MultilingualString(
            en="Weight column",
            es="Columna de peso",
            pt="Coluna de peso",
            de="Gewichtungsspalte",
            zh="权重列",
        ),
    )  # type: ignore
    color_column: schema_field(
        column_field(required=False, scope="any"),
        None,
        description=MultilingualString(
            en=(
                "Optional. The column that splits the bars by its values, one color "
                "per value. It may also be the plotted column."
            ),
            es=(
                "Opcional. La columna que divide las barras según sus valores, un "
                "color por valor. Puede ser también la columna graficada."
            ),
            pt=(
                "Opcional. A coluna que divide as barras pelos seus valores, uma cor "
                "por valor. Também pode ser a coluna representada."
            ),
            de=(
                "Optional. Die Spalte, die die Balken nach ihren Werten aufteilt, eine "
                "Farbe pro Wert. Sie kann auch die dargestellte Spalte sein."
            ),
            zh="可选。按其取值拆分柱形的列，每个值一种颜色。它也可以是所绘制的列。",
        ),
        alias=MultilingualString(
            en="Bar color",
            es="Color de las barras",
            pt="Cor das barras",
            de="Balkenfarbe",
            zh="柱形颜色",
        ),
    )  # type: ignore
    pattern_column: schema_field(
        column_field(required=False, scope="any"),
        None,
        description=MultilingualString(
            en=(
                "Optional. The column that gives the bars their pattern: one pattern "
                "per value. It may also be one of the selected columns."
            ),
            es=(
                "Opcional. La columna que da a las barras su patrón: un patrón por "
                "valor. Puede ser también una de las columnas seleccionadas."
            ),
            pt=(
                "Opcional. A coluna que dá às barras o seu padrão: um padrão por "
                "valor. Também pode ser uma das colunas selecionadas."
            ),
            de=(
                "Optional. Die Spalte, die den Balken ihr Muster gibt: ein Muster pro "
                "Wert. Sie kann auch eine der ausgewählten Spalten sein."
            ),
            zh="可选。决定柱形图案的列：每个值一种图案。它也可以是所选列之一。",
        ),
        alias=MultilingualString(
            en="Bar pattern",
            es="Patrón de las barras",
            pt="Padrão das barras",
            de="Balkenmuster",
            zh="柱形图案",
        ),
    )  # type: ignore
    horizontal: schema_field(
        bool_field(),
        False,
        description=MultilingualString(
            en="Draws the bars from left to right, which leaves room for long names.",
            es=(
                "Dibuja las barras de izquierda a derecha, lo que deja espacio para "
                "nombres largos."
            ),
            pt=(
                "Desenha as barras da esquerda para a direita, o que deixa espaço para "
                "nomes longos."
            ),
            de=(
                "Zeichnet die Balken von links nach rechts, was Platz für lange Namen "
                "lässt."
            ),
            zh="从左到右绘制柱形，为较长的名称留出空间。",
        ),
        alias=MultilingualString(
            en="Horizontal bars",
            es="Barras horizontales",
            pt="Barras horizontais",
            de="Horizontale Balken",
            zh="水平柱形",
        ),
    ) = False  # type: ignore
    bar_order: schema_field(
        enum_field(
            [e.value for e in BarOrder],
            labels={
                BarOrder.DATA.value: MultilingualString(
                    en="Order of the data",
                    es="Orden de los datos",
                    pt="Ordem dos dados",
                    de="Reihenfolge der Daten",
                    zh="数据中的顺序",
                ),
                BarOrder.LARGEST.value: MultilingualString(
                    en="Largest first",
                    es="Mayor primero",
                    pt="Maior primeiro",
                    de="Größte zuerst",
                    zh="从大到小",
                ),
                BarOrder.SMALLEST.value: MultilingualString(
                    en="Smallest first",
                    es="Menor primero",
                    pt="Menor primeiro",
                    de="Kleinste zuerst",
                    zh="从小到大",
                ),
            },
        ),
        BarOrder.DATA.value,
        description=MultilingualString(
            en=(
                "Order of the bars of a categorical column. The bars of a numeric "
                "column always follow its values."
            ),
            es=(
                "Orden de las barras de una columna categórica. Las barras de una "
                "columna numérica siempre siguen sus valores."
            ),
            pt=(
                "Ordem das barras de uma coluna categórica. As barras de uma coluna "
                "numérica seguem sempre os seus valores."
            ),
            de=(
                "Reihenfolge der Balken einer kategorischen Spalte. Die Balken einer "
                "numerischen Spalte folgen immer ihren Werten."
            ),
            zh="类别列的柱形顺序。数值列的柱形始终按其数值排列。",
        ),
        alias=MultilingualString(
            en="Bar order",
            es="Orden de las barras",
            pt="Ordem das barras",
            de="Reihenfolge der Balken",
            zh="柱形顺序",
        ),
    ) = BarOrder.DATA.value  # type: ignore


class HistogramPlotExplorer(DistributionExplorer):
    """Explorer that renders an interactive histogram for a single column.

    A histogram divides the value range of the selected column into adjacent
    bins and represents the number (or aggregated value) of observations falling
    into each bin as a bar height.  It is the most direct way to visualise the
    frequency distribution of a numeric variable: the overall shape reveals
    whether the data are roughly symmetric, skewed, bimodal, or uniform, while
    the spread of the bars indicates the range and variability of the values.

    Normalisation options allow the y-axis to be expressed as raw counts,
    percentages, probabilities, or probability densities, making it easy to
    compare distributions with different sample sizes on the same scale.  The
    optional colour and pattern grouping parameters produce stacked or
    side-by-side histograms that compare frequency distributions across
    categorical subgroups.

    Use this explorer as a first step in univariate data exploration or to
    verify the distributional assumptions of a model (e.g. checking normality
    of residuals).
    """

    DISPLAY_NAME = MultilingualString(
        en="Histogram Plot",
        es="Histograma",
        pt="Histograma",
        de="Histogramm",
        zh="直方图",
    )
    DESCRIPTION = MultilingualString(
        en=("Displays a histogram for a selected column to explore its distribution."),
        es=(
            "Muestra un histograma de una columna seleccionada para explorar su "
            "distribución."
        ),
        pt=(
            "Exibe um histograma de uma coluna selecionada para explorar sua "
            "distribuição."
        ),
        de=(
            "Zeigt ein Histogramm einer ausgewählten Spalte zur Erkundung "
            "ihrer Verteilung an."
        ),
        zh="显示所选列的直方图，以探索其分布。",
    )
    IMAGE_PREVIEW = "histogram_plot.png"

    SCHEMA = HistogramPlotSchema
    metadata: Dict[str, Any] = {
        "allowed_types": [Float, Integer, Categorical],
        "allowed_dtypes": [],
        "input_cardinality": {"exact": 1},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the HistogramPlotExplorer with binning and grouping options.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments. Recognized keys:
            nbins (int, optional): Number of bins to use. If None, Plotly
            chooses automatically. Defaults to None.
            histfunc (str, optional): Aggregation function applied to each bin.
            One of ``"count"``, ``"sum"``, ``"avg"``, ``"min"``, or
            ``"max"``. Defaults to ``"count"``.
            histnorm (str, optional): Normalization method. One of ``""``
            (counts), ``"percent"``, ``"probability"``, ``"density"``,
            or ``"probability density"``. Defaults to ``""`` (counts).
            weight_column (str, optional): Name of the numeric column the
            binning function aggregates in each bin. Defaults to None, which
            counts the rows of each bin.
            color_column (str, optional): Name of the column that colours
            the bars. Defaults to None.
            pattern_column (str, optional): Name of the column that gives
            the bars their pattern. Defaults to None.
            horizontal (bool, optional): Draw the bars from left to right.
            Defaults to False.
            bar_order (str, optional): Order of the bars of a categorical
            column. One of ``"data"``, ``"largest"`` or ``"smallest"``.
            Defaults to ``"data"``.
        """
        self.nbins: Union[int, None] = kwargs.get("nbins")
        self.histfunc: HistFunc = HistFunc(kwargs.get("histfunc"))
        self.histnorm: HistNorm = HistNorm(kwargs.get("histnorm"))
        self.weight_column: Optional[str] = kwargs.get("weight_column")
        self.color_column: Optional[str] = kwargs.get("color_column")
        self.pattern_column: Optional[str] = kwargs.get("pattern_column")
        self.horizontal: bool = bool(kwargs.get("horizontal", False))
        self.bar_order: BarOrder = BarOrder(kwargs.get("bar_order", "data"))
        super().__init__(**kwargs)

    def launch_exploration(self, dataset: "DashAIDataset", explorer_info: Explorer):
        """Generate a Plotly histogram for the selected column.

        The histogram is configured with the binning function, normalization,
        optional weight column, optional color grouping, and optional pattern
        grouping set during initialization. Exactly one primary column is
        supported. With a weight column the binning function aggregates that
        column in each bin; without one every bar is the row count of its bin.

        Parameters
        ----------
        dataset : DashAIDataset
            Dataset containing the selected column and any
            weight or grouping columns.
        explorer_info : Explorer
            Explorer record with column names and optional
            display name.

        Returns
        -------
        plotly.graph_objects.Figure
            An interactive histogram figure.

        Raises
        ------
        ValueError
            If the bars of a numeric column are asked to be sorted by size.
        """
        import plotly.express as px

        _df = dataset.to_pandas()
        columns = [col["columnName"] for col in explorer_info.columns]

        sorts = self.bar_order != BarOrder.DATA
        if sorts and not isinstance(dataset.types.get(columns[0]), Categorical):
            raise ValueError(
                f"The bars of the numeric column '{columns[0]}' follow its values, so "
                "they cannot be sorted by size. Choose a categorical column or keep "
                "the order of the data."
            )

        axes = (
            {"y": columns[0], "x": self.weight_column, "orientation": "h"}
            if self.horizontal
            else {"x": columns[0], "y": self.weight_column}
        )
        fig = px.histogram(
            _df,
            **axes,
            nbins=self.nbins,
            histnorm=self.histnorm.value or None,
            histfunc=self.histfunc.value,
            color=self.color_column,
            pattern_shape=self.pattern_column,
            title=f"Histogram of {columns[0]}",
        )

        if self.weight_column is not None:
            self._label_weighted_axis(fig)
        elif self.histfunc != HistFunc.COUNT:
            count_label = self.histnorm.value or HistFunc.COUNT.value
            size, size_axis = self._size_axis(fig)
            plotly_label = size_axis.title.text
            size_axis.title.text = count_label
            fig.for_each_trace(
                lambda trace: trace.update(
                    hovertemplate=trace.hovertemplate.replace(
                        f"{plotly_label}=%{{{size}}}", f"{count_label}=%{{{size}}}"
                    )
                )
            )

        if sorts:
            self._sort_bars(fig)

        if explorer_info.name is not None and explorer_info.name != "":
            fig.update_layout(title=f"{explorer_info.name}")

        return fig

    def _size_axis(self, fig: Any) -> Tuple[str, Any]:
        """Return the axis that measures the bars.

        Parameters
        ----------
        fig : plotly.graph_objects.Figure
            Histogram built with or without horizontal bars.

        Returns
        -------
        Tuple[str, Any]
            The letter of the axis and the axis itself.
        """
        if self.horizontal:
            return "x", fig.layout.xaxis
        return "y", fig.layout.yaxis

    def _sort_bars(self, fig: Any) -> None:
        """Sort the bars by their size, all colors and patterns together.

        Parameters
        ----------
        fig : plotly.graph_objects.Figure
            Histogram of a categorical column. The first bar is the one on the
            left, or the one on top when the bars are horizontal.
        """
        rises = (self.bar_order == BarOrder.SMALLEST) != self.horizontal
        update = fig.update_yaxes if self.horizontal else fig.update_xaxes
        update(
            type="category",
            categoryorder="total ascending" if rises else "total descending",
        )

    def _label_weighted_axis(self, fig: Any) -> None:
        """Replace the size labels plotly builds for a weighted histogram.

        Parameters
        ----------
        fig : plotly.graph_objects.Figure
            Histogram that measures the weight column. The title of that axis
            and the hover text of every trace get the label from
            ``weighted_axis_label``.
        """
        label = weighted_axis_label(
            self.histfunc, self.histnorm, str(self.weight_column)
        )
        size, size_axis = self._size_axis(fig)
        plotly_name = size_axis.title.text or ""
        size_axis.title.text = label
        for trace in fig.data:
            if trace.hovertemplate:
                trace.hovertemplate = trace.hovertemplate.replace(
                    f"{plotly_name}=%{{{size}}}", f"{label}=%{{{size}}}"
                )

    def save_notebook(
        self,
        __notebook_info__: Notebook,
        explorer_info: Explorer,
        save_path: "Path",
        result: Any,
    ) -> str:
        """Save the histogram figure to a JSON file on disk.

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
        """Load and return the saved histogram for the frontend.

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
