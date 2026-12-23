import re
from typing import Any, ClassVar, Dict, Final, List

from DashAI.back.config_object import ConfigObject
from DashAI.back.core.schema_fields import BaseSchema, schema_field, string_field
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.exceptions import RAGPromptValidationError


class PromptSchema(BaseSchema):
    """Schema for prompt templates.

    Attributes:
        template: The prompt template string with placeholders.
    """

    template: schema_field(
        string_field(),
        placeholder="",
        description="The prompt template with placeholders.",
        alias=MultilingualString(
            en="Prompt template",
            es="Plantilla de prompt",
            pt="Modelo de prompt",
            de="Promptvorlage",
            zh="提示词模板",
        ),
    )  # type: ignore


class BasePrompt(ConfigObject):
    """
    Base class for all RAG prompt templates.
    This class defines the interface for creating and formatting prompts.
    """

    TYPE: Final[str] = "Prompt"
    SCHEMA = PromptSchema
    DESCRIPTION: str = "Base class for RAG prompts."
    DISPLAY_NAME: str = "Base RAG Prompt"

    #: Whether a configuration may omit or blank this prompt's ``template``: the
    #: language-driven template is then injected from ``metadata["templates"]``
    #: before validation. Only the default prompts set it; every other prompt
    #: must carry its own template.
    TEMPLATE_INJECTED_FROM_METADATA: ClassVar[bool] = False

    #: Inert technique metadata of the prompt family. Every prompt inherits this
    #: empty mapping unless its class declares its own.
    metadata: ClassVar[Dict[str, Any]] = {}

    #: Placeholders every template of the prompt must contain. Each concrete
    #: prompt declares them, itself or through an ancestor; reading a prompt that
    #: declares none fails with AttributeError.
    required_placeholders: ClassVar[List[str]]

    @classmethod
    def merge_defaults(
        cls, schema_defaults: Dict[str, Any], caller_params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Return the prompt's parameters with the caller's values on top.

        Parameters
        ----------
        schema_defaults : Dict[str, Any]
            The placeholders resolved from the prompt's schema.
        caller_params : Dict[str, Any]
            The values the caller sent; they win over the schema defaults.

        Returns
        -------
        Dict[str, Any]
            The merged parameters.
        """
        return {**schema_defaults, **caller_params}

    @classmethod
    def check_template(cls, template: Any, where: str) -> None:
        """Check a template against the rules every prompt of this class obeys.

        The template must be a non-blank string that carries every required
        placeholder. This is the single owner of those rules.

        Parameters
        ----------
        template : Any
            The template to check.
        where : str
            Human-readable location of the template, used in error messages.

        Raises
        ------
        RAGPromptValidationError
            If the template is blank, not a string, or lacks a required
            placeholder.
        """
        if template is None or (isinstance(template, str) and not template.strip()):
            raise RAGPromptValidationError(
                f"'{where}' must not be blank; provide a template containing the "
                "required placeholders."
            )
        if not isinstance(template, str):
            raise RAGPromptValidationError(
                f"'{where}' must be a string, got {type(template).__name__}."
            )
        if not cls.validate_template(template):
            raise RAGPromptValidationError(
                f"Invalid template for prompt {cls.__name__}. "
                f"Required tokens are: {cls.get_required_placeholders()}"
            )

    @classmethod
    def validate_nested_template(cls, template: Any, where: str) -> None:
        """Validate the ``template`` a configuration sends for this prompt.

        A blank or absent template is accepted only when the prompt has its
        template injected from metadata (see
        :attr:`TEMPLATE_INJECTED_FROM_METADATA`); every other value goes through
        :meth:`check_template`.

        Parameters
        ----------
        template : Any
            The raw ``template`` value, or ``None`` when the key is absent.
        where : str
            Human-readable location of the template, used in error messages.

        Raises
        ------
        RAGPromptValidationError
            If the template fails :meth:`check_template`.
        """
        is_blank = template is None or (
            isinstance(template, str) and not template.strip()
        )
        if is_blank and cls.TEMPLATE_INJECTED_FROM_METADATA:
            return
        cls.check_template(template, where)

    @classmethod
    def get_metadata(cls) -> Dict[str, Any]:
        """Return the prompt-specific metadata declared by the subclass.

        Returns
        -------
        Dict[str, Any]
            A copy of the class ``metadata`` attribute.
        """
        return dict(cls.metadata)

    @classmethod
    def get_required_placeholders(cls) -> List[str]:
        """
        Get the list of required placeholders for the prompt template.
        Returns:
            List[str]: List of required placeholders.
        Raises:
            AttributeError: If the subclass does not define 'required_placeholders'.
        """
        return cls.required_placeholders

    @classmethod
    def validate_template(cls, template: str) -> bool:
        """
        Validate that the template contains all required placeholders.
        Args:
            template (str): The prompt template to be validated.
        Returns:
            bool: True if the template is valid, False otherwise.
        """
        return all(placeholder in template for placeholder in cls.required_placeholders)

    @staticmethod
    def render_placeholders(template: str, values: Dict[str, Any]) -> str:
        """Substitute every placeholder token in a single left-to-right pass.

        Matching is done against the *original* template only: a value inserted
        for one token is never re-scanned for further tokens. A user message or
        chunk that literally contains ``"{input}"`` (or any other token) is
        therefore preserved verbatim instead of being expanded again.

        Parameters
        ----------
        template : str
            Template containing zero or more placeholder tokens.
        values : Dict[str, Any]
            Mapping of placeholder token (for example ``"{input}"``) to its
            replacement value. Values are coerced with ``str``.

        Returns
        -------
        str
            The rendered template.
        """
        if not values:
            return template
        # Longest tokens first so a token that is a prefix of another (for
        # example ``"{n}"`` against ``"{n_max}"``) cannot shadow the longer one.
        tokens = sorted(values, key=len, reverse=True)
        pattern = re.compile("|".join(re.escape(token) for token in tokens))
        return pattern.sub(lambda match: str(values[match.group(0)]), template)

    @classmethod
    def render_optional(cls, template: str, key: str, value: Any) -> str:
        """Render an optional placeholder following the line-drop contract.

        When ``value`` is ``None`` every physical line containing ``key`` is
        removed, so an optional sentence collapses entirely instead of leaving
        a dangling fragment. Otherwise ``key`` is replaced in place with
        ``str(value)``.

        Parameters
        ----------
        template : str
            Template that may contain the optional placeholder token.
        key : str
            The optional placeholder token (for example ``"{n_max}"``).
        value : Any
            Replacement value. When ``None`` the token's lines are dropped.

        Returns
        -------
        str
            The rendered template.
        """
        if value is None:
            kept: List[str] = []
            for line in template.split("\n"):
                if key not in line:
                    kept.append(line)
            return "\n".join(kept)
        return template.replace(key, str(value))

    def format(self, input: str, **kwargs: Any) -> str:
        """
        Instantiate and format the prompt.
        Args:
            input (str): The input to be formatted.
            **kwargs: Additional keyword arguments for formatting.
        Returns:
            str: The formatted prompt.
        """
        raise NotImplementedError("Subclasses must implement this method.")
