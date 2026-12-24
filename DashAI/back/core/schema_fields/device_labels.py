"""What a device option is called in a dropdown.

The device lists are built at import time from the hardware the server finds
(``DashAI.back.models.utils.DEVICE_ENUM`` and its llama.cpp twin), so they
cannot be keyed by option set the way ``enum_labels`` is: the set differs from
one machine to the next. They are recognised by shape instead. A GPU entry
already names the card ("GPU 0: NVIDIA ... - Compute Capability 8.6"), which is
what a user wants to read, so only the bare ``CPU`` and ``GPU`` options get a
name of their own.
"""

from typing import Dict, Sequence

from DashAI.back.core.utils import MultilingualString, proper_name

__all__ = ["DEVICE_LABELS", "device_labels_for"]

DEVICE_LABELS: Dict[str, MultilingualString] = {
    "CPU": MultilingualString(
        en="CPU (processor)",
        es="CPU (procesador)",
        pt="CPU (processador)",
        de="CPU (Prozessor)",
        zh="CPU（处理器）",
    ),
    "GPU": MultilingualString(
        en="GPU (graphics card)",
        es="GPU (tarjeta gráfica)",
        pt="GPU (placa de vídeo)",
        de="GPU (Grafikkarte)",
        zh="GPU（显卡）",
    ),
}


def _is_device(option) -> bool:
    return isinstance(option, str) and (
        option in DEVICE_LABELS or option.startswith("GPU ")
    )


def device_labels_for(enum: Sequence) -> Dict[str, MultilingualString]:
    """Names for a device option set, or an empty mapping if it is not one.

    Parameters
    ----------
    enum : sequence
        The option values, in the order the field declares them.

    Returns
    -------
    dict
        Option to name for every option that is a device. A GPU entry that
        already names its card is its own label in every language. Empty unless
        every option is a device and ``CPU`` is one of them.
    """
    options = list(enum)
    if "CPU" not in options or not all(_is_device(o) for o in options):
        return {}
    return {o: DEVICE_LABELS.get(o) or proper_name(o) for o in options}
