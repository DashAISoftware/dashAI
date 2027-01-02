from typing import TYPE_CHECKING, List, Union

from sklearn.impute import SimpleImputer as SimpleImputerOperation

from DashAI.back.converters.category.basic_preprocessing import (
    BasicPreprocessingConverter,
)
from DashAI.back.converters.sklearn_wrapper import SklearnWrapper
from DashAI.back.core.schema_fields import (
    Check,
    Eq,
    F,
    IsNull,
    Not,
    Relevance,
    bool_field,
    enum_field,
    float_field,
    int_field,
    labeled,
    none_type,
    schema_field,
    string_field,
    union_type,
)
from DashAI.back.core.schema_fields.base_schema import BaseSchema
from DashAI.back.core.utils import MultilingualString
from DashAI.back.preprocessing.structure_types import (
    BlockItem,
    StateItem,
    StructureDelta,
    type_fields,
)
from DashAI.back.types.categorical import Categorical
from DashAI.back.types.dashai_data_type import DashAIDataType
from DashAI.back.types.value_types import Float, Integer

if TYPE_CHECKING:
    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset


WHOLE_NUMBER = MultilingualString(
    en="Whole number",
    es="Número entero",
    pt="Número inteiro",
    de="Ganze Zahl",
    zh="整数",
)
DECIMAL_NUMBER = MultilingualString(
    en="Decimal number",
    es="Número decimal",
    pt="Número decimal",
    de="Dezimalzahl",
    zh="小数",
)
TEXT = MultilingualString(
    en="Text",
    es="Texto",
    pt="Texto",
    de="Text",
    zh="文本",
)
DEFAULT_FILL = MultilingualString(
    en='Default (0, or "missing_value" for text)',
    es='Predeterminado (0, o "missing_value" para texto)',
    pt='Padrão (0, ou "missing_value" para texto)',
    de='Standard (0, bei Text "missing_value")',
    zh='默认（0，文本为 "missing_value"）',
)


