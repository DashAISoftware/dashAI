from typing import TYPE_CHECKING, Any, Dict, List

from DashAI.back.core.artifacts import Artifact, PlotlyArtifact
from DashAI.back.core.chart_theme import SURFACE_SCALE
from DashAI.back.core.schema_fields import (
    column_field,
    int_field,
    none_type,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer, Notebook
from DashAI.back.exploration.base_explorer import BaseExplorerSchema
from DashAI.back.exploration.relationship_explorer import RelationshipExplorer
from DashAI.back.types.categorical import Categorical
from DashAI.back.types.value_types import Float, Integer

if TYPE_CHECKING:
    from pathlib import Path

    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset


#: What an axis of the heatmap takes.
_AXIS_COLUMN = column_field(allowed_types=(Float, Integer, Categorical), scope="any")


class DensityHeatmapSchema(BaseExplorerSchema):
    """Schema for DensityHeatmapExplorer configuration.

    ``x_column`` and ``y_column`` are the columns on the two axes, each a
    column field. The rest controls the binning resolution of the 2-D density
    grid.  ``nbinsx`` sets
    the number of bins along the x-axis and ``nbinsy`` sets the number along the
    y-axis.  Leaving either value as ``None`` lets Plotly choose an automatic
    bin count based on the data range.  Increasing the bin count reveals finer
    detail in the joint distribution at the cost of sparser (noisier) bins when
    data are limited; decreasing it gives a smoother but coarser picture.
    """

    x_column: schema_field(
        _AXIS_COLUMN,
        None,
        description=MultilingualString(
            en="The column on the horizontal axis.",
            es="La columna del eje horizontal.",
            pt="A coluna do eixo horizontal.",
            de="Die Spalte auf der horizontalen Achse.",
            zh="横轴上的列。",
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
            en="The column on the vertical axis.",
            es="La columna del eje vertical.",
            pt="A coluna do eixo vertical.",
            de="Die Spalte auf der vertikalen Achse.",
            zh="纵轴上的列。",
        ),
        alias=MultilingualString(
            en="Y axis",
            es="Eje Y",
            pt="Eixo Y",
            de="Y-Achse",
            zh="Y 轴",
        ),
    )  # type: ignore
    nbinsx: schema_field(
        none_type(int_field(ge=1)),
        None,
        description=MultilingualString(
            en=("Number of bins along the x axis."),
            es=("Número de bins a lo largo del eje x."),
            pt=("Número de bins ao longo do eixo x."),
            de=("Anzahl der Klassen entlang der x-Achse."),
            zh="沿x轴的分箱数量。",
        ),
        alias=MultilingualString(
            en="Bins (x)", es="Bins (x)", pt="Bins (x)", de="Klassen (x)", zh="分箱(x)"
        ),
    )  # type: ignore
    nbinsy: schema_field(
        none_type(int_field(ge=1)),
        None,
        description=MultilingualString(
            en=("Number of bins along the y axis."),
            es=("Número de bins a lo largo del eje y."),
            pt=("Número de bins ao longo do eixo y."),
            de=("Anzahl der Klassen entlang der y-Achse."),
            zh="沿y轴的分箱数量。",
        ),
        alias=MultilingualString(
            en="Bins (y)", es="Bins (y)", pt="Bins (y)", de="Klassen (y)", zh="分箱(y)"
        ),
    )  # type: ignore


class DensityHeatmapExplorer(RelationshipExplorer):
    """Explorer that visualises the joint distribution of two columns as a 2-D heatmap.

    The explorer partitions the value range of each selected column into a
    regular grid of rectangular bins and colours each cell according to the count
    of data points that fall inside it.  Darker or warmer colours (depending on
    the colour scale) indicate regions of higher data density, making it easy to
    identify modes, concentration areas, and gaps in the joint distribution of
    the two variables.

    This visualisation is especially useful when there are too many data points
    for a scatter plot to remain legible.  It provides a non-parametric estimate
    of the joint density and reveals whether the relationship between the two
    columns is concentrated around a single peak, multimodal, or approximately
    uniform.

    The two columns are parameters: ``x_column`` maps to the x-axis and
    ``y_column`` to the y-axis.
    """

    DISPLAY_NAME = MultilingualString(
        en="Density Heatmap",
        es="Mapa de Calor de Densidad",
        pt="Mapa de Calor de Densidade",
        de="Dichte-Heatmap",
        zh="密度热图",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Returns a density heatmap for two selected columns to visualize the "
            "joint distribution."
        ),
        es=(
            "Devuelve un mapa de calor de densidad para dos columnas "
            "seleccionadas y visualizar su distribución conjunta."
        ),
        pt=(
            "Retorna um mapa de calor de densidade para duas colunas "
            "selecionadas para visualizar a distribuição conjunta."
        ),
        de=(
            "Gibt eine Dichte-Heatmap für zwei ausgewählte Spalten zurück, um "
            "die gemeinsame Verteilung zu visualisieren."
        ),
        zh="返回两个所选列的密度热图，以可视化联合分布。",
    )
    IMAGE_PREVIEW = "density_heatmap.png"

    SCHEMA = DensityHeatmapSchema
    metadata: Dict[str, Any] = {
        "allowed_dtypes": [],
        # No scope: the axes are the column fields x_column and y_column,
        # which declare the types they take.
        "input_cardinality": {"exact": 0},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the DensityHeatmapExplorer with optional bin counts.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments. Recognized keys:
            x_column (str): Name of the column on the x axis.
            y_column (str): Name of the column on the y axis.
            nbinsx (int, optional): Number of bins along the x axis.
            Defaults to None (auto).
            nbinsy (int, optional): Number of bins along the y axis.
            Defaults to None (auto).
        """
        self.x_column = kwargs.get("x_column")
        self.y_column = kwargs.get("y_column")
        self.nbinsx = kwargs.get("nbinsx")
        self.nbinsy = kwargs.get("nbinsy")
        super().__init__(**kwargs)

    def launch_exploration(self, dataset: "DashAIDataset", explorer_info: Explorer):
        """Generate a Plotly density heatmap of the two axis columns.

        Parameters
        ----------
        dataset : DashAIDataset
            The prepared dataset with the two axis columns.
        explorer_info : Explorer
            Explorer record with the optional display name.

        Returns
        -------
        plotly.graph_objects.Figure
            An interactive density heatmap figure.
        """
        import plotly.express as px

        _df = dataset.to_pandas()

        fig = px.density_heatmap(
            _df,
            x=self.x_column,
            y=self.y_column,
            nbinsx=self.nbinsx,
            nbinsy=self.nbinsy,
            color_continuous_scale=SURFACE_SCALE,
            title=f"Density Heatmap of {self.x_column} and {self.y_column}",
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
        """Save the density heatmap figure to a JSON file on disk.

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
        """Load and return the saved density heatmap for the frontend.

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
