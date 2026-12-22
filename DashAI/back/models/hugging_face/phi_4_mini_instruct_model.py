from typing import List

from DashAI.back.core.schema_fields import (
    enum_field,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString, proper_name
from DashAI.back.models.generation_result import (
    GenerationResult,
    result_from_chat_completion,
)
from DashAI.back.models.hugging_face.gguf_text_generation_base import (
    LLAMA_GENERATION_PARAMS,
    _release_llama_model,
    gguf_text_generation_schema,
    llama_sampling_arguments,
)
from DashAI.back.models.hugging_face.llama_utils import load_llama_or_raise
from DashAI.back.models.text_to_text_generation_model import (
    TextToTextGenerationTaskModel,
)
from DashAI.back.models.utils import (
    LLAMA_DEVICE_TO_IDX,
)


def _quantization_label(
    name: str, en: str, es: str, pt: str, de: str, zh: str
) -> MultilingualString:
    """Name a GGUF file by its quantization type plus a short gloss."""
    return MultilingualString(
        en=f"{name} ({en})",
        es=f"{name} ({es})",
        pt=f"{name} ({pt})",
        de=f"{name} ({de})",
        zh=f"{name}（{zh}）",
    )


#: What each GGUF file is called in the quantization dropdown.
_PHI4_QUANTIZATION_LABELS = {
    "Phi-4-mini-instruct-Q2_K.gguf": _quantization_label(
        "Q2_K",
        "2-bit, smallest",
        "2 bits, el más pequeño",
        "2 bits, o menor",
        "2 Bit, am kleinsten",
        "2 位，最小",
    ),
    "Phi-4-mini-instruct-Q2_K_L.gguf": _quantization_label(
        "Q2_K_L",
        "2-bit, large",
        "2 bits, grande",
        "2 bits, grande",
        "2 Bit, groß",
        "2 位，大",
    ),
    "Phi-4-mini-instruct-Q3_K_M.gguf": _quantization_label(
        "Q3_K_M",
        "3-bit, medium",
        "3 bits, medio",
        "3 bits, médio",
        "3 Bit, mittel",
        "3 位，中",
    ),
    "Phi-4-mini-instruct-Q4_K_M.gguf": _quantization_label(
        "Q4_K_M",
        "4-bit, medium",
        "4 bits, medio",
        "4 bits, médio",
        "4 Bit, mittel",
        "4 位，中",
    ),
    "Phi-4-mini-instruct-Q5_K_M.gguf": _quantization_label(
        "Q5_K_M",
        "5-bit, medium",
        "5 bits, medio",
        "5 bits, médio",
        "5 Bit, mittel",
        "5 位，中",
    ),
    "Phi-4-mini-instruct-Q6_K.gguf": _quantization_label(
        "Q6_K", "6-bit", "6 bits", "6 bits", "6 Bit", "6 位"
    ),
    "Phi-4-mini-instruct.BF16.gguf": _quantization_label(
        "BF16",
        "16-bit, unquantized",
        "16 bits, sin cuantizar",
        "16 bits, sem quantização",
        "16 Bit, nicht quantisiert",
        "16 位，未量化",
    ),
    "Phi-4-mini-instruct.Q8_0.gguf": _quantization_label(
        "Q8_0", "8-bit", "8 bits", "8 bits", "8 Bit", "8 位"
    ),
}

_PHI4_MINI_FIELDS = gguf_text_generation_schema(
    max_context_window=131_072,
    temperature=0.0,
    leading_fields={
        "model_name": schema_field(
            enum_field(
                enum=[
                    "unsloth/Phi-4-mini-instruct-GGUF",
                ],
                labels={
                    "unsloth/Phi-4-mini-instruct-GGUF": proper_name(
                        "unsloth/Phi-4-mini-instruct-GGUF"
                    ),
                },
            ),
            placeholder="unsloth/Phi-4-mini-instruct-GGUF",
            description=MultilingualString(
                en=(
                    "Phi-4-mini-instruct is a lightweight open model built upon"
                    " synthetic data and filtered publicly available websites,"
                    " with a focus on high-quality, reasoning dense data. The"
                    " model belongs to the Phi-4 model family and supports"
                    " 128K token context length. The model underwent an"
                    " enhancement process, incorporating both supervised"
                    " fine-tuning and direct preference optimization to support"
                    " precise instruction adherence and robust safety measures."
                ),
                es=(
                    "Phi-4-mini-instruct es un modelo abierto ligero construido"
                    " sobre datos sintéticos y sitios web disponibles"
                    " públicamente filtrados, con un enfoque en datos de alta"
                    " calidad y densos en razonamiento. El modelo pertenece a la"
                    " familia de modelos Phi-4 y soporta un contexto de longitud"
                    " de 128K tokens. El modelo se sometió a un proceso de"
                    " mejora, incorporando tanto ajuste fino (fine-tuning)"
                    " supervisado como optimización directa de preferencias para"
                    " soportar una adherencia precisa a las instrucciones y"
                    " medidas de seguridad."
                ),
                pt=(
                    "Phi-4-mini-instruct é um modelo aberto e leve construído"
                    " sobre dados sintéticos e sites públicos filtrados, com foco"
                    " em dados de alta qualidade e densos em raciocínio. O modelo"
                    " pertence à família de modelos Phi-4 e suporta comprimento"
                    " de contexto de 128K tokens. O modelo passou por um processo"
                    " de aprimoramento, incorporando tanto ajuste fino"
                    " (fine-tuning) supervisionado quanto otimização direta de"
                    " preferências, para suportar adesão precisa às instruções e"
                    " medidas robustas de segurança."
                ),
                de=(
                    "Phi-4-mini-instruct ist ein leichtgewichtiges offenes Modell,"
                    " das auf synthetischen Daten und gefilterten, öffentlich"
                    " verfügbaren Websites aufbaut, mit Schwerpunkt auf"
                    " hochwertigen, reasoning-intensiven Daten. Das Modell gehört zur"
                    " Phi-4-Modellfamilie und unterstützt eine Kontextlänge von"
                    " 128K Token. Das Modell durchlief einen Verbesserungsprozess,"
                    " der sowohl überwachtes Fine-Tuning als auch direkte"
                    " Präferenzoptimierung umfasst, um präzise Befolgung von"
                    " Anweisungen und robuste Sicherheitsmaßnahmen zu unterstützen."
                ),
                zh=(
                    "Phi-4-mini-instruct 是一个轻量级开源模型，"
                    "基于合成数据和经过筛选的公开网站构建，侧重于高质量、推理密集的数据。"
                    "该模型属于 Phi-4 模型系列，支持 128K token 的上下文长度。"
                    "该模型经过了增强处理，融合了监督微调和直接偏好优化，"
                    "以支持精确遵循指令和稳健的安全措施。"
                ),
            ),
            alias=MultilingualString(
                en="Model Name",
                es="Nombre del Modelo",
                pt="Nome do Modelo",
                de="Modellname",
                zh="模型名称",
            ),
        ),
        "quantization": schema_field(
            enum_field(
                enum=[
                    "Phi-4-mini-instruct-Q2_K.gguf",
                    "Phi-4-mini-instruct-Q2_K_L.gguf",
                    "Phi-4-mini-instruct-Q3_K_M.gguf",
                    "Phi-4-mini-instruct-Q4_K_M.gguf",
                    "Phi-4-mini-instruct-Q5_K_M.gguf",
                    "Phi-4-mini-instruct-Q6_K.gguf",
                    "Phi-4-mini-instruct.BF16.gguf",
                    "Phi-4-mini-instruct.Q8_0.gguf",
                ],
                labels=_PHI4_QUANTIZATION_LABELS,
            ),
            placeholder="Phi-4-mini-instruct.Q8_0.gguf",
            description=MultilingualString(
                en=(
                    "The specific Phi 4 Mini Instruct model quantization to use. "
                    "Options include various quantization sizes and the BF16 "
                    "format. The choice of quantization can affect the model's "
                    "performance and resource usage, with smaller quantizations "
                    "typically requiring less memory but potentially sacrificing "
                    "some accuracy."
                ),
                es=(
                    "La cuantización específica del modelo Phi 4 Mini Instruct a"
                    " utilizar. Las opciones incluyen varios tamaños de"
                    " cuantización y el formato BF16. La elección de la"
                    " cuantización puede afectar el rendimiento y el uso de"
                    " recursos del modelo, generalmente con cuantizaciones más"
                    " pequeñas requieren menos memoria pero potencialmente"
                    " sacrifican algo de precisión."
                ),
                pt=(
                    "A quantização específica do modelo Phi 4 Mini Instruct a"
                    " utilizar. As opções incluem vários tamanhos de quantização"
                    " e o formato BF16. A escolha da quantização pode afetar o"
                    " desempenho e o uso de recursos do modelo, com quantizações"
                    " menores geralmente exigindo menos memória, mas"
                    " potencialmente sacrificando um pouco de precisão."
                ),
                de=(
                    "Die spezifische Phi-4-Mini-Instruct-Modellquantisierung, die"
                    " verwendet werden soll. Die Optionen umfassen verschiedene"
                    " Quantisierungsgrößen und das BF16-Format. Die Wahl der"
                    " Quantisierung kann die Leistung und Ressourcennutzung des"
                    " Modells beeinflussen, wobei kleinere Quantisierungen in der"
                    " Regel weniger Speicher benötigen, aber möglicherweise etwas"
                    " Genauigkeit opfern."
                ),
                zh=(
                    "要使用的特定 Phi 4 Mini Instruct 模型量化。"
                    "选项包括各种量化大小和 BF16 格式。"
                    "量化的选择会影响模型的性能和资源使用，"
                    "较小的量化通常需要更少的内存，但可能会牺牲一些准确性。"
                ),
            ),
            alias=MultilingualString(
                en="Quantization",
                es="Cuantización",
                pt="Quantização",
                de="Quantisierung",
                zh="量化",
            ),
        ),
    },
)


class Phi4MiniInstructSchema(_PHI4_MINI_FIELDS):
    """Schema for Phi 4 Mini Instruct model hyperparameters.

    The checkpoint and quantization choices come first, then the shared GGUF
    generation fields, bounded by the native 128K-token window. The default
    temperature, 0.0, is the one Microsoft's model card samples with; the card
    publishes no other sampling value, so the rest keep llama.cpp's defaults.
    """


class Phi4MiniInstructModel(TextToTextGenerationTaskModel):
    """Phi 4 Mini Instruct model for text generation using llama.cpp library."""

    SCHEMA = Phi4MiniInstructSchema
    COLOR: str = "#FF5733"
    DISPLAY_NAME: str = MultilingualString(
        en="Phi 4 Mini Instruct",
        es="Phi 4 Mini Instruct",
        pt="Phi 4 Mini Instruct",
        de="Phi 4 Mini Instruct",
        zh="Phi 4 Mini Instruct",
    )
    DESCRIPTION: str = MultilingualString(
        en=(
            "Phi-4-mini-instruct is a lightweight open model built upon"
            " synthetic data and filtered publicly available websites,"
            " with a focus on high-quality, reasoning dense data. The"
            " model belongs to the Phi-4 model family and supports"
            " 128K token context length. The model underwent an"
            " enhancement process, incorporating both supervised"
            " fine-tuning and direct preference optimization to support"
            " precise instruction adherence and robust safety measures."
        ),
        es=(
            "Phi-4-mini-instruct es un modelo abierto ligero construido"
            " sobre datos sintéticos y sitios web disponibles públicamente"
            " filtrados, con un enfoque en datos de alta calidad y densos"
            " en razonamiento. El modelo pertenece a la familia de modelos"
            " Phi-4 y soporta un contexto de longitud de 128K tokens. El"
            " modelo se sometió a un proceso de mejora, incorporando tanto"
            " ajuste fino (fine-tuning) supervisado como optimización"
            " directa de preferencias para soportar una adherencia precisa"
            " a las instrucciones y medidas de seguridad."
        ),
        pt=(
            "Phi-4-mini-instruct é um modelo aberto e leve construído"
            " sobre dados sintéticos e sites públicos filtrados, com foco"
            " em dados de alta qualidade e densos em raciocínio. O modelo"
            " pertence à família de modelos Phi-4 e suporta comprimento"
            " de contexto de 128K tokens. O modelo passou por um processo"
            " de aprimoramento, incorporando tanto ajuste fino"
            " (fine-tuning) supervisionado quanto otimização direta de"
            " preferências, para suportar adesão precisa às instruções e"
            " medidas robustas de segurança."
        ),
        de=(
            "Phi-4-mini-instruct ist ein leichtgewichtiges offenes Modell,"
            " das auf synthetischen Daten und gefilterten, öffentlich"
            " verfügbaren Websites aufbaut, mit Schwerpunkt auf"
            " hochwertigen, reasoning-intensiven Daten. Das Modell gehört zur"
            " Phi-4-Modellfamilie und unterstützt eine Kontextlänge von"
            " 128K Token. Das Modell durchlief einen Verbesserungsprozess,"
            " der sowohl überwachtes Fine-Tuning als auch direkte"
            " Präferenzoptimierung umfasst, um präzise Befolgung von"
            " Anweisungen und robuste Sicherheitsmaßnahmen zu unterstützen."
        ),
        zh=(
            "Phi-4-mini-instruct 是一个轻量级开源模型，"
            "基于合成数据和经过筛选的公开网站构建，侧重于高质量、推理密集的数据。"
            "该模型属于 Phi-4 模型系列，支持 128K token 的上下文长度。"
            "该模型经过了增强处理，融合了监督微调和直接偏好优化，"
            "以支持精确遵循指令和稳健的安全措施。"
        ),
    )

    CACHEABLE = True
    GENERATION_PARAMS = LLAMA_GENERATION_PARAMS

    def __init__(self, **kwargs):
        """Load the Phi 4 Mini Instruct checkpoint via llama.cpp.

        The checkpoint is fetched from the HuggingFace hub with
        ``Llama.from_pretrained`` and loaded using the requested quantization.

        Parameters
        ----------
        **kwargs : dict
            model_name : str
                HuggingFace repository holding the GGUF checkpoint.
            quantization : str, optional
                GGUF filename to load. Default ``"Phi-4-mini-instruct.Q8_0.gguf"``.
            max_tokens : int
                Maximum number of new tokens to generate per response.
            temperature : float
                Sampling temperature in [0.0, 1.0].
            frequency_penalty : float
                Token-frequency penalty in [0.0, 2.0].
            top_p, top_k, min_p, repeat_penalty, presence_penalty, seed
                The shared GGUF sampling parameters, filled from the schema
                defaults when the caller leaves them out.
            context_window : int
                Total token budget for a single forward pass, at most 131072.
            device : str, optional
                Target device from ``LLAMA_DEVICE_ENUM``. CPU runs in RAM only;
                a GPU label enables full GPU offload via ``n_gpu_layers=-1``.

        Raises
        ------
        RuntimeError
            If ``llama-cpp-python`` is not installed, or if llama.cpp fails to
            download or load the checkpoint. The latter carries the repo/file,
            device, context window, a device-specific hint and the captured log
            excerpt.
        """
        try:
            from llama_cpp import Llama
        except ImportError as e:
            raise RuntimeError(
                "llama-cpp-python is not installed. "
                "Please install it to use Phi4MiniInstructModel."
            ) from e

        kwargs = self.validate_and_transform(kwargs)
        self.model_name = kwargs.pop("model_name")
        self.quantization = kwargs.pop("quantization", "Phi-4-mini-instruct.Q8_0.gguf")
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

        device_val = kwargs.get("device")
        use_gpu = LLAMA_DEVICE_TO_IDX.get(device_val) >= 0

        self.model = load_llama_or_raise(
            lambda: Llama.from_pretrained(
                repo_id=self.model_name,
                filename=self.quantization,
                verbose=True,
                n_ctx=self.n_ctx,
                n_gpu_layers=-1 if use_gpu else 0,
                main_gpu=LLAMA_DEVICE_TO_IDX.get(device_val) if use_gpu else 0,
            ),
            model_label=type(self).__name__,
            model_path=f"{self.model_name} ({self.quantization})",
            device=device_val,
            context_window=self.n_ctx,
        )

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

        The backend is closed explicitly, its reference dropped, and the CUDA
        cache cleared when available. The call is idempotent and never raises:
        a backend close failure is logged as a warning so cleanup cannot mask
        the failure that ended the stage.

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

    def _chat_completion_result(self, prompt: list[dict[str, str]]) -> GenerationResult:
        """Run the chat completion and build the typed result."""
        response = self.model.create_chat_completion(
            messages=prompt, **llama_sampling_arguments(self)
        )
        return result_from_chat_completion(response)

    def generate_result(self, prompt: list[dict[str, str]]) -> GenerationResult:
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
        if type(self).generate is not Phi4MiniInstructModel.generate:
            return super().generate_result(prompt)
        return self._chat_completion_result(prompt)

    def generate(self, prompt: list[dict[str, str]]) -> List[str]:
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
        if type(self).generate is not Phi4MiniInstructModel.generate:
            # Reached through super() from a subclass override of generate.
            return self._chat_completion_result(prompt).to_outputs()
        return self.generate_result(prompt).to_outputs()
