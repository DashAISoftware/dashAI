# Database Schema

This page documents every table the RAG module reads or writes, column by
column, together with the identity rules that decide when two configurations
share a row and how deletion actually happens. It is the reference for
migrations, cleanup work and debugging by query.

The authoritative source is `DashAI/back/dependencies/database/models.py`; this
page explains what the rows *mean*. Generic tables (datasets, runs, notebooks)
are out of scope and appear only where RAG references them.

## At a glance

| Group | Tables |
| --- | --- |
| Session and turn | `generative_session`, `generative_process`, `process_data`, `parameter_history` |
| RAG session state | `rag_pipeline`, `rag_session_prompt`, `rag_session_document` |
| Prompts and LLMs | `rag_prompt`, `rag_generation_model`, `rag_retrieval_model` |
| Chunks and indexes | `rag_chunk_set`, `rag_chunk_set_document`, `rag_chunking_model` |
| Retrievers | `rag_retriever`, `rag_retriever_child`, `rag_sparse_retriever`, `rag_dense_retriever`, `rag_retriever_chunk_set` |
| Embeddings | `rag_embedding_model`, `rag_embedding_matrix` |
| Data module reference | `data_document` (owned by Data, read by RAG) |
| Legacy | `rag_legacy_document` |

```mermaid
erDiagram
    generative_session ||--o{ generative_process : "runs"
    generative_process ||--o{ process_data : "input/output rows"
    generative_session ||--o{ parameter_history : "snapshots"
    generative_session ||--|| rag_pipeline : "build state"
    generative_session ||--o{ rag_session_prompt : "prompt slots"
    generative_session ||--o{ rag_session_document : "attached documents"
    rag_session_document }o--|| data_document : "references"
    rag_session_prompt }o--|| rag_prompt : "binds"
    rag_pipeline }o--|| rag_chunking_model : "chunking"
    rag_pipeline }o--|| rag_prompt : "last build prompt"
    rag_pipeline }o--|| rag_generation_model : "generation LLM"
    rag_pipeline ||--o| rag_retriever : "retriever tree root"
    rag_retriever ||--o{ rag_retriever_child : "children"
    rag_retriever ||--o| rag_sparse_retriever : "sparse detail"
    rag_retriever ||--o| rag_dense_retriever : "dense detail"
    rag_retriever }o--o{ rag_chunk_set : "rag_retriever_chunk_set"
    rag_chunk_set ||--o{ rag_chunk_set_document : "documents"
    data_document ||--o{ rag_chunk_set_document : "chunks stored for"
    rag_chunk_set ||--o{ rag_embedding_matrix : "matrices"
    rag_embedding_model ||--o{ rag_embedding_matrix : "matrix rows"
    rag_embedding_model ||--o{ rag_dense_retriever : "used by"
```

Each membership row points at one Data document, which is why `data_document`
appears even though the Data module owns it. The diagram shows the relationships
the code actually queries; the `ondelete` annotations in the models are not
enforced by SQLite (see "Cascades" below).

## Session and turn tables

### `generative_session`

One row per session, shared with the generic generative module.

| Column | Type / default | Meaning for RAG |
| --- | --- | --- |
| `id` | PK, autoincrement | Session id used by every RAG route and table. |
| `created` | `DateTime`, default `now` | Creation timestamp. |
| `last_modified` | `DateTime`, default/onupdate `now` | Bumped by parameter and metadata updates. |
| `task_name` | `String`, NOT NULL | The generative task the workflow runs: `TextToTextGenerationTask`. |
| `model_name` | `String`, NOT NULL | The generation LLM component (`parameters.generation_model.component`), kept in step with the parameters by the workflow session service. |
| `parameters` | `JSON`, NOT NULL | The prompt-free RAG configuration (see the layout below). |
| `workflow_name` | `String`, NOT NULL, server default `"InferenceWorkflow"` | `"RAGWorkflow"` is what makes the session a RAG session: it selects `RAGWorkflowSessionService` and `RAGJob`. |
| `name` | `String`, UNIQUE, NOT NULL | User-facing name; the unique index is the duplicate guard (409 on clash). |
| `description` | `String`, nullable | Free text shown in the panel. |
| `index_job_id` | `String`, nullable | Pointer to the last `RAGIndexJob`. Not authoritative: the queue's `task_copy` row decides whether it is alive. |
| `needs_reindex` | `Boolean`, NOT NULL, default `False` | Set by startup backfills (legacy documents, legacy retrievers) and by import; cleared when an index is built. |

