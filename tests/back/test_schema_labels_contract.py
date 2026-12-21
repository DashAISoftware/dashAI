"""Every choice a component's form offers has a name the user can read.

The forms are generated from the components' JSON Schemas, and the browser only
shows what the schema declares. Two shapes used to reach the user raw:

* **Enums.** Without ``enumNames`` a dropdown lists the library's own values
  ("k-means++", "covariance_eigh", "pacf") in every language.
* **Unions.** ``union_type`` emitted bare ``anyOf`` branches, and the form named
  them by their JSON type: chips reading "Int", "Float" and "Null" above PCA's
  number of components, which says nothing about what a count or a fraction of
  the variance is.

So every enum names its options, and every branch of a union that is not an
enum carries a ``title``. A new component, or a plugin added to the initial
components, fails here instead of shipping an unlabelled control.

``PENDING_ENUM_LABELS`` lists the enums still to be named, by component and
path. It only shrinks: naming one of them fails ``test_pending_is_still_pending``
until it is struck off.
"""

from typing import Any, Dict, Iterator, List, Tuple

import pytest

from DashAI.back.core.schema_fields import NONE_LABEL_KEY
from DashAI.back.dependencies.config_builder import get_initial_components

#: Enums whose options are not named yet, as "Component path". Generative
#: models, data loaders, optimizers, job units, explainers, retrievers, the
#: chunker and the report: everything outside explorers, models and converters,
#: whose forms were not part of this pass.
PENDING_ENUM_LABELS = frozenset(
    {
        # Data loaders
        "CSVDataLoader .separator",
        "CSVDataLoader .encoding",
        "PlainTextDocumentDataLoader .encoding",
        # Optimizers
        "OptunaOptimizer .sampler",
        "OptunaOptimizer .pruner",
        "HyperOptOptimizer .sampler",
        # Job units
        "FitModelUnit .trial_splits[]",
        "FitModelOverFoldsUnit .scored_splits[]",
        "FitModelOverNestedFoldsUnit .scored_splits[]",
        "EvaluateModelUnit .splits[]",
        "EvaluateModelToArtifactUnit .splits[]",
        # Report
        "ConfusionMatrix .normalize",
        # Explainers
        "DiceCounterfactual .method",
        "GradCam .method",
        "KernelShap .link",
        "KernelShap .fit_parameter_sampling_method",
        "NearestCounterfactual .distance",
        "PermutationFeatureImportance .scoring",
        "RegressionPermutationFeatureImportance .scoring",
        "TokenAblation .replacement",
        # Chunking and retrieval
        "TokenChunkModel .tokenizer_name",
        "SentenceTransformerCrossEncoderRetriever .model_name",
        "ParallelRetriever .merge_strategy",
    }
)

#: Component types whose enums are all pending, rather than listed one by one:
#: the generative models' forms are rendered by their own code.
PENDING_ENUM_TYPES = frozenset({"GenerativeModel"})


def _walk(schema: Any, path: str) -> Iterator[Tuple[str, Dict[str, Any]]]:
    """Every sub-schema of a component schema, with its path.

    Paths read ``.field`` for a property, ``|i`` for the i-th ``anyOf`` branch,
    ``[]`` for list items and ``{choice}`` for a conditional schema.
    """
    if not isinstance(schema, dict):
        return
    yield path, schema
    for index, branch in enumerate(schema.get("anyOf") or ()):
        yield from _walk(branch, f"{path}|{index}")
    for key, sub in (schema.get("properties") or {}).items():
        yield from _walk(sub, f"{path}.{key}")
    if "items" in schema:
        yield from _walk(schema["items"], f"{path}[]")
    for choice, sub in (schema.get("conditionalSchemas") or {}).items():
        yield from _walk(sub, f"{path}{{{choice}}}")


def _schemas() -> List[Tuple[str, str, Dict[str, Any]]]:
    rows = []
    for component in get_initial_components():
        if not hasattr(component, "get_schema"):
            continue
        rows.append(
            (component.__name__, getattr(component, "TYPE", ""), component.get_schema())
        )
    return rows


SCHEMAS = _schemas()


