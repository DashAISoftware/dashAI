from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any, Dict, Type, TypeAlias

from kink import inject

from DashAI.back.core.schema_fields.base_schema import BaseSchema
from DashAI.back.core.schema_fields.component_field import (
    COMPONENT_KEY,
    PARAMS_KEY,
    declared_component_fields,
    is_component_ref,
)
from DashAI.back.dependencies.registry.component_registry import REGISTRY_CLASS_KEY

if TYPE_CHECKING:
    from DashAI.back.dependencies.registry import ComponentRegistry


def normalize_payload(data):
    """Recursively normalizes the frontend ``properties`` wrapper into the
    canonical ``{component, params}`` format.

    This is the factored-out version of the unwrapping logic found in
    ``model_factory._process_param`` (approximately line 162).

    The frontend auto-generated forms (``generateInitialValues`` in
    ``utils/schema.js``) produce a ``properties`` wrapper structure:

    .. code-block:: python

        {
            "properties": {
                "component": "ParentModelName",
                "params": {
                    "comp": {
                        "component": "ActualModelName",
                        "params": { ... sub‑params ... },
                    },
                },
            },
        }

    This function converts it into the canonical form that
    ``fill_objects()`` and ``model_class.SCHEMA.model_validate()`` expect:

    .. code-block:: python

        {"component": "ActualModelName", "params": { ... sub‑params ... }}

    Any scalar, list, or already-canonical dict values are returned
    unchanged.

    Parameters
    ----------
    data : Any
        Arbitrary JSON-like data (output of ``model_dump()`` or raw
        frontend payload) that may contain ``properties`` wrappers.

    Returns
    -------
    Any
        The same data with all ``properties`` wrappers replaced by the
        canonical ``{component, params}`` form.
    """
    if isinstance(data, dict):
        if "properties" in data and len(data) == 1:
            inner = data["properties"]
            if isinstance(inner, dict) and "component" in inner:
                raw_params = inner.get("params", {})
                comp = raw_params.get("comp", {})
                if isinstance(comp, dict) and "component" in comp:
                    return {
                        "component": comp["component"],
                        "params": normalize_payload(comp.get("params", {})),
                    }
                return normalize_payload(inner)
        return {k: normalize_payload(v) for k, v in data.items()}
    if isinstance(data, list):
        return [normalize_payload(item) for item in data]
    return data


@inject
def fill_objects(
    schema_instance: "BaseSchema",
    component_registry: "ComponentRegistry" = lambda di: di["component_registry"],
    *,
    lazy_model_classes: tuple[type, ...] = (),
) -> dict:
    """Fills in the schema instance, replacing the component fields with the
    target component. Returns the dumped dictionary of the schema instance.

    This function transforms all fields of the component into actual components.
    To do this, the component type is looked up in the component registry and
    instantiated using the corresponding parameters.

    Example
    ----------
    If the input schema_instance has a dict value:

    ```python
    schema_instance = {
        "dict_field": {"component": "ComponentName", "params": {}},
        "other_field": 1,
    }
    ```
    The function will transform it into:
    ```python
    schema_instance = {"dict_field": ComponentName(), "other_field": 1}
    ```
    Replacing the dictionary with a class instance and not modifying the other fields.

    Parameters
    ----------
    schema_instance : BaseSchema
        An instance of a component schema, constructed using the user's
        parameters.
    component_registry : ComponentRegistry
        Registry used to resolve component names to their classes.
    lazy_model_classes : tuple of type, optional
        Component classes that must be wrapped in a lazy proxy instead of being
        instantiated. Only component references whose class is a subclass of an
        entry are deferred; every other reference keeps the eager behavior.
        The deferred component's ``SCHEMA`` is still validated here, so invalid
        parameters fail during assembly rather than on first use. Empty by
        default, which preserves every existing caller.

    Returns
    -------
    dict
        The dictionary representation of the schema instance
        with the components filled in.
    """
    from DashAI.back.core.schema_fields.search_space import SearchSpace

    schema_params = schema_instance.model_dump()

    # A search space resolves to the value the library underneath expects. The
    # envelope is what the form sends and what the database stores; sklearn
    # wants the number. `ModelFactory` already unwraps it on the training path,
    # so this is the same resolution for every other caller.
    for field_name in schema_params:
        if isinstance(getattr(schema_instance, field_name, None), SearchSpace):
            schema_params[field_name] = getattr(schema_instance, field_name).resolve()

    for field_name, field_value in schema_params.items():
        if isinstance(field_value, dict) and {"component", "params"}.issubset(
            set(field_value.keys())
        ):
            component_class = component_registry[field_value["component"]]["class"]
            if lazy_model_classes and issubclass(component_class, lazy_model_classes):
                # Imported locally to avoid a schema-fields -> models cycle.
                from DashAI.back.models.lazy_llm import LazyLLM

                factory_params = dict(field_value["params"])
                # Mirror ``LLMFactory.create``: validate the parameters now so a
                # bad nested configuration fails during assembly, while the
                # constructor itself still runs lazily on first use.
                if (
                    hasattr(component_class, "SCHEMA")
                    and component_class.SCHEMA is not None
                ):
                    component_class.SCHEMA(**factory_params)
                schema_params[field_name] = LazyLLM(
                    lambda cls=component_class, p=factory_params: cls(**p),
                    label=field_value["component"],
                    supports_function_calling=(
                        component_class.supports_function_calling()
                    ),
                )
            else:
                schema_params[field_name] = component_class(**field_value["params"])
    return schema_params


