"""Hyperparameter fields shared by the ControlNet models.

Every ControlNet wrapper takes the same negative prompt and seed. The fields
carry a pydantic default so stored configurations written before them still
validate.
"""

from typing import TYPE_CHECKING, Any, Optional

from DashAI.back.core.schema_fields import (
    int_field,
    schema_field,
    string_field,
)
from DashAI.back.core.utils import MultilingualString

if TYPE_CHECKING:
    import torch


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
                    "描述生成图像中应排除内容的文本，例如“低质量、模糊、失真”。"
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
            "Zufalls-Seed der Generierung. Eine feste ganze Zahl ab 0 liefert "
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