class SimpleImputerSchema(BaseSchema):
    """Schema for configuring the SimpleImputer converter.

    Wraps ``sklearn.impute.SimpleImputer`` and exposes strategy selection,
    fill value, copy behaviour, indicator stacking, and empty-feature
    handling as schema fields validated before being forwarded to the
    underlying scikit-learn estimator.
    """

    strategy: schema_field(
        enum_field(
            [
                "mean",
                "median",
                "most_frequent",
                "constant",
            ]
        ),
        "mean",
        description=MultilingualString(
            en="The imputation strategy.",
            es="La estrategia de imputación.",
            pt="A estratégia de imputação.",
            de="Die Imputationsstrategie.",
            zh="插补策略。",
        ),
        alias=MultilingualString(
            en="Strategy",
            es="Estrategia",
            pt="Estratégia",
            de="Strategie",
            zh="策略",
        ),
    )  # type: ignore
    fill_value: schema_field(
        none_type(
            union_type(
                labeled(int_field(), WHOLE_NUMBER),
                labeled(float_field(), DECIMAL_NUMBER),
                labeled(string_field(), TEXT),
            ),
            none_label=DEFAULT_FILL,
        ),
        None,
        description=MultilingualString(
            en="The value to replace missing values with.",
            es="El valor para reemplazar los valores faltantes.",
            pt="O valor para substituir os valores ausentes.",
            de="Der Wert zum Ersetzen fehlender Werte.",
            zh="用于替换缺失值的填充值。",
        ),
        alias=MultilingualString(
            en="Fill value",
            es="Valor de relleno",
            pt="Valor de preenchimento",
            de="Füllwert",
            zh="填充值",
        ),
    )  # type: ignore
    add_indicator: schema_field(
        bool_field(),
        False,
        description=MultilingualString(
            en="When enabled, a MissingIndicator transform is stacked onto the output.",
            es=("Cuando está activado, se apila un MissingIndicator sobre la salida."),
            pt=(
                "Quando ativado, uma transformação MissingIndicator é empilhada na "
                "saída."
            ),
            de=(
                "Wenn aktiviert, wird eine MissingIndicator-Transformation auf die "
                "Ausgabe gestapelt."
            ),
            zh="启用时，将 MissingIndicator 变换叠加到输出上。",
        ),
        alias=MultilingualString(
            en="Add missing indicator",
            es="Agregar indicador de faltantes",
            pt="Adicionar indicador de valores ausentes",
            de="Indikator für fehlende Werte hinzufügen",
            zh="添加缺失值指示器",
        ),
    )  # type: ignore
    keep_empty_features: schema_field(
        bool_field(),
        False,
        description=MultilingualString(
            en="When enabled, empty features are kept.",
            es="Cuando está activado, se conservan las características vacías.",
            pt="Quando ativado, as características vazias são mantidas.",
            de="Wenn aktiviert, werden leere Merkmale beibehalten.",
            zh="启用时保留空特征。",
        ),
        alias=MultilingualString(
            en="Keep empty features",
            es="Conservar características vacías",
            pt="Manter características vazias",
            de="Leere Merkmale behalten",
            zh="保留空特征",
        ),
    )  # type: ignore

    # scikit-learn reads `fill_value` only when the strategy is "constant" and
    # silently ignores it otherwise: with strategy="mean" and fill_value=99 it
    # imputes the mean and never says a word, so a value the user typed and
    # dashAI persisted is quietly discarded. And with strategy="constant" and
    # no fill value, sklearn substitutes 0 (or "missing_value" for object
    # columns) rather than asking. Both are stated here instead of nowhere,
    # which is where the dependency lived before: unlike the holdout seed, it
    # was not even mentioned in the field's description.
    #
    # The Check needs no strategy condition of its own: a check whose target a
    # relevance rule has marked irrelevant does not run, so this one applies
    # exactly when `fill_value` is meaningful.
    rules = [
        Relevance(
            "fill_value",
            when=Eq(F("strategy"), "constant"),
            effect="disable",
            reason=MultilingualString(
                en=(
                    "The fill value is only used by the “A fixed value” strategy; "
                    "the others compute the replacement from the data."
                ),
                es=(
                    "El valor de relleno solo lo usa la estrategia “Un valor fijo”; "
                    "las demás calculan el reemplazo a partir de los datos."
                ),
                pt=(
                    "O valor de preenchimento só é usado pela estratégia “Um valor "
                    "fixo”; as outras calculam a substituição a partir dos dados."
                ),
                de=(
                    "Der Füllwert wird nur von der Strategie “Ein fester Wert” "
                    "verwendet; die anderen berechnen den Ersatzwert aus den Daten."
                ),
                zh="填充值仅用于“固定值”策略；其他策略从数据中计算替换值。",
            ),
        ),
        Check(
            Not(IsNull(F("fill_value"))),
            id="simple_imputer.constant_needs_fill_value",
            targets=["fill_value"],
            message=MultilingualString(
                en=(
                    "The “A fixed value” strategy needs a fill value. Left empty, "
                    "missing values become 0 for numeric columns."
                ),
                es=(
                    "La estrategia “Un valor fijo” necesita un valor de relleno. Si se "
                    "deja vacío, los valores faltantes quedan en 0 en las columnas "
                    "numéricas."
                ),
                pt=(
                    "A estratégia “Um valor fixo” precisa de um valor de "
                    "preenchimento. Se ficar vazio, os valores ausentes tornam-se 0 "
                    "nas colunas numéricas."
                ),
                de=(
                    "Die Strategie “Ein fester Wert” benötigt einen Füllwert. Bleibt "
                    "er leer, werden fehlende Werte in numerischen Spalten zu 0."
                ),
                zh="“固定值”策略需要填充值。留空时，数值列的缺失值将变为 0。",
            ),
        ),
    ]