#: Builds the live instance of one component reference: it receives the
#: registered component name and the reference's params, already validated.
ComponentBuilder: TypeAlias = Callable[[str, dict[str, Any]], Any]


class ComponentFieldError(ValueError):
    """A component field of a schema holds a value that cannot be built."""


class ComponentNotRegisteredError(ComponentFieldError):
    """A component field names a component that the registry does not hold."""


class ComponentFamilyError(ComponentFieldError):
    """A built component does not derive from the family its field declares."""


class ComponentSchemaError(ComponentFieldError):
    """A component class does not declare its own ``SCHEMA``."""


def build_component_fields(
    schema_instance: "BaseSchema",
    component_registry: "ComponentRegistry",
    *,
    exclude: frozenset[str] = frozenset(),
    builders: Mapping[str, ComponentBuilder] | None = None,
) -> dict[str, Any]:
    """Dump a validated schema, replacing each declared component field by its instance.

    The component fields are the ones the schema declares with
    ``component_field`` (see :func:`declared_component_fields`); a dict that
    merely looks like a reference is not built. Every other value is dumped
    unchanged, so the result is ``schema_instance.model_dump()`` with the
    component fields built.

    A reference is built in three steps. Its component is looked up in the
    registry, and its params are validated against the class ``SCHEMA``. The
    class is then called with them, unless *builders* holds a builder for the
    family the field declares; the builder receives the same validated params.
    The built instance must derive from that family.

    Search spaces are not resolved here; that is the concern of
    :func:`fill_objects`, which also builds every reference eagerly. This
    function leaves fields named in *exclude* out of the result, so a caller
    can build them itself, and it lets the caller decide how a family is built.

    Parameters
    ----------
    schema_instance : BaseSchema
        A schema instance validated against its class schema.
    component_registry : ComponentRegistry
        Registry used to resolve component names to their classes.
    exclude : frozenset[str], optional
        Names of schema fields to leave out of the result, for example the
        children of a composite, which the caller builds itself.
    builders : Mapping[str, ComponentBuilder] | None, optional
        Builder per family, keyed by the family name a field declares as its
        parent. A family without a builder is built as ``cls(**params)``.

    Returns
    -------
    dict[str, Any]
        The dumped schema, with each built component field replaced by its
        instance. An optional field holding ``None`` stays ``None``.

    Raises
    ------
    ComponentFieldError
        If a required field is ``None``, or a value is not a
        ``{component, params}`` reference.
    ComponentNotRegisteredError
        If a reference names a component the registry does not hold.
    ComponentFamilyError
        If a built component does not derive from the family its field declares.
    pydantic.ValidationError
        If the params of a reference do not satisfy the component's schema.
    """
    schema_type = type(schema_instance)
    family_builders: Mapping[str, ComponentBuilder] = builders or {}
    built: dict[str, Any] = schema_instance.model_dump(exclude=set(exclude))
    for name, spec in declared_component_fields(schema_type).items():
        if name in exclude:
            continue
        built[name] = _build_component_field(
            schema_type.__name__,
            name,
            spec.parent,
            spec.optional,
            built[name],
            component_registry,
            family_builders,
        )
    return built


