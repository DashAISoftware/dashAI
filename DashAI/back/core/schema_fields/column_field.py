"""A schema field whose value is a column of the dataset.

A component parameter that names a column, such as the column that colours a
scatter plot or the cluster labels a clustering explorer reads, is declared
with :func:`column_field`. The value is the column's name, or None when an
optional column is left unset. An empty name is None too: the field turns it
into None when it validates, so a component never receives an empty column.

The declaration travels to the browser under :data:`COLUMN_KEY`, which the
generic form draws as a selector over the dataset's columns. The schema alone
cannot check a column, because it does not know the dataset: the caller that
does, such as the endpoint that creates an exploration, checks the values with
:func:`column_problems`.

Only the component families that admit column fields may declare one, such as
the explorers: a family says so with ``COLUMN_FIELDS_ALLOWED`` on its base
class, and the component registry refuses any other component whose schema
holds one (see :func:`schema_column_paths`).
"""

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Optional, Set, Tuple, Type

from pydantic import BeforeValidator, Field, GetJsonSchemaHandler
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import core_schema
from typing_extensions import Annotated

from DashAI.back.core.data_kinds import type_names

#: Root key of a column field in the JSON schema the form reads.
COLUMN_KEY = "x-dashai-column"

#: The values of a column field's ``scope``: the column must be outside the
#: columns selected in the scope, or it may be any column of the dataset.
COLUMN_SCOPES = ("outside", "any")


def _empty_as_none(value: Any) -> Any:
    """Turn an empty column name into None, and leave any other value as is."""
    return None if value == "" else value


@dataclass(frozen=True)
class ColumnSpec:
    """What a column field accepts.

    Attributes
    ----------
    allowed_types : Tuple[str, ...]
        Names of the DashAI types the column may have, as the dataset's
        columns report them. Empty means any type.
    non_allowed_dtypes : Tuple[str, ...]
        Storage dtypes the column may not have, as the dataset's columns
        report them, with the empty string for a dtype the dataset does not
        name. The same blacklist as a component's ``non_allowed_dtypes``
        metadata. Empty means any dtype.
    required : bool
        Whether the component cannot run without the column.
    scope : str
        Where the column may be with respect to the columns selected in the
        scope: ``outside`` them, the default, or ``any`` column, one of them
        included.

    Raises
    ------
    ValueError
        If ``scope`` is not one of :data:`COLUMN_SCOPES`.
    """

    allowed_types: Tuple[str, ...] = ()
    non_allowed_dtypes: Tuple[str, ...] = ()
    required: bool = True
    scope: str = "outside"

    def __post_init__(self) -> None:
        if self.scope not in COLUMN_SCOPES:
            raise ValueError(
                f"A column field's scope is one of {', '.join(COLUMN_SCOPES)}, "
                f"not {self.scope!r}"
            )

    def to_wire(self) -> Dict[str, Any]:
        """Serialize the declaration for the form.

        Returns
        -------
        Dict[str, Any]
            ``allowed_types``, ``non_allowed_dtypes``, ``required`` and
            ``scope``.
        """
        return {
            "allowed_types": list(self.allowed_types),
            "non_allowed_dtypes": list(self.non_allowed_dtypes),
            "required": self.required,
            "scope": self.scope,
        }

    def __get_pydantic_json_schema__(
        self, schema: core_schema.CoreSchema, handler: GetJsonSchemaHandler
    ) -> JsonSchemaValue:
        json_schema = handler(schema)
        json_schema[COLUMN_KEY] = self.to_wire()
        return json_schema


