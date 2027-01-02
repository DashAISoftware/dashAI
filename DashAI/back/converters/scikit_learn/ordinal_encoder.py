from typing import TYPE_CHECKING, Union

from sklearn.preprocessing import OrdinalEncoder as OrdinalEncoderOperation

from DashAI.back.api.utils import cast_string_to_type
from DashAI.back.converters.category.encoding import EncodingConverter
from DashAI.back.converters.drop_source_columns import (
    AddColumnsConverterSchema,
    split_converter_params,
)
from DashAI.back.converters.scikit_learn.category_order import (
    AUTO,
    custom_orders,
    sorted_categories,
)
from DashAI.back.converters.sklearn_wrapper import SklearnWrapper
from DashAI.back.core.schema_fields import (
    enum_field,
    float_field,
    int_field,
    labeled,
    none_type,
    schema_field,
    string_field,
    union_type,
)
from DashAI.back.core.schema_fields.union_labels import (
    MIN_FREQUENCY_COUNT,
    MIN_FREQUENCY_FRACTION,
    NO_MINIMUM,
)
from DashAI.back.core.schema_fields.utils import schema_placeholder_defaults
from DashAI.back.core.utils import MultilingualString
from DashAI.back.types.categorical import Categorical
from DashAI.back.types.dashai_data_type import DashAIDataType
from DashAI.back.types.value_types import Integer

if TYPE_CHECKING:
    import pandas as pd

    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset

INTEGER_CODE = MultilingualString(
    en="Integer code",
    es="Código entero",
    pt="Código inteiro",
    de="Ganzzahliger Code",
    zh="整数编码",
)
NO_UNKNOWN_VALUE = MultilingualString(
    en="None (unknown categories raise an error)",
    es="Ninguno (las categorías desconocidas dan error)",
    pt="Nenhum (categorias desconhecidas geram erro)",
    de="Keiner (unbekannte Kategorien lösen einen Fehler aus)",
    zh="无（未知类别时报错）",
)


