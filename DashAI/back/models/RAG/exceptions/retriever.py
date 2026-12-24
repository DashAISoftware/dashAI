"""Retriever-related RAG exceptions."""

from DashAI.back.models.RAG.exceptions.base import RAGWorkflowError


class RAGRetrieverError(RAGWorkflowError):
    """Error during retrieval."""


class RAGRetrieverMissingParameterError(RAGRetrieverError):
    """A required parameter was not provided to the retriever."""


class RAGRetrieverCompositeValidationError(RAGRetrieverError):
    """A composite or agentic retriever's own invariant is violated.

    Raised by a constructor or the single-child accessor for a parameter outside
    its contract (for example ``function_call_max_trials``) or a child count that
    must be exactly one. It is not a reference error and is not a
    :class:`ValueError`. Reference, placement and child-parent failures are
    :class:`RAGReferenceValidationError` instead.
    """


class RAGReferenceValidationError(RAGRetrieverError, ValueError):
    """A retriever reference is malformed, misplaced, or names an unknown component.

    Covers reference shape, unknown components and the child-parent rule. It is
    a :class:`ValueError`,
    so the services surface it to the API as a validation failure without
    translating it. Composite invariants that are not references use
    :class:`RAGRetrieverCompositeValidationError` instead.
    """


class RAGRetrieverEmptyChildrenError(RAGRetrieverError):
    """A composite retriever was configured with no children."""


class RAGRetrieverEvaluationError(RAGRetrieverError):
    """An LLM retrieval evaluation was malformed or could not be parsed."""


class RAGRetrieverRerankError(RAGRetrieverError):
    """A chunk scorer could not rank any chunk of the pool it was given."""
