"""Document and corpus knowledge shared by the agentic retrievers.

``RetrievalContext`` is the single owner of "which chunks exist and which
documents they belong to". It never formats text: prompt rendering belongs to
the prompt components and verdict parsing belongs to the evaluator.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Dict, List, Mapping

from DashAI.back.models.RAG.documents import Chunk, SourceDocument
from DashAI.back.models.RAG.retrievers.agentic_evaluation_contract import (
    DOCUMENT_CHUNKS,
    DOCUMENT_ID,
    DOCUMENT_NAME,
    DOCUMENT_PAGES,
    DocumentSummary,
)

if TYPE_CHECKING:
    from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever


class RetrievalContext:
    """Read-only document and corpus knowledge for one retrieval run.

    Parameters
    ----------
    documents : Mapping[int, SourceDocument]
        Known documents keyed by document id.
    corpus : Mapping[int, Mapping[int, Chunk]]
        Full chunk corpus keyed by document id and chunk id.
    """

    def __init__(
        self,
        documents: Mapping[int, SourceDocument],
        corpus: Mapping[int, Mapping[int, Chunk]],
    ) -> None:
        self._documents: Dict[int, SourceDocument] = dict(documents)
        self._corpus: Dict[int, Dict[int, Chunk]] = {}
        for document_id, document_chunks in corpus.items():
            self._corpus[document_id] = dict(document_chunks)

    @classmethod
    def from_retriever(cls, retriever: "BaseRetriever") -> "RetrievalContext":
        """Build a context from what a retriever and its children hold.

        Parameters
        ----------
        retriever : BaseRetriever
            Retriever whose :meth:`~BaseRetriever.collect_documents` and
            :meth:`~BaseRetriever.collect_corpus` supply the knowledge. A
            composite merges its children's knowledge into its own.

        Returns
        -------
        RetrievalContext
            A context exposing the documents and corpus.
        """
        return cls(retriever.collect_documents(), retriever.collect_corpus())

    def corpus(self) -> Mapping[int, Mapping[int, Chunk]]:
        """Return a deeply read-only view of the corpus mapping.

        Returns
        -------
        Mapping[int, Mapping[int, Chunk]]
            The corpus keyed by document id and chunk id. Both the outer mapping
            and each per-document chunk mapping are read-only.
        """
        frozen: Dict[int, Mapping[int, Chunk]] = {}
        for document_id, document_chunks in self._corpus.items():
            frozen[document_id] = MappingProxyType(document_chunks)
        return MappingProxyType(frozen)

    def documents(self) -> Mapping[int, SourceDocument]:
        """Return a read-only view of the document mapping.

        Returns
        -------
        Mapping[int, SourceDocument]
            The known documents keyed by document id.
        """
        return MappingProxyType(self._documents)

    def get_chunk(self, document_id: int, position: int) -> Chunk | None:
        """Return the chunk at a document position.

        Parameters
        ----------
        document_id : int
            Document id to search.
        position : int
            Zero-based ``Chunk.document_position`` to resolve.

        Returns
        -------
        Chunk | None
            The matching chunk, or ``None`` when the position is absent.
        """
        document_chunks = self._corpus.get(document_id, {})
        for chunk in document_chunks.values():
            if chunk.document_position == position:
                return chunk
        return None

    def document_payload(self) -> List[DocumentSummary]:
        """Return one structured summary entry per known document.

        Entries are sorted by document id and carry the raw document name
        (``None`` when the document is missing), chunk count and highest page
        number (``0`` when the chunks have no pages).

        Returns
        -------
        List[DocumentSummary]
            The document summaries in ascending document-id order.
        """
        document_ids = sorted(set(self._documents) | set(self._corpus))
        payload: List[DocumentSummary] = []
        for document_id in document_ids:
            document = self._documents.get(document_id)
            # Pipeline documents are SourceDocument, which names a document
            # by its file_name; the payload still exposes it as DOCUMENT_NAME.
            name = None if document is None else document.file_name
            document_chunks = list(self._corpus.get(document_id, {}).values())
            max_page = 0
            for chunk in document_chunks:
                if chunk.page is None:
                    continue
                if chunk.page > max_page:
                    max_page = chunk.page
            payload.append(
                {
                    DOCUMENT_ID: document_id,
                    DOCUMENT_NAME: name,
                    DOCUMENT_CHUNKS: len(document_chunks),
                    DOCUMENT_PAGES: max_page,
                }
            )
        return payload