class OrdinalEncoderSchema(AddColumnsConverterSchema):
    """Schema for OrdinalEncoder hyperparameters.

    Configures the category ordering, output dtype, unknown-value handling,
    and infrequent-category grouping for sklearn's ``OrdinalEncoder``. The
    ``handle_unknown`` field determines whether an unseen category at
    transform time raises an error or is replaced by a sentinel value
    specified in ``unknown_value``.
    """

    categories: schema_field(
        string_field(),
        AUTO,
        description=MultilingualString(
            en=(
                "The order of the categories. Write auto for the alphabetical "
                "order, or all the categories from the lowest to the highest, "
                "separated by commas: light, medium, heavy. For several columns, "
                "name each one and separate them with semicolons: size: small, "
                "large; weight: light, heavy. A column without a name here takes "
                "the alphabetical order."
            ),
            es=(
                "El orden de las categorías. Escriba auto para el orden "
                "alfabético, o todas las categorías de la más baja a la más alta, "
                "separadas por comas: liviano, medio, pesado. Para varias "
                "columnas, nombre cada una y sepárelas con punto y coma: tamaño: "
                "chico, grande; peso: liviano, pesado. Una columna que no se "
                "nombra aquí toma el orden alfabético."
            ),
            pt=(
                "A ordem das categorias. Escreva auto para a ordem alfabética, ou "
                "todas as categorias da mais baixa à mais alta, separadas por "
                "vírgulas: leve, médio, pesado. Para várias colunas, indique o "
                "nome de cada uma e separe com ponto e vírgula: tamanho: pequeno, "
                "grande; peso: leve, pesado. Uma coluna sem nome aqui usa a ordem "
                "alfabética."
            ),
            de=(
                "Die Reihenfolge der Kategorien. Schreiben Sie auto für die "
                "alphabetische Reihenfolge oder alle Kategorien von der niedrigsten "
                "zur höchsten, durch Kommas getrennt: leicht, mittel, schwer. Bei "
                "mehreren Spalten nennen Sie jede Spalte und trennen sie mit "
                "Semikolons: Größe: klein, groß; Gewicht: leicht, schwer. Eine "
                "Spalte, die hier nicht genannt wird, erhält die alphabetische "
                "Reihenfolge."
            ),
            zh=(
                "类别的顺序。填写 auto 表示按字母顺序，或从低到高写出所有类别，"
                "用英文逗号分隔：light, medium, heavy。有多列时，写出每列的名称，"
                "并用英文分号分隔：size: small, large; weight: light, heavy。"
                "此处未写出的列按字母顺序排列。"
            ),
        ),
        alias=MultilingualString(
            en="Categories",
            es="Categorías",
            pt="Categorias",
            de="Kategorien",
            zh="类别",
        ),
    )  # type: ignore
    dtype: schema_field(
        enum_field(["int32", "int64"]),
        "int64",
        description=MultilingualString(
            en="Desired dtype of output.",
            es="Tipo de dato de salida deseado.",
            pt="Tipo de dado de saída desejado.",
            de="Gewünschter Datentyp der Ausgabe.",
            zh="所需的输出数据类型。",
        ),
        alias=MultilingualString(
            en="Output data type",
            es="Tipo de datos de salida",
            pt="Tipo de dados de saída",
            de="Ausgabedatentyp",
            zh="输出数据类型",
        ),
    )  # type: ignore
    handle_unknown: schema_field(
        enum_field(["error", "use_encoded_value"]),
        # Strict, as the notebook uses it: there it may be fitted on a subset
        # of rows and applied to all of them, and what it writes is saved. A
        # session treats an unseen category instead (``SESSION_PARAMS``).
        "error",
        description=MultilingualString(
            en=(
                "Whether to raise an error or use a specific encoded value when "
                "an unknown category is seen."
            ),
            es=(
                "Si se debe lanzar un error o usar un valor codificado específico "
                "cuando se vea una categoría desconocida."
            ),
            pt=(
                "Se deve lançar um erro ou usar um valor codificado específico "
                "quando uma categoria desconhecida for encontrada."
            ),
            de=(
                "Ob ein Fehler ausgelöst oder ein spezifischer kodierter Wert verwendet"
                "werden soll, "
                "wenn eine unbekannte Kategorie gesehen wird."
            ),
            zh="遇到未知类别时是报错还是使用特定的编码值。",
        ),
        alias=MultilingualString(
            en="Unknown category handling",
            es="Manejo de categorías desconocidas",
            pt="Tratamento de categorias desconhecidas",
            de="Umgang mit unbekannten Kategorien",
            zh="未知类别处理方式",
        ),
    )  # type: ignore
    unknown_value: schema_field(
        # sklearn wants an actual number here, or nan. The old enum offered the
        # type names "int" and "np.nan" as if they were values: "np.nan" was
        # translated by cast_string_to_type, but "int" reached sklearn as the
        # class `int` and was rejected. A user needs to type the sentinel
        # integer, so the int branch is a real number field now.
        none_type(
            union_type(labeled(int_field(), INTEGER_CODE), enum_field(["np.nan"])),
            none_label=NO_UNKNOWN_VALUE,
        ),
        None,
        description=MultilingualString(
            en="The value to use for unknown categories.",
            es="El valor a usar para categorías desconocidas.",
            pt="O valor a usar para categorias desconhecidas.",
            de="Der Wert für unbekannte Kategorien.",
            zh="用于未知类别的值。",
        ),
        alias=MultilingualString(
            en="Unknown category value",
            es="Valor para categorías desconocidas",
            pt="Valor para categorias desconhecidas",
            de="Wert für unbekannte Kategorien",
            zh="未知类别的编码值",
        ),
    )  # type: ignore
    # Added in version 1.3
    min_frequency: schema_field(
        none_type(
            union_type(
                labeled(int_field(ge=1), MIN_FREQUENCY_COUNT),
                labeled(float_field(gt=0.0, lt=1.0), MIN_FREQUENCY_FRACTION),
            ),
            none_label=NO_MINIMUM,
        ),
        None,
        description=MultilingualString(
            en="Minimum frequency of a category to be considered as frequent.",
            es="Frecuencia mínima para considerar una categoría como frecuente.",
            pt="Frequência mínima para considerar uma categoria como frequente.",
            de="Mindesthäufigkeit einer Kategorie, um als häufig betrachtet zu werden.",
            zh="将类别视为频繁类别的最低频率。",
        ),
        alias=MultilingualString(
            en="Minimum frequency",
            es="Frecuencia mínima",
            pt="Frequência mínima",
            de="Mindesthäufigkeit",
            zh="最小频率",
        ),
    )  # type: ignore
    # Added in version 1.3
    max_categories: schema_field(
        none_type(int_field(ge=1)),
        None,
        description=MultilingualString(
            en="Maximum number of categories to encode.",
            es="Número máximo de categorías a codificar.",
            pt="Número máximo de categorias a codificar.",
            de="Maximale Anzahl der zu kodierenden Kategorien.",
            zh="要编码的最大类别数。",
        ),
        alias=MultilingualString(
            en="Maximum categories",
            es="Máximo de categorías",
            pt="Máximo de categorias",
            de="Maximale Kategorienanzahl",
            zh="最大类别数",
        ),
    )  # type: ignore


