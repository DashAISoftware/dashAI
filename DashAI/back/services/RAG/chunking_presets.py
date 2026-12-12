"""Chunking preset recipes resolved from the component registry.

Mirrors :mod:`DashAI.back.services.RAG.retriever_presets`: the backend owns the
friendly name, the human summary and the concrete ``{component, params}``
recipe, so the frontend only has to render what it receives.
"""

import math
from typing import Any, Dict, List

from DashAI.back.core.schema_fields.defaults import resolve_component_defaults
from DashAI.back.core.utils import MultilingualString
from DashAI.back.services.RAG.config_equality import configs_equal
from DashAI.back.services.RAG.preset_info import CHUNKING_PRESET_INFO

#: Chunker every preset is built on. Character based so no download is needed.
DEFAULT_CHUNKER = "CharacterChunkModel"

#: Rough characters-per-token ratio used to turn a chunk size into a token
#: estimate for display. Character based chunking counts characters, so this is
#: the only place that converts between the two units.
CHARS_PER_TOKEN = 4

#: Preset key that a session gets when it does not choose one.
DEFAULT_PRESET_KEY = "paragraph"

_SIZE_SUMMARY = MultilingualString(
    en="{chars} characters ≈ {tokens} tokens",
    es="{chars} caracteres ≈ {tokens} tokens",
    pt="{chars} caracteres ≈ {tokens} tokens",
    de="{chars} Zeichen ≈ {tokens} Tokens",
    zh="{chars} 字符 ≈ {tokens} 标记",
)

_PRESETS: List[Dict[str, Any]] = [
    {
        "key": "small",
        "display_name": MultilingualString(
            en="Small chunks",
            es="Largo de varias oraciones",
            pt="Fragmentos pequenos",
            de="Kleine Chunks",
            zh="小块",
        ),
        "config": {"chunk_size": 250, "chunk_overlap": 25},
    },
    {
        "key": "paragraph",
        "display_name": MultilingualString(
            en="Paragraph length",
            es="Largo de un párrafo",
            pt="Tamanho de parágrafo",
            de="Absatzlänge",
            zh="段落长度",
        ),
        "config": {"chunk_size": 500, "chunk_overlap": 50},
    },
    {
        "key": "page",
        "display_name": MultilingualString(
            en="Page chunk",
            es="Largo de una página",
            pt="Fragmento de página",
            de="Seiten-Chunk",
            zh="页面块",
        ),
        "config": {"chunk_size": 2000, "chunk_overlap": 200},
    },
    {
        "key": "large",
        "display_name": MultilingualString(
            en="Large sections",
            es="Secciones grandes",
            pt="Seções grandes",
            de="Große Abschnitte",
            zh="大节",
        ),
        "config": {"chunk_size": 4000, "chunk_overlap": 400},
    },
]


def estimate_tokens(chars: int) -> int:
    """Return the token estimate for a character count."""
    return math.ceil(chars / CHARS_PER_TOKEN)


def _describe(chunk_size: int) -> MultilingualString:
    """Build the localized ``N characters ≈ M tokens`` summary."""
    values = {"chars": chunk_size, "tokens": estimate_tokens(chunk_size)}
    return MultilingualString(
        **{
            lang: getattr(_SIZE_SUMMARY, lang).format(**values)
            for lang in ("en", "es", "pt", "de", "zh")
        }
    )


def _build(preset: Dict[str, Any], registry) -> Dict[str, Any]:
    """Resolve one preset into a full ``{component, params}`` recipe."""
    params = resolve_component_defaults(DEFAULT_CHUNKER, registry)
    params.update(preset["config"])
    return {
        "key": preset["key"],
        "display_name": preset["display_name"],
        "description": _describe(preset["config"]["chunk_size"]),
        **CHUNKING_PRESET_INFO[preset["key"]],
        "component": DEFAULT_CHUNKER,
        "params": params,
    }


def get_chunking_presets(registry) -> List[Dict[str, Any]]:
    """Return every chunking preset recipe, resolved against the registry."""
    return [_build(preset, registry) for preset in _PRESETS]


def get_default_chunking(registry) -> Dict[str, Any]:
    """Return the ``{component, params}`` ref for the default preset.

    Raises
    ------
    ValueError
        If no preset carries the default key.
    """
    preset = None
    for candidate in _PRESETS:
        if candidate["key"] == DEFAULT_PRESET_KEY:
            preset = candidate
    if preset is None:
        raise ValueError(
            f"No chunking preset has the default key {DEFAULT_PRESET_KEY!r}."
        )
    recipe = _build(preset, registry)
    return {"component": recipe["component"], "params": recipe["params"]}


def match_preset_key(component: str, params: Dict[str, Any], registry) -> str | None:
    """Return the preset key a chunking config corresponds to, if any.

    The configuration must equal a preset's full recipe, as built by
    :func:`_build` and resolved against the registry, under
    :func:`DashAI.back.services.RAG.config_equality.configs_equal`. A stored
    configuration with an extra parameter, or a missing one, is custom.

    Parameters
    ----------
    component : str
        Chunker class name.
    params : dict
        Chunker parameters.
    registry : ComponentRegistry
        Registry used to resolve each preset's full recipe.

    Returns
    -------
    str | None
        The matching preset key, or ``None`` for a custom configuration.

    Raises
    ------
    TypeError
        If the configuration holds a value outside the configuration contract.
    ValueError
        If the configuration holds a non-finite number, or an integer beyond the
        safe integer range.
    """
    # configs_equal validates both of its arguments before comparing, so checking
    # the stored params against themselves enforces the contract for every
    # component, not only the one a preset can match.
    configs_equal(params, params)
    if component != DEFAULT_CHUNKER:
        return None
    for recipe in get_chunking_presets(registry):
        if configs_equal(recipe["params"], params):
            return recipe["key"]
    return None
