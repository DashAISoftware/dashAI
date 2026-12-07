"""Query transformation preset recipes resolved from the component registry.

Mirrors :mod:`DashAI.back.services.RAG.chunking_presets` and
:mod:`DashAI.back.services.RAG.retriever_presets`: the backend owns the name, the
explanatory texts and the concrete ``{component, params}`` recipe, so the
frontend only has to render and apply what it receives.

A preset is one per transformation technique (rewriting, expansion,
decomposition). Its recipe is built through the same defaulting the session
update applies to a stage, so it has the shape the session stores and a stored
stage can be compared with it. The nested language model is left out: which
model runs the transformation is the user's choice, independent of the
technique, so it never decides which preset a stage belongs to.
"""

from typing import Any, Dict, Final, List

from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.RAG.RAG_constants import (
    COMPONENT_KEY,
    PARAMS_KEY,
    RAG_LLM_MODEL_KEY,
    RAG_PARAM_QUERY_TRANSFORMATION,
    RAG_PRESET_RECOMMENDED_FOR_KEY,
    RAG_PRESET_WHAT_IT_DOES_KEY,
)
from DashAI.back.services.RAG.query_transformation_validation import (
    QueryTransformationValidationService,
)

#: Parent class of the transformer components a preset can be built for.
TRANSFORMER_BASE: Final[str] = "BaseQueryTransformation"
#: Parent class of the transformation prompts.
PROMPT_BASE: Final[str] = "QueryTransformationPrompt"

#: ``metadata`` key naming a transformer's technique, and the prompt's.
TECHNIQUE_KEY: Final[str] = "technique"
#: ``metadata`` key telling a default prompt from a custom one.
VARIANT_KEY: Final[str] = "variant"
#: ``variant`` value of the prompt a preset uses.
DEFAULT_VARIANT: Final[str] = "default"

#: Key of the nested prompt in a transformer's params, and its language.
PROMPT_PARAM: Final[str] = "prompt"
LANGUAGE_PARAM: Final[str] = "language"
TEMPLATE_PARAM: Final[str] = "template"
#: ``metadata`` key of a prompt holding its template per language.
TEMPLATES_KEY: Final[str] = "templates"

#: Order the techniques are offered in. Any other technique follows by name.
TECHNIQUE_ORDER: Final[tuple] = ("rewriting", "expansion", "decomposition")


def _no_template_check(_component: str, _template: str) -> None:
    """Stand in for the prompt validator, which defaulting never calls."""


def _default_prompt_name(technique: str, registry: ComponentRegistry) -> str:
    """Return the default prompt registered for a technique.

    Raises
    ------
    ValueError
        If the technique has no default prompt, or more than one.
    """
    names = [
        entry["name"]
        for entry in registry.get_child_components(PROMPT_BASE, recursive=True)
        if (entry.get("metadata") or {}).get(TECHNIQUE_KEY) == technique
        and (entry.get("metadata") or {}).get(VARIANT_KEY) == DEFAULT_VARIANT
    ]
    if len(names) != 1:
        raise ValueError(
            f"Technique {technique!r} needs exactly one default prompt, found "
            f"{names!r}."
        )
    return names[0]


def _resolve_prompt_template(
    prompt_name: str, params: Dict[str, Any], registry
) -> None:
    """Write the language template into a prompt's params, as a save does.

    A default prompt is stored with its template for the chosen language: the
    session update injects it before validating, so the recipe does too.

    Raises
    ------
    ValueError
        If the prompt declares no template for its language.
    """
    if isinstance(params.get(TEMPLATE_PARAM), str) and params[TEMPLATE_PARAM].strip():
        return
    language = params.get(LANGUAGE_PARAM)
    templates = (registry[prompt_name].get("metadata") or {}).get(TEMPLATES_KEY) or {}
    if language not in templates:
        raise ValueError(
            f"Prompt {prompt_name!r} has no template for language {language!r}."
        )
    params[TEMPLATE_PARAM] = templates[language]


def _build(entry: Dict[str, Any], registry: ComponentRegistry) -> Dict[str, Any]:
    """Resolve one transformer into a preset recipe."""
    metadata = entry["metadata"]
    technique = metadata[TECHNIQUE_KEY]
    prompt_name = _default_prompt_name(technique, registry)

    normalized = {
        RAG_PARAM_QUERY_TRANSFORMATION: {
            COMPONENT_KEY: entry["name"],
            PARAMS_KEY: {PROMPT_PARAM: {COMPONENT_KEY: prompt_name, PARAMS_KEY: {}}},
        }
    }
    # ``is_new=False``: enabling the stage on a stored session is an update.
    QueryTransformationValidationService(registry, _no_template_check).apply_defaults(
        normalized, is_new=False
    )
    ref = normalized[RAG_PARAM_QUERY_TRANSFORMATION]
    # The schema carries a default model, but the model is the user's choice.
    ref[PARAMS_KEY].pop(RAG_LLM_MODEL_KEY, None)
    _resolve_prompt_template(
        prompt_name, ref[PARAMS_KEY][PROMPT_PARAM][PARAMS_KEY], registry
    )

    recommended_for = metadata.get(RAG_PRESET_RECOMMENDED_FOR_KEY)
    if not isinstance(recommended_for, MultilingualString):
        raise ValueError(
            f"Transformer {entry['name']!r} must declare "
            f"{RAG_PRESET_RECOMMENDED_FOR_KEY!r} in its metadata."
        )
    return {
        "key": entry["name"],
        "display_name": entry["display_name"],
        "description": entry["description"],
        RAG_PRESET_WHAT_IT_DOES_KEY: entry["description"],
        RAG_PRESET_RECOMMENDED_FOR_KEY: recommended_for,
        COMPONENT_KEY: entry["name"],
        PARAMS_KEY: ref[PARAMS_KEY],
    }


def get_query_transformation_presets(
    registry: ComponentRegistry,
) -> List[Dict[str, Any]]:
    """Return one preset recipe per registered transformation technique.

    Parameters
    ----------
    registry : ComponentRegistry
        Registry the transformers, prompts and schema defaults are read from.

    Returns
    -------
    List[Dict[str, Any]]
        ``{key, display_name, description, what_it_does, recommended_for,
        component, params}`` per technique, keyed by the transformer name, in
        :data:`TECHNIQUE_ORDER`.
    """
    transformers = [
        entry
        for entry in registry.get_child_components(TRANSFORMER_BASE, recursive=True)
        if (entry.get("metadata") or {}).get(TECHNIQUE_KEY)
    ]

    def order(entry: Dict[str, Any]) -> tuple:
        technique = entry["metadata"][TECHNIQUE_KEY]
        known = technique in TECHNIQUE_ORDER
        position = TECHNIQUE_ORDER.index(technique) if known else len(TECHNIQUE_ORDER)
        return (position, technique)

    return [_build(entry, registry) for entry in sorted(transformers, key=order)]
