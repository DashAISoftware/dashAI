from typing import Optional, Type, TypeVar, Union

from typing_extensions import Annotated

from DashAI.back.core.schema_fields.schema_extra import NONE_LABEL_KEY, SchemaExtra
from DashAI.back.core.utils import MultilingualString

T = TypeVar("T")


def none_type(
    t: T, none_label: Optional[Union[str, MultilingualString]] = None
) -> Type[Optional[T]]:
    """A type that also admits ``None``.

    Parameters
    ----------
    t : type
        The type of the value when there is one.
    none_label : str or MultilingualString, optional
        What ``None`` means for this field, as the user should read it: "No
        limit" for a depth, "All the components" for a count of components.
        Emitted as ``x-none-label``. Without it the form shows a generic
        "None", so pass it whenever null has a meaning of its own.

    Returns
    -------
    type
        ``Optional[t]``, annotated with the label when there is one.
    """
    if none_label is None:
        return Optional[t]
    if isinstance(none_label, str):
        none_label = MultilingualString(en=none_label)
    return Annotated[Optional[t], SchemaExtra(**{NONE_LABEL_KEY: none_label})]