def column_field(
    allowed_types: Iterable[Any] = (),
    non_allowed_dtypes: Iterable[str] = (),
    required: bool = True,
    scope: str = "outside",
) -> Type[Optional[str]]:
    """Create the type of a parameter whose value is a column of the dataset.

    Use it inside ``schema_field``, with None as the placeholder::

        color_column: schema_field(
            column_field(required=False, scope="any"),
            None,
            description=...,
            alias=...,
        )

    The value is always optional for pydantic: whether the column is required
    is checked by :func:`column_problems`, which says which column is missing,
    instead of the generic error of a missing parameter. An empty name
    validates as None.

    Parameters
    ----------
    allowed_types : Iterable[Any], optional
        DashAI type classes, or their names, the column may have. Empty, the
        default, means any type.
    non_allowed_dtypes : Iterable[str], optional
        Storage dtypes the column may not have, such as
        ``NON_NUMERIC_DTYPES`` for a column drawn on a numeric axis. Empty,
        the default, means any dtype.
    required : bool, optional
        Whether the component cannot run without the column, True by default.
    scope : str, optional
        ``outside``, the default, when the column may not be one of the
        columns selected in the scope, or ``any`` when it may.

    Returns
    -------
    Type[Optional[str]]
        A pydantic-like type holding a column name or None.

    Raises
    ------
    ValueError
        If ``scope`` is not one of :data:`COLUMN_SCOPES`.
    """
    spec = ColumnSpec(
        allowed_types=tuple(type_names(allowed_types)),
        non_allowed_dtypes=tuple(non_allowed_dtypes),
        required=required,
        scope=scope,
    )
    return Annotated[
        Optional[str], BeforeValidator(_empty_as_none), Field(default=None), spec
    ]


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


def _holds_column_key(node: Any, defs: Mapping[str, Any], seen: Set[str]) -> bool:
    """Say whether a piece of a JSON schema declares a column field anywhere."""
    if isinstance(node, Mapping):
        if COLUMN_KEY in node:
            return True
        ref = node.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/$defs/"):
            def_name = ref.rsplit("/", 1)[-1]
            if def_name not in seen and def_name in defs:
                seen.add(def_name)
                if _holds_column_key(defs[def_name], defs, seen):
                    return True
        return any(_holds_column_key(value, defs, seen) for value in node.values())
    if isinstance(node, (list, tuple)):
        return any(_holds_column_key(item, defs, seen) for item in node)
    return False


def schema_column_paths(json_schema: Mapping[str, Any]) -> List[str]:
    """Find the parameters of a JSON schema that declare a column field.

    Unlike :func:`column_fields`, which reads a schema class's own fields,
    this reads the JSON schema the form gets, so a column field anywhere
    inside a parameter counts: in a union, in a list's items, in a nested
    schema or in the schemas a parameter's choices bring.

    Parameters
    ----------
    json_schema : Mapping[str, Any]
        A component's JSON schema, with or without ``$defs``.

    Returns
    -------
    List[str]
        The top-level parameters holding a column field, in the schema's
        order.
    """
    defs = json_schema.get("$defs") or {}
    return [
        name
        for name, prop in (json_schema.get("properties") or {}).items()
        if _holds_column_key(prop, defs, set())
    ]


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
    return _empty_as_none(params.get(name))


def with_column_values(schema_cls: type, params: Mapping[str, Any]) -> Dict[str, Any]:
    """Copy a component's parameters with its column fields as they validate.

    The parameters are stored and handed to the component as they came, not
    as the schema validated them. This puts each column field the parameters
    carry back as the field reads it, so an empty one is None.

    Parameters
    ----------
    schema_cls : type
        A ``BaseSchema`` subclass.
    params : Mapping[str, Any]
        The component's parameters.

    Returns
    -------
    Dict[str, Any]
        A new dict with the same keys. The parameters are not changed.
    """
    cleaned = dict(params)
    for name in column_fields(schema_cls):
        if name in cleaned:
            cleaned[name] = column_value(cleaned, name)
    return cleaned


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