`parameters` holds exactly the pipeline keys:

```json
{
  "chunking_model":   {"component": "CharacterChunkModel", "params": {"chunk_size": 500, "chunk_overlap": 50}},
  "retriever_model":  {"component": "BM25Retriever", "params": {}},
  "generation_model": {"component": "Qwen3_8B", "params": {}},
  "documents": [3, 7],
  "query_transformation": {"component": "LLMQueryRewriter", "params": {}}
}
```

`documents` is a derived mirror of `rag_session_document`; `query_transformation`
is absent or `null` when the stage is off. Prompts are **not** here: they live in
`rag_session_prompt`.

### `generative_process`

One row per chat turn.

| Column | Type / default | Meaning |
| --- | --- | --- |
| `id` | PK | Process id used by `/generative-process/{id}`. |
| `created`, `last_modified` | `DateTime` | Timestamps. |
| `session_id` | FK → `generative_session.id` (`CASCADE`), nullable=false | Owning session. |
| `status` | `Enum(RunStatus)`, default `NOT_STARTED` | Normal path `NOT_STARTED → DELIVERED → STARTED → FINISHED`. `ERROR` and `CANCELLED` can be set from any earlier state. A retry sets it back to `NOT_STARTED` (`generative_process` endpoint). |
| `delivery_time`, `start_time`, `end_time` | `DateTime`, nullable | Set by the status setters. |
| `progress` | `JSON`, nullable | Live pipeline stage payload (`{"stage": ...}` plus optional `message`/`justification`); cleared on finish and on error. |
| `generation_metadata` | `JSON`, nullable | Usage, finish reason and non-text parts of the reply. |

### `process_data`

One row per input or output item of a process.

| Column | Type / default | Meaning |
| --- | --- | --- |
| `id` | PK | Row order inside the process. |
| `data` | `String`, NOT NULL | The item itself; RAG stores JSON for four kinds and the answer text for `str`. |
| `data_type` | `String`, NOT NULL | `Queries`, `Dict`, `Trace`, `Timings` or `str`. |
| `process_id` | FK → `generative_process.id` (`CASCADE`), NOT NULL | Owning process. |
| `is_input` | `Boolean`, default `True` | Input rows are the user message/history; output rows are the five RAG rows. The default matters: a row written without the flag is treated as input. |

A finished RAG turn has exactly five output rows in this order: `Queries`,
`Dict`, `Trace`, `Timings`, `str`. The `Dict` keys and the `Trace` chunk refs
share the `"<document_id>_<document_position>"` format.

### `parameter_history`

Append-only snapshots of a session's configuration.

| Column | Type / default | Meaning |
| --- | --- | --- |
| `id` | PK | Snapshot id; the history endpoint reads it. |
| `session_id` | FK → `generative_session.id` (`CASCADE`), NOT NULL | Owning session. |
| `parameters` | `JSON`, NOT NULL | The configuration at that moment. |
| `prompt_bindings` | `JSON`, nullable | Per-slot prompt snapshot (`{slot_path: {component, params, language}}`); nullable for pre-migration rows. |
| `model_name` | `String`, nullable | Generation model active at that snapshot, so the history can show a model change. |
| `modified_at` | `DateTime`, default `now` | Snapshot time. |

A row is written on create, on every real update (not when the configuration is
unchanged) and on every document-list change.

## RAG session state

### `rag_pipeline`

The last built pipeline state for a session.

| Column | Type / default | Meaning |
| --- | --- | --- |
| `id` | PK | Pipeline id. |
| `session_id` | FK → `generative_session.id` (`CASCADE`), NOT NULL | Owner. There is **no** unique constraint; lookups use `filter_by(session_id=...).first()`. |
| `name` | `String`, NOT NULL | Metadata; the placeholder row is created with `""`. |
| `description` | `String`, nullable | Metadata; created as `None`. |
| `parameters` | `JSON`, nullable | The parameters used by the last build. |
| `chunking_model_id` | FK → `rag_chunking_model.id` (`CASCADE`), nullable | Chunking configuration of the last build. |
| `prompt_id` | FK → `rag_prompt.id` (`SET NULL`), nullable | Last generation prompt used. A snapshot only, **not** the source of truth for a session's prompts. |
| `generation_model_id` | FK → `rag_generation_model.id` (`CASCADE`), nullable | Generation LLM of the last build. |

