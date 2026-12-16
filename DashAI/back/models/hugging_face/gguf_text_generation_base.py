"""Shared base for GGUF-backed text-generation models loaded via llama.cpp."""

import gc
import logging
import random
from typing import TYPE_CHECKING, Any, ClassVar, Dict, List, Optional, Tuple, Type

from DashAI.back.core.schema_fields import (
    BaseSchema,
    enum_field,
    float_field,
    int_field,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.downloads.downloadable import HFDownloadableMixin
from DashAI.back.models.generation_result import (
    GenerationResult,
    result_from_chat_completion,
)
from DashAI.back.models.hugging_face.llama_utils import load_llama_or_raise
from DashAI.back.models.text_to_text_generation_model import (
    FunctionCallResult,
    TextToTextGenerationTaskModel,
)
from DashAI.back.models.utils import (
    LLAMA_DEVICE_ENUM,
    LLAMA_DEVICE_PLACEHOLDER,
    LLAMA_DEVICE_TO_IDX,
)

if TYPE_CHECKING:
    from llama_cpp.llama_chat_format import (
        ChatFormatter,
        ChatFormatterResponse,
        LlamaChatCompletionHandler,
    )

log = logging.getLogger(__name__)

#: ``type`` discriminator of the OpenAI-style ``tools`` / ``tool_choice`` envelope.
_TOOL_TYPE = "function"

#: Legacy single-call field of a llama.cpp chat response message.
_FUNCTION_CALL_KEY = "function_call"

#: Modern multi-call envelope of a llama.cpp chat response message.
_TOOL_CALLS_KEY = "tool_calls"

#: GGUF metadata key that stores the checkpoint's Jinja chat template.
_CHAT_TEMPLATE_METADATA_KEY = "tokenizer.chat_template"

#: ``chat_format`` llama.cpp assigns when it renders the GGUF Jinja template.
_GGUF_TEMPLATE_CHAT_FORMAT = "chat_template.default"

#: llama.cpp's sentinel for a token that the vocabulary does not define.
_NO_TOKEN_ID = -1


def _extract_function_call(message: Any, function_name: str) -> Dict[str, Any]:
    """Extract the forced call from a llama.cpp chat response message.

    Reads the legacy ``function_call`` field or the modern ``tool_calls``
    envelope, both produced by llama.cpp's generic chat handler. Every
    malformed envelope shape (``None``/non-mapping message, non-mapping call
    payloads, malformed ``tool_calls`` entries) normalizes to the same
    ``RuntimeError`` instead of leaking low-level exceptions past the
    pipeline boundary.

    Parameters
    ----------
    message : Any
        The ``choices[0]["message"]`` value of the llama.cpp response.
    function_name : str
        The function the model was forced to call; used in the error message.

    Returns
    -------
    Dict[str, Any]
        The ``{"name", "arguments"}`` mapping emitted by llama.cpp.

    Raises
    ------
    RuntimeError
        If no function call carrying a name was emitted, or the response
        envelope is malformed.
    """
    function_call = _read_function_call(message)
    if not isinstance(function_call, dict) or not function_call.get("name"):
        raise RuntimeError(
            "The function calling model did not emit a call for "
            f"'{function_name}'. Response message: {message}"
        )
    return function_call


def _read_function_call(message: Any) -> Any:
    """Return the raw call payload of a llama.cpp message, or ``None``.

    Parameters
    ----------
    message : Any
        The ``choices[0]["message"]`` value of the llama.cpp response.

    Returns
    -------
    Any
        The legacy ``function_call`` payload or the first well-formed
        ``tool_calls`` entry's ``function`` payload; ``None`` when the
        message carries no usable call (malformed shapes included).
    """
    if not isinstance(message, dict):
        return None
    function_call = message.get(_FUNCTION_CALL_KEY)
    if function_call is not None:
        return function_call
    tool_calls = message.get(_TOOL_CALLS_KEY)
    if isinstance(tool_calls, list) and tool_calls:
        first_entry = tool_calls[0]
        if isinstance(first_entry, dict):
            return first_entry.get("function")
    return None


def _clear_accelerator_cache() -> None:
    """Ask PyTorch to release freed CUDA blocks when CUDA is available.

    Returns
    -------
    None
        Nothing. A cache-cleanup failure is logged and swallowed.
    """
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        log.warning(
            "Could not clear the CUDA cache after closing a llama model.",
            exc_info=True,
        )


def _release_llama_model(model: Any, label: str) -> None:
    """Close a llama.cpp backend and drop every reference that pins it.

    Parameters
    ----------
    model : Any
        The llama.cpp backend instance. It may or may not expose ``close``.
    label : str
        Component name used in the warning when the backend fails to close.

    Notes
    -----
    A close failure is logged at warning level and swallowed: cleanup must
    never mask the failure that ended the stage. The reference is dropped and
    the accelerator cache cleared even when the backend's own ``close`` raises.
    """
    close_method = None
    try:
        close_method = getattr(model, "close", None)
        if callable(close_method):
            close_method()
    except Exception:
        log.warning("Error closing %s backend.", label, exc_info=True)
    finally:
        # The bound method would keep the backend alive through gc.collect().
        close_method = None
        del model
        gc.collect()

    _clear_accelerator_cache()


def _sampling_seed(seed: int) -> int:
    """Return the seed one chat completion samples with.

    Parameters
    ----------
    seed : int
        The configured seed; a negative value asks for a random one.

    Returns
    -------
    int
        ``seed`` itself when it is 0 or more, otherwise a fresh random value
        below ``0xFFFFFFFF``, the value llama.cpp reserves for its own default.
    """
    if seed >= 0:
        return seed
    return random.SystemRandom().randrange(0xFFFFFFFF)


LLAMA_GENERATION_PARAMS = frozenset(
    {
        "max_tokens",
        "temperature",
        "top_p",
        "top_k",
        "min_p",
        "repeat_penalty",
        "presence_penalty",
        "frequency_penalty",
        "seed",
    }
)


def llama_sampling_arguments(model: Any) -> Dict[str, Any]:
    """Return every sampling argument of a llama.cpp chat completion.

    Each value is passed explicitly, so llama-cpp-python never falls back to
    its own defaults and the configured values are the ones that run. A
    subclass whose ``__init__`` predates the sampling fields and leaves one of
    them unset gets the shared default for it instead of an ``AttributeError``.

    Parameters
    ----------
    model : Any
        A text-generation model holding ``max_tokens``, ``temperature``,
        ``top_p``, ``top_k``, ``min_p``, ``repeat_penalty``,
        ``presence_penalty``, ``frequency_penalty`` and ``seed``.

    Returns
    -------
    Dict[str, Any]
        Keyword arguments for ``Llama.create_chat_completion``, with a
        negative seed replaced by a fresh random one.
    """
    return {
        "max_tokens": model.max_tokens,
        "temperature": model.temperature,
        "top_p": getattr(model, "top_p", DEFAULT_TOP_P),
        "top_k": getattr(model, "top_k", DEFAULT_TOP_K),
        "min_p": getattr(model, "min_p", DEFAULT_MIN_P),
        "repeat_penalty": getattr(model, "repeat_penalty", DEFAULT_REPEAT_PENALTY),
        "presence_penalty": getattr(
            model, "presence_penalty", DEFAULT_PRESENCE_PENALTY
        ),
        "frequency_penalty": model.frequency_penalty,
        "seed": _sampling_seed(getattr(model, "seed", DEFAULT_SEED)),
    }


class _TemplateKwargsFormatter:
    """Chat formatter that renders a GGUF template with fixed extra variables.

    Implements llama-cpp-python's public ``ChatFormatter`` protocol. The fixed
    variables are merged into every render and take precedence over any caller
    argument with the same name, so the checkpoint's policy cannot be dropped.
    """

    def __init__(
        self, formatter: "ChatFormatter", template_kwargs: Dict[str, Any]
    ) -> None:
        self._formatter = formatter
        self._template_kwargs = dict(template_kwargs)

    def __call__(
        self, *, messages: List[Any], **kwargs: Any
    ) -> "ChatFormatterResponse":
        return self._formatter(messages=messages, **{**kwargs, **self._template_kwargs})


def _special_token_text(model: Any, token_id: int) -> str:
    """Return the text of a special token, or ``""`` when it is undefined.

    Parameters
    ----------
    model : Any
        Loaded llama.cpp backend exposing ``detokenize``.
    token_id : int
        Token id to decode, or llama.cpp's ``-1`` missing-token sentinel.

    Returns
    -------
    str
        Decoded special token, empty for the missing-token sentinel.
    """
    if token_id == _NO_TOKEN_ID:
        return ""
    return model.detokenize([token_id], special=True).decode("utf-8", "replace")


def _require_gguf_chat_template(model: Any, label: str) -> str:
    """Return the GGUF Jinja chat template a Qwen-style checkpoint renders with.

    Parameters
    ----------
    model : Any
        The loaded llama.cpp backend.
    label : str
        Component name used in the error message.

    Returns
    -------
    str
        The ``tokenizer.chat_template`` GGUF metadata value.

    Raises
    ------
    RuntimeError
        If llama.cpp selected a built-in ``chat_format`` (which has no Jinja
        template to extend) or the GGUF file carries no chat template.
    """
    chat_format = getattr(model, "chat_format", None)
    if chat_format != _GGUF_TEMPLATE_CHAT_FORMAT:
        raise RuntimeError(
            f"{label} needs the GGUF chat template ({_GGUF_TEMPLATE_CHAT_FORMAT!r}) "
            f"to apply template variables, but llama.cpp selected chat_format "
            f"{chat_format!r}, which cannot carry them."
        )
    metadata = getattr(model, "metadata", None) or {}
    template = metadata.get(_CHAT_TEMPLATE_METADATA_KEY)
    if not isinstance(template, str) or not template.strip():
        raise RuntimeError(
            f"{label} has no chat template in its GGUF metadata, so template "
            "variables cannot be applied. Download the checkpoint again."
        )
    return template


def _require_template_variables(
    template: str, names: Dict[str, Any], label: str
) -> None:
    """Verify that every variable in ``names`` is read by the Jinja template.

    A variable that the template never references would be silently ignored,
    so this check fails instead of reporting a successful configuration.

    Raises
    ------
    RuntimeError
        If any name in ``names`` is not an undeclared variable of ``template``.
    """
    import jinja2
    import jinja2.meta
    from llama_cpp.llama_chat_format import Jinja2ChatFormatter

    environment = jinja2.Environment(
        extensions=[Jinja2ChatFormatter.IgnoreGenerationTags, jinja2.ext.loopcontrols]
    )
    referenced = jinja2.meta.find_undeclared_variables(environment.parse(template))
    unused: List[str] = []
    for name in names:
        if name not in referenced:
            unused.append(name)
    unused.sort()
    if unused:
        raise RuntimeError(
            f"The chat template of {label} does not reference {unused}, so those "
            "template variables would be ignored."
        )


def _build_template_handler(
    model: Any, template: str, template_kwargs: Dict[str, Any]
) -> "LlamaChatCompletionHandler":
    """Compose a public chat handler that renders ``template`` with the kwargs.

    The formatter uses the same special tokens and stop token that llama.cpp
    derives for its own GGUF template, so only the extra variables differ.

    Parameters
    ----------
    model : Any
        Loaded llama.cpp backend providing the checkpoint's special-token ids.
    template : str
        Jinja chat template stored in the GGUF metadata.
    template_kwargs : Dict[str, Any]
        Variables fixed for each chat-template render.

    Returns
    -------
    LlamaChatCompletionHandler
        Public llama.cpp chat handler using the wrapped Jinja formatter.
    """
    from llama_cpp.llama_chat_format import (
        Jinja2ChatFormatter,
        chat_formatter_to_chat_completion_handler,
    )

    eos_token_id = model.token_eos()
    formatter = Jinja2ChatFormatter(
        template=template,
        eos_token=_special_token_text(model, eos_token_id),
        bos_token=_special_token_text(model, model.token_bos()),
        stop_token_ids=[eos_token_id],
    )
    return chat_formatter_to_chat_completion_handler(
        _TemplateKwargsFormatter(formatter, template_kwargs)
    )


DEFAULT_MAX_TOKENS = 1024
DEFAULT_CONTEXT_WINDOW = 8192
DEFAULT_TEMPERATURE = 0.7
DEFAULT_FREQUENCY_PENALTY = 0.0
DEFAULT_TOP_P = 0.95
DEFAULT_TOP_K = 40
DEFAULT_MIN_P = 0.05
DEFAULT_REPEAT_PENALTY = 1.0
DEFAULT_PRESENCE_PENALTY = 0.0
DEFAULT_SEED = -1
MAX_CONTEXT_WINDOW = 131_072

_MAX_TOKENS_DESCRIPTION = MultilingualString(
    en=(
        "Maximum number of new tokens the model will generate per response. "
        "Roughly 1 token ≈ 0.75 English words. Set to 256 to 512 for short "
        "answers, 1024 to 2048 for detailed explanations, tables or code. Must not "
        "exceed the context window minus the prompt length."
    ),
    es=(
        "Número máximo de tokens nuevos que el modelo generará por respuesta. "
        "Aproximadamente 1 token ≈ 0.75 palabras en español. Use 256 a 512 "
        "para respuestas cortas, 1024 a 2048 para explicaciones detalladas, "
        "tablas o código. No debe superar la ventana de contexto menos la "
        "longitud del prompt."
    ),
    pt=(
        "Número máximo de tokens novos que o modelo gerará por resposta. "
        "Aproximadamente 1 token ≈ 0.75 palavras em português. Use 256 a 512 "
        "para respostas curtas, 1024 a 2048 para explicações detalhadas, tabelas "
        "ou código. Não deve exceder a janela de contexto menos o comprimento "
        "do prompt."
    ),
    de=(
        "Maximale Anzahl neuer Token, die das Modell pro Antwort erzeugt. "
        "Ungefähr 1 Token ≈ 0,75 englische Wörter. 256 bis 512 für kurze "
        "Antworten, 1024 bis 2048 für ausführliche Erklärungen, Tabellen oder Code. "
        "Darf die Kontextfenstergröße abzüglich der Prompt-Länge nicht "
        "überschreiten."
    ),
    zh=(
        "模型每次响应生成的最大新 token 数量。"
        "大约 1 token 约等于 0.75 个英文单词。短答案设为 256至512，"
        "详细说明、表格或代码设为 1024至2048。不得超过上下文窗口减去提示词长度的值。"
    ),
)

_MAX_TOKENS_ALIAS = MultilingualString(
    en="Max tokens",
    es="Tokens máximos",
    pt="Tokens máximos",
    de="Maximale neue Token",
    zh="最大 token 数",
)

_TEMPERATURE_DESCRIPTION = MultilingualString(
    en=(
        "Sampling temperature controlling output randomness (range 0.0 to 1.0). "
        "At 0.0 the model always picks the most likely token (greedy, fully "
        "deterministic). Use 0.1 to 0.3 for factual answers about documents and "
        "around 0.7 for conversational tasks. At 1.0 outputs are maximally "
        "varied and unpredictable. The default follows the model vendor's "
        "recommendation when there is one."
    ),
    es=(
        "Temperatura de muestreo que controla la aleatoriedad de la salida "
        "(rango 0.0 a 1.0). En 0.0 el modelo siempre elige el token más "
        "probable (greedy, totalmente determinista). Use 0.1 a 0.3 para "
        "respuestas factuales sobre documentos y alrededor de 0.7 para tareas "
        "conversacionales. En 1.0 las salidas son máximamente variadas e "
        "impredecibles. El valor por defecto sigue la recomendación del "
        "fabricante del modelo cuando existe."
    ),
    pt=(
        "Temperatura de amostragem que controla a aleatoriedade da saída "
        "(intervalo 0.0 a 1.0). Em 0.0 o modelo sempre escolhe o token mais "
        "provável (greedy, totalmente determinístico). Use 0.1 a 0.3 para "
        "respostas factuais sobre documentos e em torno de 0.7 para tarefas "
        "conversacionais. Em 1.0 as saídas são maximamente variadas e "
        "imprevisíveis. O valor padrão segue a recomendação do fabricante do "
        "modelo quando existe."
    ),
    de=(
        "Stichprobentemperatur zur Steuerung der Ausgabezufälligkeit (0.0 bis 1.0). "
        "Bei 0.0 wählt das Modell stets den wahrscheinlichsten Token (greedy, "
        "vollständig deterministisch). 0.1 bis 0.3 für sachliche Antworten zu "
        "Dokumenten, um 0.7 für Konversationsaufgaben. Bei 1.0 sind Ausgaben "
        "maximal variiert und unvorhersehbar. Der Standardwert folgt der "
        "Empfehlung des Modellherstellers, sofern es eine gibt."
    ),
    zh=(
        "控制输出随机性的采样温度（范围 0.0至1.0）。"
        "0.0 时模型始终选择最可能的 token（贪心，完全确定性）。"
        "针对文档的事实性回答建议 0.1至0.3，对话任务建议 0.7 左右。"
        "1.0 时输出变化最大，不可预测。默认值采用模型厂商的推荐值（如有）。"
    ),
)

_TEMPERATURE_ALIAS = MultilingualString(
    en="Temperature",
    es="Temperatura",
    pt="Temperatura",
    de="Temperatur",
    zh="温度",
)

_FREQUENCY_PENALTY_DESCRIPTION = MultilingualString(
    en=(
        "Penalizes tokens that have already appeared in the output based on "
        "how often they occur (range 0.0 to 2.0). At 0.0 there is no penalty, "
        "which keeps names, figures and citations exact when answering about "
        "documents. Values around 0.1 to 0.3 gently discourage repetition if a "
        "small model starts looping. High values (1.5+) strongly prevent reuse "
        "of any word, which may produce less coherent text."
    ),
    es=(
        "Penaliza los tokens que ya aparecieron en la salida según su "
        "frecuencia (rango 0.0 a 2.0). En 0.0 no hay penalización, lo que "
        "mantiene exactos los nombres, cifras y citas al responder sobre "
        "documentos. Valores entre 0.1 y 0.3 desincentivan suavemente la "
        "repetición si un modelo pequeño empieza a repetirse. Valores altos "
        "(1.5+) previenen fuertemente la reutilización de palabras, lo que "
        "puede producir texto menos coherente."
    ),
    pt=(
        "Penaliza os tokens que já apareceram na saída com base em sua "
        "frequência (intervalo 0.0 a 2.0). Em 0.0 não há penalização, o que "
        "mantém exatos os nomes, números e citações ao responder sobre "
        "documentos. Valores entre 0.1 e 0.3 desestimulam suavemente a "
        "repetição se um modelo pequeno começar a se repetir. Valores altos "
        "(1.5+) impedem fortemente a reutilização de palavras, o que pode "
        "produzir texto menos coerente."
    ),
    de=(
        "Bestraft Token, die bereits in der Ausgabe erschienen sind, basierend "
        "auf ihrer Häufigkeit (0.0 bis 2.0). Bei 0.0 gibt es keine Strafe, sodass "
        "Namen, Zahlen und Zitate bei Antworten zu Dokumenten exakt bleiben. "
        "Werte um 0.1 bis 0.3 hemmen Wiederholungen sanft, falls ein kleines Modell "
        "in Schleifen gerät. Hohe Werte (1.5+) verhindern die Wiederverwendung "
        "von Wörtern stark, was zu weniger kohärentem Text führen kann."
    ),
    zh=(
        "根据 token 在输出中出现的频率对其进行惩罚（范围 0.0至2.0）。"
        "0.0 时无惩罚，回答文档问题时可保持名称、数字和引用准确。"
        "如果小模型开始重复，0.1至0.3 左右可轻微抑制重复。"
        "高值（1.5+）会强烈阻止任何词的复用，可能导致文本连贯性下降。"
    ),
)

_FREQUENCY_PENALTY_ALIAS = MultilingualString(
    en="Frequency penalty",
    es="Penalización de frecuencia",
    pt="Penalização de frequência",
    de="Häufigkeitsstrafe",
    zh="频率惩罚",
)

_CONTEXT_WINDOW_ALIAS = MultilingualString(
    en="Context window",
    es="Ventana de contexto",
    pt="Janela de contexto",
    de="Kontextfenster",
    zh="上下文窗口",
)

_DEVICE_DESCRIPTION = MultilingualString(
    en=(
        "Hardware device for llama.cpp inference. 'CPU' runs the model "
        "fully in RAM with no GPU requirement. Selecting a GPU option "
        "offloads all layers for faster inference, setting n_gpu_layers=-1 "
        "so every transformer layer is GPU-accelerated."
    ),
    es=(
        "Dispositivo de hardware para la inferencia con llama.cpp. 'CPU' "
        "ejecuta el modelo completamente en RAM sin requisito de GPU. "
        "Seleccionar una opción de GPU descarga todas las capas para "
        "inferencia más rápida, estableciendo n_gpu_layers=-1 para que "
        "cada capa del transformer sea acelerada por GPU."
    ),
    pt=(
        "Dispositivo de hardware para inferência com llama.cpp. 'CPU' "
        "executa o modelo completamente na RAM sem requisito de GPU. "
        "Selecionar uma opção de GPU descarrega todas as camadas para "
        "inferência mais rápida, definindo n_gpu_layers=-1 para que "
        "cada camada do transformer seja acelerada por GPU."
    ),
    de=(
        "Hardware-Gerät für die llama.cpp-Inferenz. 'CPU' führt das Modell "
        "vollständig im RAM ohne GPU-Anforderung aus. Eine GPU-Option "
        "lagert alle Schichten für schnellere Inferenz aus und setzt "
        "n_gpu_layers=-1, damit jede Transformer-Schicht GPU-beschleunigt wird."
    ),
    zh=(
        "llama.cpp 推理所使用的硬件设备。'CPU' 完全在内存中运行模型，无需 GPU。"
        "选择 GPU 选项会将所有层卸载以加快推理速度，"
        "并设置 n_gpu_layers=-1 使每个 Transformer 层均由 GPU 加速。"
    ),
)

_DEVICE_ALIAS = MultilingualString(
    en="Device",
    es="Dispositivo",
    pt="Dispositivo",
    de="Gerät",
    zh="设备",
)


_VENDOR_DEFAULT_NOTE = {
    "en": "The default is the model vendor's value, or llama.cpp's {value}.",
    "es": (
        "El valor por defecto es el del fabricante del modelo, o {value} de "
        "llama.cpp si no lo publica."
    ),
    "pt": (
        "O valor padrão é o do fabricante do modelo, ou {value} do llama.cpp "
        "se ele não o publica."
    ),
    "de": (
        "Der Standardwert ist der des Modellherstellers, sonst {value} von llama.cpp."
    ),
    "zh": "默认值为模型厂商推荐的值；若厂商未给出，则为 llama.cpp 的 {value}。",
}


def _with_vendor_note(text: Dict[str, str], value: Any) -> MultilingualString:
    """Append the vendor default note to a field description.

    Parameters
    ----------
    text : Dict[str, str]
        Description by language code.
    value : Any
        llama.cpp's own default for the field, named in the note.

    Returns
    -------
    MultilingualString
        The description followed by the note in every language.
    """
    return MultilingualString(
        **{
            language: f"{sentence} {_VENDOR_DEFAULT_NOTE[language].format(value=value)}"
            for language, sentence in text.items()
        }
    )


_TOP_P_DESCRIPTION = _with_vendor_note(
    {
        "en": (
            "Nucleus sampling: each token is chosen only among the most likely "
            "tokens whose probabilities add up to this value (range 0.0至1.0). "
            "Lower values give more focused answers; 1.0 disables the filter."
        ),
        "es": (
            "Muestreo de núcleo: cada token se elige solo entre los tokens más "
            "probables cuyas probabilidades suman este valor (rango 0.0至1.0). "
            "Valores más bajos dan respuestas más enfocadas; 1.0 desactiva el "
            "filtro."
        ),
        "pt": (
            "Amostragem de núcleo: cada token é escolhido apenas entre os tokens "
            "mais prováveis cujas probabilidades somam este valor (intervalo "
            "0.0至1.0). Valores menores dão respostas mais focadas; 1.0 desativa o "
            "filtro."
        ),
        "de": (
            "Nucleus Sampling: Jeder Token wird nur aus den wahrscheinlichsten "
            "Token gewählt, deren Wahrscheinlichkeiten zusammen diesen Wert "
            "ergeben (0.0至1.0). Niedrigere Werte geben fokussiertere Antworten; "
            "1.0 deaktiviert den Filter."
        ),
        "zh": (
            "核采样：每个 token 只从累计概率达到该值的最可能 token 中选择"
            "（范围 0.0至1.0）。值越低回答越集中；1.0 表示不过滤。"
        ),
    },
    DEFAULT_TOP_P,
)

_TOP_P_ALIAS = MultilingualString(
    en="Top-p", es="Top-p", pt="Top-p", de="Top-p", zh="Top-p"
)

_TOP_K_DESCRIPTION = _with_vendor_note(
    {
        "en": (
            "Limits each choice to the K most likely tokens. Lower values give "
            "more focused answers; 0 disables the limit."
        ),
        "es": (
            "Limita cada elección a los K tokens más probables. Valores más bajos "
            "dan respuestas más enfocadas; 0 desactiva el límite."
        ),
        "pt": (
            "Limita cada escolha aos K tokens mais prováveis. Valores menores dão "
            "respostas mais focadas; 0 desativa o limite."
        ),
        "de": (
            "Beschränkt jede Wahl auf die K wahrscheinlichsten Token. Niedrigere "
            "Werte geben fokussiertere Antworten; 0 deaktiviert die Grenze."
        ),
        "zh": (
            "每一步只从概率最高的 K 个 token 中选择。值越低回答越集中；0 表示不限制。"
        ),
    },
    DEFAULT_TOP_K,
)

_TOP_K_ALIAS = MultilingualString(
    en="Top-k", es="Top-k", pt="Top-k", de="Top-k", zh="Top-k"
)

_MIN_P_DESCRIPTION = _with_vendor_note(
    {
        "en": (
            "Drops every token whose probability is below this fraction of the "
            "most likely token's probability (range 0.0 to 1.0). It removes unlikely "
            "words without fixing how many candidates remain; 0.0 disables it."
        ),
        "es": (
            "Descarta todo token cuya probabilidad sea menor que esta fracción de "
            "la probabilidad del token más probable (rango 0.0 to 1.0). Elimina "
            "palabras improbables sin fijar cuántos candidatos quedan; 0.0 lo "
            "desactiva."
        ),
        "pt": (
            "Descarta todo token cuja probabilidade seja menor que esta fração da "
            "probabilidade do token mais provável (intervalo 0.0 to 1.0). Remove "
            "palavras improváveis sem fixar quantos candidatos restam; 0.0 o "
            "desativa."
        ),
        "de": (
            "Verwirft jeden Token, dessen Wahrscheinlichkeit unter diesem Anteil "
            "der Wahrscheinlichkeit des wahrscheinlichsten Tokens liegt "
            "(0.0 to 1.0). Entfernt unwahrscheinliche Wörter, ohne die Zahl der "
            "Kandidaten festzulegen; 0.0 deaktiviert es."
        ),
        "zh": (
            "丢弃概率低于最可能 token 概率乘以该比例的所有 token（范围 0.0 to 1.0）。"
            "它去掉不太可能的词，而不固定候选数量；0.0 表示关闭。"
        ),
    },
    DEFAULT_MIN_P,
)

_MIN_P_ALIAS = MultilingualString(
    en="Min-p", es="Min-p", pt="Min-p", de="Min-p", zh="Min-p"
)

_REPEAT_PENALTY_DESCRIPTION = _with_vendor_note(
    {
        "en": (
            "Lowers the score of tokens that appeared among the most recent "
            "tokens by this factor (range 1.0 to 2.0). 1.0 disables it. Values around "
            "1.05 to 1.1 help small models that start looping; higher values can "
            "make them avoid names and figures they should repeat."
        ),
        "es": (
            "Reduce por este factor la puntuación de los tokens que aparecieron "
            "entre los más recientes (rango 1.0 to 2.0). 1.0 lo desactiva. Valores "
            "en torno a 1.05 to 1.1 ayudan a los modelos pequeños que empiezan a "
            "repetirse; valores más altos pueden hacer que eviten nombres y "
            "cifras que deberían repetir."
        ),
        "pt": (
            "Reduz por este fator a pontuação dos tokens que apareceram entre os "
            "mais recentes (intervalo 1.0 to 2.0). 1.0 o desativa. Valores em torno "
            "de 1.05 to 1.1 ajudam modelos pequenos que começam a se repetir; "
            "valores maiores podem fazê-los evitar nomes e números que deveriam "
            "repetir."
        ),
        "de": (
            "Senkt die Bewertung von Token, die unter den letzten Token "
            "vorkamen, um diesen Faktor (1.0 to 2.0). 1.0 deaktiviert es. Werte um "
            "1.05 to 1.1 helfen kleinen Modellen, die in Schleifen geraten; höhere "
            "Werte können dazu führen, dass sie Namen und Zahlen meiden, die sie "
            "wiederholen sollten."
        ),
        "zh": (
            "按该系数降低最近出现过的 token 的得分（范围 1.0 to 2.0）。1.0 表示关闭。"
            "1.05 to 1.1 左右可帮助开始重复的小模型；"
            "更高的值可能使模型回避本应重复的名称和数字。"
        ),
    },
    DEFAULT_REPEAT_PENALTY,
)

_REPEAT_PENALTY_ALIAS = MultilingualString(
    en="Repeat penalty",
    es="Penalización de repetición",
    pt="Penalização de repetição",
    de="Wiederholungsstrafe",
    zh="重复惩罚",
)

_PRESENCE_PENALTY_DESCRIPTION = _with_vendor_note(
    {
        "en": (
            "Penalizes every token that already appeared in the output by the same "
            "amount, however often it appeared (range 0.0至2.0). At 0.0 there is "
            "no penalty. Qwen suggests raising it up to 1.5 when a model repeats "
            "itself endlessly; high values can mix languages or make the model "
            "avoid exact names and figures."
        ),
        "es": (
            "Penaliza por igual todo token que ya apareció en la salida, sin "
            "importar cuántas veces (rango 0.0至2.0). En 0.0 no hay penalización. "
            "Qwen sugiere subirla hasta 1.5 cuando un modelo se repite sin fin; "
            "valores altos pueden mezclar idiomas o hacer que el modelo evite "
            "nombres y cifras exactos."
        ),
        "pt": (
            "Penaliza igualmente todo token que já apareceu na saída, não importa "
            "quantas vezes (intervalo 0.0至2.0). Em 0.0 não há penalização. A Qwen "
            "sugere aumentá-la até 1.5 quando um modelo se repete sem parar; "
            "valores altos podem misturar idiomas ou fazer o modelo evitar nomes "
            "e números exatos."
        ),
        "de": (
            "Bestraft jeden Token, der bereits in der Ausgabe vorkam, gleich "
            "stark, egal wie oft (0.0至2.0). Bei 0.0 gibt es keine Strafe. Qwen "
            "empfiehlt bis zu 1.5, wenn sich ein Modell endlos wiederholt; hohe "
            "Werte können Sprachen mischen oder exakte Namen und Zahlen meiden."
        ),
        "zh": (
            "对输出中已出现过的每个 token 施加相同的惩罚，与出现次数无关"
            "（范围 0.0至2.0）。0.0 表示无惩罚。模型无休止重复时，Qwen 建议提高到 1.5；"
            "过高的值可能导致语言混杂或回避准确的名称和数字。"
        ),
    },
    DEFAULT_PRESENCE_PENALTY,
)

_PRESENCE_PENALTY_ALIAS = MultilingualString(
    en="Presence penalty",
    es="Penalización de presencia",
    pt="Penalização de presença",
    de="Präsenzstrafe",
    zh="存在惩罚",
)

_SEED_DESCRIPTION = MultilingualString(
    en=(
        "Random seed for sampling. A fixed integer of 0 or more gives the same "
        "answer to the same prompt with identical settings. Use -1 for a new "
        "random seed on each call."
    ),
    es=(
        "Semilla aleatoria del muestreo. Un entero fijo de 0 o más da la misma "
        "respuesta al mismo prompt con la misma configuración. Use -1 para una "
        "semilla aleatoria nueva en cada llamada."
    ),
    pt=(
        "Semente aleatória da amostragem. Um inteiro fixo de 0 ou mais dá a "
        "mesma resposta ao mesmo prompt com as mesmas configurações. Use -1 para "
        "uma semente aleatória nova a cada chamada."
    ),
    de=(
        "Zufallsstartwert für das Sampling. Eine feste ganze Zahl ab 0 liefert bei "
        "gleichen Einstellungen dieselbe Antwort auf denselben Prompt. -1 "
        "verwendet bei jedem Aufruf einen neuen zufälligen Seed."
    ),
    zh=(
        "采样的随机种子。固定的 0 或正整数在相同设置下对同一提示给出相同回答。"
        "使用 -1 表示每次调用使用新的随机种子。"
    ),
)

_SEED_ALIAS = MultilingualString(
    en="Seed", es="Semilla", pt="Semente", de="Seed", zh="随机种子"
)


def _context_window_description(limit: int) -> MultilingualString:
    """Describe the context window field of a checkpoint.

    Parameters
    ----------
    limit : int
        The checkpoint's native context window, the largest accepted value.

    Returns
    -------
    MultilingualString
        The field description naming ``limit``.
    """
    return MultilingualString(
        en=(
            "Total token budget for a single forward pass, including both the "
            "input prompt and the generated response. Larger values hold more "
            "document text and longer conversations but reserve more RAM/VRAM "
            "and slow down long prompts on CPU. This model was trained with up "
            f"to {limit} tokens, its maximum."
        ),
        es=(
            "Presupuesto total de tokens para una sola pasada, incluyendo tanto "
            "el prompt de entrada como la respuesta generada. Valores más altos "
            "admiten más texto de documentos y conversaciones más largas, pero "
            "reservan más RAM/VRAM y hacen más lentos los prompts largos en CPU. "
            f"Este modelo se entrenó con hasta {limit} tokens, su máximo."
        ),
        pt=(
            "Orçamento total de tokens para uma única passagem, incluindo tanto "
            "o prompt de entrada quanto a resposta gerada. Valores maiores "
            "comportam mais texto de documentos e conversas mais longas, mas "
            "reservam mais RAM/VRAM e deixam prompts longos mais lentos em CPU. "
            f"Este modelo foi treinado com até {limit} tokens, seu máximo."
        ),
        de=(
            "Gesamtes Token-Budget für einen einzelnen Vorwärtsdurchlauf, "
            "einschließlich Eingabe-Prompt und generierter Antwort. Größere "
            "Werte fassen mehr Dokumenttext und längere Gespräche, reservieren "
            "aber mehr RAM/VRAM und verlangsamen lange Prompts auf der CPU. "
            f"Dieses Modell wurde mit bis zu {limit} Token trainiert, seinem "
            "Maximum."
        ),
        zh=(
            "单次前向传播的总 token 预算，包含输入提示和生成响应。"
            "较大的值可容纳更多文档文本和更长的对话，但会预留更多 RAM/VRAM，"
            "并使 CPU 上的长提示变慢。"
            f"该模型训练时最多使用 {limit} 个 token，即其上限。"
        ),
    )


def gguf_text_generation_schema(
    *,
    max_context_window: int,
    temperature: float = DEFAULT_TEMPERATURE,
    top_p: float = DEFAULT_TOP_P,
    top_k: int = DEFAULT_TOP_K,
    min_p: float = DEFAULT_MIN_P,
    repeat_penalty: float = DEFAULT_REPEAT_PENALTY,
    leading_fields: Optional[Dict[str, Any]] = None,
) -> Type[BaseSchema]:
    """Build the hyperparameter fields of a family of GGUF checkpoints.

    Every checkpoint shares the same fields. What differs is the native
    context window it was trained with, which bounds ``context_window`` and
    ``max_tokens``, and the sampling temperature its vendor recommends. Past
    the native window llama.cpp extrapolates positions the model never saw and
    the output degrades, so the form rejects it. The sampling defaults are
    the values the vendor publishes for the family. A family schema subclasses
    the returned class and documents where its values come from.

    Parameters
    ----------
    max_context_window : int
        Native context window of the checkpoints, in tokens.
    temperature : float, optional
        Default sampling temperature. Defaults to ``DEFAULT_TEMPERATURE``.
    top_p : float, optional
        Default nucleus sampling threshold. Defaults to ``DEFAULT_TOP_P``.
    top_k : int, optional
        Default number of candidate tokens. Defaults to ``DEFAULT_TOP_K``.
    min_p : float, optional
        Default minimum relative probability. Defaults to ``DEFAULT_MIN_P``.
    repeat_penalty : float, optional
        Default repetition penalty. Defaults to ``DEFAULT_REPEAT_PENALTY``.
    leading_fields : Dict[str, Any], optional
        Extra ``schema_field`` annotations by name, placed before the shared
        fields (for example the checkpoint and quantization choices).

    Returns
    -------
    Type[BaseSchema]
        The schema class. Its ``MAX_CONTEXT_WINDOW`` class variable holds
        ``max_context_window``.

    Notes
    -----
    The placeholders are sized for chat and questions about documents:

    * ``context_window`` is ``DEFAULT_CONTEXT_WINDOW`` (8192), or the native
      window when it is shorter. It holds a system prompt, a few retrieved
      passages or pages and the reply, and is the native window of the
      smallest checkpoint (SmolLM2). Its KV cache stays under about 1.3 GB
      even for the 12B checkpoint. The former 512 could not hold one document
      passage plus its answer.
    * ``max_tokens`` is ``DEFAULT_MAX_TOKENS`` (1024): room for several
      paragraphs, a table or a short code block. The former 100 cut most
      answers off mid-sentence.
    * ``frequency_penalty`` is ``DEFAULT_FREQUENCY_PENALTY`` (0.0). Answers
      about documents repeat names, figures and citations on purpose; a
      penalty pushes the model to paraphrase them, and no vendor recommends
      one for these checkpoints.
    * ``top_p``, ``top_k``, ``min_p`` and ``repeat_penalty`` default to the
      values llama-cpp-python applies when a caller leaves them out (0.95, 40,
      0.05 and 1.0). Every value is passed explicitly, so a family with vendor
      values overrides them and the form shows what actually runs.
    * ``presence_penalty`` is 0.0 and ``seed`` is -1, a new random seed per
      call. Without a seed llama-cpp-python chains each call's seed from a
      fixed start, so a reloaded model would replay the same samples.

    The sampling fields added after the first release carry a pydantic
    default equal to their placeholder, so stored configurations written
    before them still validate.
    """
    context_window = min(DEFAULT_CONTEXT_WINDOW, max_context_window)
    annotations = {
        "MAX_CONTEXT_WINDOW": ClassVar[int],
        **(leading_fields or {}),
        "max_tokens": schema_field(
            int_field(ge=1, le=max_context_window),
            placeholder=min(DEFAULT_MAX_TOKENS, context_window),
            description=_MAX_TOKENS_DESCRIPTION,
            alias=_MAX_TOKENS_ALIAS,
        ),
        "temperature": schema_field(
            float_field(ge=0.0, le=1.0),
            placeholder=temperature,
            description=_TEMPERATURE_DESCRIPTION,
            alias=_TEMPERATURE_ALIAS,
        ),
        "top_p": schema_field(
            float_field(ge=0.0, le=1.0),
            placeholder=top_p,
            description=_TOP_P_DESCRIPTION,
            alias=_TOP_P_ALIAS,
        ),
        "top_k": schema_field(
            int_field(ge=0),
            placeholder=top_k,
            description=_TOP_K_DESCRIPTION,
            alias=_TOP_K_ALIAS,
        ),
        "min_p": schema_field(
            float_field(ge=0.0, le=1.0),
            placeholder=min_p,
            description=_MIN_P_DESCRIPTION,
            alias=_MIN_P_ALIAS,
        ),
        "repeat_penalty": schema_field(
            float_field(ge=1.0, le=2.0),
            placeholder=repeat_penalty,
            description=_REPEAT_PENALTY_DESCRIPTION,
            alias=_REPEAT_PENALTY_ALIAS,
        ),
        "presence_penalty": schema_field(
            float_field(ge=0.0, le=2.0),
            placeholder=DEFAULT_PRESENCE_PENALTY,
            description=_PRESENCE_PENALTY_DESCRIPTION,
            alias=_PRESENCE_PENALTY_ALIAS,
        ),
        "frequency_penalty": schema_field(
            float_field(ge=0.0, le=2.0),
            placeholder=DEFAULT_FREQUENCY_PENALTY,
            description=_FREQUENCY_PENALTY_DESCRIPTION,
            alias=_FREQUENCY_PENALTY_ALIAS,
        ),
        "seed": schema_field(
            int_field(ge=-1),
            placeholder=DEFAULT_SEED,
            description=_SEED_DESCRIPTION,
            alias=_SEED_ALIAS,
        ),
        "context_window": schema_field(
            int_field(ge=1, le=max_context_window),
            placeholder=context_window,
            description=_context_window_description(max_context_window),
            alias=_CONTEXT_WINDOW_ALIAS,
        ),
        "device": schema_field(
            enum_field(enum=LLAMA_DEVICE_ENUM),
            placeholder=LLAMA_DEVICE_PLACEHOLDER,
            description=_DEVICE_DESCRIPTION,
            alias=_DEVICE_ALIAS,
        ),
    }
    namespace = {
        "__module__": __name__,
        "__qualname__": "GGUFTextGenerationFields",
        "__doc__": "Hyperparameter fields of GGUF text-generation checkpoints.",
        "__annotations__": annotations,
        "MAX_CONTEXT_WINDOW": max_context_window,
        "top_p": top_p,
        "top_k": top_k,
        "min_p": min_p,
        "repeat_penalty": repeat_penalty,
        "presence_penalty": DEFAULT_PRESENCE_PENALTY,
        "seed": DEFAULT_SEED,
    }
    return type(BaseSchema)("GGUFTextGenerationFields", (BaseSchema,), namespace)


class GGUFTextGenerationSchema(
    gguf_text_generation_schema(max_context_window=MAX_CONTEXT_WINDOW)
):
    """Schema for GGUF-based text-generation model hyperparameters.

    Controls generation length, sampling randomness, repetition penalty,
    context budget and the hardware device used by llama.cpp. Its context
    window ceiling is 128K tokens, the longest native window among the
    registered checkpoints; each family declares its own bounded schema.
    """


class GGUFTextGenerationModel(HFDownloadableMixin, TextToTextGenerationTaskModel):
    """Base class for GGUF quantized text-generation models loaded via llama.cpp.

    Each concrete subclass represents one specific checkpoint and sets the class
    attributes ``REPO_ID``, ``GGUF_PATTERN``, and ``DOWNLOAD_SIZE_BYTES``. The
    base class provides the shared ``hf_repos`` classmethod, a helper that locates
    the downloaded GGUF file on disk, the ``__init__`` that loads the model, and
    the ``generate`` method.

    Subclasses must NOT override ``hf_repos`` or ``_local_gguf_path`` unless they
    need non-standard repo layout.
    """

    REPO_ID: str = ""
    GGUF_PATTERN: str = ""
    DOWNLOAD_SIZE_BYTES: Optional[int] = None
    COMPATIBLE_COMPONENTS = ["TextToTextGenerationTask"]
    SCHEMA = GGUFTextGenerationSchema
    SUPPORTS_FUNCTION_CALLING: ClassVar[bool] = True

    #: Extra variables rendered into the checkpoint's Jinja chat template for
    #: every chat completion, both free-form and function-call. Qwen3 sets
    #: ``{"enable_thinking": False}``, which applies to all of its prompts.
    #: Other checkpoints leave it empty so their prompt rendering is unchanged.
    CHAT_TEMPLATE_KWARGS: ClassVar[Dict[str, Any]] = {}

    #: Chat handler installed by :meth:`_install_chat_template_kwargs`, kept so a
    #: repeated install is recognised as already applied.
    _template_chat_handler: Optional["LlamaChatCompletionHandler"] = None

    @classmethod
    def hf_repos(
        cls,
    ) -> List[Tuple[str, str, List[str]]]:
        """Return the single HuggingFace repo entry for this checkpoint.

        Returns
        -------
        list of tuple
            A list containing one 3-tuple ``(repo_id, "model", [gguf_pattern])``
            when ``REPO_ID`` is set, or an empty list otherwise.
        """
        if cls.REPO_ID:
            return [(cls.REPO_ID, "model", [cls.GGUF_PATTERN])]
        return []

    @classmethod
    def _local_gguf_path(cls):
        """Locate the downloaded GGUF file within this component's repo directory.

        Returns
        -------
        pathlib.Path
            Absolute path to the first file matching ``GGUF_PATTERN`` under the
            repo directory for ``REPO_ID``.

        Raises
        ------
        RuntimeError
            If no matching file exists because the download is missing or
            incomplete. The message names the component, repo directory and
            expected pattern, and asks the user to re-download.
        """
        repo_dir = cls._repo_dir(cls.REPO_ID)
        pattern = cls.GGUF_PATTERN or "*.gguf"
        matches = []
        for path in repo_dir.glob(pattern):
            if path.is_file():
                matches.append(path)
        matches.sort()
        if not matches:
            raise RuntimeError(
                f"{cls.__name__} could not find a downloaded GGUF file for repo "
                f"{cls.REPO_ID!r} in '{repo_dir}' matching GGUF_PATTERN "
                f"{pattern!r}. The download is missing or incomplete; "
                "download the component again before using it."
            )
        return matches[0]

    @classmethod
    def is_downloaded(cls) -> bool:
        """Return whether a GGUF file matching the checkpoint pattern exists.

        Unlike the generic HuggingFace check, a non-empty repo directory is not
        enough: a folder holding only a README, a cache or an ``.incomplete``
        file must not be treated as a finished download.

        Returns
        -------
        bool
            ``True`` when every repo in ``hf_repos()`` contains at least one
            file matching ``GGUF_PATTERN``; ``False`` otherwise.
        """
        repos = cls.hf_repos()
        if not repos:
            return False
        pattern = cls.GGUF_PATTERN or "*.gguf"
        for repo_id, *_ in repos:
            repo_dir = cls._repo_dir(repo_id)
            if not repo_dir.is_dir():
                return False
            if not any(path.is_file() for path in repo_dir.glob(pattern)):
                return False
        return True

    CACHEABLE = True
    GENERATION_PARAMS = LLAMA_GENERATION_PARAMS

    def __init__(self, **kwargs):
        """Load a GGUF checkpoint from disk and initialise the llama.cpp model.

        Parameters
        ----------
        **kwargs : dict
            max_tokens : int
                Maximum number of new tokens to generate per response.
            temperature : float
                Sampling temperature in [0.0, 1.0].
            top_p : float
                Nucleus sampling threshold in [0.0, 1.0].
            top_k : int
                Number of candidate tokens; 0 disables the limit.
            min_p : float
                Minimum probability relative to the top token, in [0.0, 1.0].
            repeat_penalty : float
                Penalty on recently repeated tokens in [1.0, 2.0].
            presence_penalty : float
                Penalty on tokens already in the output, in [0.0, 2.0].
            frequency_penalty : float
                Token-frequency penalty in [0.0, 2.0].
            seed : int
                Sampling seed; -1 draws a new random seed for each call.
            context_window : int
                Total token budget for a single forward pass, at most the
                schema's ``MAX_CONTEXT_WINDOW``.
            device : str
                Target device from ``LLAMA_DEVICE_ENUM``. CPU runs in RAM only;
                a GPU label enables full GPU offload via ``n_gpu_layers=-1``.

        Raises
        ------
        RuntimeError
            If ``llama-cpp-python`` is not installed, or if llama.cpp fails to
            load the checkpoint. The latter carries the model path, device,
            context window, a device-specific hint and the captured log excerpt.
        """
        try:
            from llama_cpp import Llama
        except ImportError as e:
            raise RuntimeError(
                "llama-cpp-python is not installed. "
                "Please install it to use this model."
            ) from e

        kwargs = self.validate_and_transform(kwargs)
        self.max_tokens = kwargs.pop("max_tokens")
        self.temperature = kwargs.pop("temperature")
        self.frequency_penalty = kwargs.pop("frequency_penalty")
        self.top_p = kwargs.pop("top_p")
        self.top_k = kwargs.pop("top_k")
        self.min_p = kwargs.pop("min_p")
        self.repeat_penalty = kwargs.pop("repeat_penalty")
        self.presence_penalty = kwargs.pop("presence_penalty")
        self.seed = kwargs.pop("seed")
        self.n_ctx = kwargs.pop("context_window")
        self._template_kwargs = self._resolve_chat_template_kwargs(kwargs)

        device_val = kwargs.get("device")
        use_gpu = LLAMA_DEVICE_TO_IDX.get(device_val, -1) >= 0
        main_gpu = LLAMA_DEVICE_TO_IDX.get(device_val, 0) if use_gpu else 0
        model_path = str(self._local_gguf_path())

        self.model = load_llama_or_raise(
            lambda: Llama(
                model_path=model_path,
                verbose=True,
                n_ctx=self.n_ctx,
                n_gpu_layers=-1 if use_gpu else 0,
                main_gpu=main_gpu,
            ),
            model_label=type(self).__name__,
            model_path=model_path,
            device=device_val,
            context_window=self.n_ctx,
        )
        try:
            self._install_chat_template_kwargs()
        except Exception:
            self.close()
            raise

    def _resolve_chat_template_kwargs(self, kwargs: Dict[str, Any]) -> Dict[str, Any]:
        """Return the chat-template variables for this checkpoint.

        Subclasses with a schema parameter that maps to a Jinja variable
        override this method, pop the parameter from ``kwargs`` and return it
        as a template variable. The default returns the static class values.

        Parameters
        ----------
        kwargs : Dict[str, Any]
            Validated model parameters not consumed by the base class.

        Returns
        -------
        Dict[str, Any]
            Variables rendered into the checkpoint's chat template.
        """
        return dict(self.CHAT_TEMPLATE_KWARGS)

    def _install_chat_template_kwargs(self) -> None:
        """Render the checkpoint's chat-template variables into its handler.

        llama-cpp-python 0.3.x has no ``chat_template_kwargs`` argument on
        ``create_chat_completion``. This method rebuilds the GGUF Jinja template
        as a public ``Jinja2ChatFormatter`` with the variables bound, and assigns
        the resulting handler to the public ``chat_handler`` attribute. Calling
        it again while that handler is installed is a no-op.

        Returns
        -------
        None
            Nothing. A checkpoint with no template variables is left untouched.

        Raises
        ------
        RuntimeError
            If the backend is missing, the backend already has a custom chat
            handler, the chat format is not the GGUF Jinja template, the
            template is missing, or the template does not read every variable
            (llama.cpp would otherwise ignore it silently).
        """
        template_kwargs = getattr(self, "_template_kwargs", None)
        if template_kwargs is None:
            raise RuntimeError(
                f"{type(self).__name__} has no resolved chat-template variables; "
                "build it from its schema instead of bypassing __init__."
            )
        if not template_kwargs:
            return
        label = type(self).__name__
        model = getattr(self, "model", None)
        if model is None:
            raise RuntimeError(
                f"{label} has no llama.cpp backend to apply {template_kwargs}."
            )
        if (
            self._template_chat_handler is not None
            and model.chat_handler is self._template_chat_handler
        ):
            return
        if model.chat_handler is not None:
            raise RuntimeError(
                f"{label} backend already has a custom chat handler; DashAI cannot "
                f"add template variables to it."
            )
        template = _require_gguf_chat_template(model, label)
        _require_template_variables(template, template_kwargs, label)
        handler = _build_template_handler(model, template, template_kwargs)
        model.chat_handler = handler
        self._template_chat_handler = handler
        log.debug("Applied chat-template kwargs %s to %s", template_kwargs, label)

    def set_generation_params(self, **params) -> None:
        """Update the generation parameters of an already loaded model.

        Parameters
        ----------
        **params
            Generation parameters. Keys outside ``GENERATION_PARAMS`` are ignored.
        """
        for name, value in params.items():
            if name in self.GENERATION_PARAMS:
                setattr(self, name, value)

    def close(self) -> None:
        """Release the llama.cpp backend and reclaim its accelerator memory.

        The backend is closed explicitly (instead of waiting for garbage
        collection), its reference is dropped, and the CUDA cache is cleared
        when available. The call is idempotent: a second call is a no-op. A
        failure while closing the backend is logged as a warning and never
        propagated, so cleanup cannot mask the failure that ended the stage.

        Returns
        -------
        None
            Nothing.
        """
        model = getattr(self, "model", None)
        self.model = None
        if model is None:
            return
        _release_llama_model(model, type(self).__name__)

    def _chat_completion_result(self, prompt: List[Dict[str, str]]) -> GenerationResult:
        """Run the chat completion and build the typed result."""
        response = self.model.create_chat_completion(
            messages=prompt, **llama_sampling_arguments(self)
        )
        return result_from_chat_completion(response)

    def generate_result(self, prompt: List[Dict[str, str]]) -> GenerationResult:
        """Generate a reply and report usage and finish reason.

        Parameters
        ----------
        prompt : list of dict
            Conversation history in OpenAI chat format.

        Returns
        -------
        GenerationResult
            Reply text with token usage and finish reason. A subclass that
            overrides ``generate`` is served through the base wrapper.
        """
        if type(self).generate is not GGUFTextGenerationModel.generate:
            return super().generate_result(prompt)
        return self._chat_completion_result(prompt)

    def generate(self, prompt: List[Dict[str, str]]) -> List[str]:
        """Generate a reply for the given chat prompt.

        Parameters
        ----------
        prompt : list of dict
            Conversation history in OpenAI chat format. Each dict must contain
            at least ``"role"`` (``"system"``, ``"user"``, or ``"assistant"``)
            and ``"content"`` (the message text).

        Returns
        -------
        list of str
            A single-element list containing the model's reply text, extracted
            from ``choices[0]["message"]["content"]``.
        """
        if type(self).generate is not GGUFTextGenerationModel.generate:
            # Reached through super() from a subclass override of generate.
            return self._chat_completion_result(prompt).to_outputs()
        return self.generate_result(prompt).to_outputs()

    def generate_function_call(
        self,
        messages: List[Dict[str, str]],
        functions: List[Dict[str, Any]],
    ) -> FunctionCallResult:
        """Produce a named function call via constrained sampling.

        The notebook's pattern (llama-cpp-python ``Functions.ipynb``) is used:
        the first function is forced through ``tool_choice`` so llama.cpp
        derives a GBNF grammar from the function's JSON ``parameters`` schema
        and the emitted arguments shape is deterministic rather than
        prompt-based. The sampling parameters are the same ones ``generate``
        passes (see ``llama_sampling_arguments``).

        Parameters
        ----------
        messages : List[Dict[str, str]]
            Chat messages (OpenAI format) as passed to ``generate``.
        functions : List[Dict[str, Any]]
            OpenAI-style function specs. The first spec is the one the model is
            forced to call.

        Returns
        -------
        FunctionCallResult
            The called function name and its raw ``arguments`` payload (the
            JSON-encoded string emitted by llama.cpp, left unresolved for the
            caller).

        Raises
        ------
        ValueError
            If no function spec carrying a ``name`` is provided.
        RuntimeError
            If the model did not emit a function call for the forced function.
        """
        if not functions or "name" not in functions[0]:
            raise ValueError(
                "generate_function_call requires at least one function spec "
                "carrying a 'name'."
            )
        function_name = functions[0]["name"]
        response = self.model.create_chat_completion(
            messages=messages,
            tools=[{"type": _TOOL_TYPE, "function": functions[0]}],
            tool_choice={
                "type": _TOOL_TYPE,
                "function": {"name": function_name},
            },
            **llama_sampling_arguments(self),
        )
        message = response["choices"][0]["message"]
        function_call = _extract_function_call(message, function_name)
        return FunctionCallResult(
            name=function_call["name"],
            arguments=function_call.get("arguments"),
        )
