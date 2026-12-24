"""The parameters of a scikit-learn wrapper are those of the estimator it wraps.

Every DashAI wrapper declares ``__init__(self, **kwargs)`` and forwards the
keyword arguments to the scikit-learn estimator in its ``__mro__``.
scikit-learn reads an estimator's parameters off the signature of its
``__init__``, so on a wrapper it found none: ``get_params()`` returned ``{}``,
``clone()`` rebuilt the estimator with the library's defaults, and the
``_validate_params()`` that ``fit`` runs checked nothing. A decision tree with
``min_samples_split=1`` or an SVC with ``degree=1.0`` trained without an error,
though scikit-learn rejects both.

``library_param_names`` reads the names off the wrapped estimator instead, and
the wrapper bases (``SklearnLikeModel`` and ``SklearnLikeClusterer``) return it
from ``_get_param_names``. scikit-learn's ``__init__`` stores every one of them
as an attribute, so ``get_params``, ``clone`` and ``_validate_params`` then
work as they do on the plain estimator.
"""

from typing import List, Optional


def library_estimator(cls: type) -> Optional[type]:
    """The estimator class whose constructor a wrapper forwards to.

    Parameters
    ----------
    cls : type
        A DashAI wrapper class.

    Returns
    -------
    type or None
        The first class in ``cls.__mro__`` that is a scikit-learn compatible
        estimator, defines its own ``__init__`` and neither is nor extends a
        DashAI class. None when there is none.

    Notes
    -----
    A plugin's wrapper lives outside the DashAI package but extends DashAI's
    wrapper bases, and may declare its own ``__init__(self, **kwargs)`` as the
    wrappers in this package do. Checking only the module would return that
    wrapper itself, whose ``_get_param_names`` calls back here without end.
    """
    from sklearn.base import BaseEstimator

    for base in cls.__mro__:
        if (
            issubclass(base, BaseEstimator)
            and "__init__" in vars(base)
            and not _extends_dashai(base)
        ):
            return base
    return None


def _extends_dashai(cls: type) -> bool:
    """Whether a class is or extends a class of the DashAI package."""
    return any(klass.__module__.split(".")[0] == "DashAI" for klass in cls.__mro__)


def library_param_names(cls: type) -> List[str]:
    """The parameter names of the estimator a wrapper forwards to.

    Parameters
    ----------
    cls : type
        A DashAI wrapper class.

    Returns
    -------
    list of str
        The sorted names ``get_params`` reads, as scikit-learn lists them for
        the wrapped estimator. Empty when the wrapper wraps no estimator.
    """
    estimator = library_estimator(cls)
    if estimator is None:
        return []
    return estimator._get_param_names()
