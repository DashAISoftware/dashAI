from typing import Any, Optional

from DashAI.back.core.schema_fields import (
    BaseSchema,
    enum_field,
    schema_field,
    string_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.exceptions import RAGPromptTemplateError
from DashAI.back.models.RAG.prompts.generation.RAG_generation_prompt import (
    RAGGenerationPrompt,
)

TEMPLATES = {
    "en": (
        "You are a question-answering assistant with access to a set of "
        "retrieved documents.\n"
        "Your task is to answer the user's question using ONLY the "
        "information found in the documents below. If the documents do "
        "not contain enough information to answer the question, respond "
        'with "I don\'t know" and explain what information is missing.\n'
        "Cite the source of each claim with its document number in square "
        "brackets, such as [1], right after the claim. Prefer inserting the "
        'marker directly over using phrases such as "as stated in", '
        '"according to" or "as mentioned in", unless the user asks '
        "otherwise.\n"
        'Expected usage: "Dense retrieval encodes text into vectors [1] and '
        'enables semantic matching [2]."\n'
        'Usage to avoid: "As mentioned in [1], dense retrieval encodes text '
        'into vectors."\n'
        "Use ONLY the numbers of the retrieved documents shown above and "
        "never invent numbers.\n"
        "\n"
        "User question:\n"
        "{input}\n"
        "Search queries used for retrieval: {queries}\n"
        "\n"
        "Retrieved documents:\n"
        "{chunks}\n"
        "\n"
        "Answer:"
    ),
    "es": (
        "Eres un asistente de preguntas y respuestas con acceso a un "
        "conjunto de documentos recuperados.\n"
        "Tu tarea es responder la pregunta del usuario usando SOLAMENTE "
        "la información encontrada en los documentos a continuación. Si "
        "los documentos no contienen suficiente información para responder "
        'la pregunta, responde con "No lo sé" y explica qué información '
        "falta.\n"
        "Cita la fuente de cada afirmación con el número del documento entre "
        "corchetes, como [1], justo después de la afirmación. Prefiere "
        "insertar el marcador directamente en lugar de usar frases como "
        '"como indica", "según" o "como se menciona en", a menos que el '
        "usuario indique lo contrario.\n"
        'Uso esperado: "La recuperación densa codifica el texto en vectores '
        '[1] y permite la coincidencia semántica [2]."\n'
        'Uso a evitar: "Como se menciona en [1], la recuperación densa '
        'codifica el texto en vectores."\n'
        "Usa SOLO los números de los documentos recuperados mostrados arriba "
        "y nunca inventes números.\n"
        "\n"
        "Pregunta del usuario:\n"
        "{input}\n"
        "Consultas de búsqueda utilizadas para recuperar: {queries}\n"
        "\n"
        "Documentos recuperados:\n"
        "{chunks}\n"
        "\n"
        "Respuesta:"
    ),
    "pt": (
        "Você é um assistente de perguntas e respostas com acesso a um "
        "conjunto de documentos recuperados.\n"
        "Sua tarefa é responder à pergunta do usuário usando SOMENTE as "
        "informações encontradas nos documentos abaixo. Se os documentos "
        "não contiverem informações suficientes para responder à pergunta, "
        'responda com "Não sei" e explique quais informações estão '
        "faltando.\n"
        "Cite a fonte de cada afirmação com o número do documento entre "
        "colchetes, como [1], logo após a afirmação. Prefira inserir o "
        'marcador diretamente em vez de usar frases como "conforme indica", '
        '"segundo" ou "como mencionado em", a menos que o usuário peça o '
        "contrário.\n"
        'Uso esperado: "A recuperação densa codifica o texto em vetores [1] '
        'e permite a correspondência semântica [2]."\n'
        'Uso a evitar: "Como mencionado em [1], a recuperação densa codifica '
        'o texto em vetores."\n'
        "Use SOMENTE os números dos documentos recuperados mostrados acima e "
        "nunca invente números.\n"
        "\n"
        "Pergunta do usuário:\n"
        "{input}\n"
        "Consultas de pesquisa utilizadas para recuperar: {queries}\n"
        "\n"
        "Documentos recuperados:\n"
        "{chunks}\n"
        "\n"
        "Resposta:"
    ),
}


class DefaultQARAGGenerationPromptSchema(BaseSchema):
    """Schema for the default QA RAG generation prompt.

    Attributes:
        language: Language code for the response (en, es, pt).
        template: The prompt template string with placeholders.
    """

    language: schema_field(
        enum_field(enum=["en", "es", "pt"]),
        placeholder="en",
        description=MultilingualString(
            en="Language for the generated response.",
            es="Idioma de la respuesta generada.",
            pt="Idioma da resposta gerada.",
            de="Sprache der generierten Antwort.",
            zh="生成回复的语言。",
        ),
        alias=MultilingualString(
            en="Language",
            es="Idioma",
            pt="Idioma",
            de="Sprache",
            zh="语言",
        ),
    )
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
    )


