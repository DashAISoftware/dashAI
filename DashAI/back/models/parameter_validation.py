"""Check the parameters of a run against the schema of its model.

``ModelFactory`` reads a run's parameters without validating them, so a bad
value used to surface as an unrelated crash in the middle of training. These
helpers read each parameter the way ``ModelFactory`` does and validate it
against the field the model declares for it, so the API can refuse the run
before it is stored.

``complete_parameters`` fills in what a run leaves out with the defaults its
schema declares, so a stored run names every parameter it trains with.
"""

from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

from pydantic import TypeAdapter, ValidationError
from typing_extensions import Annotated

from DashAI.back.core.schema_fields.base_schema import check_rules
from DashAI.back.core.schema_fields.defaults import resolve_component_defaults
from DashAI.back.core.schema_fields.search_space import SearchSpace

ENVELOPE_KEYS = ("fixed_value", "lower_bound", "upper_bound", "choices", "optimize")


def complete_parameters(
    component_name: str, parameters: Dict[str, Any], registry
) -> Dict[str, Any]:
    """A component's parameters with what they leave out set to its defaults.

    Without this a parameter left out fell back to whatever the component's
    ``__init__`` did: the library's default for the sklearn wrappers, a
    fallback of the wrapper's own for some models, and a validation error at
    training time for the Hugging Face ones, whose schema requires every
    field. The defaults are the schema's placeholders
    (``resolve_component_defaults``), the ones the run dialog starts from.

    A nested component the parameters select (``{"component", "params"}``,
    also in the form's ``params.comp`` shape) is completed the same way with
    its own defaults. Values given are kept as they are, None included, and
    so are keys the schema does not declare.

    Parameters
    ----------
    component_name : str
        Registered name of the component: a run's model or its optimizer.
    parameters : dict
        The parameters given for it.
    registry : ComponentRegistry
        Registry the component and any nested one are looked up in.

    Returns
    -------
    dict
        A new dict: the defaults, overridden by the parameters given. The
        parameters unchanged for a component the registry does not have.
    """
    if not isinstance(component_name, str) or component_name not in registry:
        return dict(parameters)
    schema = getattr(registry[component_name]["class"], "SCHEMA", None)
    completed = {
        **resolve_component_defaults(component_name, registry),
        **parameters,
    }
    for name, value in parameters.items():
        if schema is None or name not in schema.model_fields:
            continue
        if _nested_component(_unwrap_properties(value)) is None:
            continue
        if not _is_component_field(schema, name):
            continue
        completed[name] = _complete_nested(value, registry)
    return completed


def _complete_nested(value: Dict[str, Any], registry) -> Dict[str, Any]:
    """A nested component selection with its own parameters completed."""
    wrapped = value
    value = _unwrap_properties(value)
    params = value.get("params")
    if not isinstance(params, dict):
        params = {}
    selected = params.get("comp", {})
    if selected == {}:
        inner = {
            **value,
            "params": complete_parameters(value["component"], params, registry),
        }
    else:
        selected_params = selected.get("params")
        if not isinstance(selected_params, dict):
            selected_params = {}
        inner = {
            **value,
            "params": {
                **params,
                "comp": {
                    **selected,
                    "params": complete_parameters(
                        selected.get("component"), selected_params, registry
                    ),
                },
            },
        }
    if wrapped is not value:
        return {"properties": inner}
    return inner


def run_parameter_errors(
    model_name: str, parameters: Dict[str, Any], registry
) -> List[str]:
    """List what is wrong with a run's parameters for the given model.

    Parameters
    ----------
    model_name : str
        Registered name of the run's model.
    parameters : dict
        The run's parameters, as the run dialog sends them: bare values,
        search space envelopes and nested component selections. A parameter
        left out is not an error: the API completes it with its default
        before checking (``complete_parameters``).
    registry : ComponentRegistry
        Registry the model and any nested component are looked up in.

    Returns
    -------
    list of str
        One message per invalid parameter, each starting with the parameter's
        path. Empty when every parameter is valid.
    """
    return _component_errors(registry[model_name]["class"], parameters, registry, "")


