from typing import TYPE_CHECKING, Dict, List, Union

from DashAI.back.converters.base_converter import BaseConverter
from DashAI.back.converters.category.basic_preprocessing import (
    BasicPreprocessingConverter,
)
from DashAI.back.core.schema_fields import enum_field, int_field, schema_field
from DashAI.back.core.schema_fields.base_schema import BaseSchema
from DashAI.back.core.utils import MultilingualString
from DashAI.back.types.dashai_data_type import DashAIDataType
from DashAI.back.types.value_types import Date, Float, Integer

if TYPE_CHECKING:
    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset

FREQUENCIES: Dict[str, str] = {
    "minute": "min",
    "hour": "h",
    "day": "D",
    "week": "W",
    "month": "MS",
    "quarter": "QS",
    "year": "YS",
}

FREQUENCY_LABELS: Dict[str, MultilingualString] = {
    "minute": MultilingualString(
        en="Minute", es="Minuto", pt="Minuto", de="Minute", zh="分钟"
    ),
    "hour": MultilingualString(en="Hour", es="Hora", pt="Hora", de="Stunde", zh="小时"),
    "day": MultilingualString(en="Day", es="Día", pt="Dia", de="Tag", zh="天"),
    "week": MultilingualString(
        en="Week", es="Semana", pt="Semana", de="Woche", zh="周"
    ),
    "month": MultilingualString(en="Month", es="Mes", pt="Mês", de="Monat", zh="月"),
    "quarter": MultilingualString(
        en="Quarter", es="Trimestre", pt="Trimestre", de="Quartal", zh="季度"
    ),
    "year": MultilingualString(en="Year", es="Año", pt="Ano", de="Jahr", zh="年"),
}

#: The layout the dates are written in when the column's own format would
#: write two periods of the grid as the same text, such as a date-only column
#: put on an hourly grid.
FULL_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

AGGREGATIONS: List[str] = ["mean", "sum", "median", "min", "max", "first", "last"]

FILLS: List[str] = ["none", "forward", "backward", "interpolate", "zero"]

FREQUENCY_LABELS: Dict[str, MultilingualString] = {
    "day": MultilingualString(
        en="Daily",
        es="Diaria",
        pt="Diária",
        de="Täglich",
        zh="每天",
    ),
    "week": MultilingualString(
        en="Weekly",
        es="Semanal",
        pt="Semanal",
        de="Wöchentlich",
        zh="每周",
    ),
    "month": MultilingualString(
        en="Monthly",
        es="Mensual",
        pt="Mensal",
        de="Monatlich",
        zh="每月",
    ),
    "quarter": MultilingualString(
        en="Quarterly",
        es="Trimestral",
        pt="Trimestral",
        de="Vierteljährlich",
        zh="每季度",
    ),
    "year": MultilingualString(
        en="Yearly",
        es="Anual",
        pt="Anual",
        de="Jährlich",
        zh="每年",
    ),
}

AGGREGATION_LABELS: Dict[str, MultilingualString] = {
    "mean": MultilingualString(
        en="Mean",
        es="Media",
        pt="Média",
        de="Mittelwert",
        zh="平均值",
    ),
    "sum": MultilingualString(
        en="Sum",
        es="Suma",
        pt="Soma",
        de="Summe",
        zh="总和",
    ),
    "median": MultilingualString(
        en="Median",
        es="Mediana",
        pt="Mediana",
        de="Median",
        zh="中位数",
    ),
    "min": MultilingualString(
        en="Minimum",
        es="Mínimo",
        pt="Mínimo",
        de="Minimum",
        zh="最小值",
    ),
    "max": MultilingualString(
        en="Maximum",
        es="Máximo",
        pt="Máximo",
        de="Maximum",
        zh="最大值",
    ),
    "first": MultilingualString(
        en="First value",
        es="Primer valor",
        pt="Primeiro valor",
        de="Erster Wert",
        zh="第一个值",
    ),
    "last": MultilingualString(
        en="Last value",
        es="Último valor",
        pt="Último valor",
        de="Letzter Wert",
        zh="最后一个值",
    ),
}