class OrdinalEncoder(EncodingConverter, SklearnWrapper, OrdinalEncoderOperation):
    """Encode categorical feature columns as integer ordinal codes.

    For each input feature column every unique category value is mapped to a
    contiguous integer starting at 0. Given categories ``["cold", "warm",
    "hot"]`` sorted alphabetically the default mapping would be
    ``cold -> 0``, ``hot -> 1``, ``warm -> 2``. To impose another order, write
    it in ``categories`` from the lowest to the highest, as in
    ``cold, warm, hot``. With several columns, name each one:
    ``water: cold, warm, hot; size: small, large``. A column that is not named
    keeps the alphabetical order, and an order without a name applies to every
    column. Double quotes protect a category that contains a comma, a colon or
    a semicolon.

    Unlike ``OneHotEncoder``, ordinal encoding produces a single output
    column per input column and implicitly encodes a numerical order between
    the categories. This makes it appropriate when:

    * The categories have a meaningful rank (e.g. education level, severity
      score, shirt size).
    * The downstream model can exploit ordinal structure (e.g. tree based
      models such as gradient-boosted trees or random forests).

    For unordered nominal categories, ``OneHotEncoder`` is typically
    preferred because ordinal codes introduce a spurious ordering.

    References
    ----------
    - [1] https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.OrdinalEncoder.html
    """

    SCHEMA = OrdinalEncoderSchema
    DESCRIPTION = MultilingualString(
        en="Encode categorical features as an integer array.",
        es="Codifica características categóricas como un arreglo de enteros.",
        pt="Codifica características categóricas como um array de inteiros.",
        de="Kategoriale Merkmale als Ganzzahl-Array kodieren.",
        zh="将类别特征编码为整数数组。",
    )
    DISPLAY_NAME = MultilingualString(
        en="Ordinal Encoder",
        es="Codificador Ordinal",
        pt="Codificador Ordinal",
        de="Ordinaler Kodierer",
        zh="序数编码器",
    )
    IMAGE_PREVIEW = "ordinal_encoder.png"

    PREFIX = "oe_"
    ONE_COLUMN_PER_INPUT = True

    UNKNOWN_HINT = (
        'set "handle_unknown" to "use_encoded_value" to encode them as its '
        '"unknown_value"'
    )

    # A session fits its converters on the training rows only, so a category
    # seen only in validation, test or the rows to predict is the normal
    # case, not an accident: it gets -1. Not nan: the output dtype is an
    # integer one.
    SESSION_PARAMS = {"handle_unknown": "use_encoded_value", "unknown_value": -1}

    metadata = {
        "allowed_types": [Categorical],
        "allowed_dtypes": [],
    }

    def __init__(self, **kwargs):
        """Initialize the OrdinalEncoder converter.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments matching the converter's
            schema fields. A field left out takes its schema default, as
            the form would have sent it. ``dtype``, ``unknown_value``, and
            ``min_frequency`` string values are cast to their corresponding
            NumPy or Python types before being forwarded to the underlying
            scikit-learn class.
        """
        # The placeholders include the drop option, which is not sklearn's.
        kwargs, _ = split_converter_params(
            {**schema_placeholder_defaults(type(self)), **kwargs}
        )

        self.dtype = cast_string_to_type(kwargs.pop("dtype"))
        kwargs["dtype"] = self.dtype

        self.unknown_value = kwargs.pop("unknown_value")
        # sklearn refuses an unknown value unless it is used, and the form
        # sends the default one along with "error".
        if kwargs.get("handle_unknown") == "error":
            self.unknown_value = None
        if self.unknown_value is not None:
            self.unknown_value = cast_string_to_type(self.unknown_value)
        kwargs["unknown_value"] = self.unknown_value

        self.min_frequency = kwargs.pop("min_frequency", None)
        if self.min_frequency is not None:
            self.min_frequency = cast_string_to_type(self.min_frequency)
        kwargs["min_frequency"] = self.min_frequency

        super().__init__(**kwargs)

    def fit(
        self, x: "DashAIDataset", y: Union["DashAIDataset", None] = None
    ) -> "OrdinalEncoder":
        """Learn the code of each category, in the order of the user if any.

        Parameters
        ----------
        x : DashAIDataset
            The columns to encode.
        y : DashAIDataset, optional
            Ignored. Defaults to None.

        Returns
        -------
        OrdinalEncoder
            The fitted converter instance (self).

        Raises
        ------
        ValueError
            If the order of the user does not fit the columns.
        """
        written = self.categories
        if not isinstance(written, str):
            return super().fit(x, y)

        frame = super()._input_frame(x)
        orders = custom_orders(written, frame)
        self._ordered_columns = list(orders)
        if not orders:
            self.categories = AUTO
        else:
            self.categories = [
                [*orders.get(name, sorted_categories(frame[name]))]
                + [float("nan")] * bool(frame[name].isna().any())
                for name in frame.columns
            ]
        try:
            return super().fit(x, y)
        finally:
            self.categories = written

    def _input_frame(self, x: "DashAIDataset") -> "pd.DataFrame":
        """Return the columns to encode, as scikit-learn can order them.

        scikit-learn takes a custom order of numbers only if it is ascending,
        unless the column holds objects.
        """
        frame = super()._input_frame(x)
        ordered = getattr(self, "_ordered_columns", [])
        return frame.astype({name: object for name in ordered if name in frame})

    def get_output_type(self, column_name: str = None) -> DashAIDataType:
        """Return the DashAI data type produced by this converter for a column.

        Parameters
        ----------
        column_name : str, optional
            Not used; all output columns share the
            same type. Defaults to None.

        Returns
        -------
        DashAIDataType
            A placeholder ``Integer`` type with the same dtype
            as the encoder's output. The actual categories will
            be set by sklearn_wrapper's transform method.

        """
        import pyarrow as pa

        # Return a placeholder categorical type
        # The actual categories will be set by sklearn_wrapper's transform method
        return Integer(arrow_type=pa.from_numpy_dtype(self.dtype))
