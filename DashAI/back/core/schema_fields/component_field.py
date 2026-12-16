from typing import Any, ClassVar, Type, get_args

from pydantic import BaseModel, Field, GetCoreSchemaHandler, GetJsonSchemaHandler
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import core_schema
from typing_extensions import Annotated


class ComponentType(BaseModel):
    component: str
    params: dict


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
    parents: list[str] = []
    _collect_parents(annotation, parents)
    if len(parents) != 1:
        raise ValueError(
            f"Expected exactly one component field in {annotation!r}, "
            f"found {len(parents)}."
        )
    return parents[0]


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