`SetupService` creates the row as a placeholder (`name=""`, `description=None`,
`parameters=None`, all three FKs `NULL`) before an index exists, and patches the
FKs during a full pipeline build.

### `rag_session_prompt`

The session's prompt slots.

| Column | Type / default | Meaning |
| --- | --- | --- |
| `session_id` | FK → `generative_session.id` (`CASCADE`), PK | Owner. |
| `slot_path` | `String`, PK | Pipeline location: `generation`, `query_transformation.prompt`, `retriever_model.children[0].prompt`, ... |
| `prompt_id` | FK → `rag_prompt.id` (`RESTRICT`), NOT NULL | Bound prompt row. |
| `language` | `String`, nullable | Selected default template language; meaningful only for default prompts. |

The composite primary key means one prompt per slot; reassigning a slot replaces
the link. `SessionDocumentService.delete_session()` deletes these rows
explicitly.

### `rag_session_document`

The session ↔ Data-document links.

| Column | Type / default | Meaning |
| --- | --- | --- |
| `id` | PK | Link id. |
| `session_id` | FK → `generative_session.id` (`CASCADE`), NOT NULL | Session. |
| `data_document_id` | FK → `data_document.id` (`RESTRICT`), NOT NULL | Document. |
| `created` | `DateTime` | When it was attached. |

Unique `(session_id, data_document_id)`. Detaching deletes the link, never the
document.

## Prompts and LLMs

### `rag_prompt`

| Column | Type / default | Meaning |
| --- | --- | --- |
| `id` | PK, `sqlite_autoincrement` | Prompt id. Auto-increment is explicit so a deleted id is never reused by a stale binding. |
| `class_name` | `String`, NOT NULL | Concrete prompt class (`DefaultRAGGenerationPrompt`, `LLMQueryRewritingPrompt`, ...). |
| `name` | `String`, nullable | Display name for library rows. |
| `parameters` | `JSON`, nullable | `{"template": ..., "language": ...}` for custom rows, `{"templates": {lang: text}, "language": ...}` for defaults. |
| `parameters_hash` | `String`, NOT NULL, **UNIQUE** | SHA-256 over `{"class_name", normalize(params)}`; the dedup key. |
| `is_library` | `Boolean`, default `False` | User-created row, visible in the library and editable. |
| `is_default` | `Boolean`, default `False` | Code-owned default; immutable, seeded lazily. |
| `based_on_id` | `Integer`, nullable | Lineage for forks. A soft reference, not an FK. |
| `created`, `last_modified` | `DateTime` | Timestamps. |

Neither flag set means an internal **draft**: content-addressed, hidden from the
library, used for session-local edits.

### `rag_generation_model` and `rag_retrieval_model`

Both have the same shape:

| Column | Type / default | Meaning |
| --- | --- | --- |
| `id` | PK | Row id. |
| `class_name` | `String`, NOT NULL | LLM component name. |
| `parameters` | `JSON`, nullable | Resolved parameters (including the RAG overrides). |
| `parameters_hash` | `String`, NOT NULL, **UNIQUE** | Dedup key. |

`rag_generation_model` is the answer LLM; `rag_prompt` and this table are
deduplicated by hash. `rag_retrieval_model` is the evaluation LLM of the agentic
retrievers, kept separate on purpose: the same checkpoint in a different role
must not share a row with the generator.

## Chunks and indexes

### `rag_chunk_set`

| Column | Type / default | Meaning |
| --- | --- | --- |
| `id` | PK, autoincrement | Also the on-disk folder name under `chunk_sets/`. |
| `signature` | `String`, NOT NULL, **UNIQUE** | SHA-256 of `{session_id, sorted(document_ids), sorted(chunking config)}`. |
| `parameters` | `JSON`, nullable | The chunking configuration used. |
| `session_id` | FK → `generative_session.id` (`CASCADE`), **nullable** | Owner. `NULL` only for chunk sets detached by the chunk-storage migration or built before sessions owned them; startup cleanup deletes those. |

