"""Generic contract for the optional query transformation stage.

A transformer maps a user message and the previous conversation messages to
one or more search queries. The LLM+prompt family is only one implementation;
a pretrained transformation model can implement the same interface and
register under the same type.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import (
    TYPE_CHECKING,
    Any,
    ClassVar,
    Dict,
    Final,
    List,
    Optional,
    Sequence,
)

from DashAI.back.config_object import ConfigObject
from DashAI.back.core.schema_fields import BaseSchema
from DashAI.back.core.utils import MultilingualString

if TYPE_CHECKING:
    from DashAI.back.models.RAG.retrievers.capabilities import ChunkScorer


@dataclass(frozen=True)
class QueryTransformationResult:
    """Typed output of a query transformation.

    Attributes
    ----------
    queries : List[str]
        The transformed search queries. A single-query technique (rewriting)
        is represented as a one-element list.
    message : str
        Optional short, user-facing sentence describing what the transformer
        did. Empty when the model did not supply one.
    justification : str
        Optional short rationale for the transformation. Empty when the model
        did not supply one.
    """

    queries: List[str]
    message: str = ""
    justification: str = ""

    def to_list(self) -> List[str]:
        """Return a copy of the queries as a plain list.

        Returns
        -------
        List[str]
            A shallow copy of ``queries``.
        """
        return list(self.queries)


class QueryTransformationSchema(BaseSchema):
    """Empty base schema for query transformations.

    Concrete transformers declare their own ``SCHEMA`` with the parameters
    they need (a prompt, an LLM model, a history window, ...).
    """


class BaseQueryTransformation(ConfigObject):
    """Base class for every query transformation component.

    Implementations decide how many of the previous conversation messages to
    use when transforming the current message. This window is a phase
    parameter for the implementations that need it.
    """

    TYPE: Final[str] = "QueryTransformation"
    SCHEMA = QueryTransformationSchema

    DESCRIPTION: str = MultilingualString(
        en=(
            "Optional pre-retrieval stage that transforms a user message into "
            "one or more search queries."
        ),
        es=(
            "Etapa opcional previa a la recuperación que transforma el mensaje "
            "del usuario en una o varias consultas de búsqueda."
        ),
        pt=(
            "Etapa opcional antes da recuperação que transforma a mensagem do "
            "usuário em uma ou mais consultas de busca."
        ),
        de=(
            "Optionale Stufe vor dem Abruf, die eine Benutzernachricht in eine "
            "oder mehrere Suchanfragen umwandelt."
        ),
        zh="在检索之前将用户消息转换为一个或多个搜索查询的可选阶段。",
    )
    DISPLAY_NAME: str = MultilingualString(
        en="Query Transformation",
        es="Transformación de Consulta",
        pt="Transformação de Consulta",
        de="Abfragetransformation",
        zh="查询转换",
    )

    #: Inert technique metadata (``technique``, ``prompt_parent``, ...). It
    #: carries no ``TYPE``-like semantics, so it never influences registry
    #: base-type resolution; the frontend reads it to pair a transformer with
    #: its prompt family without hardcoding class names.
    metadata: Dict[str, Any] = {}

    #: Value a stored configuration takes for a parameter it omits, when that
    #: absence has a meaning other than the schema default (a stored
    #: decomposition without a sub-query cap runs uncapped, while a new
    #: session starts from the schema placeholder). The factory applies it to
    #: every listed key that the stored parameters do not carry.
    STORED_ABSENT_VALUES: ClassVar[Dict[str, Any]] = {}

    #: Component fields the index setup attaches after construction, such as the
    #: reranker. The factory never builds or validates them: it hands the
    #: constructor ``None`` for each one, so the instance starts without it.
    DEFERRED_COMPONENT_FIELDS: ClassVar[frozenset[str]] = frozenset()

    #: Optional retriever that reorders the merged multi-query retrieval pool.
    #: It is built with the retrieval infrastructure by the index setup, not by
    #: the transformer factory, and attached here; a transformer without one
    #: leaves it ``None``.
    reranker: Optional[ChunkScorer] = None

    @classmethod
    def get_metadata(cls) -> Dict[str, Any]:
        """Return the technique metadata declared by the subclass.

        Returns
        -------
        Dict[str, Any]
            A copy of the class ``metadata`` attribute.
        """
        return dict(cls.metadata)

    def close(self) -> None:
        """Release resources owned by this transformer.

        Lifecycle hook called by the pipeline when the transformation stage
        ends. The default implementation does nothing; subclasses holding a
        model override it and must keep the call idempotent.

        Returns
        -------
        None
            Nothing.
        """

    def transform(
        self,
        message: str,
        history: Sequence[Dict[str, str]],
    ) -> QueryTransformationResult:
        """Transform a user message into one or more search queries.

        Parameters
        ----------
        message : str
            The current user message.
        history : Sequence[Dict[str, str]]
            The conversation as earlier chat entries (``{"role", "content"}``
            dicts, oldest first, excluding the current message). The
            implementation decides how many previous messages to use.

        Returns
        -------
        QueryTransformationResult
            One or more transformed queries.

        Raises
        ------
        NotImplementedError
            Always; concrete subclasses implement this method.
        """
        raise NotImplementedError("Subclasses must implement this method.")
