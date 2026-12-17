"""Prompt-related RAG exceptions."""

from DashAI.back.models.RAG.exceptions.base import RAGWorkflowError


class RAGPromptError(RAGWorkflowError):
    """Error in prompt template handling."""


class RAGPromptValidationError(RAGPromptError, ValueError):
    """Prompt template validation failed (blank, malformed or missing placeholders).

    A ``ValueError`` too, so that a configuration validator reports it with the
    same error contract as the other reference checks.
    """


class RAGPromptTemplateError(RAGPromptError):
    """The prompt template is missing required placeholders or is malformed."""