def _component_errors(
    component_class, parameters: Dict[str, Any], registry, prefix: str
) -> List[str]:
    schema = component_class.SCHEMA
    errors: List[str] = []
    values: Dict[str, Any] = {}
    for name, raw in parameters.items():
        if name not in schema.model_fields:
            continue
        path = f"{prefix}{name}"
        value = _unwrap_properties(raw)
        nested = _nested_component(value)
        if nested is not None and _is_component_field(schema, name):
            component_name, params = nested
            if not isinstance(component_name, str) or component_name not in registry:
                errors.append(f"{path}: component {component_name!r} is not registered")
                continue
            errors.extend(
                _component_errors(
                    registry[component_name]["class"], params, registry, f"{path}."
                )
            )
            continue
        enveloped = isinstance(value, dict)
        kind = (
            "envelope"
            if enveloped and (value.get("optimize") is True or "fixed_value" in value)
            else "value"
        )
        try:
            validated = _field_adapter(schema, name, kind).validate_python(value)
        except ValidationError as error:
            errors.extend(_messages(path, error, enveloped))
            continue
        if not isinstance(validated, SearchSpace):
            values[name] = validated
            continue
        if validated.optimize:
            continue
        try:
            values[name] = _field_adapter(schema, name, "fixed").validate_python(
                validated.fixed_value
            )
        except ValidationError as error:
            fixed_path = f"{path}.fixed_value" if enveloped else path
            errors.extend(_messages(fixed_path, error, False))
    for violation in check_rules(schema, values).violations:
        targets = ", ".join(f"{prefix}{target}" for target in violation["targets"])
        errors.append(f"{targets}: {violation['message'].get('en')}")
    return errors


def _unwrap_properties(value: Any) -> Any:
    if isinstance(value, dict) and "properties" in value and len(value) == 1:
        return value["properties"]
    return value


def _nested_component(value: Any) -> Optional[Tuple[Any, Dict[str, Any]]]:
    if not isinstance(value, dict) or "component" not in value:
        return None
    params = value.get("params")
    if not isinstance(params, dict):
        params = {}
    selected = params.get("comp", {})
    if selected == {}:
        return value["component"], params
    if not isinstance(selected, dict):
        return None, {}
    selected_params = selected.get("params")
    if not isinstance(selected_params, dict):
        selected_params = {}
    return selected.get("component"), selected_params


@lru_cache(maxsize=None)
def _is_component_field(schema, name: str) -> bool:
    return "parent" in _field_adapter(schema, name, "value").json_schema()


@lru_cache(maxsize=None)
def _field_adapter(schema, name: str, kind: str) -> TypeAdapter:
    field = schema.model_fields[name]
    annotation = field.annotation
    if field.metadata:
        annotation = Annotated[(annotation, *field.metadata)]
    inner = None
    if isinstance(field.annotation, type) and issubclass(field.annotation, SearchSpace):
        inner = field.annotation.__pydantic_generic_metadata__["args"][0]
    if kind == "fixed":
        return TypeAdapter(annotation if inner is None else inner)
    if kind == "envelope" and inner is None:
        return TypeAdapter(SearchSpace[annotation])
    return TypeAdapter(annotation)


def _messages(path: str, error: ValidationError, enveloped: bool) -> List[str]:
    reasons: Dict[str, List[str]] = {}
    for detail in error.errors():
        location = [
            str(part)
            for part in detail["loc"]
            if isinstance(part, int) or part in ENVELOPE_KEYS
        ]
        if not enveloped and location[:1] == ["fixed_value"]:
            location = location[1:]
        reason = detail["msg"].removeprefix("Value error, ")
        where = reasons.setdefault(".".join([path, *location]), [])
        if reason not in where:
            where.append(reason)
    return [f"{where}: {' or '.join(found)}" for where, found in reasons.items()]
