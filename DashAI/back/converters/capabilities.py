"""Capabilities a converter opts into by inheritance.

A capability is a plain mixin, not a registered component base type. A
converter has a capability when its class inherits it, and the component
registry resolves a schema field declared with that capability as its parent
(``component_field(parent="ColumnScaler")``) by walking the class MRO, the way
the retriever capabilities of ``models/RAG/retrievers/capabilities.py`` are
resolved. So which converters a field offers is decided by the class
hierarchy, never by a list of names: a new converter that inherits a
capability shows up wherever that capability is asked for, with no other
change.
"""


class ColumnScaler:
    """Capability: rescales each numeric column on its own.

    A converter is a column scaler when it fits one set of statistics per
    column and maps every value of that column through them, keeping the
    column, its name and its rows. Fitted once, it puts new rows in the same
    space as the ones it was fitted on, which is what a session needs from the
    scaling it applies to every run and, later, to every prediction.

    ``Normalizer`` is not one: it rescales each row to unit norm, so a value
    depends on the other columns of its row.
    """