### `rag_chunk_set_document`

| Column | Type / default | Meaning |
| --- | --- | --- |
| `id` | PK | Membership id. |
| `chunk_set_id` | FK → `rag_chunk_set.id` (`CASCADE`), NOT NULL | Chunk set. |
| `document_id` | FK → `data_document.id` (`CASCADE`), NOT NULL | Document. |
| `path` | `String`, nullable | Folder holding the document's `text.arrow` and `document.json`. |
| `n_chunks` | `Integer`, nullable | Number of chunks stored for that document. |

Unique `(chunk_set_id, document_id)`. There is no chunk table: the chunks are
Arrow rows on disk, and this row is the index into them.

### `rag_chunking_model`

| Column | Type / default | Meaning |
| --- | --- | --- |
| `id` | PK | Row id. |
| `class_name` | `String`, NOT NULL | Chunker component. |
| `parameters` | `JSON`, nullable | Resolved chunker parameters. |

Unique `(class_name, parameters)`: sessions configured identically share one
row. Cleanup deletes it only when no `rag_pipeline` references it.

## Retrievers

### `rag_retriever`

Canonical identity row for every retriever, leaf or composite.

| Column | Type / default | Meaning |
| --- | --- | --- |
| `id` | PK | Bridge id referenced by the sub-tables and by children. |
| `class_name` | `String`, NOT NULL | Retriever component. |
| `pipeline_id` | FK → `rag_pipeline.id` (`CASCADE`), NOT NULL | Owning pipeline. |

### `rag_retriever_child`

| Column | Type / default | Meaning |
| --- | --- | --- |
| `id` | PK | Link id. |
| `parent_id` | FK → `rag_retriever.id` (`CASCADE`), NOT NULL | Composite. |
| `child_id` | FK → `rag_retriever.id` (`CASCADE`), NOT NULL | Child. |
| `child_order` | `Integer`, NOT NULL | Position in the composite's ordered children. |

Unique `(parent_id, child_order)`. Order matters: a composite is matched and
rebuilt from its ordered children.

### `rag_sparse_retriever`

| Column | Type / default | Meaning |
| --- | --- | --- |
| `id` | PK | Detail id. |
| `bridge_id` | FK → `rag_retriever.id` (`CASCADE`), NOT NULL | Canonical row. |
| `chunk_set_id` | FK → `rag_chunk_set.id` (`CASCADE`), NOT NULL | Corpus it was fitted on. |
| `class_name` | `String`, NOT NULL | `BM25Retriever` / `TFIDFRetriever`. |
| `parameters` | `JSON`, nullable | Canonical persistence signature (key-sorted, expansion options stripped), not the raw UI params. |
| `storage_folder` | `String`, NOT NULL | Content-addressed folder (`sparse_retriever_id-<16 hex>`). |

Unique `(class_name, parameters, chunk_set_id)`: the fitted state is reused per
corpus and configuration, and the folder is shared when the content hash matches.

### `rag_dense_retriever`

Same shape, plus:

| Column | Type / default | Meaning |
| --- | --- | --- |
| `embedding_model_id` | FK → `rag_embedding_model.id` (`CASCADE`), NOT NULL | Embedding configuration. |
| `vector_index_folder` | `String`, nullable | Folder of the saved vector index (FAISS). Owned by this row alone, so it is removed with it; NULL when the vector database keeps no index on disk. |

Unique `(class_name, parameters, chunk_set_id, embedding_model_id)`. The dense
detail stores **no matrix path**: the per-document matrices are
`rag_embedding_matrix` rows and the folders they name.

### `rag_retriever_chunk_set`

| Column | Type / default | Meaning |
| --- | --- | --- |
| `id` | PK | Link id. |
| `retriever_id` | FK → `rag_retriever.id` (`CASCADE`), NOT NULL | Retriever. |
| `chunk_set_id` | FK → `rag_chunk_set.id` (`CASCADE`), NOT NULL | Corpus. |

Unique `(retriever_id, chunk_set_id)`.

## Embeddings

### `rag_embedding_model`

