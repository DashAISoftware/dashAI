from enum import Enum
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from DashAI.back.core.artifacts import Artifact, PlotlyArtifact
from DashAI.back.core.schema_fields import (
    column_field,
    enum_field,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer, Notebook
from DashAI.back.exploration.base_explorer import (
    NON_NUMERIC_DTYPES,
    BaseExplorerSchema,
)
from DashAI.back.exploration.distribution_explorer import DistributionExplorer
from DashAI.back.types.categorical import Categorical
from DashAI.back.types.value_types import Float, Integer

if TYPE_CHECKING:
    from pathlib import Path

    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset


class ECDFNorm(Enum):
    NONE = "none"
    PERCENT = "percent"
    PROBABILITY = "probability"


class ECDFPlotSchema(BaseExplorerSchema):
    """Schema for ECDFPlotExplorer configuration.

    Controls grouping, faceting, and the normalisation of the y-axis.
    ``color_column`` splits the ECDF into separate colour-coded traces for each
    distinct value of the chosen column, making it easy to compare distributions
    across groups on the same axes.  ``facet_col`` and ``facet_row`` create a
    grid of subplots, one per category, for column wise and row wise faceting
    respectively.

    ``ecdf_norm`` sets how the y-axis is scaled: ``"probability"`` maps the
    y-axis to [0, 1] and is the most common choice for comparing shapes across
    groups; ``"percent"`` scales it to [0, 100]; ``"none"`` shows the raw
    cumulative count.
    """

    color_column: schema_field(
        column_field(required=False, scope="any"),
        None,
        description=MultilingualString(
            en=(
                "Optional. The column that splits each curve by its values, one "
                "colored curve per value. It may also be one of the selected columns."
            ),
            es=(
                "Opcional. La columna que divide cada curva según sus valores, una "
                "curva de un color por valor. Puede ser también una de las columnas "
                "seleccionadas."
            ),
            pt=(
                "Opcional. A coluna que divide cada curva pelos seus valores, uma "
                "curva de uma cor por valor. Também pode ser uma das colunas "
                "selecionadas."
            ),
            de=(
                "Optional. Die Spalte, die jede Kurve nach ihren Werten aufteilt, eine "
                "farbige Kurve pro Wert. Sie kann auch eine der ausgewählten Spalten "
                "sein."
            ),
            zh="可选。按其取值拆分每条曲线的列，每个值一条不同颜色的曲线。它也可以是所选列之一。",
        ),
        alias=MultilingualString(
            en="Curve color",
            es="Color de las curvas",
            pt="Cor das curvas",
            de="Kurvenfarbe",
            zh="曲线颜色",
        ),
    )  # type: ignore
    facet_col: schema_field(
        column_field(required=False, scope="any"),
        None,
        description=MultilingualString(
            en=(
                "Optional. The column whose values split the ECDF into side by side "
                "plots, one per value. It may also be one of the selected columns."
            ),
            es=(
                "Opcional. La columna cuyos valores dividen el ECDF en gráficos lado a "
                "lado, uno por valor. Puede ser también una de las columnas "
                "seleccionadas."
            ),
            pt=(
                "Opcional. A coluna cujos valores dividem o ECDF em gráficos lado a "
                "lado, um por valor. Também pode ser uma das colunas selecionadas."
            ),
            de=(
                "Optional. Die Spalte, deren Werte das ECDF in nebeneinanderliegende "
                "Diagramme aufteilen, eines pro Wert. Sie kann auch eine der "
                "ausgewählten Spalten sein."
            ),
            zh="可选。按其值将ECDF拆分为并排子图的列，每个值一个子图。它也可以是所选列之一。",
        ),
        alias=MultilingualString(
            en="Facet column",
            es="Facetear por columnas",
            pt="Facetar por colunas",
            de="Facettenspalte",
            zh="分面列",
        ),
    )  # type: ignore
    facet_row: schema_field(
        column_field(required=False, scope="any"),
        None,
        description=MultilingualString(
            en=(
                "Optional. The column whose values split the ECDF into stacked plots, "
                "one per value. It may also be one of the selected columns."
            ),
            es=(
                "Opcional. La columna cuyos valores dividen el ECDF en gráficos "
                "apilados, uno por valor. Puede ser también una de las columnas "
                "seleccionadas."
            ),
            pt=(
                "Opcional. A coluna cujos valores dividem o ECDF em gráficos "
                "empilhados, um por valor. Também pode ser uma das colunas "
                "selecionadas."
            ),
            de=(
                "Optional. Die Spalte, deren Werte das ECDF in untereinanderliegende "
                "Diagramme aufteilen, eines pro Wert. Sie kann auch eine der "
                "ausgewählten Spalten sein."
            ),
            zh="可选。按其值将ECDF拆分为上下排列子图的列，每个值一个子图。它也可以是所选列之一。",
        ),
        alias=MultilingualString(
            en="Facet row",
            es="Facetear por filas",
            pt="Facetar por linhas",
            de="Facettenzeile",
            zh="分面行",
        ),
    )  # type: ignore
    ecdf_norm: schema_field(
        enum_field([e.value for e in ECDFNorm]),
        ECDFNorm.PROBABILITY.value,
        description=MultilingualString(
            en=("Type of normalization used for the ECDF plot."),
            es=("Tipo de normalización usada en el gráfico ECDF."),
            pt=("Tipo de normalização usada no gráfico ECDF."),
            de=("Normalisierungstyp für das ECDF-Diagramm."),
            zh="ECDF图使用的归一化类型。",
        ),
        alias=MultilingualString(
            en="ECDF normalization",
            es="Normalización ECDF",
            pt="Normalização ECDF",
            de="ECDF-Normalisierung",
            zh="ECDF归一化",
        ),
    )  # type: ignore


class ECDFPlotExplorer(DistributionExplorer):
    """Explorer that creates an Empirical Cumulative Distribution Function (ECDF) plot.

    The ECDF is a non-parametric, step-function estimate of the cumulative
    distribution of a numeric variable.  For each unique observed value x, the
    y-coordinate gives the proportion (or count, depending on normalisation) of
    data points that are less than or equal to x.  Because it uses the actual
    data without binning, the ECDF preserves every observation and does not
    require a choice of bandwidth or bin width.

    The plot reveals the full shape of a distribution: a steep rise in a region
    indicates many observations concentrated there, while a flat segment
    indicates few observations.  Comparing ECDFs for two groups on the same axes
    immediately shows differences in median, spread, and tail behaviour.

    Use this explorer when you need a precise, assumption-free view of a
    distribution, or to compare distributions across subgroups without the
    distortion that binning can introduce in histograms.
    """

    DISPLAY_NAME = MultilingualString(
        en="Empirical Cumulative Distribution Plot",
        es="Gráfico ECDF (Distribución Acumulada Empírica)",
        pt="Gráfico ECDF",
        de="Empirisches Kumulatives Verteilungsdiagramm",
        zh="经验累积分布函数图",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Nonparametric plot showing the proportion or count of "
            "observations at or below each unique value. Missing values are not "
            "counted."
        ),
        es=(
            "Gráfico no paramétrico que muestra la proporción o el conteo de "
            "observaciones menores o iguales a cada valor único. Los valores "
            "faltantes no se cuentan."
        ),
        pt=(
            "Gráfico não paramétrico que mostra a proporção ou a contagem de "
            "observações menores ou iguais a cada valor único. Os valores "
            "ausentes não são contados."
        ),
        de=(
            "Nichtparametrisches Diagramm, das den Anteil oder die Anzahl der "
            "Beobachtungen zeigt, die höchstens so groß wie jeder eindeutige Wert "
            "sind. Fehlende Werte werden nicht gezählt."
        ),
        zh="非参数图，显示小于或等于每个唯一值的观测比例或计数。缺失值不计入。",
    )
    IMAGE_PREVIEW = "ecdf_plot.png"

    SCHEMA = ECDFPlotSchema
    metadata: Dict[str, Any] = {
        "allowed_types": [Float, Integer, Categorical],
        "allowed_dtypes": [],
        "non_allowed_dtypes": NON_NUMERIC_DTYPES,
        "input_cardinality": {"min": 1},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the ECDFPlotExplorer with coloring, faceting, and normalization.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments. Recognized keys:
            color_column (str, optional): Name of the column that splits the
            ECDF into color-coded traces. Defaults to None.
            facet_col (str, optional): Name of the column whose values create
            column wise subplot facets. Defaults to None.
            facet_row (str, optional): Name of the column whose values create
            row wise subplot facets. Defaults to None.
            ecdf_norm (str, optional): Y-axis normalization. One of ``"none"``
            (cumulative count), ``"percent"``, or ``"probability"``.
            Defaults to ``"probability"``.
        """
        self.color_column: Optional[str] = kwargs.get("color_column")
        self.facet_col: Optional[str] = kwargs.get("facet_col")
        self.facet_row: Optional[str] = kwargs.get("facet_row")
        self.ecdf_norm: ECDFNorm = ECDFNorm(kwargs.get("ecdf_norm"))
        super().__init__(**kwargs)

    def launch_exploration(self, dataset: "DashAIDataset", explorer_info: Explorer):
        """Generate a Plotly empirical cumulative distribution function (ECDF) plot.

        With one column, the ECDF is plotted for that column. With multiple columns,
        each column is rendered as a separate ECDF trace. Optional color coding,
        column facets, and row facets are applied when configured. A row without
        a value in a column is not an observation of that column, so the curve
        leaves it out and ends at the whole.

        Parameters
        ----------
        dataset : DashAIDataset
            Dataset containing the selected numeric columns
            and any grouping or faceting columns.
        explorer_info : Explorer
            Explorer record with column names and optional
            display name.

        Returns
        -------
        plotly.graph_objects.Figure
            An interactive ECDF figure.
        """
        import plotly.express as px

        _df = dataset.to_pandas()
        columns = [col["columnName"] for col in explorer_info.columns]

        groups = list(
            dict.fromkeys(
                name
                for name in (self.color_column, self.facet_col, self.facet_row)
                if name is not None
            )
        )
        color = self.color_column
        if len(columns) == 1:
            value = columns[0]
            observed = _df.dropna(subset=[value])
        else:
            variable, value = (
                f"_{name}" if name in groups else name for name in ("variable", "value")
            )
            color = color or variable
            observed = _df.melt(
                id_vars=groups,
                value_vars=[name for name in columns if name not in groups] or columns,
                var_name=variable,
                value_name=value,
            ).dropna(subset=[value])

        fig = px.ecdf(
            observed,
            x=value,
            color=color,
            facet_col=self.facet_col,
            facet_row=self.facet_row,
            ecdfnorm=(
                self.ecdf_norm.value if self.ecdf_norm is not ECDFNorm.NONE else None
            ),
            title=(
                f"ECDF Plot of {len(columns)} columns"
                if len(columns) > 1
                else f"ECDF Plot of {columns[0]}"
            ),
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
        """Save the ECDF figure to a JSON file on disk.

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
        """Load and return the saved ECDF plot for the frontend.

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
