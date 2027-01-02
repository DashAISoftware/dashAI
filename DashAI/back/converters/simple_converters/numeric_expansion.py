from typing import TYPE_CHECKING, Dict, List, Union

from DashAI.back.converters.base_converter import BaseConverter
from DashAI.back.converters.category.feature_engineering import (
    FeatureEngineeringConverter,
)
from DashAI.back.converters.drop_source_columns import AddColumnsConverterSchema
from DashAI.back.core.schema_fields import enum_field, schema_field
from DashAI.back.core.utils import MultilingualString
from DashAI.back.preprocessing.structure_types import (
    ColumnItem,
    StateItem,
    StructureDelta,
    type_fields,
)
from DashAI.back.types.dashai_data_type import DashAIDataType
from DashAI.back.types.value_types import Float, Integer

if TYPE_CHECKING:
    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset

OPERATIONS = ["log1p", "square", "sqrt"]
OPERATION_LABELS = {
    "log1p": MultilingualString(
        en="Logarithm, log(1 + x)",
        es="Logaritmo, log(1 + x)",
        pt="Logaritmo, log(1 + x)",
        de="Logarithmus, log(1 + x)",
        zh="对数 log(1 + x)",
    ),
    "square": MultilingualString(
        en="Square (x^2)",
        es="Cuadrado (x^2)",
        pt="Quadrado (x^2)",
        de="Quadrat (x^2)",
        zh="平方 (x^2)",
    ),
    "sqrt": MultilingualString(
        en="Square root, sqrt(x)",
        es="Raíz cuadrada, sqrt(x)",
        pt="Raiz quadrada, sqrt(x)",
        de="Quadratwurzel, sqrt(x)",
        zh="平方根 sqrt(x)",
    ),
}


class NumericExpansionSchema(AddColumnsConverterSchema):
    """Schema for NumericExpansion hyperparameters."""

    operation: schema_field(
        enum_field(OPERATIONS, labels=OPERATION_LABELS),
        "log1p",
        description=MultilingualString(
            en=(
                "Unary numeric expansion to apply to each selected column: "
                "“Logarithm, log(1 + x)”, “Square (x^2)” or “Square root, sqrt(x)”."
            ),
            es=(
                "Expansión numérica unaria a aplicar a cada columna "
                "seleccionada: “Logaritmo, log(1 + x)”, “Cuadrado (x^2)” o "
                "“Raíz cuadrada, sqrt(x)”."
            ),
            pt=(
                "Expansão numérica unária a aplicar a cada coluna "
                "selecionada: “Logaritmo, log(1 + x)”, “Quadrado (x^2)” ou "
                "“Raiz quadrada, sqrt(x)”."
            ),
            de=(
                "Unäre numerische Erweiterung, die auf jede ausgewählte "
                "Spalte angewendet wird: “Logarithmus, log(1 + x)”, "
                "“Quadrat (x^2)” oder “Quadratwurzel, sqrt(x)”."
            ),
            zh="应用于每个所选列的一元数值扩展："
            "“对数 log(1 + x)”、“平方 (x^2)”或“平方根 sqrt(x)”。",
        ),
        alias=MultilingualString(
            en="Operation",
            es="Operación",
            pt="Operação",
            de="Operation",
            zh="运算",
        ),
    )  # type: ignore