| Column | Type / default | Meaning |
| --- | --- | --- |
| `id` | PK | Model row. |
| `class_name` | `String`, NOT NULL | `TextEmbeddingConverter` subclass. |
| `parameters` | `JSON`, nullable | Resolved embedding parameters. |

Unique `(class_name, parameters)`; shared by every dense retriever that resolves
to the same configuration.

### `rag_embedding_matrix`

| Column | Type / default | Meaning |
| --- | --- | --- |
| `id` | PK | Row id. |
| `document_id` | FK → `data_document.id` (`CASCADE`), NOT NULL | Document. |
| `chunk_set_id` | FK → `rag_chunk_set.id` (`CASCADE`), NOT NULL | Chunk set. |
| `embedding_model_id` | FK → `rag_embedding_model.id` (`CASCADE`), NOT NULL | Embedding model. |
| `storage_folder` | `String`, NOT NULL | Folder containing `embeddings.npy`. |
| `matrix_shape` | `JSON`, NOT NULL | `[rows, dimensions]`; `num_chunks`/`embedding_dimension` derive from it. |
| `created`, `last_modified` | `DateTime` | Timestamps. |

Unique `(document_id, chunk_set_id, embedding_model_id)`. One row per document
and embedding model; the matrix is loaded row by row in
`(document_id, position)` order.

## Data module reference

### `data_document`

RAG reads it; it is owned by the Data module.

| Column | Type / default | Meaning |
| --- | --- | --- |
| `id` | PK | Document id. |
| `name` | `String`, UNIQUE, NOT NULL | Display name; the duplicate guard for uploads. |
| `file_name` | `String`, NOT NULL | Original file name. |
| `file_type` | `String`, NOT NULL | Lowercase extension without the dot. |
| `file_hash` | `String`, nullable | SHA-256 of the source file; empty until parsing finishes. Used by import to reuse documents. |
| `file_path` | `String`, NOT NULL, default `""` | Folder of the parsed document (`source/`, `document/`); filled when parsing starts. |
| `dataloader`, `dataloader_params` | `String` / `JSON`, nullable | Loader and its redacted parameters. |
| `converter_pipeline` | `JSON`, nullable | Ordered `[{"converter", "params"}]` steps applied after parsing. |
| `content_counts` | `JSON`, nullable | Counts per content type, e.g. `{"Text": 12, "Image": 3}`. |
| `total_pages` | `Integer`, nullable | Page count of the parsed document. |
| `folder_id` | FK → `folder.id` (`SET NULL`), nullable | Data folder. |
| `huey_id` | `String`, nullable | Parse job id. |
| `status` | `Enum(DocumentStatus)`, default `NOT_STARTED` | `NOT_STARTED → DELIVERED → STARTED → FINISHED`, or `ERROR` / `CANCELLED`. RAG only accepts `FINISHED`. |
| `created`, `last_modified` | `DateTime` | Timestamps. |

## Legacy

### `rag_legacy_document`

Staging table for documents that belonged to the old session-owned RAG model.

| Column | Type / default | Meaning |
| --- | --- | --- |
| `id` | PK | Old document id, preserved so chat citations can be remapped. |
| `session_id` | `Integer`, nullable | Old session owner. |
| `file_name`, `file_type`, `file_path`, `file_hash` | `String` | Old document identity; `file_path` points at the old stored file. |
| `optional_metadata`, `extractor_component`, `extractor_params` | `JSON` / `String` | Old extractor configuration. |
| `created` | `DateTime`, nullable | Old creation time. |
| `error` | `String`, nullable | Why the row could not be converted. |

Migration `c5d1a9e74f28` fills it from the dropped `document` and
`rag_extractor` tables; `backfill_rag_documents` empties it at startup.

## Identity and uniqueness rules

