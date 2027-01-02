"""Parameters that several chart explorers declare the same way."""

from typing import Any

from DashAI.back.core.schema_fields import (
    bool_field,
    column_field,
    int_field,
    none_type,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.types.categorical import Categorical
from DashAI.back.types.value_types import Float, Integer


def value_column_field() -> Any:
    """Return the field of the column that sizes the parts of a chart.

    Returns
    -------
    Any
        An optional numeric column field.
    """
    return schema_field(
        column_field(allowed_types=(Float, Integer), required=False, scope="any"),
        None,
        description=MultilingualString(
            en=(
                "Optional. A numeric column that is added up to get the size of each "
                "part. Leave it empty to count the rows. It cannot have negative "
                "values."
            ),
            es=(
                "Opcional. Una columna numérica que se suma para obtener el tamaño de "
                "cada parte. Déjala vacía para contar las filas. No puede tener "
                "valores negativos."
            ),
            pt=(
                "Opcional. Uma coluna numérica que é somada para obter o tamanho de "
                "cada parte. Deixe vazia para contar as linhas. Não pode ter valores "
                "negativos."
            ),
            de=(
                "Optional. Eine numerische Spalte, deren Summe die Größe jedes Teils "
                "ergibt. Leer lassen, um die Zeilen zu zählen. Sie darf keine "
                "negativen Werte enthalten."
            ),
            zh="可选。对该数值列求和以得到每个部分的大小。留空则统计行数。不能包含负值。",
        ),
        alias=MultilingualString(
            en="Value column",
            es="Columna de valor",
            pt="Coluna de valor",
            de="Wertspalte",
            zh="数值列",
        ),
    )


def group_column_field() -> Any:
    """Return the field of the column that splits a chart into groups.

    Returns
    -------
    Any
        An optional categorical column field.
    """
    return schema_field(
        column_field(allowed_types=(Categorical,), required=False, scope="any"),
        None,
        description=MultilingualString(
            en=(
                "Optional. A categorical column that splits the rows into groups, one "
                "shape and one color per value. Without it, all the rows are drawn "
                "together."
            ),
            es=(
                "Opcional. Una columna categórica que divide las filas en grupos, una "
                "forma y un color por valor. Sin ella, todas las filas se dibujan "
                "juntas."
            ),
            pt=(
                "Opcional. Uma coluna categórica que divide as linhas em grupos, uma "
                "forma e uma cor por valor. Sem ela, todas as linhas são desenhadas "
                "juntas."
            ),
            de=(
                "Optional. Eine kategorische Spalte, die die Zeilen in Gruppen "
                "aufteilt, eine Form und eine Farbe pro Wert. Ohne sie werden alle "
                "Zeilen zusammen gezeichnet."
            ),
            zh=(
                "可选。将行划分为若干组的类别列，每个值一个形状和一种颜色。"
                "不设置时，所有行会一起绘制。"
            ),
        ),
        alias=MultilingualString(
            en="Group column",
            es="Columna de grupo",
            pt="Coluna de grupo",
            de="Gruppenspalte",
            zh="分组列",
        ),
    )


def point_color_field() -> Any:
    """Return the field of the column that colors the points of a chart.

    Returns
    -------
    Any
        An optional column field of any type.
    """
    return schema_field(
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
    )


def cells_field() -> Any:
    """Return the field with the number of cells per axis of a grid.

    Returns
    -------
    Any
        An optional integer field.
    """
    return schema_field(
        none_type(int_field(ge=2, le=200)),
        None,
        description=MultilingualString(
            en=(
                "Optional. Number of cells each axis is divided into, from 2 to 200. "
                "Leave it empty to choose it from the number of rows. More cells show "
                "more detail but leave more of them without data."
            ),
            es=(
                "Opcional. Cantidad de celdas en que se divide cada eje, de 2 a 200. "
                "Déjala vacía para elegirla según la cantidad de filas. Más celdas "
                "muestran más detalle, pero dejan más de ellas sin datos."
            ),
            pt=(
                "Opcional. Quantidade de células em que cada eixo é dividido, de 2 a "
                "200. Deixe vazia para escolhê-la pela quantidade de linhas. Mais "
                "células mostram mais detalhe, mas deixam mais delas sem dados."
            ),
            de=(
                "Optional. Anzahl der Zellen, in die jede Achse aufgeteilt wird, von 2 "
                "bis 200. Leer lassen, um sie aus der Anzahl der Zeilen zu bestimmen. "
                "Mehr Zellen zeigen mehr Details, lassen aber mehr davon ohne Daten."
            ),
            zh=(
                "可选。每个坐标轴划分的单元格数量，从2到200。留空则根据行数自动选择。"
                "单元格越多，细节越多，但没有数据的单元格也越多。"
            ),
        ),
        alias=MultilingualString(
            en="Cells per axis",
            es="Celdas por eje",
            pt="Células por eixo",
            de="Zellen pro Achse",
            zh="每轴单元格数",
        ),
    )


def horizontal_field() -> Any:
    """Return the switch that lays a chart on its side.

    Returns
    -------
    Any
        A boolean field, off by default.
    """
    return schema_field(
        bool_field(),
        False,
        description=MultilingualString(
            en="Draws the values from left to right, which leaves room for long names.",
            es=(
                "Dibuja los valores de izquierda a derecha, lo que deja espacio para "
                "nombres largos."
            ),
            pt=(
                "Desenha os valores da esquerda para a direita, o que deixa espaço "
                "para nomes longos."
            ),
            de=(
                "Zeichnet die Werte von links nach rechts, was Platz für lange Namen "
                "lässt."
            ),
            zh="从左到右绘制数值，为较长的名称留出空间。",
        ),
        alias=MultilingualString(
            en="Horizontal plot",
            es="Gráfico horizontal",
            pt="Gráfico horizontal",
            de="Horizontales Diagramm",
            zh="水平图",
        ),
    )