def build_component(
    component_registry: "ComponentRegistry",
    component_name: str,
    params: dict[str, Any],
    *,
    family: str,
    where: str,
    builder: ComponentBuilder | None = None,
) -> Any:
    """Build one registered component from its name and its params.

    This is the single sequence every component construction goes through: the
    registered class is checked against *family*, its *params* are validated
    against its ``SCHEMA``, and then it is built. Without a *builder* the class
    is called with the params. With one, the builder builds the instance, and
    the instance must derive from *family* as well.

    Parameters
    ----------
    component_registry : ComponentRegistry
        Registry used to resolve the component name to its class.
    component_name : str
        Registered name of the component.
    params : dict[str, Any]
        Parameters of the component, validated against its class schema before
        it is built.
    family : str
        Name of the class the component must derive from.
    where : str
        Human-readable location of the component, used in the error messages.
    builder : ComponentBuilder | None, optional
        Builds the instance instead of calling the class, for example to defer
        its construction. It receives the same validated params.

    Returns
    -------
    Any
        The built component.

    Raises
    ------
    ComponentNotRegisteredError
        If the registry does not hold *component_name*.
    ComponentFamilyError
        If the registered class, or the instance a builder returns, does not
        derive from *family*.
    ComponentSchemaError
        If the registered class does not declare its own ``SCHEMA``.
    pydantic.ValidationError
        If *params* do not satisfy the component's schema.
    """
    component_class, _ = validate_component(
        component_registry, component_name, params, family=family, where=where
    )
    if builder is None:
        return component_class(**params)
    instance = builder(component_name, params)
    _require_family(where, family, component_name, type(instance))
    return instance


def validate_component(
    component_registry: "ComponentRegistry",
    component_name: str,
    params: dict[str, Any],
    *,
    family: str,
    where: str,
) -> tuple[type, "BaseSchema"]:
    """Resolve a registered component, check its family and validate its params.

    The steps that come before anything is built, in order: the name is looked
    up, the registered class is checked against *family*, and *params* are
    validated against the class ``SCHEMA`` through
    :func:`validate_component_class`. :func:`build_component` runs this
    sequence and then constructs the component; a caller that builds the
    component itself runs it alone.

    Parameters
    ----------
    component_registry : ComponentRegistry
        Registry used to resolve the component name to its class.
    component_name : str
        Registered name of the component.
    params : dict[str, Any]
        Parameters of the component, validated against its class schema.
    family : str
        Name of the class the component must derive from.
    where : str
        Human-readable location of the component, used in the error messages.

    Returns
    -------
    tuple[type, BaseSchema]
        The registered class and the validated schema instance of *params*.

    Raises
    ------
    ComponentNotRegisteredError
        If the registry does not hold *component_name*.
    ComponentFamilyError
        If the registered class does not derive from *family*.
    ComponentSchemaError
        If the registered class does not declare its own ``SCHEMA``.
    pydantic.ValidationError
        If *params* do not satisfy the component's schema.
    """
    component_class = resolve_component_family(
        component_registry, component_name, family=family, where=where
    )
    return component_class, validate_component_class(
        component_class, params, where=where
    )


def validate_component_class(
    component_class: type,
    params: dict[str, Any],
    *,
    where: str,
) -> BaseSchema:
    """Validate the params of a component class against its own ``SCHEMA``.

    Every component inherits ``SCHEMA`` from its base class, so a class that
    forgot to declare its own would silently validate against the empty base
    schema. Such a class is rejected here instead, for every family.

    Parameters
    ----------
    component_class : type
        The component class the params belong to. It must already be checked
        against its family.
    params : dict[str, Any]
        Parameters of the component, validated against its class schema.
    where : str
        Human-readable location of the component, used in the error message.

    Returns
    -------
    BaseSchema
        The validated schema instance of *params*.

    Raises
    ------
    ComponentSchemaError
        If *component_class* does not declare its own ``SCHEMA``.
    pydantic.ValidationError
        If *params* do not satisfy the class schema.
    """
    if component_class.SCHEMA is BaseSchema:
        raise ComponentSchemaError(
            f"{component_class.__name__} for {where} does not declare its own "
            "SCHEMA; every component must validate its parameters against a schema."
        )
    return component_class.SCHEMA.model_validate(params)