FILL_LABELS: Dict[str, MultilingualString] = {
    "none": MultilingualString(
        en="Leave empty",
        es="Dejar vacío",
        pt="Deixar vazio",
        de="Leer lassen",
        zh="留空",
    ),
    "forward": MultilingualString(
        en="Previous value",
        es="Valor anterior",
        pt="Valor anterior",
        de="Vorheriger Wert",
        zh="前一个值",
    ),
    "backward": MultilingualString(
        en="Next value",
        es="Valor siguiente",
        pt="Valor seguinte",
        de="Nächster Wert",
        zh="后一个值",
    ),
    "interpolate": MultilingualString(
        en="Linear interpolation",
        es="Interpolación lineal",
        pt="Interpolação linear",
        de="Lineare Interpolation",
        zh="线性插值",
    ),
    "zero": MultilingualString(
        en="Zero",
        es="Cero",
        pt="Zero",
        de="Null",
        zh="零",
    ),
}

EXACT_AGGREGATIONS: List[str] = ["sum", "min", "max", "first", "last"]


class TimeResamplerSchema(BaseSchema):
    """Schema for TimeResamplerConverter hyperparameters."""

    every: schema_field(
        int_field(ge=1),
        1,
        description=MultilingualString(
            en=(
                "How many units of the frequency one period spans: 5 with "
                "minute gives one row every 5 minutes, 2 with week one row "
                "every two weeks."
            ),
            es=(
                "Cuántas unidades de la frecuencia abarca un período: 5 con "
                "minuto da una fila cada 5 minutos, 2 con semana una fila "
                "cada dos semanas."
            ),
            pt=(
                "Quantas unidades da frequência um período abrange: 5 com "
                "minuto dá uma linha a cada 5 minutos, 2 com semana uma linha "
                "a cada duas semanas."
            ),
            de=(
                "Wie viele Einheiten der Frequenz ein Zeitraum umfasst: 5 mit "
                "Minute ergibt eine Zeile alle 5 Minuten, 2 mit Woche eine "
                "Zeile alle zwei Wochen."
            ),
            zh=(
                "一个时间段包含多少个频率单位：5 配合分钟表示每 5 分钟一行，"
                "2 配合周表示每两周一行。"
            ),
        ),
        alias=MultilingualString(
            en="Every",
            es="Cada",
            pt="A cada",
            de="Alle",
            zh="间隔",
        ),
    )  # type: ignore
    frequency: schema_field(
        enum_field(list(FREQUENCIES), labels=FREQUENCY_LABELS),
        "day",
        description=MultilingualString(
            en=(
                "The unit of the calendar grid to put the rows on: minute, "
                "hour, day, week, month, quarter or year. Together with "
                "'Every' it sets the length of one period."
            ),
            es=(
                "La unidad de la grilla de calendario sobre la que quedan las "
                "filas: minuto, hora, día, semana, mes, trimestre o año. Junto "
                "con 'Cada' fija el largo de un período."
            ),
            pt=(
                "A unidade da grade de calendário em que as linhas ficam: "
                "minuto, hora, dia, semana, mês, trimestre ou ano. Junto com "
                "'A cada' define a duração de um período."
            ),
            de=(
                "Die Einheit des Kalenderrasters für die Zeilen: Minute, "
                "Stunde, Tag, Woche, Monat, Quartal oder Jahr. Zusammen mit "
                "'Alle' legt sie die Länge eines Zeitraums fest."
            ),
            zh=(
                "行所落在的日历网格的单位：分钟、小时、天、周、月、季度或年。"
                "与“间隔”一起决定一个时间段的长度。"
            ),
        ),
        alias=MultilingualString(
            en="Frequency",
            es="Frecuencia",
            pt="Frequência",
            de="Frequenz",
            zh="频率",
        ),
    )  # type: ignore
    aggregation: schema_field(
        enum_field(AGGREGATIONS, labels=AGGREGATION_LABELS),
        "mean",
        description=MultilingualString(
            en=(
                "How several readings falling in the same period are reduced "
                "to the single value of that period."
            ),
            es=(
                "Cómo se reducen a un solo valor las varias mediciones que "
                "caen en el mismo período."
            ),
            pt=(
                "Como várias leituras que caem no mesmo período são "
                "reduzidas ao único valor desse período."
            ),
            de=(
                "Wie mehrere Messwerte desselben Zeitraums auf den einen Wert "
                "dieses Zeitraums reduziert werden."
            ),
            zh="将落在同一时间段内的多条读数归约为该时间段单一取值的方式。",
        ),
        alias=MultilingualString(
            en="Aggregation",
            es="Agregación",
            pt="Agregação",
            de="Aggregation",
            zh="聚合方式",
        ),
    )  # type: ignore
    fill: schema_field(
        enum_field(FILLS, labels=FILL_LABELS),
        "none",
        description=MultilingualString(
            en=(
                "What to write into a period the data never covered: nothing, "
                "the previous value, the next value, a straight line between "
                "the two, or zero."
            ),
            es=(
                "Qué escribir en un período que los datos nunca cubrieron: "
                "nada, el valor anterior, el valor siguiente, una recta entre "
                "ambos o cero."
            ),
            pt=(
                "O que escrever em um período que os dados nunca cobriram: "
                "nada, o valor anterior, o valor seguinte, uma reta entre os "
                "dois ou zero."
            ),
            de=(
                "Was in einen Zeitraum geschrieben wird, den die Daten nie "
                "abdecken: nichts, der vorherige Wert, der nächste Wert, eine "
                "Gerade dazwischen oder null."
            ),
            zh=(
                "对数据从未覆盖的时间段写入什么："
                "不写入、前一个值、后一个值、两者之间的直线插值，或零。"
            ),
        ),
        alias=MultilingualString(
            en="Fill gaps with",
            es="Rellenar huecos con",
            pt="Preencher lacunas com",
            de="Lücken füllen mit",
            zh="缺口填充方式",
        ),
    )  # type: ignore