class SimpleImputer(
    BasicPreprocessingConverter, SklearnWrapper, SimpleImputerOperation
):
    """Fill missing values using a simple univariate per-column strategy.

    Each feature is imputed independently using one of four strategies:

    * ``"mean"``: replace missing values with the column mean (numeric only).
    * ``"median"``: replace with the column median (numeric only).
    * ``"most_frequent"``: replace with the most common value (works with
      strings and numeric data).
    * ``"constant"``: replace with a fixed ``fill_value`` supplied by the
      user.

    Columns with all-missing values are handled according to the
    ``keep_empty_features`` flag. When ``add_indicator=True``, a
    ``MissingIndicator`` binary matrix is stacked onto the output.

    Output typing preserves the original column type whenever the strategy
    does not perform arithmetic: ``"most_frequent"`` and ``"constant"`` only
    copy existing values, so the source type (Integer, Float, or
    Categorical) is kept. ``"mean"``/``"median"`` always produce ``Float64``,
    even when the statistic happens to be a whole number, so the output type
    follows from the params alone and never from the data.

    Wraps ``sklearn.impute.SimpleImputer``.

    References
    ----------
    - [1] https://scikit-learn.org/stable/modules/generated/sklearn.impute.SimpleImputer.html
    """

    SCHEMA = SimpleImputerSchema
    DESCRIPTION = MultilingualString(
        en=(
            "Univariate imputer for completing missing values with simple "
            "strategies. Replace missing values using a descriptive statistic "
            "(e.g. mean, median, or most frequent) along each column, or using "
            "a constant value."
        ),
        es=(
            "Imputador univariante para completar valores faltantes con "
            "estrategias simples. Reemplaza valores faltantes usando una "
            "estadística descriptiva (p. ej., media, mediana o más frecuente) "
            "por columna, o usando un valor constante."
        ),
        pt=(
            "Imputador univariado para completar valores ausentes com "
            "estratégias simples. Substitui valores ausentes usando uma "
            "estatística descritiva (p. ex., média, mediana ou moda) "
            "por coluna, ou usando um valor constante."
        ),
        de=(
            "Univariater Imputierer zum Vervollständigen fehlender Werte mit einfachen "
            "Strategien. Fehlende Werte werden durch eine deskriptive Statistik "
            "(z.B. Mittelwert, Median oder häufigster Wert) entlang jeder Spalte "
            "oder durch einen konstanten Wert ersetzt."
        ),
        zh=(
            "用于通过简单策略完成缺失值插补的单变量插补器。"
            "使用每列的描述性统计量（如均值、中位数或众数）或常数值替换缺失值。"
        ),
    )
    DISPLAY_NAME = MultilingualString(
        en="Simple Imputer",
        es="Imputador Simple",
        pt="Imputador Simples",
        de="Einfacher Imputierer",
        zh="简单插补器",
    )
    IMAGE_PREVIEW = "simple_imputer.png"

    metadata = {
        "allowed_types": [Float, Integer, Categorical],
        "allowed_dtypes": ["float64", "float32", "int64", "int32"],
    }

    def __init__(self, **kwargs):
        """Initialize the SimpleImputer converter.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments matching the converter's
            schema fields. Forwarded to the underlying scikit-learn class.
        """
        super().__init__(**kwargs)

    def fit(
        self, x: "DashAIDataset", y: Union["DashAIDataset", None] = None
    ) -> "SimpleImputer":
        """Fit the imputer, remembering the input column types.

        ``get_output_type`` needs them to preserve the original column type
        for the "most_frequent" and "constant" strategies.

        Parameters
        ----------
        x : DashAIDataset
            The input dataset to fit the imputer on.
        y : DashAIDataset, optional
            Ignored; present for API consistency.

        Returns
        -------
        SimpleImputer
            The fitted imputer instance (self).
        """
        if hasattr(x, "types") and x.types is not None:
            self._input_types = dict(x.types)
        return super().fit(x, y)

    def infer_output_columns(self, inputs: List[StateItem]) -> StructureDelta:
        """Estimate the output: the scope imputed in place, plus indicators.

        "most_frequent" and "constant" only copy existing values, so every
        column keeps its type; "mean" and "median" produce Float. With
        ``add_indicator``, one indicator column is added per column that had
        missing values during fit, a count only known after fit.

        Parameters
        ----------
        inputs : list of ColumnItem | BlockItem
            The dataset state items in this converter's scope.

        Returns
        -------
        StructureDelta
            The imputed inputs, plus an indicator block if requested.
        """
        import pyarrow as pa

        if self.strategy in ("most_frequent", "constant"):
            kept = list(inputs)
        else:
            type_name, dtype = type_fields(Float(arrow_type=pa.float64()))
            kept = [
                item.model_copy(update={"type": type_name, "dtype": dtype})
                for item in inputs
            ]
        added = []
        if self.add_indicator:
            type_name, dtype = type_fields(Integer(arrow_type=pa.int64()))
            added = [BlockItem(label="missingindicator_*", type=type_name, dtype=dtype)]
        return StructureDelta(kept=kept, added=added)

    def get_output_type(self, column_name: str = None) -> DashAIDataType:
        """Return the DashAI data type produced by this converter for a column.

        Parameters
        ----------
        column_name : str, optional
            The name of the output column. Defaults to None.

        Returns
        -------
        DashAIDataType
            ``Integer`` for the binary ``MissingIndicator`` columns appended
            when ``add_indicator=True``. Otherwise, the original column type
            for ``"most_frequent"``/``"constant"`` (no arithmetic is performed
            on the values), and a Float type backed by ``pyarrow.float64()``
            for ``"mean"``/``"median"``. The type never depends on the fitted
            statistics, so it can be known before fitting (see
            ``infer_output_columns``).
        """
        import pyarrow as pa

        if column_name and str(column_name).startswith("missingindicator_"):
            return Integer(arrow_type=pa.int64())

        input_types = getattr(self, "_input_types", None)
        input_type = input_types.get(column_name) if input_types else None

        if self.strategy in ("most_frequent", "constant"):
            if input_type is not None:
                return input_type
            return Float(arrow_type=pa.float64())

        return Float(arrow_type=pa.float64())
