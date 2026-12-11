"""Check the credentials a component declares against the stored ones."""

from typing import List

from kink import di


def missing_credentials(component: type) -> List[str]:
    """Return the required credentials of a component that are not stored.

    Parameters
    ----------
    component : type
        A component class that may declare ``REQUIRED_CREDENTIALS``.

    Returns
    -------
    List[str]
        Names of the required credentials without a verified stored key, in
        declaration order. Empty when the component requires none.
    """
    required = getattr(component, "REQUIRED_CREDENTIALS", None) or []
    if not required:
        return []
    store = di["credential_store"]
    return [name for name in required if not store.is_verified(name)]


def credential_labels(names: List[str]) -> str:
    """Join the English display names of credentials for a message.

    Parameters
    ----------
    names : List[str]
        Credential component names.

    Returns
    -------
    str
        Comma separated display names, falling back to the component name of
        a credential that is not registered.
    """
    registry = di["component_registry"]
    labels = []
    for name in names:
        try:
            display_name = registry[name]["class"].DISPLAY_NAME
        except Exception:
            display_name = name
        labels.append(getattr(display_name, "en", display_name) or name)
    return ", ".join(labels)