@dataclass(frozen=True)
class ColumnProblem:
    """One thing wrong with the column a column field names.

    Attributes
    ----------
    field : str
        The column field.
    kind : str
        ``unset`` when a required field has no column, ``document`` when the
        data has no columns, ``absent`` when the column is not in the data,
        ``type`` when the column's type is not allowed, ``dtype`` when its
        storage dtype is not allowed, and ``in_scope`` when
        the column is also selected in the scope and the field does not allow
        it.
    message : str
        The problem, written for the user.
    """

    field: str
    kind: str
    message: str


def field_title(schema_cls: type, name: str) -> str:
    """Name a field as the form shows it, in English.

    Messages about a parameter are read by the user, who knows the field by its
    title ("Color column"), never by its key (``color_column``).

    Parameters
    ----------
    schema_cls : type
        A ``BaseSchema`` subclass.
    name : str
        The field's key.

    Returns
    -------
    str
        The field's English title, or its key when it declares none.
    """
    field = getattr(schema_cls, "model_fields", {}).get(name)
    extra = (field.json_schema_extra if field is not None else None) or {}
    label = extra.get("display_name") if isinstance(extra, dict) else None
    return getattr(label, "en", None) or (label if isinstance(label, str) else name)


def find_column_problems(
    schema_cls: type,
    params: Mapping[str, Any],
    columns_spec: Mapping[str, Mapping[str, Any]],
    scope_names: Optional[Iterable[str]] = None,
    is_document: bool = False,
) -> List[ColumnProblem]:
    """Find what is wrong with the columns a component's parameters name.

    Takes the same arguments as :func:`column_problems`, and returns each
    problem with its field and kind, for a caller whose advice depends on
    them.

    Returns
    -------
    List[ColumnProblem]
        One per problem, at most one per field, in the schema's order.
    """
    scope = set(scope_names) if scope_names is not None else None
    problems: List[ColumnProblem] = []
    for name, spec in column_fields(schema_cls).items():
        column = column_value(params, name)
        title = field_title(schema_cls, name)
        if column is None:
            if spec.required:
                problems.append(
                    ColumnProblem(name, "unset", f"“{title}” requires a column")
                )
            continue
        if is_document:
            problems.append(
                ColumnProblem(
                    name,
                    "document",
                    f"“{title}” takes a column, and documents have no columns",
                )
            )
            continue
        if column not in columns_spec:
            problems.append(
                ColumnProblem(
                    name,
                    "absent",
                    f"The column {column!r} of “{title}” is not a column "
                    "of the dataset",
                )
            )
            continue
        column_type = columns_spec[column].get("type", "")
        if spec.allowed_types and column_type not in spec.allowed_types:
            problems.append(
                ColumnProblem(
                    name,
                    "type",
                    f"The column {column!r} of “{title}” is "
                    f"{column_type}, and the parameter takes a column of type "
                    f"{', '.join(spec.allowed_types)}",
                )
            )
            continue
        column_dtype = columns_spec[column].get("dtype") or ""
        if column_dtype in spec.non_allowed_dtypes:
            shown = repr(column_dtype) if column_dtype else "an unnamed dtype"
            problems.append(
                ColumnProblem(
                    name,
                    "dtype",
                    f"The column {column!r} of parameter '{name}' is stored as "
                    f"{shown}, which the parameter does not take",
                )
            )
            continue
        if scope is not None and spec.scope == "outside" and column in scope:
            problems.append(
                ColumnProblem(
                    name,
                    "in_scope",
                    f"The column {column!r} of “{title}” is also among "
                    "the selected columns",
                )
            )
    return problems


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
        Column name to its ``type`` and ``dtype``, as the dataset's columns
        report them. A missing or None ``dtype`` reads as the empty string.
    scope_names : Optional[Iterable[str]], optional
        The columns selected in the scope. None skips the scope check.
    is_document : bool, optional
        Whether the data is a document, which has no columns to name.

    Returns
    -------
    List[str]
        One message per problem, empty when every column is fine.
    """
    return [
        problem.message
        for problem in find_column_problems(
            schema_cls, params, columns_spec, scope_names, is_document
        )
    ]