| Table | Natural key | Consequence |
| --- | --- | --- |
| `rag_chunk_set` | `signature` (unique) | One chunk set per session + documents + chunking configuration. |
| `rag_chunking_model` | `(class_name, parameters)` | Shared by every session with the same chunker configuration. |
| `rag_sparse_retriever` | `(class_name, parameters, chunk_set_id)` | Fitted sparse state shared per corpus and configuration; `parameters` is the canonical signature. |
| `rag_dense_retriever` | `(class_name, parameters, chunk_set_id, embedding_model_id)` | Same, per embedding model. |
| `rag_embedding_model` | `(class_name, parameters)` | Shared by every dense retriever with the same encoder configuration. |
| `rag_embedding_matrix` | `(document_id, chunk_set_id, embedding_model_id)` | One matrix per document per model. |
| `rag_prompt` | `parameters_hash` (unique) | Content-addressed prompts; two families with identical text never collide. |
| `rag_generation_model`, `rag_retrieval_model` | `parameters_hash` (unique) | Content-addressed LLM rows. |
| `rag_session_prompt` | `(session_id, slot_path)` (PK) | One prompt per slot. |
| `rag_session_document` | `(session_id, data_document_id)` (unique) | A document is attached once. |
| `rag_chunk_set_document` | `(chunk_set_id, document_id)` (unique) | One membership per document. |
| `rag_retriever_child` | `(parent_id, child_order)` (unique) | Ordered children without duplicates at a position. |
| `rag_retriever_chunk_set` | `(retriever_id, chunk_set_id)` (unique) | One link per pair. |

Two "same configuration?" questions are answered by hashes rather than JSON
comparison:

- **Chunking**: `rag_chunk_set.signature` (session, documents, configuration).
- **Retriever**: `persistence_signature()` (class, parameters with the
  non-persistent keys stripped at every level, nested references expanded,
  keys sorted). Stored in `parameters` and compared as JSON text.
- **Prompts and LLMs**: `parameters_hash` (class name + normalized parameters).

## Cascades, and why deletion is explicit

The models declare `ondelete="CASCADE"`/`"RESTRICT"`/`"SET NULL"`, but the
application creates its SQLite engine **without `PRAGMA foreign_keys=ON`** and
never enables it per connection. Those clauses are documentation, not
behaviour. What actually deletes rows:

- SQLAlchemy relationships with `cascade="all, delete-orphan"`:
  `GenerativeSession.parameters_history`, `GenerativeSession.processes`,
  `GenerativeSession.document_links`, `RAGChunkSet.documents`,
  `RAGChunkSet.retriever_links`, `RAGRetriever.children`,
  `RAGEmbeddingModel.embedding_matrices`.
- Explicit application code:
  - `SessionDocumentService.delete_session()` deletes process data and
    processes, chunk sets and their fitted artefacts, history, links, prompt
    bindings, `rag_pipeline` and finally the session. It also stops the live
    index job first.
  - `CleanupService` removes retrievers before chunking models, releases bridge
    trees, and deletes shared folders only when the last row referencing them
    goes away.
  - Prompt deletion repoints or deletes `rag_pipeline.prompt_id` explicitly,
    because SQLite cannot be trusted with `SET NULL`.

Treat any new foreign key as unenforced: whatever writes it must also validate,
and whatever deletes the parent must delete or repoint the child.

## Migrations and backfills

| Revision | What it does |
| --- | --- |
| `f06652057903` | Creates the initial RAG tables. |
| `d4e5f6a7b8c9` | Introduces the chunk-set architecture. |
| `d8f3a1c6e2b9` | Moves chunks out of the database into per-document Arrow files; detaches old chunk sets (`session_id = NULL`). |
| `c5d1a9e74f28` | Stages legacy session-owned documents in `rag_legacy_document`. |
| `a7c3e91b5d20` | Adds `data_document`; RAG documents become Data documents. |
| `b3e8f2c61d47` | Links RAG sessions to Data documents (`rag_session_document`). |
| `c3d4e5f6a7b8` | Inverts the retriever foreign key and adds `rag_retriever_child`. |
| `a7c1e2f3b4d5` | Adds `is_library` to `rag_prompt`. |
| `e2f3a4b5c6d7` | Prompt scopes and session prompt links (`rag_session_prompt`). |
| `e7f8a9b0c1d2` | Adds `rag_retrieval_model` for agentic retrievers. |
| `a4b5c6d7e8f9` | Renames the LLM-evaluated retrievers to agentic. |
| `a7f3c9e2d5b8` | Adds `workflow_name` to generative sessions. |
| `e9f8a7b6c5d4` | Makes `rag_pipeline` FKs nullable (placeholder rows). |
| `a7b3c9d1e5f2` | Adds `parameters_hash` to `rag_prompt` and `rag_generation_model`. |
| `l5m6n7o8p9q0` | Adds `index_job_id`. |
| `n7o8p9q1r2s3` | Adds `progress` to `generative_process`. |
| `c9e2f4a7b1d3` | Adds `converter_pipeline` to `data_document`. |
| `a7d2c9e4f1b0` | Adds `model_name` to `parameter_history`. |
| `9b4e7c2a1f30` | Drops the legacy session columns. |

