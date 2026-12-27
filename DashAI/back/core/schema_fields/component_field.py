from typing import Any, ClassVar, NamedTuple, Type, TypeGuard, get_args

from pydantic import BaseModel, Field, GetCoreSchemaHandler, GetJsonSchemaHandler
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import core_schema
from typing_extensions import Annotated

#: Keys of a ``{component, params}`` reference, the shape of :class:`ComponentType`.
COMPONENT_KEY = "component"
PARAMS_KEY = "params"

#: Registry entry field holding the registered class of a component. It lives
#: in core, not in the registry module, because the registry imports
#: ``core.schema_fields`` and core must not import the registry back.
REGISTRY_CLASS_KEY = "class"


def is_component_ref(value: Any) -> TypeGuard[dict[str, Any]]:
    """Return whether ``value`` is a ``{component, params}`` reference dict.

    Parameters
    ----------
    value : Any
        Candidate configuration value.

    Returns
    -------
    bool
        ``True`` when ``value`` is a dict carrying a string ``component`` and a
        ``params`` entry.
    """
    return (
        isinstance(value, dict)
        and COMPONENT_KEY in value
        and PARAMS_KEY in value
        and isinstance(value.get(COMPONENT_KEY), str)
    )


class ComponentType(BaseModel):
    component: str
    params: dict


class ComponentFieldSpec(NamedTuple):
    """The component declared by one schema field.

    Attributes
    ----------
    parent : str
        The family name the field was declared with (``component_field(parent=...)``).
    optional : bool
        Whether the field also accepts ``None`` (declared with ``none_type``).
    """

    parent: str
    optional: bool


def _component_type_factory(parent: str) -> Type[ComponentType]:
    """Factory function to create a ComponentType parameterized by
    the component parent.
    It overwrites the schema of the model in order to show the parent field
    and avoid the $defs definitions.

    Parameters
    ----------
    parent: str
        The name of the parent class of the component.

    Returns
    -------
    type[ComponentType]
        A pydantic-like type to represent the component.
    """

    class ComponentTypeWithParent(ComponentType):
        component: str
        params: dict
        PARENT: ClassVar[str] = parent

        @classmethod
        def __get_pydantic_core_schema__(
            cls, source_type: Any, handler: GetCoreSchemaHandler
        ) -> core_schema.CoreSchema:
            return core_schema.typed_dict_schema(
                {
                    "component": core_schema.typed_dict_field(core_schema.str_schema()),
                    "params": core_schema.typed_dict_field(core_schema.dict_schema()),
                },
            )

        @classmethod
        def __get_pydantic_json_schema__(
            cls, core_schema: core_schema.CoreSchema, handler: GetJsonSchemaHandler
        ) -> JsonSchemaValue:
            json_schema = handler(core_schema)
            json_schema = handler.resolve_ref_schema(json_schema)
            json_schema["parent"] = parent
            return json_schema

    return ComponentTypeWithParent


def component_field(parent: str) -> Type[ComponentType]:
    """Function to create a custom pydantic-like type to support components.

    Parameters
    ----------
    parent: str
        The name of the parent class of the component.
        Is used to select the components to show to the user.

    Returns
    -------
    type[ComponentType]
        A pydantic-like type to represent the component.
    """
    return Annotated[
        _component_type_factory(parent),
        Field(),
    ]


def declared_component_parent(annotation: Any) -> str:
    """Return the parent name of the single component field in *annotation*.

    The annotation of a schema field (for example ``List[...]`` of a component
    field, or an optional one) is searched for the component type created by
    :func:`component_field`. Exactly one such type must be present, so a field
    that declares no parent, or two, is an error rather than a guess.

    Parameters
    ----------
    annotation : Any
        The annotation of a schema field.

    Returns
    -------
    str
        The ``parent`` name the component field was declared with.

    Raises
    ------
    ValueError
        If the annotation holds no component field or more than one.
    """
    parents = component_parents(annotation)
    if len(parents) != 1:
        raise ValueError(
            f"Expected exactly one component field in {annotation!r}, "
            f"found {len(parents)}."
        )
    return parents[0]


def component_parents(annotation: Any) -> list[str]:
    """Return the parent of every component field found in *annotation*.

    Parameters
    ----------
    annotation : Any
        The annotation of a schema field.

    Returns
    -------
    list[str]
        The ``parent`` of each component type inside the annotation, in order.
        Empty when the annotation holds no component field.
    """
    parents: list[str] = []
    _collect_parents(annotation, parents)
    return parents


def declared_component_fields(schema: type[BaseModel]) -> dict[str, ComponentFieldSpec]:
    """Return the component fields a schema declares, keyed by field name.

    The schema is the single source of a component's nested references: a
    field declared with :func:`component_field` (optionally wrapped in
    ``none_type``, ``list_field`` and the like) is a nested component whose
    family is its parent. A field holding two component types is ambiguous and
    is rejected instead of being guessed.

    Parameters
    ----------
    schema : type[BaseModel]
        The schema class to read.

    Returns
    -------
    dict[str, ComponentFieldSpec]
        Each component field's parent and whether it accepts ``None``, in the
        schema's field order.

    Raises
    ------
    ValueError
        If a field declares more than one component type.
    """
    specs: dict[str, ComponentFieldSpec] = {}
    for name, field in schema.model_fields.items():
        parents = component_parents(field.annotation)
        if len(parents) > 1:
            raise ValueError(
                f"Field '{name}' of {schema.__name__} declares {len(parents)} "
                "component fields; exactly one is allowed."
            )
        if parents:
            specs[name] = ComponentFieldSpec(
                parent=parents[0],
                optional=type(None) in get_args(field.annotation),
            )
    return specs


def _collect_parents(annotation: Any, parents: list[str]) -> None:
    """Append the parent of every component type found inside *annotation*."""
    if (
        isinstance(annotation, type)
        and issubclass(annotation, ComponentType)
        and "PARENT" in vars(annotation)
    ):
        parents.append(vars(annotation)["PARENT"])
        return
    for argument in get_args(annotation):
        _collect_parents(argument, parents)
