"""Check every inference reason rule the backend can set has a frontend text."""

import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).parents[3]
INFERENCE_DIR = REPO_ROOT / "DashAI" / "back" / "types" / "inf"
POPOVER_PATH = (
    REPO_ROOT
    / "DashAI"
    / "front"
    / "src"
    / "components"
    / "notebooks"
    / "dataset"
    / "InferenceReasonPopover.tsx"
)
EN_DATASETS_PATH = (
    REPO_ROOT
    / "DashAI"
    / "front"
    / "src"
    / "utils"
    / "i18n"
    / "locales"
    / "en"
    / "datasets.json"
)

INTERNAL_RULES = {"passes_categorical_filters"}

RULE_PATTERNS = [
    re.compile(r"""\[\s*["']rule["']\s*\]\s*=\s*["']([a-z_]+)["']"""),
    re.compile(r"""["']rule["']\s*:\s*["']([a-z_]+)["']"""),
]


def _backend_rules():
    """Collect the rule names the type inference code assigns.

    Returns
    -------
    set of str
        Rule names written to an inference reason, without the internal ones
        that are always replaced before the reason leaves the inference code.
    """
    rules = set()
    for path in INFERENCE_DIR.rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        for pattern in RULE_PATTERNS:
            rules.update(pattern.findall(source))
    return rules - INTERNAL_RULES


def _frontend_rule_keys():
    """Read the rule to translation key map of the reason popover.

    Returns
    -------
    dict of str to str
        Backend rule name mapped to its key path in the datasets namespace.
    """
    source = POPOVER_PATH.read_text(encoding="utf-8")
    block = re.search(
        r"const RULE_DESCRIPTIONS(?:: [^=]+)? = \{(.*?)\n\};", source, re.DOTALL
    )
    assert block is not None, "RULE_DESCRIPTIONS not found in the popover"
    pairs = re.findall(r'([a-z_]+):\s*"datasets:([^"]+)"', block.group(1))
    return dict(pairs)


def _resolve(translations, key_path):
    """Return the text at a dotted key path, or None when it is missing.

    Parameters
    ----------
    translations : dict
        Parsed namespace file.
    key_path : str
        Dotted path such as ``inferenceReason.rule.boolean``.

    Returns
    -------
    str or None
        The text at that path, or None when any part of the path is missing.
    """
    node = translations
    for part in key_path.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node if isinstance(node, str) else None


def test_every_backend_reason_rule_has_an_english_text():
    """Every rule the backend can set maps to an English text in the popover."""
    rules = _backend_rules()
    assert {"unknown", "integer_wide_range_few_values"} <= rules

    rule_keys = _frontend_rule_keys()
    translations = json.loads(EN_DATASETS_PATH.read_text(encoding="utf-8"))

    unmapped = sorted(rule for rule in rules if rule not in rule_keys)
    assert not unmapped, f"Rules without an entry in RULE_DESCRIPTIONS: {unmapped}"

    missing = sorted(
        rule for rule in rules if not _resolve(translations, rule_keys[rule])
    )
    assert not missing, f"Rules without an English text in datasets.json: {missing}"