The startup sequence in `DashAI/back/app.py` runs the backfills after
migrations: RAG documents (`backfill_rag_documents`) and legacy retriever
configurations (`backfill_rag_retrievers`). A legacy retriever that cannot be
validated is left untouched and the session is marked `needs_reindex`, so the
user can reselect it.

## Design decisions

| Decision | Why | Consequence |
| --- | --- | --- |
| `parameters` excludes prompts | Prompt edits should not invalidate the retriever or the index. | Prompts live in `rag_session_prompt`; `rag_pipeline.prompt_id` is only a snapshot. |
| Chunk sets carry the session id | One session's cleanup must never destroy another's index. | Chunk sets are per session even for identical documents. |
| Fitted state is content-addressed | Two sessions over the same corpus should not pay twice. | Sparse/embedding folders are shared; cleanup is reference-counted. |
| Stored retriever params are a canonical signature | SQLite compares JSON text, and key order would break dedup. | Lookups and stored rows use `persistence_signature`, not the raw payload. |
| Prompt/LLM rows are content-addressed | The same template or configuration must resolve to one row. | `parameters_hash` unique; edits create drafts or forks. |
| Cascades are explicit | SQLite foreign keys are off. | Deleting a session is a service method, not a database cascade. |
| `index_job_id` is a pointer | The queue already knows whether a job is alive. | A stale id resolves to nothing and is overwritten. |

## Sharp edges

- `rag_pipeline` has no unique `session_id`; concurrent builds can in principle
  leave two rows and `first()` decides. The job layer serialises builds in
  practice.
- `rag_chunk_set` commits the set row before its membership rows. A failure
  between the two leaves an orphan set that the next run reuses; the folder may
  be empty.
- `rag_chunk_set.session_id` is nullable only for legacy rows; new code must
  always set it.
- `rag_sparse_retriever.parameters` is not the UI payload. Reading it as if it
  were (for example to change `top_k`) edits the wrong thing and can make the
  row stop matching.
- `rag_embedding_matrix` rows are per document. Deleting a document without
  going through `CleanupService` leaves matrix rows (and folders) behind.
- `rag_prompt.based_on_id` is a soft reference; deleting the source prompt does
  not clear it.
- `process_data.is_input` defaults to `True`: any code that inserts output rows
  must set it to `False` explicitly.
- `rag_legacy_document` must be empty before the legacy tables can be dropped;
  the backfill records conversion failures in `error` rather than deleting them.

## Where to change what

| I want to... | Touch |
| --- | --- |
| Add a RAG table or column | `dependencies/database/models.py`, a new Alembic revision, and the table list in this page. |
| Change what a chunk set covers | `services/RAG/chunking_service.py` (signature) and the chunk-set section here. |
| Change retriever deduplication | `models/RAG/retrievers/persistence_signature.py` and `retriever_db_service.py`. |
| Change prompt uniqueness | `services/RAG/prompt_service.py` (`get_or_create`, `parameters_hash`). |
| Change deletion order | `services/RAG/session_document_service.py`, `services/RAG/cleanup_service.py`. |
| Understand a legacy row | the migration that created it, then `dependencies/database/backfill.py`. |

## Related documents

- [09-session-lifecycle-and-indexing.md](./09-session-lifecycle-and-indexing.md)
  How these rows are created, updated and invalidated.
- [13-chunking-and-embeddings.md](./13-chunking-and-embeddings.md): what the
  chunk set and matrix rows point at on disk.
- [14-prompts-and-llm.md](./14-prompts-and-llm.md): prompt scopes, slots and
  copy-on-write.
- [16-jobs-and-model-lifecycle.md](./16-jobs-and-model-lifecycle.md): process
  rows, output rows and job status.
- [10-retrievers.md](./10-retrievers.md): retriever identity and persistence.
