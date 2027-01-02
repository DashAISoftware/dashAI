from DashAI.back.core.utils import MultilingualString
from DashAI.back.exploration.hierarchy_explorer import HierarchyExplorer
from DashAI.back.exploration.plotly_chart import in_lines


class SunburstExplorer(HierarchyExplorer):
    """Draw nested categories as rings around a center.

    Each selected column is a ring, and the angle of each piece is its share
    of the rows, or of the sum of a numeric column. It shows the levels more
    clearly than a treemap when there are few categories.
    """

    TRACE = "sunburst"
    CHART_NAME = "Sunburst Chart"
    part_name = staticmethod(in_lines)
    DISPLAY_NAME = MultilingualString(
        en="Sunburst Chart",
        es="Gráfico de Anillos",
        pt="Gráfico de Anéis",
        de="Sunburst-Diagramm",
        zh="旭日图",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Draws categories as rings, one ring per column. The size of each piece "
            "is its share of the rows or of the sum of a column. Select the "
            "categories from the inner ring to the outer one, and click a piece to "
            "look at it alone."
        ),
        es=(
            "Dibuja las categorías como anillos, un anillo por columna. El tamaño de "
            "cada trozo es su parte de las filas o de la suma de una columna. "
            "Selecciona las categorías del anillo interior al exterior, y haz clic en "
            "un trozo para verlo solo."
        ),
        pt=(
            "Desenha as categorias como anéis, um anel por coluna. O tamanho de cada "
            "pedaço é a sua parte das linhas ou da soma de uma coluna. Selecione as "
            "categorias do anel interior ao exterior e clique em um pedaço para vê-lo "
            "sozinho."
        ),
        de=(
            "Zeichnet Kategorien als Ringe, einen Ring pro Spalte. Die Größe jedes "
            "Stücks ist sein Anteil an den Zeilen oder an der Summe einer Spalte. "
            "Wählen Sie die Kategorien vom inneren zum äußeren Ring aus, und klicken "
            "Sie auf ein Stück, um es allein zu sehen."
        ),
        zh=(
            "将类别绘制为圆环，每列一个圆环。每一块的大小是它在行数或某列总和中"
            "所占的份额。请按从内环到外环的顺序选择类别，点击某一块可单独查看。"
        ),
    )
    IMAGE_PREVIEW = "sunburst.png"