def resolve_component_family(
    component_registry: "ComponentRegistry",
    component_name: str,
    *,
    family: str,
    where: str,
) -> type:
    """Return the registered class of a component after checking its family.

    Callers that build the component themselves, in several steps, use this
    lookup; :func:`build_component` uses it as its first step.

    Parameters
    ----------
    component_registry : ComponentRegistry
        Registry used to resolve the component name to its class.
    component_name : str
        Registered name of the component.
    family : str
        Name of the class the component must derive from.
    where : str
        Human-readable location of the component, used in the error messages.

    Returns
    -------
    type
        The registered class of the component.

    Raises
    ------
    ComponentNotRegisteredError
        If the registry does not hold *component_name*.
    ComponentFamilyError
        If the registered class does not derive from *family*.
    """
    if component_name not in component_registry:
        raise ComponentNotRegisteredError(
            f"Component '{component_name}' for {where} is not registered."
        )
    component_class: type = component_registry[component_name][REGISTRY_CLASS_KEY]
    _require_family(where, family, component_name, component_class)
    return component_class


def _build_component_field(
    schema_name: str,
    name: str,
    family: str,
    optional: bool,
    value: Any,
    component_registry: "ComponentRegistry",
    builders: Mapping[str, ComponentBuilder],
) -> Any:
    """Build the instance of one declared component field from its dumped value.

    The class is checked against the family before its params are validated or
    it is constructed, so a wrong-family component is never built. A builder's
    result is checked as well, since a builder may return any object.

    Raises
    ------
    ComponentFieldError
        If the value is ``None`` for a required field, or is not a reference.
    ComponentNotRegisteredError
        If the reference names a component the registry does not hold.
    ComponentFamilyError
        If the component class, or a built instance, does not derive from
        *family*.
    """
    if value is None:
        if optional:
            return None
        raise ComponentFieldError(
            f"'{name}' is required in {schema_name} and must be a component reference."
        )
    if not is_component_ref(value) or not isinstance(value[PARAMS_KEY], dict):
        raise ComponentFieldError(
            f"'{name}' of {schema_name} must be a component reference with "
            f"'{COMPONENT_KEY}' and '{PARAMS_KEY}', got {value!r}."
        )
    return build_component(
        component_registry,
        value[COMPONENT_KEY],
        value[PARAMS_KEY],
        family=family,
        where=f"'{name}' of {schema_name}",
        builder=builders.get(family),
    )


def _require_family(
    where: str, family: str, component_name: str, component_class: type
) -> None:
    """Raise unless *component_class* derives from a class named *family*.

    The check matches class names along the MRO, as
    :meth:`ComponentRegistry.get_child_components` does, so it needs no import
    of the family's module.

    Parameters
    ----------
    where : str
        Human-readable location of the component, used in the error message.
    family : str
        Name of the class the component must derive from.
    component_name : str
        Registered name of the component, used in the error message.
    component_class : type
        The class to check.

    Raises
    ------
    ComponentFamilyError
        If no class in the MRO of *component_class* is named *family*.
    """
    if family not in {klass.__name__ for klass in component_class.__mro__}:
        raise ComponentFamilyError(
            f"Component '{component_name}' for {where} must be a {family}."
        )


def schema_placeholder_defaults(component_cls: "Type") -> Dict[str, Any]:
    """Collect the placeholder value declared for each schema parameter.

    The frontend seeds its form with these values, so filling them in makes a
    partial payload (for example a manual split, which carries no
    proportions, or a document upload that sends no loader parameters)
    validate exactly as the form would have submitted it.

    Parameters
    ----------
    component_cls : type
        A component class exposing ``get_schema``.

    Returns
    -------
    dict
        Parameter name to placeholder value, skipping parameters that declare
        no placeholder.
    """
    properties = component_cls.get_schema().get("properties", {})
    return {
        name: prop["placeholder"]
        for name, prop in properties.items()
        if "placeholder" in prop
    }
