"""Give parameter values the type their schema field declares.

JSON written by a JavaScript client has a single number type: the default
``1.0`` of a decimal field comes back as ``1``. The schema accepts it, since
pydantic converts it, but the values are stored and handed to the libraries as
they were sent, and some libraries read the two apart. scikit-learn takes
``max_features=1.0`` as "every feature" and ``max_features=1`` as "one
feature", so a random forest configured in the run dialog looked at a single
feature per split.

``typed_value`` returns a value the way its field declares it, search
envelopes included, and ``typed_parameters`` does it for a whole component and
the components nested in it. ``ModelFactory`` applies it to every parameter it
builds a model with, which covers the runs already stored, and the run API to
the parameters it stores.

A field that admits both an integer and a decimal keeps the type it was sent:
nothing tells which of the two a ``1`` stood for.

Only the type changes, never the value. A field may declare a function that
transforms its value, such as a plugin's percentage turned into a fraction.
That is the model's to run, once, when it validates its parameters: run here
too, the stored 50 would reach the model as 0.5 and end up as 0.005.
"""

from functools import lru_cache
from types import UnionType
from typing import Any, Dict, List, Literal, Optional, Tuple, Union

from pydantic import (
    AfterValidator,
    BeforeValidator,
    PlainValidator,
    TypeAdapter,
    ValidationError,
    WrapValidator,
)
from typing_extensions import Annotated, get_args, get_origin

from DashAI.back.core.schema_fields.enum_field import EnumField
from DashAI.back.core.schema_fields.search_space import SearchSpace

#: The keys of a search envelope that hold one value of the parameter.
_ENVELOPE_VALUES = ("fixed_value", "lower_bound", "upper_bound")

#: The functions a field may run on its value.
_FUNCTIONS = (AfterValidator, BeforeValidator, PlainValidator, WrapValidator)


def typed_parameters(
    component_class: type, parameters: Dict[str, Any], registry
) -> Dict[str, Any]:
    """A component's parameters with the types its schema declares.

    Parameters
    ----------
    component_class : type
        The component the parameters are for.
    parameters : dict
        Its parameters: bare values, search envelopes and nested component
        selections, in either of their shapes. It is not modified.
    registry : ComponentRegistry
        Registry the nested components are looked up in.

    Returns
    -------
    dict
        A new dict with the same keys. A value its field does not accept, and
        a key the schema does not declare, are kept as they are.
    """
    schema = getattr(component_class, "SCHEMA", None)
    return {
        name: _typed_nested(value, registry)
        if is_component_value(schema, name, value)
        else typed_value(schema, name, value)
        for name, value in parameters.items()
    }


def typed_value(schema: Optional[type], name: str, value: Any) -> Any:
    """One parameter's value with the type its schema field declares.

    Parameters
    ----------
    schema : type or None
        The component's ``SCHEMA``.
    name : str
        The parameter's name.
    value : Any
        A bare value or a search envelope, whose fixed value, bounds and
        choices are converted one by one.

    Returns
    -------
    Any
        The converted value; the given one when the field does not accept it,
        when the schema does not declare the field and for any other object,
        such as a nested component.
    """
    if schema is None or name not in schema.model_fields:
        return value
    inner = unwrap_properties(value)
    if not isinstance(inner, dict):
        return _typed_scalar(schema, name, inner)
    if "fixed_value" not in inner and "optimize" not in inner:
        return value
    envelope = dict(inner)
    for key in _ENVELOPE_VALUES:
        if key in envelope:
            envelope[key] = _typed_scalar(schema, name, envelope[key])
    if isinstance(envelope.get("choices"), list):
        envelope["choices"] = [
            _typed_scalar(schema, name, choice) for choice in envelope["choices"]
        ]
    return envelope if inner is value else {"properties": envelope}


def _typed_scalar(schema: type, name: str, value: Any) -> Any:
    if value is None:
        return None
    try:
        typed = field_adapter(schema, name, "type").validate_python(value)
    except ValidationError:
        # A value stored under an older schema: the library decides.
        return value
    return typed if _is_same_value(value, typed) else value


def _is_same_value(given: Any, typed: Any) -> bool:
    """Whether a conversion changed at most the type of a value.

    The declared functions are not run, but a type may still carry its own
    (``__get_pydantic_core_schema__``) or one that rewrites text
    (``StringConstraints``).
    """
    if isinstance(given, list) and isinstance(typed, list):
        return len(given) == len(typed) and all(map(_is_same_value, given, typed))
    if isinstance(given, str) and type(typed) is bool:
        return True
    if isinstance(given, str) and type(typed) in (int, float):
        return type(typed)(float(given)) == typed or type(typed)(given) == typed
    return type(typed) in (bool, int, float, str, type(None)) and given == typed