class TimeResamplerConverter(BasicPreprocessingConverter, BaseConverter):
    """Put a dated table on a regular calendar grid, one row per period.

    Almost every forecasting model assumes the series it is given is a value
    per period with no period missing and none repeated. Real data rarely
    arrives that way: a shop closes on Sunday, a sensor drops out for two
    days, two readings land on the same afternoon. ARIMA and exponential
    smoothing read such a table by position, so a missing week silently
    shortens the calendar and every seasonal claim after it is wrong.

    This converter rebuilds the table on the grid the user names: a unit
    (minute, hour, day, week, month, quarter, year) and how many of them one
    period spans, so a sensor read every 5 minutes can be put on its own
    5-minute grid. Rows
    falling in the same period are reduced by the chosen aggregation, periods
    the data never covered appear as their own rows, and the fill setting
    decides what those rows hold. Leaving them empty is honest and refused by
    most models; carrying the previous value forward suits a stock level;
    interpolating suits a smooth physical measurement; zero suits a count of
    events that simply did not happen.

    The date column keeps its name and its format, so the result is still a
    dated table that a forecasting task and the exploration side can read.
    The one exception is a format too coarse for the grid, such as a
    date-only column put on an hourly grid: it would write several periods
    as the same text, so the dates are written with the time of day instead.
    Columns that are neither the date nor numeric are dropped, since there is
    no meaningful way to average a piece of text over a week.
    """

    SCHEMA = TimeResamplerSchema
    CHANGES_ROW_COUNT = True
    COLUMN_OPERATION = "rows"
    LEARNS_FROM_DATA = False
    DESCRIPTION = MultilingualString(
        en=(
            "Puts a dated table on a regular calendar grid: one row every N "
            "minutes, hours, days, weeks, months, quarters or years. Readings "
            "in the same period are "
            "aggregated, uncovered periods become rows of their own, and the "
            "chosen fill decides what those rows hold. Non numeric columns "
            "are dropped."
        ),
        es=(
            "Coloca una tabla con fechas sobre una grilla de calendario "
            "regular: una fila cada N minutos, horas, días, semanas, meses, "
            "trimestres o años. Las "
            "mediciones del mismo período se agregan, los períodos no "
            "cubiertos pasan a ser filas propias y el relleno elegido decide "
            "qué contienen. Las columnas no numéricas se descartan."
        ),
        pt=(
            "Coloca uma tabela com datas em uma grade de calendário regular: "
            "uma linha a cada N minutos, horas, dias, semanas, meses, "
            "trimestres ou anos. As leituras do "
            "mesmo período são agregadas, os períodos não cobertos viram "
            "linhas próprias e o preenchimento escolhido decide o que elas "
            "contêm. Colunas não numéricas são descartadas."
        ),
        de=(
            "Legt eine datierte Tabelle auf ein regelmäßiges Kalenderraster: "
            "eine Zeile alle N Minuten, Stunden, Tage, Wochen, Monate, "
            "Quartale oder Jahre. Messwerte "
            "desselben Zeitraums werden aggregiert, nicht abgedeckte "
            "Zeiträume werden zu eigenen Zeilen, und die gewählte Füllung "
            "bestimmt deren Inhalt. Nicht numerische Spalten entfallen."
        ),
        zh=(
            "将带日期的表格放到规则的日历网格上：每 N 分钟、小时、天、周、月、"
            "季度或年一行。同一时间段内的读数会被聚合，"
            "未被覆盖的时间段成为独立的行，并由所选填充方式决定其取值。"
            "非数值列会被丢弃。"
        ),
    )
    SHORT_DESCRIPTION = MultilingualString(
        en="Puts a dated table on a regular calendar grid.",
        es="Coloca una tabla con fechas en una grilla de calendario regular.",
        pt="Coloca uma tabela com datas em uma grade de calendário regular.",
        de="Legt eine datierte Tabelle auf ein regelmäßiges Kalenderraster.",
        zh="将带日期的表格放到规则的日历网格上。",
    )
    DISPLAY_NAME = MultilingualString(
        en="Time Resampler",
        es="Remuestreo Temporal",
        pt="Reamostragem Temporal",
        de="Zeitliches Resampling",
        zh="时间重采样",
    )

    metadata = {
        "allowed_types": [Date, Float, Integer],
        "allowed_dtypes": [],
    }

    def __init__(
        self,
        frequency: str = "day",
        aggregation: str = "mean",
        fill: str = "none",
        every: int = 1,
    ):
        """Initialise the converter with the grid, the aggregation and the fill.

        Parameters
        ----------
        frequency : str, optional
            The unit of the grid. One of ``"minute"``, ``"hour"``, ``"day"``,
            ``"week"``, ``"month"``, ``"quarter"``, ``"year"``. Defaults to
            ``"day"``.
        aggregation : str, optional
            How readings of the same period are reduced. One of
            ``"mean"``, ``"sum"``, ``"median"``, ``"min"``, ``"max"``,
            ``"first"``, ``"last"``. Defaults to ``"mean"``.
        fill : str, optional
            What an uncovered period holds. One of ``"none"``,
            ``"forward"``, ``"backward"``, ``"interpolate"``, ``"zero"``.
            Defaults to ``"none"``.
        every : int, optional
            How many units of ``frequency`` one period spans, at least 1.
            Defaults to 1.

        Raises
        ------
        ValueError
            If any setting is not one of its allowed values.
        """
        super().__init__()
        if frequency not in FREQUENCIES:
            raise ValueError(
                f"'frequency' must be one of {list(FREQUENCIES)}, got '{frequency}'."
            )
        if aggregation not in AGGREGATIONS:
            raise ValueError(
                f"'aggregation' must be one of {AGGREGATIONS}, got '{aggregation}'."
            )
        if fill not in FILLS:
            raise ValueError(f"'fill' must be one of {FILLS}, got '{fill}'.")
        if isinstance(every, bool) or not isinstance(every, int) or every < 1:
            raise ValueError(
                f"'every' must be an integer of at least 1, got {every!r}."
            )

        self.every = every
        self.frequency = frequency
        self.aggregation = aggregation
        self.fill = fill
        self._date_column = None
        self._date_format = None
        self._value_columns: List[str] = []
        self._integer_columns: List[str] = []
        self._output_types: Dict[str, DashAIDataType] = {}

    def fit(
        self, x: "DashAIDataset", y: Union["DashAIDataset", None] = None
    ) -> "TimeResamplerConverter":
        """Identify the date column and the numeric columns to aggregate.

        Parameters
        ----------
        x : DashAIDataset
            The scoped columns. Exactly one must be a ``Date``.
        y : DashAIDataset, optional
            Ignored. Defaults to None.

        Returns
        -------
        TimeResamplerConverter
            The fitted converter instance (self).

        Raises
        ------
        ValueError
            If the scope does not hold exactly one ``Date`` column.
        """
        from DashAI.back.types.date_utils import DEFAULT_DATE_FORMAT

        date_columns = [
            name for name in x.column_names if isinstance(x.types.get(name), Date)
        ]
        if len(date_columns) != 1:
            raise ValueError(
                "TimeResamplerConverter needs one Date column to build the "
                f"calendar grid from, got {len(date_columns)}."
            )

        self._date_column = date_columns[0]
        self._date_format = (
            getattr(x.types[self._date_column], "format", None) or DEFAULT_DATE_FORMAT
        )
        self._value_columns = [
            name
            for name in x.column_names
            if name != self._date_column
            and isinstance(x.types.get(name), (Float, Integer))
        ]
        self._integer_columns = [
            name
            for name in self._value_columns
            if isinstance(x.types.get(name), Integer)
        ]

        dropped = [
            name
            for name in x.column_names
            if name != self._date_column and name not in self._value_columns
        ]
        if dropped:
            print(
                "Warning: TimeResamplerConverter has no way to aggregate the "
                f"non numeric column(s) {', '.join(dropped)} over a period, "
                "so they are dropped."
            )
        return self

    def transform(
        self, x: "DashAIDataset", y: Union["DashAIDataset", None] = None
    ) -> "DashAIDataset":
        """Rebuild the table with one row per period of the chosen grid.

        Parameters
        ----------
        x : DashAIDataset
            The dataset to transform.
        y : DashAIDataset, optional
            Ignored. Defaults to None.

        Returns
        -------
        DashAIDataset
            The date column followed by the aggregated numeric columns, one
            row per period from the first date to the last, in chronological
            order.

        Raises
        ------
        ValueError
            If any row has no date, or if the dates do not match the format
            the column declares.
        """
        import pandas as pd
        import pyarrow as pa

        from DashAI.back.dataloaders.classes.dashai_dataset import to_dashai_dataset
        from DashAI.back.types.date_utils import parse_date_column

        frame = x.to_pandas()
        dates = parse_date_column(frame[self._date_column], self._date_format)

        undated = int(dates.isna().sum())
        if undated:
            raise ValueError(
                f"The date column holds {undated} row(s) with no date, so "
                "there is no period to put them in. Fill them in or drop "
                "those rows before resampling."
            )

        indexed = frame[self._value_columns].copy()
        indexed.index = dates
        resampled = indexed.sort_index().resample(self._rule())
        aggregated = (
            resampled.sum(min_count=1)
            if self.aggregation == "sum"
            else resampled.agg(self.aggregation)
        )
        aggregated = _fill_gaps(aggregated, self.fill)

        date_format = self._date_format
        written = aggregated.index.strftime(date_format)
        if written.duplicated().any():
            # The column's format cannot tell two periods of this grid apart,
            # e.g. "%Y-%m-%d" on an hourly grid: every hour of a day would be
            # written as the same date, and the result would hold the very
            # repeats it exists to remove.
            date_format = FULL_DATE_FORMAT
            written = aggregated.index.strftime(date_format)

        result = {self._date_column: written.tolist()}
        self._output_types = {
            self._date_column: Date(arrow_type=pa.string(), format=date_format)
        }
        for name in self._value_columns:
            values = aggregated[name]
            keeps_integer = (
                name in self._integer_columns
                and self.aggregation in EXACT_AGGREGATIONS
                and not values.isna().any()
            )
            result[name] = values.astype("int64") if keeps_integer else values
            self._output_types[name] = (
                Integer(arrow_type=pa.int64())
                if keeps_integer
                else Float(arrow_type=pa.float64())
            )

        return to_dashai_dataset(
            pd.DataFrame(result).reset_index(drop=True), types=self._output_types
        )

    def _rule(self) -> str:
        """The pandas alias of one period, such as ``"5min"`` or ``"2W"``."""
        alias = FREQUENCIES[self.frequency]
        return alias if self.every == 1 else f"{self.every}{alias}"

    def get_output_type(self, column_name: str = None) -> DashAIDataType:
        """Return the type of one column of the resampled table.

        Parameters
        ----------
        column_name : str, optional
            Name of the output column. Defaults to None.

        Returns
        -------
        DashAIDataType
            ``Date`` for the date column, ``Integer`` for an integer column
            that stayed exact through the aggregation and the fill, and
            ``Float`` for every other numeric column.
        """
        import pyarrow as pa

        if column_name in self._output_types:
            return self._output_types[column_name]
        return Float(arrow_type=pa.float64())


def _fill_gaps(aggregated, fill: str):
    """Write values into the periods the data never covered.

    Parameters
    ----------
    aggregated : pandas.DataFrame
        The resampled table, where an uncovered period is a row of ``NaN``.
    fill : str
        One of ``"none"``, ``"forward"``, ``"backward"``, ``"interpolate"``,
        ``"zero"``.

    Returns
    -------
    pandas.DataFrame
        The table with its gaps filled as asked.
    """
    if fill == "forward":
        return aggregated.ffill()
    if fill == "backward":
        return aggregated.bfill()
    if fill == "interpolate":
        return aggregated.interpolate(method="linear")
    if fill == "zero":
        return aggregated.fillna(0)
    return aggregated
