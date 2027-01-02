"""Keys a schema field adds to its own JSON Schema, kept as declared.

pydantic serializes ``Field(json_schema_extra=...)`` to plain JSON, so a
``MultilingualString`` placed there arrives as a dict with every language and is
never localized. Labels added through ``SchemaExtra`` are written after the
schema is generated and keep their type, which is what lets ``localize`` turn
them into the reader's language on the way out, the same as ``enumNames``.
"""

from typing import Any

from pydantic import GetJsonSchemaHandler
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import core_schema

#: What null means for a field that admits it: "No limit", "All features".
#: The form shows it instead of a generic "None" when the value is off.
NONE_LABEL_KEY = "x-none-label"


class SchemaExtra:
    """Annotation that adds keys to the JSON Schema of the type it annotates.

    Used as ``Annotated[T, SchemaExtra(title=...)]``. On a member of a union the
    keys land on that member's branch of ``anyOf``; on a whole field they land
    on the field.

    Parameters
    ----------
    **extra : Any
        Keys and values to add. Values are kept as they are, so a
        ``MultilingualString`` is still one when the API localizes the schema.
    """

    def __init__(self, **extra: Any) -> None:
        self.extra = extra

    def __get_pydantic_json_schema__(
        self, schema: core_schema.CoreSchema, handler: GetJsonSchemaHandler
    ) -> JsonSchemaValue:
        json_schema = handler(schema)
        json_schema = handler.resolve_ref_schema(json_schema)
        json_schema.update(self.extra)
        return json_schema

    def __repr__(self) -> str:
        return f"SchemaExtra({self.extra!r})"