def _typed_nested(value: Dict[str, Any], registry) -> Dict[str, Any]:
    """A nested component selection with its own parameters typed."""
    inner = unwrap_properties(value)
    params = inner.get("params")
    if not isinstance(params, dict):
        return value
    selected = params.get("comp", {})
    if selected == {}:
        typed = {**inner, "params": _typed_component(inner, registry)}
    elif isinstance(selected, dict):
        comp = {**selected, "params": _typed_component(selected, registry)}
        typed = {**inner, "params": {**params, "comp": comp}}
    else:
        return value
    return typed if inner is value else {"properties": typed}


def _typed_component(reference: Dict[str, Any], registry) -> Any:
    name = reference.get("component")
    params = reference.get("params")
    if not isinstance(params, dict):
        return {} if params is None else params
    if not isinstance(name, str) or name not in registry:
        return params
    return typed_parameters(registry[name]["class"], params, registry)


def unwrap_properties(value: Any) -> Any:
    """The content of the single-key ``properties`` wrapper the forms add."""
    if isinstance(value, dict) and "properties" in value and len(value) == 1:
        return value["properties"]
    return value


def is_component_value(schema: Optional[type], name: str, value: Any) -> bool:
    """Whether a parameter holds the selection of a nested component."""
    if schema is None or name not in schema.model_fields:
        return False
    inner = unwrap_properties(value)
    return (
        isinstance(inner, dict)
        and "component" in inner
        and is_component_field(schema, name)
    )


def nested_component(value: Any) -> Optional[Tuple[Any, Dict[str, Any]]]:
    """The component a value selects and its parameters.

    Parameters
    ----------
    value : Any
        A parameter's value, out of its ``properties`` wrapper.

    Returns
    -------
    tuple or None
        The selected component's name and parameters. None when the value is
        not a selection, or when its ``params.comp`` is not an object.
    """
    if not isinstance(value, dict) or "component" not in value:
        return None
    params = value.get("params")
    if not isinstance(params, dict):
        params = {}
    selected = params.get("comp", {})
    if selected == {}:
        return value["component"], params
    if not isinstance(selected, dict):
        return None
    selected_params = selected.get("params")
    if not isinstance(selected_params, dict):
        selected_params = {}
    return selected.get("component"), selected_params


@lru_cache(maxsize=None)
def is_component_field(schema: type, name: str) -> bool:
    """Whether a schema's field selects another component."""
    return "parent" in field_adapter(schema, name, "value").json_schema()


@lru_cache(maxsize=None)
def field_adapter(schema: type, name: str, kind: str) -> TypeAdapter:
    """The validator of one schema field.

    Parameters
    ----------
    schema : type
        The component's ``SCHEMA``.
    name : str
        The field's name.
    kind : {"value", "fixed", "envelope", "type"}
        What is validated: the field as declared, the parameter's own value
        without the search envelope around it, or a search envelope, also for
        a field that is not declared as a search space. ``type`` is the
        parameter's own value without the functions the field runs on it.

    Returns
    -------
    TypeAdapter
        The adapter, built once per field and kind.
    """
    field = schema.model_fields[name]
    annotation = field.annotation
    if field.metadata:
        annotation = Annotated[(annotation, *field.metadata)]
    inner = None
    if isinstance(field.annotation, type) and issubclass(field.annotation, SearchSpace):
        inner = field.annotation.__pydantic_generic_metadata__["args"][0]
    if kind == "fixed":
        return TypeAdapter(annotation if inner is None else inner)
    if kind == "type":
        return TypeAdapter(_without_functions(annotation if inner is None else inner))
    if kind == "envelope" and inner is None:
        return TypeAdapter(SearchSpace[annotation])
    return TypeAdapter(annotation)


def _without_functions(annotation: Any) -> Any:
    """A field's type and limits, without the functions it runs on its value.

    An ``enum_field`` checks its options with one of them, so it becomes the
    literal of its options.
    """
    origin = get_origin(annotation)
    if origin is Annotated:
        inner, *metadata = get_args(annotation)
        for item in metadata:
            if isinstance(item, type) and issubclass(item, EnumField):
                return Literal[item.OPTIONS]
        kept = [item for item in metadata if not isinstance(item, _FUNCTIONS)]
        inner = _without_functions(inner)
        return Annotated[(inner, *kept)] if kept else inner
    if origin in (Union, UnionType):
        return Union[tuple(_without_functions(arg) for arg in get_args(annotation))]
    if origin is list:
        return List[_without_functions(get_args(annotation)[0])]
    return annotation
