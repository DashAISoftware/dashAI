"""Typed payload contracts shared by the agentic evaluation collaborators.

Keeping the field names in one module stops the context, the evaluator and the
prompt components from drifting apart. The schema summary contract lives with
:class:`~DashAI.back.models.RAG.retrievers.base_retriever.BaseRetriever`, which
produces it.
"""

from __future__ import annotations

from typing import Dict, List, Sequence, TypedDict

from DashAI.back.models.RAG.documents import Chunk
from DashAI.back.models.RAG.retrievers.base_retriever import SchemaSummary

#: Structured chunk payload field names. The document id key is shared by chunk
#: payloads and document summaries, so it is declared once as ``DOCUMENT_ID``.
CHUNK_POSITION = "position"
CHUNK_TEXT = "text"

#: Structured document summary field names.
DOCUMENT_ID = "document_id"
DOCUMENT_NAME = "name"
DOCUMENT_CHUNKS = "chunks"
DOCUMENT_PAGES = "pages"

#: Canonical retrieval-evaluation verdict field names.
SUFFICIENT_KEY = "sufficient"
CALL_RETRIEVERS_KEY = "call_retrievers"
REQUEST_CHUNKS_KEY = "request_specific_chunks"
DISCARD_KEY = "discard_specific_chunks"

#: Canonical agentic reranker selection field name.
SELECTED_CHUNKS_KEY = "selected_chunks"

#: Key carrying the human-readable operations dropped while evaluating.
DROPPED_OPERATIONS_KEY = "dropped_operations"


class ChunkPayload(TypedDict):
    """One chunk as shown to the evaluation prompt."""

    document_id: int
    position: int
    text: str


def chunk_payloads(chunks: Sequence[Chunk]) -> List[ChunkPayload]:
    """Return the structured prompt payload of each chunk, in order.

    This is the single builder of chunk payloads: the retrieval evaluator and
    the filter evaluator both show chunks to the model through it.

    Parameters
    ----------
    chunks : Sequence[Chunk]
        The chunks to describe.

    Returns
    -------
    List[ChunkPayload]
        One payload per chunk with its document id, position and raw text.
    """
    return [
        {
            DOCUMENT_ID: chunk.document_id,
            CHUNK_POSITION: chunk.document_position,
            CHUNK_TEXT: chunk.text,
        }
        for chunk in chunks
    ]


class DocumentSummary(TypedDict):
    """One document summary as shown to the evaluation prompt."""

    document_id: int
    name: str | None
    chunks: int
    pages: int


#: 1-based retriever index to its recursive schema summary.
RetrieverCatalog = Dict[int, SchemaSummary]
