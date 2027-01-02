from DashAI.back.core.utils import MultilingualString
from DashAI.back.exploration.hierarchy_explorer import HierarchyExplorer


class TreemapExplorer(HierarchyExplorer):
    """Draw nested categories as rectangles inside rectangles.

    The area of each rectangle is its share of the rows, or of the sum of a
    numeric column. Rectangles use the space better than rings, so a treemap
    is the best choice when there are many categories.
    """

    TRACE = "treemap"
    CHART_NAME = "Treemap"
    DISPLAY_NAME = MultilingualString(
        en="Treemap",
        es="Mapa de Árbol",
        pt="Mapa de Árvore",
        de="Treemap",
        zh="矩形树图",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Draws categories as rectangles inside other rectangles. The area of each "
            "one is its share of the rows or of the sum of a column. Select the "
            "categories from the most general to the most specific, and click a "
            "rectangle to look inside it."
        ),
        es=(
            "Dibuja las categorías como rectángulos dentro de otros rectángulos. El "
            "área de cada uno es su parte de las filas o de la suma de una columna. "
            "Selecciona las categorías de la más general a la más específica, y haz "
            "clic en un rectángulo para ver lo que contiene."
        ),
        pt=(
            "Desenha as categorias como retângulos dentro de outros retângulos. A "
            "área de cada um é a sua parte das linhas ou da soma de uma coluna. "
            "Selecione as categorias da mais geral à mais específica e clique em um "
            "retângulo para ver o que ele contém."
        ),
        de=(
            "Zeichnet Kategorien als Rechtecke in anderen Rechtecken. Die Fläche jedes "
            "Rechtecks ist sein Anteil an den Zeilen oder an der Summe einer Spalte. "
            "Wählen Sie die Kategorien von der allgemeinsten bis zur genauesten aus, "
            "und klicken Sie auf ein Rechteck, um hineinzusehen."
        ),
        zh=(
            "将类别绘制为嵌套的矩形。每个矩形的面积是它在行数或某列总和中所占的份额。"
            "请按从最概括到最具体的顺序选择类别，点击矩形可查看其内部。"
        ),
    )
    IMAGE_PREVIEW = "treemap.png"
