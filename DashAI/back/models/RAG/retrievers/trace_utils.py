"""Trace reference helpers shared by every retriever.

A retriever's ``retrieve()`` returns a :class:`RetrievalResult`: the retrieved
chunks and a JSON-serializable *trace node* (:class:`TraceNode`) built by
:meth:`BaseRetriever.build_trace_node`. A trace node describes which chunks this
retriever returned and, for composite retrievers, which child nodes produced
them. Trace nodes always carry ``name`` and ``chunks`` and may carry the optional
``description``, ``representation`` and ``schema_summary`` keys, which the
retriever renders from its own class and configuration.

The chunk reference string built here is the **single source of truth** for the
join key between the trace and the pipeline's ``Dict`` output row: the pipeline
keys its chunk map by the exact same ``"<document_id>_<position>"`` string, so
the frontend can join a trace reference to a chunk's text/record without
duplicating the chunk payload. The join is a LEFT-OUTER lookup: trace nodes may
reference chunks that did not survive to the pipeline's final chunk map (for
example cascade stages of a sequential retriever or re-rank candidates), so a
missing reference resolves to nothing and is not an error.
"""

from DashAI.back.models.RAG.documents import Chunk


def chunk_ref(chunk: Chunk) -> str:
    """Build the canonical reference string for a chunk.

    The format is ``f"<document_id>_<document_position>"`` — the SAME string the
    pipeline uses as the ``Dict`` output row key. Keeping the format here is what
    lets a trace node reference a chunk without repeating its text.

    Parameters
    ----------
    chunk : Chunk
        The chunk to reference.

    Returns
    -------
    str
        The ``"<document_id>_<position>"`` reference string.
    """
    return f"{chunk.document_id}_{chunk.document_position}"