class DefaultQARAGGenerationPrompt(RAGGenerationPrompt):
    """
    Default generation prompt for Question Answering tasks.
    This prompt is designed to guide the language model in generating
    answers based on provided context chunks.
    """

    SCHEMA = DefaultQARAGGenerationPromptSchema
    TEMPLATE_INJECTED_FROM_METADATA = True
    #: Registered component used when a user forks this default.
    CUSTOM_CLASS: str = "CustomRAGGenerationPrompt"
    DESCRIPTION: str = MultilingualString(
        en="Default prompt template used in the language generation step"
        " of RAG for Question Answering tasks.",
        es="Plantilla de prompt predeterminada utilizada en el paso de"
        " generación de lenguaje de RAG para tareas de preguntas y"
        " respuestas.",
        pt="Modelo de prompt padrão usado na etapa de geração de linguagem"
        " do RAG para tarefas de perguntas e respostas.",
        de="Standard-Prompt-Vorlage, die im Sprachgenerierungsschritt von"
        " RAG für Frage-Antwort-Aufgaben verwendet wird.",
        zh="用于问答任务的 RAG 语言生成步骤中的默认提示词模板。",
    )
    DISPLAY_NAME: str = MultilingualString(
        en="Default QA RAG Generation Prompt",
        es="Prompt de Generación RAG de Preguntas y Respuestas Predeterminado",
        pt="Prompt de Geração RAG de Perguntas e Respostas Padrão",
        de="Standard-QA-RAG-Generierungs-Prompt",
        zh="默认 QA RAG 生成提示词",
    )

    metadata = {
        "name": "Default QA RAG Generation Prompt",
        "description": "Default prompt template used in the language"
        " generation step of RAG for Question Answering tasks.",
        "type": "generation",
        "required_placeholders": RAGGenerationPrompt.required_placeholders,
        "optional_placeholders": RAGGenerationPrompt.optional_placeholders,
        "placeholder_descriptions": {
            "{input}": "The user input message.",
            "{chunks}": "The document chunks to be included in the context.",
            "{queries}": (
                "The search queries used for retrieval (transformed queries "
                "when query transformation is enabled). The line containing "
                "this placeholder is removed when not supplied."
            ),
        },
        "templates": TEMPLATES,
    }

    def __init__(self, **kwargs):
        """Initialize the default QA RAG generation prompt.

        Args:
            language: Language code (one of "en", "es", "pt").
            template: The prompt template string.
        """
        self.language = kwargs.pop("language")
        self.template = kwargs.pop("template")

    def format(
        self,
        input: str,
        chunks: str,
        queries: Optional[str] = None,
        **kwargs: Any,
    ) -> str:
        """Render the QA prompt by replacing placeholders with actual values.

        Args:
            input: The user's question.
            chunks: Retrieved document chunks to include as context.
            queries: The search queries used for retrieval, or None when the
                query transformation stage is disabled. When None, the line
                containing ``{queries}`` is removed.
            **kwargs: Additional formatting parameters.

        Returns:
            The fully formatted QA prompt string.

        Raises:
            RAGPromptTemplateError: If the template is missing required
                placeholders.
        """
        if not self.validate_template(self.template):
            raise RAGPromptTemplateError(
                "Template is missing required placeholders:"
                f" {self.required_placeholders}"
            )
        # Optional placeholders resolve on the raw template first so input text
        # containing a token such as ``{queries}`` is never mistaken for the
        # template's own token. Required substitution is then single-pass, so
        # inserted text is not re-expanded.
        buffer = self.render_queries(self.template, queries)
        return self.render_placeholders(buffer, {"{input}": input, "{chunks}": chunks})
