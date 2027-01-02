from typing import Type, TypeVar, Union

from typing_extensions import Annotated

from DashAI.back.core.schema_fields.schema_extra import SchemaExtra
from DashAI.back.core.utils import MultilingualString

T = TypeVar("T")


def union_type(*types: Type) -> Type:
    """A type that admits a value of any of ``types``.

    The form offers one choice per member, so every member that is not an
    ``enum_field`` needs a name: wrap it in ``labeled`` ("Number of
    components", "Fraction of the variance"). An ``enum_field`` member is named
    by its own option labels. Nested calls are flattened, as with ``Union``.

    Parameters
    ----------
    *types : type
        Two or more member types.

    Returns
    -------
    type
        ``Union[types]``.
    """
    if len(types) < 2:
        raise TypeError("union_type needs at least two member types")
    return Union[types]


def labeled(t: T, title: Union[str, MultilingualString]) -> Type[T]:
    """Name one member of a ``union_type`` for the user.

    Parameters
    ----------
    t : type
        The member type, such as ``int_field(ge=1)``.
    title : str or MultilingualString
        What choosing this member means, emitted as the ``title`` of its
        ``anyOf`` branch.

    Returns
    -------
    type
        ``t``, annotated with its title.
    """
    if isinstance(title, str):
        title = MultilingualString(en=title)
    return Annotated[t, SchemaExtra(title=title)]