def _enums() -> List[Tuple[str, str, Dict[str, Any]]]:
    """(component type, "Component path", sub-schema) for every enum."""
    return [
        (kind, f"{name} {path}", sub)
        for name, kind, schema in SCHEMAS
        for path, sub in _walk(schema, "")
        if isinstance(sub.get("enum"), list)
    ]


ENUMS = _enums()


def _unions() -> List[Tuple[str, Dict[str, Any]]]:
    """("Component path", sub-schema) for every anyOf that is not a column."""
    return [
        (f"{name} {path}", sub)
        for name, _, schema in SCHEMAS
        for path, sub in _walk(schema, "")
        if isinstance(sub.get("anyOf"), list) and "x-dashai-column" not in sub
    ]


UNIONS = _unions()


def _value_branches(union: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [b for b in union["anyOf"] if b.get("type") != "null"]


def test_there_is_something_to_check():
    assert len(SCHEMAS) > 200, len(SCHEMAS)
    assert len(ENUMS) > 100, len(ENUMS)
    assert len(UNIONS) > 100, len(UNIONS)


def test_every_enum_names_its_options():
    unnamed = sorted(
        where
        for kind, where, sub in ENUMS
        if "enumNames" not in sub
        and kind not in PENDING_ENUM_TYPES
        and where not in PENDING_ENUM_LABELS
    )
    assert not unnamed, (
        "These enums serve no enumNames, so their dropdowns show raw values. "
        "Pass enum_field(..., labels={...}), or register the option set in "
        "DashAI/back/core/schema_fields/enum_labels.py when it means the same "
        f"everywhere: {unnamed}"
    )


def test_enum_names_line_up_with_the_options():
    misaligned = sorted(
        where
        for _, where, sub in ENUMS
        if "enumNames" in sub and len(sub["enumNames"]) != len(sub["enum"])
    )
    assert not misaligned, (
        f"enumNames is read by index, so it must match enum one to one: {misaligned}"
    )


def test_pending_is_still_pending():
    """Strike an entry off PENDING_ENUM_LABELS once it has its names."""
    by_location = {where: sub for _, where, sub in ENUMS}
    stale = sorted(
        where
        for where in PENDING_ENUM_LABELS
        if where not in by_location or "enumNames" in by_location[where]
    )
    assert not stale, (
        f"These are named now, or no longer exist: remove them from "
        f"PENDING_ENUM_LABELS: {stale}"
    )


def test_every_union_branch_is_named():
    """A choice between shapes names each shape.

    Enum branches are named by their options, which the enum tests cover; every
    other branch needs a title, given with ``labeled(t, title)``.
    """
    unnamed = sorted(
        f"{where}|{index}"
        for where, union in UNIONS
        if len(_value_branches(union)) >= 2
        for index, branch in enumerate(union["anyOf"])
        if branch.get("type") != "null"
        and "enum" not in branch
        and not branch.get("title")
    )
    assert not unnamed, (
        "These union branches have no title, so the form can only name them by "
        "their JSON type. Wrap the member in labeled(t, title) inside "
        f"union_type: {unnamed}"
    )


def test_a_none_label_is_only_on_fields_that_admit_null():
    """``x-none-label`` names null, so a field without null cannot carry one."""
    misplaced = sorted(
        f"{name} {path}"
        for name, _, schema in SCHEMAS
        for path, sub in _walk(schema, "")
        if NONE_LABEL_KEY in sub
        and not any(b.get("type") == "null" for b in sub.get("anyOf") or ())
    )
    assert not misplaced, misplaced


@pytest.mark.parametrize(
    "where",
    [
        "PCA .n_components",
        "DecisionTreeClassifier .max_features",
        "OneHotEncoder .min_frequency",
    ],
)
def test_the_unions_this_pass_named_say_what_null_means(where):
    unions = dict(UNIONS)
    assert unions[where].get(NONE_LABEL_KEY), where


def test_random_state_keeps_the_generic_none():
    """What an unset seed means is the seeds work's to word, not this pass's."""
    seeds = [
        (where, union)
        for where, union in UNIONS
        if where.endswith(" .random_state") and len(_value_branches(union)) >= 2
    ]
    assert seeds
    assert all(NONE_LABEL_KEY not in union for _, union in seeds), seeds
