from dataclasses import dataclass
from typing import TypeAlias


@dataclass
class SparsePersistence:
    """Reference to a sparse retriever's on-disk dump.

    Attributes:
        model_dir: Absolute path to the directory containing ``.pkl``
            files. If ``None``, no previous dump exists and the retriever
            must train from scratch.
    """

    model_dir: str | None


@dataclass
class DensePersistence:
    """References to embedding matrices for a dense retriever.

    Attributes:
        matrix_dirs: Maps ``document_id`` to the absolute path of the
            directory containing ``embeddings.npy`` for that document.
        embedding_model_id: Identifier of the embedding model that
            produced the vectors.
        vector_index_dir: Absolute path of the directory that holds the
            retriever's saved vector index, or ``None`` when its vector database
            keeps no index on disk. A database that persists its index loads it
            from there when it is complete and writes it there after building.
    """

    matrix_dirs: dict[int, str]
    embedding_model_id: int | None
    # ``None`` is meaningful, not a missing value: the vector database keeps no
    # index on disk, as the in-memory one does.
    vector_index_dir: str | None = None


@dataclass
class CompositePersistence:
    """References to the persisted state of a composite retriever.

    No composite persists state of its own yet: the children are persisted
    individually through their own persistence, so a composite is handed
    ``None`` instead of an instance. The class exists so that a composite that
    does need persistence (for example a learned re-ranking or a cache of its
    merged results) declares its fields here and receives them through
    ``inject_infra`` without any change to the construction flow.
    """


#: Any persistence a retriever family can be handed at construction. Each
#: family accepts exactly its own type, declared as ``PERSISTENCE_TYPE``.
RetrieverPersistence: TypeAlias = (
    DensePersistence | SparsePersistence | CompositePersistence
)