class NumericExpansion(FeatureEngineeringConverter, BaseConverter):
    """Derive a new numeric feature from each selected column via a unary function.

    Applies one of ``log1p`` (``ln(1+x)``), ``square`` (``x^2``), or ``sqrt``
    (``sqrt(x)``) to every numeric column in scope, appending one new column
    per input column named ``<operation>_<column>``. Values outside the
    domain of the chosen function (``x <= -1`` for ``log1p``, ``x < 0`` for
    ``sqrt``) become ``NaN`` in the corresponding output.

    The original columns are left untouched. ``square`` preserves the input
    column's type (``Integer`` stays ``Integer``, ``Float`` stays ``Float``),
    since squaring is exact for both; a missing value stays missing. ``log1p``
    and ``sqrt`` always produce a ``Float`` column, since they can yield
    non-integer or ``NaN`` results even from integer input. The output type
    only depends on the operation and the input type, never on the values.
    """

    SCHEMA = NumericExpansionSchema
    LEARNS_FROM_DATA = False
    DESCRIPTION = MultilingualString(
        en=(
            "Applies a unary numeric expansion (log1p, square, or sqrt) to "
            "each selected column and appends the result as a new column."
        ),
        es=(
            "Aplica una expansión numérica unaria (log1p, square o sqrt) a "
            "cada columna seleccionada y agrega el resultado como una nueva "
            "columna."
        ),
        pt=(
            "Aplica uma expansão numérica unária (log1p, square ou sqrt) a "
            "cada coluna selecionada e adiciona o resultado como uma nova "
            "coluna."
        ),
        de=(
            "Wendet eine unäre numerische Erweiterung (log1p, square oder "
            "sqrt) auf jede ausgewählte Spalte an und fügt das Ergebnis als "
            "neue Spalte hinzu."
        ),
        zh=(
            "对每个所选列应用一元数值扩展（log1p、square 或 sqrt），"
            "并将结果作为新列追加。"
        ),
    )
    SHORT_DESCRIPTION = MultilingualString(
        en="Unary numeric expansion (log1p, square, sqrt) of a column.",
        es="Expansión numérica unaria (log1p, square, sqrt) de una columna.",
        pt="Expansão numérica unária (log1p, square, sqrt) de uma coluna.",
        de="Unäre numerische Erweiterung (log1p, square, sqrt) einer Spalte.",
        zh="列的一元数值扩展（log1p、square、sqrt）。",
    )
    DISPLAY_NAME = MultilingualString(
        en="Numeric Expansion",
        es="Expansión Numérica",
        pt="Expansão Numérica",
        de="Numerische Erweiterung",
        zh="数值扩展",
    )
    IMAGE_PREVIEW = "numeric_expansion.png"

    metadata = {
        "allowed_types": [Float, Integer],
        "allowed_dtypes": [],
    }

    def __init__(self, operation: str):
        """Initialise the converter with the unary operation to apply.

        Parameters
        ----------
        operation : str
            One of ``"log1p"``, ``"square"``, ``"sqrt"``.

        Raises
        ------
        ValueError
            If ``operation`` is not one of the supported operations.
        """
        super().__init__()
        if operation not in OPERATIONS:
            raise ValueError(
                f"'operation' must be one of {OPERATIONS}, got '{operation}'."
            )
        self.operation = operation
        self._target_columns: List[str] = []
        self._output_types: Dict[str, DashAIDataType] = {}

    def fit(
        self, x: "DashAIDataset", y: Union["DashAIDataset", None] = None
    ) -> "NumericExpansion":
        """Identify which columns in ``x`` are numeric (Float or Integer).

        Also precomputes the output type of each resulting column: ``square``
        keeps the input column's type, while ``log1p`` and ``sqrt`` always
        produce ``Float``.

        Parameters
        ----------
        x : DashAIDataset
            The dataset whose columns will be inspected.
        y : DashAIDataset, optional
            Ignored. Defaults to None.

        Returns
        -------
        NumericExpansion
            The fitted converter instance (self).
        """
        self._target_columns = []
        self._output_types = {}
        for col_name in x.column_names:
            col_type = x.types.get(col_name)
            if isinstance(col_type, (Float, Integer)):
                self._target_columns.append(col_name)
                self._output_types[f"{self.operation}_{col_name}"] = (
                    self._expansion_type(isinstance(col_type, Integer))
                )
            else:
                print(
                    f"Warning: Column '{col_name}' in scope is not numeric "
                    "(Float or Integer) and will be ignored by NumericExpansion."
                )
        if not self._target_columns:
            print(
                "Warning: NumericExpansion did not find any valid numeric "
                "columns in the provided scope."
            )
        return self

    def _expansion_type(self, input_is_integer: bool) -> DashAIDataType:
        """Return the type of an expanded column.

        Parameters
        ----------
        input_is_integer : bool
            Whether the source column is ``Integer`` (otherwise ``Float``).

        Returns
        -------
        DashAIDataType
            ``Integer`` for the square of an ``Integer`` column, ``Float``
            otherwise.
        """
        import pyarrow as pa

        if self.operation == "square" and input_is_integer:
            return Integer(arrow_type=pa.int64())
        return Float(arrow_type=pa.float64())

    def infer_output_columns(self, inputs: List[StateItem]) -> StructureDelta:
        """Estimate the output: the scope kept, plus one column per numeric one.

        Parameters
        ----------
        inputs : list of ColumnItem | BlockItem
            The dataset state items in this converter's scope.

        Returns
        -------
        StructureDelta
            The unchanged inputs, plus an ``<operation>_<column>`` column for
            every Float or Integer input, as ``fit`` picks them.
        """
        if not all(isinstance(item, ColumnItem) for item in inputs):
            return super().infer_output_columns(inputs)
        added = []
        for item in inputs:
            if item.type not in ("Float", "Integer"):
                continue
            type_name, dtype = type_fields(self._expansion_type(item.type == "Integer"))
            added.append(
                ColumnItem(
                    name=f"{self.operation}_{item.name}", type=type_name, dtype=dtype
                )
            )
        return StructureDelta(kept=list(inputs), added=added)

    def transform(
        self, x: "DashAIDataset", y: Union["DashAIDataset", None] = None
    ) -> "DashAIDataset":
        """Apply the configured unary expansion to the fitted numeric columns.

        Parameters
        ----------
        x : DashAIDataset
            The dataset to transform.
        y : DashAIDataset, optional
            Ignored. Defaults to None.

        Returns
        -------
        DashAIDataset
            The dataset with one new ``<operation>_<column>`` column appended
            per fitted numeric column, typed ``Integer`` or ``Float``
            depending on the source column and the operation (see class
            docstring).
        """
        import numpy as np
        import pyarrow as pa
        import pyarrow.compute as pc

        from DashAI.back.dataloaders.classes.dashai_dataset import modify_table

        if not self._target_columns:
            return x

        x_pandas = x.to_pandas()
        new_columns = {}
        new_types = dict(x.types)

        with np.errstate(divide="ignore", invalid="ignore"):
            for col in self._target_columns:
                new_col_name = f"{self.operation}_{col}"
                output_type = self._output_types[new_col_name]

                if isinstance(output_type, Integer):
                    # Arrow arithmetic keeps nulls as nulls, which a numpy
                    # int64 array cannot represent.
                    values = x.arrow_table[col].cast(pa.int64())
                    new_columns[new_col_name] = pc.multiply(values, values)
                else:
                    values = x_pandas[col].to_numpy(dtype="float64")
                    if self.operation == "log1p":
                        result = np.where(values > -1, np.log1p(values), np.nan)
                    elif self.operation == "square":
                        result = values**2
                    else:  # sqrt
                        result = np.where(values >= 0, np.sqrt(values), np.nan)
                    new_columns[new_col_name] = pa.array(
                        result, type=pa.float64(), from_pandas=True
                    )
                new_types[new_col_name] = output_type

        return modify_table(x, new_columns, types=new_types)

    def get_output_type(self, column_name: str = None) -> DashAIDataType:
        """Return the output type for a given expanded column.

        ``Integer`` when the operation is ``square`` and the source column is
        ``Integer``, ``Float`` otherwise.

        Parameters
        ----------
        column_name : str, optional
            Name of the output column (e.g. ``"square_age"``). Defaults to
            None.

        Returns
        -------
        DashAIDataType
            An ``Integer`` type backed by ``pyarrow.int64()``, or a
            ``Float`` type backed by ``pyarrow.float64()``.
        """
        import pyarrow as pa

        if column_name in self._output_types:
            return self._output_types[column_name]
        return Float(arrow_type=pa.float64())
