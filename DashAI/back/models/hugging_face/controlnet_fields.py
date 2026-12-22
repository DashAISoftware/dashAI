"""Hyperparameter fields shared by the ControlNet models.

Every ControlNet wrapper takes the same negative prompt and seed, and the
SDXL wrappers also take the classifier-free guidance scale their pipeline
otherwise fixes at 5.0. The fields carry a pydantic default so stored
configurations written before them still validate.
"""

from typing import TYPE_CHECKING, Any, Optional

from DashAI.back.core.schema_fields import (
    float_field,
    int_field,
    schema_field,
    string_field,
)
from DashAI.back.core.utils import MultilingualString

if TYPE_CHECKING:
    import torch

SDXL_CONTROLNET_GUIDANCE_SCALE = 5.0


def negative_prompt_field(placeholder: str) -> Any:
    """Build the negative prompt field of a ControlNet schema.

    Parameters
    ----------
    placeholder : str
        Text the form starts with; the model card's negative prompt, or empty.

    Returns
    -------
    Any
        An optional string field annotation; declare it with a ``None``
        default.
    """
    return Optional[
        schema_field(
            string_field(),
            placeholder=placeholder,
            description=MultilingualString(
                en=(
                    "Text describing what to keep out of the generated image, "
                    "for example 'low quality, blurry, distorted'. Leave empty "
                    "to skip negative conditioning."
                ),
                es=(
                    "Texto que describe qué dejar fuera de la imagen generada, "
                    "por ejemplo 'baja calidad, borroso, distorsionado'. Déjelo "
                    "vacío para omitir el condicionamiento negativo."
                ),
                pt=(
                    "Texto que descreve o que deixar de fora da imagem gerada, "
                    "por exemplo 'baixa qualidade, borrado, distorcido'. Deixe "
                    "vazio para omitir o condicionamento negativo."
                ),
                de=(
                    "Text, der beschreibt, was im erzeugten Bild nicht vorkommen "
                    "soll, zum Beispiel 'geringe Qualität, unscharf, verzerrt'. "
                    "Leer lassen, um die negative Konditionierung zu überspringen."
                ),
                zh=(
                    "描述生成图像中应排除内容的文本，例如 '低质量、模糊、失真'。"
                    "留空则跳过负面条件引导。"
                ),
            ),
            alias=MultilingualString(
                en="Negative prompt",
                es="Prompt negativo",
                pt="Prompt negativo",
                de="Negativer Prompt",
                zh="负面提示词",
            ),
        )
    ]


ControlNetSeedField = schema_field(
    int_field(ge=-1),
    placeholder=-1,
    description=MultilingualString(
        en=(
            "Random seed of the generation. A fixed integer of 0 or more gives "
            "the same image for the same input and settings. Use -1 for a new "
            "random seed on each run."
        ),
        es=(
            "Semilla aleatoria de la generación. Un entero fijo de 0 o más da la "
            "misma imagen para la misma entrada y configuración. Use -1 para una "
            "semilla aleatoria nueva en cada ejecución."
        ),
        pt=(
            "Semente aleatória da geração. Um inteiro fixo de 0 ou mais dá a "
            "mesma imagem para a mesma entrada e configuração. Use -1 para uma "
            "semente aleatória nova a cada execução."
        ),
        de=(
            "Zufallsstartwert der Generierung. Eine feste ganze Zahl ab 0 liefert "
            "bei gleicher Eingabe und gleichen Einstellungen dasselbe Bild. -1 "
            "verwendet bei jedem Durchlauf einen neuen zufälligen Seed."
        ),
        zh=(
            "生成的随机种子。固定的 0 或正整数在相同输入和设置下生成相同图像。"
            "使用 -1 表示每次运行使用新的随机种子。"
        ),
    ),
    alias=MultilingualString(
        en="Seed", es="Semilla", pt="Semente", de="Seed", zh="随机种子"
    ),
)

SDXLControlNetGuidanceField = schema_field(
    float_field(ge=0.0),
    placeholder=SDXL_CONTROLNET_GUIDANCE_SCALE,
    step=0.5,
    description=MultilingualString(
        en=(
            "Classifier-free guidance (CFG) scale: how strictly the image follows "
            "the text prompt. 5.0 is the default of the SDXL ControlNet pipeline; "
            "the model card suggests trying other values. 1.0 or less turns "
            "guidance off."
        ),
        es=(
            "Escala de Classifier-Free Guidance (CFG): qué tan estrictamente la "
            "imagen sigue el prompt. 5.0 es el valor por defecto del pipeline "
            "ControlNet de SDXL; la ficha del modelo sugiere probar otros "
            "valores. 1.0 o menos desactiva la guía."
        ),
        pt=(
            "Escala de Classifier-Free Guidance (CFG): com que rigor a imagem "
            "segue o prompt. 5.0 é o padrão do pipeline ControlNet do SDXL; a "
            "ficha do modelo sugere testar outros valores. 1.0 ou menos desativa "
            "a orientação."
        ),
        de=(
            "Classifier-Free-Guidance-Skala (CFG): wie streng das Bild dem "
            "Text-Prompt folgt. 5.0 ist der Standard der SDXL-ControlNet-Pipeline; "
            "die Modellkarte empfiehlt, andere Werte zu testen. 1.0 oder weniger "
            "schaltet die Führung ab."
        ),
        zh=(
            "无分类器引导（CFG）缩放系数：图像遵循文本提示的严格程度。"
            "5.0 是 SDXL ControlNet 流水线的默认值；模型卡建议尝试其他值。"
            "1.0 或更低表示关闭引导。"
        ),
    ),
    alias=MultilingualString(
        en="Guidance scale",
        es="Escala de guía",
        pt="Escala de orientação",
        de="Führungsskala",
        zh="引导缩放系数",
    ),
)


def seeded_generator(seed: Optional[int], device: str) -> Optional["torch.Generator"]:
    """Return the random generator a ControlNet pipeline runs with.

    Parameters
    ----------
    seed : int, optional
        The configured seed; a negative value or ``None`` asks for a random
        generation.
    device : str
        Torch device the generator lives on.

    Returns
    -------
    torch.Generator, optional
        A generator seeded with ``seed`` when it is 0 or more; ``None``
        otherwise, so the pipeline draws its own random noise.
    """
    if seed is None or seed < 0:
        return None
    import torch

    return torch.Generator(device=device).manual_seed(seed)
