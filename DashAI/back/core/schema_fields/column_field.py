"""A schema field whose value is a column of the dataset.

A component parameter that names a column, such as the column that colours a
scatter plot or the cluster labels a clustering explorer reads, is declared
with :func:`column_field`. The value is the column's name, or None when an
optional column is left unset.

The declaration travels to the browser under :data:`COLUMN_KEY`, which the
generic form draws as a selector over the dataset's columns. The schema alone
cannot check a column, because it does not know the dataset: the caller that
does, such as the endpoint that creates an exploration, checks the values with
:func:`column_problems`.
"""

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple, Type

from pydantic import Field, GetJsonSchemaHandler
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import core_schema
from typing_extensions import Annotated

from DashAI.back.core.data_kinds import type_names

#: Root key of a column field in the JSON schema the form reads.
COLUMN_KEY = "x-dashai-column"


@dataclass(frozen=True)
class ColumnSpec:
    """What a column field accepts.

    Attributes
    ----------
    allowed_types : Tuple[str, ...]
        Names of the DashAI types the column may have, as the dataset's
        columns report them. Empty means any type.
    required : bool
        Whether the component cannot run without the column.
    may_be_in_scope : bool
        Whether the column may also be one of the columns selected in the
        scope.
    """

    allowed_types: Tuple[str, ...] = ()
    required: bool = True
    may_be_in_scope: bool = False

    def to_wire(self) -> Dict[str, Any]:
        """Serialize the declaration for the form.

        Returns
        -------
        Dict[str, Any]
            ``allowed_types``, ``required`` and ``may_be_in_scope``.
        """
        return {
            "allowed_types": list(self.allowed_types),
            "required": self.required,
            "may_be_in_scope": self.may_be_in_scope,
        }

    def __get_pydantic_json_schema__(
        self, schema: core_schema.CoreSchema, handler: GetJsonSchemaHandler
    ) -> JsonSchemaValue:
        json_schema = handler(schema)
        json_schema[COLUMN_KEY] = self.to_wire()
        return json_schema


def column_field(
    allowed_types: Iterable[Any] = (),
    required: bool = True,
    may_be_in_scope: bool = False,
) -> Type[Optional[str]]:
    """Create the type of a parameter whose value is a column of the dataset.

    Use it inside ``schema_field``, with None as the placeholder::

        color_column: schema_field(
            column_field(required=False, may_be_in_scope=True),
            None,
            description=...,
            alias=...,
        )

    The value is always optional for pydantic: whether the column is required
    is checked by :func:`column_problems`, which says which column is missing,
    instead of the generic error of a missing parameter.

    Parameters
    ----------
    allowed_types : Iterable[Any], optional
        DashAI type classes, or their names, the column may have. Empty, the
        default, means any type.
    required : bool, optional
        Whether the component cannot run without the column, True by default.
    may_be_in_scope : bool, optional
        Whether the column may also be selected in the scope, False by
        default.

    Returns
    -------
    Type[Optional[str]]
        A pydantic-like type holding a column name or None.
    """
    spec = ColumnSpec(
        allowed_types=tuple(type_names(allowed_types)),
        required=required,
        may_be_in_scope=may_be_in_scope,
    )
    return Annotated[Optional[str], Field(default=None), spec]


def column_fields(schema_cls: type) -> Dict[str, ColumnSpec]:
    """Find the column fields of a schema.

    Parameters
    ----------
    schema_cls : type
        A ``BaseSchema`` subclass.

    Returns
    -------
    Dict[str, ColumnSpec]
        Each column field's name and declaration, in the schema's order.
    """
    found: Dict[str, ColumnSpec] = {}
    for name, field in getattr(schema_cls, "model_fields", {}).items():
        for item in field.metadata:
            if isinstance(item, ColumnSpec):
                found[name] = item
                break
    return found


def column_value(params: Mapping[str, Any], name: str) -> Optional[str]:
    """Read a column field's value, with an empty one as None.

    Parameters
    ----------
    params : Mapping[str, Any]
        The component's parameters.
    name : str
        The column field.

    Returns
    -------
    Optional[str]
        The column name, or None when the field is missing, None or empty.
    """
    value = params.get(name)
    if value is None or value == "":
        return None
    return value


def missing_columns(schema_cls: type, params: Mapping[str, Any]) -> List[str]:
    """List the required column fields that have no column.

    Parameters
    ----------
    schema_cls : type
        A ``BaseSchema`` subclass.
    params : Mapping[str, Any]
        The component's parameters.

    Returns
    -------
    List[str]
        The names of the required column fields left unset.
    """
    return [
        name
        for name, spec in column_fields(schema_cls).items()
        if spec.required and column_value(params, name) is None
    ]


def column_problems(
    schema_cls: type,
    params: Mapping[str, Any],
    columns_spec: Mapping[str, Mapping[str, Any]],
    scope_names: Optional[Iterable[str]] = None,
    is_document: bool = False,
) -> List[str]:
    """Say what is wrong with the columns a component's parameters name.

    Parameters
    ----------
    schema_cls : type
        A ``BaseSchema`` subclass.
    params : Mapping[str, Any]
        The component's parameters.
    columns_spec : Mapping[str, Mapping[str, Any]]
        Column name to its ``type``, as the dataset's columns report it.
    scope_names : Optional[Iterable[str]], optional
        The columns selected in the scope. None skips the scope check.
    is_document : bool, optional
        Whether the data is a document, which has no columns to name.

    Returns
    -------
    List[str]
        One message per problem, empty when every column is fine.
    """
    scope = set(scope_names) if scope_names is not None else None
    problems: List[str] = []
    for name, spec in column_fields(schema_cls).items():
        column = column_value(params, name)
        if column is None:
            if spec.required:
                problems.append(f"Parameter '{name}' requires a column")
            continue
        if is_document:
            problems.append(
                f"Parameter '{name}' takes a column, and documents have no columns"
            )
            continue
        if column not in columns_spec:
            problems.append(
                f"The column {column!r} of parameter '{name}' is not a column "
                "of the notebook"
            )
            continue
        column_type = columns_spec[column].get("type", "")
        if spec.allowed_types and column_type not in spec.allowed_types:
            problems.append(
                f"The column {column!r} of parameter '{name}' is {column_type}, "
                f"and the parameter takes a column of type "
                f"{', '.join(spec.allowed_types)}"
            )
            continue
        if scope is not None and not spec.may_be_in_scope and column in scope:
            problems.append(
                f"The column {column!r} of parameter '{name}' is also among the "
                "selected columns"
            )
    return problems
