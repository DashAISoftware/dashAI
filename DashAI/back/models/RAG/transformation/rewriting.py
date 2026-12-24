"""LLM-backed query rewriting (1-to-1)."""

from __future__ import annotations

from typing import Any, Dict, List

from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.exceptions import RAGTransformationOutputError
from DashAI.back.models.RAG.prompts.transformation.transformation_prompt import (
    QueryRewritingPrompt,
)
from DashAI.back.models.RAG.RAG_constants import (
    RAG_PRESET_RECOMMENDED_FOR_KEY,
    RAG_PROGRESS_JUSTIFICATION_KEY,
    RAG_PROGRESS_MESSAGE_KEY,
)
from DashAI.back.models.RAG.transformation.llm_query_transformation import (
    LLMQueryTransformation,
    LLMQueryTransformationSchema,
    transformation_prompt_field,
)


class LLMQueryRewriterSchema(LLMQueryTransformationSchema):
    """Schema for :class:`LLMQueryRewriter`.

    Attributes:
        prompt: The transformation prompt, which must be a rewriting prompt.
    """

    prompt: transformation_prompt_field(
        QueryRewritingPrompt, "DefaultQueryRewritingPrompt"
    )


class LLMQueryRewriter(LLMQueryTransformation):
    """Rewrites a user message into exactly one self-contained search query.

    The rewriting transformer is 1-to-1: it always returns a single query that
    folds the conversation context into the current request when needed.
    """

    SCHEMA = LLMQueryRewriterSchema

    DISPLAY_NAME: str = MultilingualString(
        en="LLM Query Rewriter",
        es="Reescritor de Consulta con LLM",
        pt="Reescritor de Consulta com LLM",
        de="LLM-Abfrage-Umschreiber",
        zh="LLM 查询改写器",
    )
    DESCRIPTION: str = MultilingualString(
        en="Rewrites a user message into a single self-contained search query.",
        es="Reescribe el mensaje del usuario en una única consulta de búsqueda"
        " autocontenida.",
        pt="Reescreve a mensagem do usuário em uma única consulta de busca"
        " autocontida.",
        de="Schreibt eine Benutzernachricht in eine einzelne eigenständige"
        " Suchanfrage um.",
        zh="将用户消息改写为单个自包含的搜索查询。",
    )

    EXPECTED_FUNCTION = "rewrite_query"
    ARGUMENT_KEY = "query"

    FUNCTION_DESCRIPTION: str = (
        "Rewrites the user message into one self-contained search query that "
        "keeps the original intent and folds in conversation context."
    )
    FUNCTION_PARAMETERS: Dict[str, Any] = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "The self-contained search query.",
            },
            RAG_PROGRESS_MESSAGE_KEY: {
                "type": "string",
                "description": (
                    "Optional one short user-facing sentence in the prompt "
                    "language describing what you did."
                ),
            },
            RAG_PROGRESS_JUSTIFICATION_KEY: {
                "type": "string",
                "description": (
                    "Optional one short sentence in the prompt language "
                    "explaining why you did it."
                ),
            },
        },
        "required": ["query"],
    }

    metadata = {
        "technique": "rewriting",
        "prompt_parent": "QueryRewritingPrompt",
        RAG_PRESET_RECOMMENDED_FOR_KEY: MultilingualString(
            en="Recommended for follow-up questions that depend on the conversation"
            ' (for example "and the second one?"), since the query becomes'
            " self-contained.",
            es="Se recomienda para preguntas de seguimiento que dependen de la"
            " conversación (por ejemplo «¿y la segunda?»), ya que la consulta pasa"
            " a ser autocontenida.",
            pt="Recomendado para perguntas de acompanhamento que dependem da"
            ' conversa (por exemplo "e a segunda?"), pois a consulta passa a ser'
            " autocontida.",
            de="Empfohlen für Folgefragen, die vom Gespräch abhängen (zum Beispiel"
            " „und die zweite?“), da die Suchanfrage dadurch eigenständig wird.",
            zh="适用于依赖对话上下文的追问（例如“那第二个呢？”），因为查询会变得自包含。",
        ),
    }

    def _render_prompt(self, message: str, history_block: str) -> str:
        """Render the rewriting prompt with the message and history block."""
        return self.prompt.format(input=message, history=history_block)

    def _parse_arguments(self, arguments: Dict[str, Any]) -> List[str]:
        """Parse a single rewritten query from the model arguments.

        Parameters
        ----------
        arguments : Dict[str, Any]
            The arguments mapping emitted by the model.

        Returns
        -------
        List[str]
            A one-element list with the rewritten query.

        Raises
        ------
        RAGTransformationOutputError
            If the ``query`` argument is missing or blank.
        """
        query = arguments.get(self.ARGUMENT_KEY)
        if not isinstance(query, str) or not query.strip():
            raise RAGTransformationOutputError(
                "The rewriting model did not return a 'query' string with text."
            )
        return [query]
