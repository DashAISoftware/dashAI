"""The options a session chooses for its evaluation strategy.

A strategy declares them in its ``SCHEMA`` (see ``BaseEvaluationStrategy``),
and a session stores them in ``ModelSession.strategy_params``, once for all its
runs. They are the source of truth for what they imply: the preprocessing a
scaling stands for is derived from them here, never edited on its own. The
session API and the session package import both come through this module, so
they cannot disagree on it.
"""

from typing import TYPE_CHECKING, Any, Dict, List, Optional

if TYPE_CHECKING:
    from DashAI.back.dependencies.registry import ComponentRegistry


class StrategyParamsError(ValueError):
    """The options given do not fit the strategy's schema."""


def resolve_strategy_params(
    strategy_class: type,
    given: Optional[Dict[str, Any]],
    component_registry: "ComponentRegistry",
) -> Dict[str, Any]:
    """Validate a session's strategy options and fill in what they leave out.

    Nothing given means the strategy's defaults: what its form starts on. A
    component may come in the nested shape the generated forms write
    (``normalize_payload``); it must be registered and descend from the
    field's parent, and its own parameters must be complete and valid, so
    what is stored is exactly what will be fitted.

    Parameters
    ----------
    strategy_class : type
        The session's evaluation strategy.
    given : dict, optional
        The options the client sent, or None.
    component_registry : ComponentRegistry
        Registry that resolves the components the options name.

    Returns
    -------
    dict
        The options, complete and JSON serialisable: ``{}`` for a strategy
        that declares none.

    Raises
    ------
    StrategyParamsError
        If a key is not one the schema declares, a value does not validate,
        or a component is unknown or of the wrong kind.
    """
    from pydantic import ValidationError

    from DashAI.back.core.schema_fields import resolve_component_defaults
    from DashAI.back.core.schema_fields.utils import normalize_payload

    schema = strategy_class.SCHEMA
    name = strategy_class.__name__
    if given is None:
        given = resolve_component_defaults(name, component_registry)
    given = normalize_payload(given)

    unknown = sorted(set(given) - set(schema.model_fields))
    if unknown:
        raise StrategyParamsError(
            f"Evaluation strategy {name} takes no option {', '.join(unknown)}."
        )
    try:
        values = schema.model_validate(given).model_dump(mode="json")
    except ValidationError as e:
        raise StrategyParamsError(
            f"Invalid options for evaluation strategy {name}: {e}"
        ) from e

    properties = strategy_class.get_schema().get("properties", {})
    for field, value in values.items():
        parent = _component_parent(properties.get(field, {}))
        if parent is None or value is None:
            continue
        values[field] = _resolved_component(field, value, parent, component_registry)
    return values


def _component_parent(prop: Dict[str, Any]) -> Optional[str]:
    """The parent a component field declares, optional or not."""
    if "parent" in prop:
        return prop["parent"]
    for option in prop.get("anyOf", []):
        if "parent" in option:
            return option["parent"]
    return None


def _resolved_component(
    field: str,
    value: Dict[str, Any],
    parent: str,
    component_registry: "ComponentRegistry",
) -> Dict[str, Any]:
    """Check a chosen component and validate its parameters with its schema."""
    from pydantic import ValidationError

    name = value["component"]
    offered = {
        child["name"]
        for child in component_registry.get_child_components(parent, recursive=True)
    }
    if name not in offered:
        raise StrategyParamsError(
            f"{name!r} cannot be the {field} of a session: choose one of "
            f"{sorted(offered)}."
        )
    component_class = component_registry[name]["class"]
    try:
        params = component_class.SCHEMA.model_validate(value["params"])
    except ValidationError as e:
        raise StrategyParamsError(f"Invalid parameters for {name}: {e}") from e
    return {"component": name, "params": params.model_dump(mode="json")}


def session_preprocessing_from_strategy(
    strategy_class: type, strategy_params: Dict[str, Any], input_refs: List[Any]
) -> List[Dict[str, Any]]:
    """The preprocessing steps a session's options stand for.

    The one place a session's derived preprocessing is computed: on creation,
    and to check that an imported session's steps are the ones its options
    give (``check_derived_preprocessing``).

    Parameters
    ----------
    strategy_class : type
        The session's evaluation strategy. Its ``DERIVES_PREPROCESSING`` must
        be true.
    strategy_params : dict
        The session's options, as ``resolve_strategy_params`` returns them.
    input_refs : list of ColumnRef
        The refs of the model's inputs.

    Returns
    -------
    list of dict
        The steps, in the JSON shape ``ConverterSequence`` stores.
    """
    return strategy_class.session_preprocessing(strategy_params, input_refs)


def check_derived_preprocessing(
    strategy_class: type,
    strategy_params: Optional[Dict[str, Any]],
    preprocessing: Optional[Dict[str, Any]],
    input_refs: List[Any],
    component_registry: "ComponentRegistry",
) -> None:
    """Check that a stored session's steps are the ones its options give.

    Only for a strategy that derives its preprocessing; any other session's
    steps are its own. A session stored before options existed has no options
    and must have no steps either: its scaling happened inside the run.

    Raises
    ------
    StrategyParamsError
        If the options do not validate, or the steps are not the ones they
        give, so a fitted preprocessing could not be trusted to match them.
    """
    from DashAI.back.preprocessing.column_ref import ConverterSequence

    if not getattr(strategy_class, "DERIVES_PREPROCESSING", False):
        return
    name = strategy_class.__name__
    steps = (preprocessing or {}).get("steps") or []
    if strategy_params is None:
        if steps:
            raise StrategyParamsError(
                f"A session of {name} saved without its options cannot have "
                "preprocessing steps."
            )
        return

    resolved = resolve_strategy_params(
        strategy_class, strategy_params, component_registry
    )
    expected = ConverterSequence(
        steps=session_preprocessing_from_strategy(strategy_class, resolved, input_refs)
    )
    if resolved != strategy_params or (
        ConverterSequence.model_validate({"steps": steps}).model_dump(mode="json")
        != expected.model_dump(mode="json")
    ):
        raise StrategyParamsError(
            f"The preprocessing of this {name} session is not the one its "
            "options give, so it cannot be imported."
        )


def legacy_strategy_params(strategy_class: type) -> Dict[str, Any]:
    """What a session stored before strategy options existed effectively chose.

    None of them: such a session chose nothing, so every field is None.
    """
    return dict.fromkeys(strategy_class.SCHEMA.model_fields)


def run_strategy_params(
    session_params: Optional[Dict[str, Any]], strategy_class: type
) -> Optional[Dict[str, Any]]:
    """The options a run records when it starts training.

    A run of a session with options records them. A run of a session stored
    before options existed records what such a session chose, except for the
    strategy that fits on every row: those runs keep standardising inside the
    run, a scaling no option describes and nothing saves, so they record None.
    That None is how the prediction stage tells them apart.
    """
    if session_params is not None:
        return session_params
    if getattr(strategy_class, "KIND", "holdout") == "full":
        return None
    return legacy_strategy_params(strategy_class)
