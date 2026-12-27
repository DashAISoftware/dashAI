# Backend Architecture

## Overview

The RAG backend follows a **layered architecture** with clear separation of
concerns after the service-layer refactor:

```
Endpoints (api/api_v1/endpoints/)
  │
  ├── POST  /api/v1/generative-session/         → delegates to validator
  ├── PUT   /api/v1/generative-session/{id}/parameters → delegates to validator
  ├── GET   /api/v1/generative-session/...
  └── DELETE ...
       │
       ▼
SessionValidationService (services/RAG/)
  ├── prepare_RAG_params()       : POST validation (strict, recursive)
  ├── validate_update_payload()  : PUT validation (partial, recursive)
  └── QueryTransformationValidationService : optional query_transformation stage
       │
       ▼
Services (services/RAG/)
  │
  ├── RAGWorkflowSessionService : the workflow specialised session service behind
  │                               the generative-session endpoints (create, read,
  │                               update, history, export/import, prompt slots;
  │                               module: services/workflows/RAG_workflow_session_service.py)
  ├── SetupService              : indexing (build_index) + pipeline assembly
  ├── IndexStatusService        : read-only view of a session's index state
  ├── index_job_service.py      : functions to resolve / cancel a live indexing job
  ├── DocumentService           : loads parsed Data documents and deletes them with their session cascade
  ├── SessionDocumentService    : session ↔ Data document links (attach/detach) and session deletion
  ├── SessionDefaultsService    : server-side defaults for a new session (module of
│                               functions, e.g. build_default_parameters())
  ├── SessionConfigurationService : resolved configuration for the panel
  ├── ChunkingService           : chunk set identity (SHA-256), chunking lifecycle
  ├── PromptService             : prompt CRUD, get_or_create via parameters_hash
  ├── LLMService                : LLM lookup-or-create via parameters_hash
  ├── RetrieverDBService        : all retriever DB operations
  ├── EmbeddingStorageService   : .npy matrix persistence on disk + DB
  ├── RetrieverSetupService     : full retriever lifecycle
  └── CleanupService            : cascade deletion on session delete/update
       │
       ▼
Models (models/RAG/) : pure domain definitions
  ├── Factories (no DB, no FS)
  │     ├── PromptFactory        : resolve registry → instantiate
  │     ├── ChunkingModelFactory : instantiate → chunk documents
  │     ├── RetrieverFactory     : resolve registry → validate → inject infra → init
  │     ├── LLMFactory           : resolve registry → instantiate
  │     └── TransformationFactory : resolve registry → validate → fill objects → instantiate
  ├── RAGPipeline                : inference orchestration
  └── documents/, chunking_models/, retrievers/, prompts/, transformation/ : pure domain models

Core (core/)
  └── component_validation.py : generic recursive component ref validation

### Supporting Modules

| Module                                      | Purpose                                                       |
|---------------------------------------------|---------------------------------------------------------------|
| `RAG_constants.py`                          | Canonical parameter key constants, shared across all layers   |
| `services/RAG/utils.py`                     | normalize_params(), build_parameters_hash() (SHA-256)         |
| `models/RAG/utils.py`                       | Utility functions (`hash_function` for SHA-256 hashing, `identity_token` for the short hash that names fitted folders) |
| `models/RAG/exceptions/`                    | Unified exception hierarchy: `RAGWorkflowError` with one family base per area (chunking, document, embedding, factory, generation, pipeline, prompt, retriever, vector database), and transformation errors under the pipeline runtime error |
| `retrievers/enums.py`                       | `MergeStrategy` enum for parallel retriever merge behavior    |
| `retrievers/persistence.py`                 | `SparsePersistence` / `DensePersistence` / `CompositePersistence` dataclasses |
| `retrievers/similarity/`                   | `BaseSimilarityMetric` components (cosine, euclidean, manhattan distances) |
```

## Service Layer

Each DB-backed service receives a `db: Session` in its constructor. Services
are NOT registered in the DI container; they are instantiated per request/job.

### SessionValidationService

Centralized validation for RAG session creation (POST) and parameter updates
(PUT). Two public methods with shared private helpers:

- `prepare_RAG_params()`: POST validation. Only `generation_model` is
  required; `prompt`, `chunking_model` and `retriever_model` are filled from
  backend defaults when omitted. Resolves `prompt_id` → `prompt` **before**
  structural validation. `documents` always starts empty and a non-empty list
  is *rejected* if sent: there is no session to attach documents to yet, and
  saying so beats silently dropping the list.
- `validate_update_payload()`: PUT validation. Only validates keys present in
  the partial payload, and rejects `documents` outright. The
  `rag_session_document` links are the authority, and the session-document
  endpoints keep the session's list in step with them.

Both methods use `_validate_component_params()` which **recursively** validates
every `{component, params}` reference (including nested sub-components like the
`vectorizer` converter inside `BM25Retriever`) against its own `SCHEMA`. If any
fails → HTTP 400. The only tolerated incomplete payloads are the default
prompts:
`DefaultRAGGenerationPrompt` / `DefaultQARAGenerationPrompt`, and the
transformation trio `DefaultQueryRewritingPrompt` /
`DefaultQueryExpansionPrompt` / `DefaultQueryDecompositionPrompt`. Each
auto-injects `template` from a language-based `TEMPLATES` dict before
validation. No other component auto-fills missing parameters.

Both POST and PUT additionally delegate the optional `query_transformation`
stage to `QueryTransformationValidationService` (see below), which is wired
into this service's constructor.

### QueryTransformationValidationService

Single-responsibility service for the optional `query_transformation`
parameter, extracted from `SessionValidationService`. It receives the
component registry plus `PromptService.validate_prompt_template` injected as a
callable, so it never reaches into prompt internals.

- `validate(normalized)`: structural and class checks. An **absent** key
  leaves the stage disabled; an explicit `None` is preserved as disabled (a PUT
  can use it to turn an existing stage off); a `dict` enables it and is checked:
  the outer `component` must resolve to a registered
  `BaseQueryTransformation` subclass; `params.prompt` must be present, be a
  `QueryTransformationPrompt`, and belong to the family its schema field declares
  (`component_field(parent=...)`); `params.llm_model` must be present and
  be a `TextToTextGenerationTaskModel`. A caller-provided template for a
  non-default prompt must be a non-blank string with the required placeholders
  (validated by the prompt class, `validate_nested_template`); default
  transformation prompts may omit or blank theirs.
- `apply_defaults(normalized)` — resolves the transformer's own schema
  defaults plus the nested prompt's and LLM's placeholders, sitting under
  whatever the caller sent. The nested LLM defaults to the function-calling
  Qwen3 8B reference (`default_function_calling_llm()`), sampling at
  temperature 0.1 with thinking disabled; its other parameters are the schema
  placeholders, and a caller value always wins (`merge_rag_helper_llm_params()`
  in `RAG_defaults.py`).

`SessionValidationService` calls `validate()` after model-key structure
validation and `apply_defaults()` alongside the generation-model defaults, on
both the POST (`prepare_RAG_params()`) and PUT (`validate_update_payload()`)
paths.

### SetupService

(Formerly `RAGSetupService`.) Two entry points, one code path:

- `build_index()`: documents → chunk set → chunking → retriever. Everything
  that makes documents retrievable, returned as an `IndexResult`. Takes an
  optional `progress(fraction, message)` callback so a job can report progress
  without this service knowing the job system exists.
- `build_pipeline()`: calls `build_index()`, then adds LLM → prompt, builds
  the optional query transformer via
  `RAGModelsFactory.create_query_transformation(...)` when
  `config.query_transformation` is not `None`, and returns a `RAGPipeline`
  instance.

### Session deletion

`SessionDocumentService.delete_session()` centralises the explicit cascade
SQLite cannot enforce. It stops the live indexing job, deletes `process_data`
and `generative_process` rows, invalidates the session's chunk sets, deletes
its parameter history, document links and prompt bindings, runs
`CleanupService.cleanup_orphaned_resources(..., commit=False)` while the
pipeline still exists, then deletes the `rag_pipeline` row and the session.

`DocumentService.delete()` owns the document side: it checks for dependent
sessions, optionally calls `delete_session(..., commit=False)` for each one,
and then deletes the document and its notebooks. The same `commit=False`
pattern is used by `DELETE /api/v1/documents/{id}?cascade_sessions=true` and
`DELETE /api/v1/prompt/{id}?cascade_sessions=true`, so the sessions and the
resource disappear in one transaction.

### Prompt scopes and deletion

`rag_prompt` has three scopes, tracked by `is_default` and `is_library`:

- **default** (`is_default`): code-owned rows seeded from the registered
  `Default*` prompt components. Immutable: `PATCH` and `DELETE` refuse them.
- **library** (`is_library`): user-owned rows created from
  `POST /api/v1/prompt/` or `POST /api/v1/prompt/{id}/fork`. Editable in place.
- **draft** (neither flag): internal, content-addressed rows written by
  `get_or_create` and by session-local edits. Hidden from the library list.

`parameters_hash` is a SHA-256 over `{"class_name", normalize(parameters)}`, so
two prompt families with identical text never collide. Defaults are
deduplicated by class name; library and draft rows by content hash, which makes
them content-addressed.

Each session stores its prompt slots in `rag_session_prompt`
(`(session_id, slot_path)` primary key). `slot_path` names the pipeline
location: `generation` for the top-level `parameters.prompt`, or component
paths such as `query_transformation.prompt` and
`retriever_model.children[0].prompt`. A `language` column records the selected
default template language.

Session edits are copy-on-write: a session that changes a prompt gets a draft
row and its binding is repointed, so other sessions keep the original. Library
edits propagate to every session bound to the row. Editing a default in a
session forks it to its `Custom*` counterpart; editing via the API's `PATCH`
requires forking first. `rag_pipeline.prompt_id` is only a last-build snapshot
and is not the source of truth for a session's prompts.

`GET /api/v1/prompt/library` returns the user-created rows and the built-in
defaults, plus the sessions using each one. `DELETE /api/v1/prompt/{id}`:

- refuses defaults and internal drafts (409);
- refuses a library prompt in use unless `detach=true` (repoint bindings to an
  internal draft and keep the sessions) or `cascade_sessions=true` (delete the
  sessions with it) is given;
- rejects `detach` + `cascade_sessions` together (400);
- deletes the referencing `rag_pipeline` rows explicitly before the prompt
  itself, because SQLite does not enforce the prompt foreign keys.

`PATCH /api/v1/prompt/{id}` edits a library prompt in place; duplicate content
is a 409, invalid templates a 400. `POST /api/v1/prompt/{id}/fork` creates a
library copy. For a default it uses the default's `CUSTOM_CLASS` and records
`based_on_id`, and it is idempotent when the content already exists.

The split exists so indexing never loads generation weights. It is also LLM-free
in its own right: every RAG LLM is obtained as a
[`LazyLLM`](#lazy-llms-and-per-stage-release) proxy, so the configuration record
is resolved and committed while the backend itself is constructed on first use.
`build_index()` sets up the retriever without loading it (an agentic retriever's
evaluation model is a proxy too); `build_pipeline()` adds the
generation LLM, the prompt and the optional transformer, and still constructs no
LLM model. `build_pipeline` delegates rather than repeating the steps, so the two
paths cannot drift.

No validation logic: that lives in `SessionValidationService`.

### DocumentService

Reads the parsed content of the Data-module documents a pipeline indexes:
`load(document_ids)` resolves each `DataDocument` (a missing row or one whose
status is not `FINISHED` raises `ValueError`), loads its stored parse with
`load_document`, and returns a `SourceDocument` (`id`, `file_name`, and the
parsed `DashAIDocument` content) per requested id. `delete(document_id,
cascade_sessions=...)` owns the document-side delete. Documents are parsed once by the Data
module and never change afterwards, so RAG never extracts text itself. See
[`06-document-processing.md`](./06-document-processing.md) for the loader
system, storage layout, and the attach/detach rules.

### SessionDocumentService

Owns the `rag_session_document` links between sessions and Data documents:
`attach()` / `detach()` validate the session and the documents, discard the
session's indexes, and rebuild `parameters["documents"]` with a history entry.
Documents belong to the Data module, so detaching (or deleting the session)
removes the link, never the document.

### ChunkingService

Chunk set identity via SHA-256 signature

- lookup-or-create chunking model + chunk persistence (migrated DB logic from
  `ChunkingModelFactory`).

### PromptService

Prompt CRUD + get_or_create via the class-aware deterministic
`parameters_hash` (SHA-256 of
`json.dumps({"class_name": ..., "parameters": normalize(params)}, sort_keys=True)`).
Uses `services/RAG/utils.py` shared helpers. Template validation delegates to
the component's declared `required_placeholders` (for generation prompts
`{input}` and `{chunks}`; for transformation prompts `{input}` and `{history}`,
plus `{n}` for expansion).

Also owns prompt slots and bindings: slot discovery, splitting prompts out of
session parameters, `sync_session_bindings`, injection for reads, and
`materialize_history_parameters`, which rebuilds a history entry from that
entry's own `prompt_bindings` snapshot instead of the session's current
bindings. Session-scoped edits become immutable drafts; library rows stay
shared.

### LLMService

Lookup-or-create of LLM records in `rag_generation_model` table via
`parameters_hash` (same deterministic hash as PromptService). Replaces the
DB logic that was in `LLMFactory`.

`get_or_create_lazy()` performs the same normalization, lookup/creation,
validation and commit, but returns a `LazyLLM` proxy instead of an instance:
the real backend is constructed on the first `generate` /
`generate_function_call` and released by `close()`. The eager
`get_or_create()` remains for callers that need an instance immediately.
`RetrievalLLMService` inherits the lazy path for agentic retrievers,
persisting into its own `rag_retrieval_model` table.

### RetrieverDBService

All retriever SQL operations.
Covers bridge records, sparse/dense details, composite children,
embedding models, and embedding matrices.

### EmbeddingStorageService

Coordinated .npy persistence on disk + DB records for embedding matrices.
Uses `RetrieverDBService` for DB operations and `numpy` for files.

### RetrieverSetupService

Full retriever lifecycle: DB lookup → factory invocation → embedding computation
→ persistence. Handles unit (dense/sparse) and composite retrievers with
recursive child setup.

The service holds no per-family branches. Each unit family declares its own
persistence operations on `UnitRetriever`: `find_cached` (its stored row),
`load_cached` (rebuilds the fitted model from that row), `build_persistence`
(the content-addressed folders of a fresh fit), and `prepare_save`,
`save_rows` and `discard_unsaved` (what it writes inside the transaction and
what it removes when that fails). The service owns the transaction, the bridge
row, and a SAVEPOINT around each setup's or save's writes, so a failure rolls
back only those rows. `IndexStatusService` asks the same `find_cached` whether a
configuration is fitted. A family that omits one of these operations cannot be
instantiated.

Dependency direction (a known trade-off): the family classes receive the
setup service only as a `TYPE_CHECKING`-typed collaborator and write through its
`db_service`, so the models layer performs DB writes for persistence. The
alternative, a separate persistence adapter per family, was not taken in this
refactor. The models never import the service or the database layer at runtime;
they import only the pure storage-layout constants and the corpus hash.

A failed unit setup is undone in full: the transaction is rolled back, and the
family removes what it computed and no row records (for a dense retriever, the
vector index folder and the matrix folders that attempt wrote). A cleanup
failure is logged with its context and never replaces the original error.

### CleanupService

Cascade deletion of RAG resources when a session is deleted or parameters
change. Retriever cleanup BEFORE chunking cleanup (critical ordering).

`invalidate_session_artifacts()` deletes every chunk set the session owns
together with everything fitted on it. It takes `commit=False` so a caller can
fold the deletion into a larger unit of work; on-disk storage folders are
queued with `remove_after_commit` and removed only after the caller's commit,
since an `rmtree` cannot be rolled back.

`_other_sessions_with_same_config()` is gone, but the protection it was meant
to provide is not; it is just keyed on what is actually shared now. The old
function compared the session's `documents` list, so it blocked cleanup for
two sessions that merely shared a configuration while saying nothing useful
about what was safe to delete. Which rows are actually shared decides the
guard:

- **Per chunk set**: retrievers, embedding matrices, chunks. A chunk set
  belongs to one session, so its *rows* are deleted outright. The storage
  folders behind them are shared across chunk sets: sparse state and embedding
  matrices are content-addressed and shared, so `_sparse_folder_in_use()` /
  `_embedding_folder_in_use()` keep a folder while any other row still points at
  it and delete it with the last reference.
- **Per configuration**: `rag_chunking_model` and `rag_embedding_model` are
  matched by `(class_name, parameters)` alone, so every session that settled on
  the same components shares one row. A new session takes the backend defaults,
  which makes sharing the ordinary case rather than a corner one. Each is
  deleted only once nothing references it: no other session's `rag_pipeline`
  for the chunking model, and no dense retriever or embedding matrix for the
  embedding model.

## Pure Factories (no DB or FS)

All sub-factories are **pure**: they only construct
domain objects.

### PromptFactory

```python
class PromptFactory:
    def __init__(self, registry: ComponentRegistry): ...
    def create(self, component_name, params) -> PromptFactoryResult:
        prompt_class = self._registry[component_name]["class"]
        model = prompt_class(**params)
        return PromptFactoryResult(model=model)
```

### LLMFactory

Same pattern: resolves registry, instantiates, returns. RAG setup paths do not
call it eagerly: they use `LLMService.get_or_create_lazy()` (or `fill_objects`
with `lazy_model_classes`), so assembly resolves configuration without loading
LLM weights.

### ChunkingModelFactory

```python
class ChunkingModelFactory:
    def __init__(self, registry, documents, chunk_set_id): ...
    def create(self, component_name, params) -> ChunkingFactoryResult:
        model_class = self._registry[component_name]["class"]
        params["documents"] = self._documents
        model = model_class(**params)
        return ChunkingFactoryResult(model=model, chunks=model.get_chunks())
```

### RetrieverFactory

```python
class RetrieverFactory:
    def __init__(self, registry, rag_path, chunks, chunk_set_id): ...
    def create(self, component_name, params, persistence=None) -> RetrieverFactoryResult:
        # Normalize, validate schema, fill objects, instantiate, inject infra, init
```

Accepts an optional `persistence` parameter for pre-built DensePersistence or
SparsePersistence objects.

### TransformationFactory

```python
class TransformationFactory:
    def __init__(self, registry: ComponentRegistry): ...
    def create(self, component_name, params) -> TransformationFactoryResult:
        # normalize params → resolve registry → schema validate → fill objects → instantiate
```

`create()` normalizes the params, resolves the component name in the registry,
asserts the class is a `BaseQueryTransformation`, validates params against the
class `SCHEMA`, fills nested component objects via `fill_objects`, and
instantiates the transformer. An unknown name raises
`RAGComponentNotFoundError`; a registered class that is not a transformer
raises `RAGTransformationConfigError`.

The nested `prompt` is instantiated eagerly, but `fill_objects` is called with
`lazy_model_classes=(TextToTextGenerationTaskModel,)`, so the nested
`llm_model` becomes a `LazyLLM`. Its backend is constructed on the first
`transform()` and released when the transformation stage closes.

The unified `RAGModelsFactory` exposes it as
`create_query_transformation(component, params)`, which is what
`SetupService.build_pipeline()` calls. The LLM-backed family lives in
`models/RAG/transformation/`: `BaseQueryTransformation` defines the contract
(`transform(message, history) -> QueryTransformationResult`),
`LLMQueryTransformation` owns the shared prompt/LLM/parse pipeline, and the
concrete techniques are `LLMQueryRewriter` (1 query), `LLMQueryExpander`
(up to `n_queries`) and `LLMQueryDecomposer` (model-decided sub-queries).
`llm_output_parser.py` parses the tolerant function-call output contract.

## Validation

Validation is centralized in `SessionValidationService`, so endpoints are thin
delegators. The backend follows a **strict validation contract**: every
`{component, params}` reference is recursively validated against its own
`SCHEMA`. Any failure → HTTP 400. The backend only fills schema placeholders
(the default prompt templates, the picked generation model's omitted params,
and the optional transformation stage's defaults); it never guesses component
identity.

### Unregistered component names

One rule covers every helper that looks up a referenced component by name
(`component_references.py`). The lookup helpers (`resolve_component_class`, and the
`component_is_subclass_of` predicate built on it) raise
`RAGComponentNotFoundError`. The validation helper (`resolve_subclass`) reports
an unknown name, or a class outside the required base, as
`RAGReferenceValidationError`, a `ValueError`, because the API maps `ValueError`
to a client-facing validation error. Code that intentionally tolerates an
unregistered name says so in a comment at the call site; none returns a silent
`False` or `None`.

### Generic Component Validation (`core/component_validation.py`)

Two functions that work for ANY parameter structure, not just RAG:

- `find_component_refs(data)`: Recursively walks dicts/lists finding all
  `{"component": "...", "params": {...}}` patterns. Returns list of
  `(json_path, component_name, params)` tuples.
- `validate_component_refs(data, registry)`: Validates that all found
  components exist in the registry. Returns list of error messages.

### RAG Session Creation Validation (POST)

Delegated to `SessionValidationService.prepare_RAG_params()` (the model/task
check happens first, in the endpoint):

1. Model and task are checked against the component registry.
2. Parameters are normalized via `normalize_payload()`.
3. Backend defaults fill `chunking_model`, `retriever_model` and `prompt` for
   the keys the caller omitted (an explicit `prompt_id` suppresses the default
   prompt). Explicitly sent values win.
4. If `prompt_id` is present, resolved to a `prompt` component ref **before**
   structural validation.
5. Model-key structure validation: with defaults applied, every model key must
   be a `{component, params}` mapping.
6. The optional `query_transformation` stage is checked by
   `QueryTransformationValidationService` (structure plus class checks).
7. Component refs checked against the registry (`validate_component_refs()`).
8. Generation-model and transformation defaults: omitted parameters are
   resolved from the picked classes' schemas (the transformation LLM gets the
   shared RAG 10000/300/0.1 override).
9. **Recursive schema validation**: every `{component, params}` ref (including
   nested sub-components like the `vectorizer` converter inside
   `BM25Retriever`) is validated against its own `SCHEMA`. If any fails →
   HTTP 400. On this pass the default generation and transformation prompts
   auto-inject `template` from a language-based `TEMPLATES` dict, so an absent
   or blank default template is never persisted. No other component auto-fills
   missing parameters.
10. `documents` is forced to `[]`; sending a non-empty list is an error.
11. Prompt template placeholders validated when an explicit template is
    provided.

### RAG Parameter Update Validation (PUT)

Delegated entirely to `SessionValidationService.validate_update_payload()`:

1. Normalize via `normalize_payload()`.
2. Resolve `prompt_id` → `prompt` (step 0, before validation: mirrors POST).
3. Validate structure of each sent component ref (`component` + `params` keys).
4. The optional `query_transformation` stage is checked by
   `QueryTransformationValidationService` (structure plus class checks).
5. `validate_component_refs()`: validate all components exist in registry.
6. Generation-model and transformation defaults, then **recursive schema
   validation** of every present component ref.
7. Reject `documents` if sent (managed by the session-document endpoints).
8. Returns validated dict. Then the endpoint merges with old params and
   calls `CleanupService.cleanup_orphaned_resources()`.

## RAGPipeline

### Simplified `__init__`

```python
class RAGPipeline(BaseGenerativeModel):
    def __init__(
        self,
        config: RAGPipelineConfig,
        pipeline_id: int,
        chunking_model_id: int,
        documents: Dict[int, SourceDocument],
        chunks: Dict[int, Dict[int, Chunk]],
        prompt_model: BasePrompt,
        chunking_model: BaseChunkingModel,
        retriever: BaseRetriever,
        llm_model: TextToTextGenerationTaskModel,
        query_transformation: Optional[BaseQueryTransformation] = None,
    ):
        self.session_id = config.session_id
        self.pipeline_id = pipeline_id
        self.chunking_model_id = chunking_model_id
        self.documents_ids = config.documents
        self.documents = documents
        self.prompt_model = prompt_model
        self.chunking_model = chunking_model
        self.chunks = chunks
        self.retriever = retriever
        self.llm_model = llm_model
        self.query_transformation = query_transformation
```

No DB access, no factory calls, no wiring; purely assigns attributes.

### Lazy LLMs and per-stage release

All three stage LLMs are `LazyLLM` proxies: the query-transformation model, the
retriever's evaluation model and the generation model. Their configuration is
resolved and validated during assembly (the component `SCHEMA` is checked with
the effective parameters, without loading any weights), but the real backend is
constructed on first use and released when its stage ends:

- **Transformation**: `_resolve_queries` loads the transformer's LLM if it
  needs it; `query_transformation.close()` runs once `transformation_ms` has
  been taken.
- **Retrieval**: the retriever's evaluation LLM loads on its first query;
  `retriever.close()` runs once `retrieval_ms` has been taken. Composite
  retrievers close every child, and agentic retrievers close their own
  evaluation LLM before delegating to the base.
- **Generation**: the generation LLM loads on `_generate_answer` and is closed
  once `generation_ms` (and `total_ms`) have been taken.

An outer `finally` releases all three again as a safety net, so an early failure
cannot leak a loaded model. Releases are idempotent and suppress cleanup
errors, so teardown never masks the stage failure. The proxies survive the call:
closing drops the real backend, and the next stage or turn reconstructs it.
These are the **top-level** stage LLMs, so the generation model, the retriever's
evaluation model and the transformer are never resident simultaneously; peak
memory is the largest top-level model, not the sum of all three. Stage timings
include the first-use model construction inside that stage and exclude that
stage's teardown; `total_ms` includes all teardowns.

The hooks live on `BaseRetriever` / `CompositeRetriever` /
`LLMJudgedComposite` (the base of the agentic retrievers and the agentic
reranker, which owns the close of its judge model) and `BaseQueryTransformation`
/ `LLMQueryTransformation`. Their defaults are no-ops; subclasses holding a model
extend them. A retriever's close closes every owned resource that exposes a
`close` hook: a failure is logged with its owner and resource class, the
remaining resources still close, and the first failure is raised afterwards.

### Generation Flow

`generate(input_data, progress_callback=None)`:

1. Extract the current message + history from the last entry in the input tuple.
2. Resolve the query list (`_resolve_queries`). When the transformation stage is
   disabled (`query_transformation is None`), the queries are the one-element
   `[input_message]` and the transformed-query list is `None`. When enabled, the
   transformer runs (rewriting → 1 query, expansion/decomposition → n queries);
   a `RAGTransformationError` is wrapped in `RAGPipelineRuntimeError`, and an
   empty result also raises `RAGPipelineRuntimeError`. The resolved list is
   always non-empty and is what retrieval runs over. The transformer is closed
   after its timing is taken.
3. Per-query retrieve through the single `multi_query_retrieval` path. Every
   retriever's `retrieve()` returns a `RetrievalResult` (`chunks` and `trace`), so
   this step collects one trace node per query (`{"query", "retriever"}`), appends a
   `{"stage": "rerank", "reranker"}` entry when the pool is reranked, and merges the
   per-query chunk lists round-robin by `merge_round_robin`, de-duplicating by
   `(document_id, document_position)`; a one-element list is effectively a
   no-op, preserving its content and order. The retriever is closed after its
   timing is taken.
4. `_build_chunk_references(chunks)` → format chunks into text + dict. The
   dict keys come from the shared `trace_utils.chunk_ref` helper, so the trace
   nodes' chunk references and the `Dict` row keys are byte-identical.
5. `prompt_model.format(input, chunks, queries)` → render prompt. The `{queries}`
   placeholder stays optional: it is `None` when no transformation ran, and
   otherwise the transformed queries joined with `"; "`.
6. `llm_model.generate(history + [{"role": "user", "content": prompt}])` → response.
   The generation LLM is closed after its timing is taken.
7. Return `RAGGenerationOutput(message, chunks, queries, trace, timings)`.

The optional `progress_callback` receives one small payload per stage:
`{"stage": "transforming"}` (only when the transformation stage is enabled),
`{"stage": "retrieving", "queries": [...]}` once the queries are resolved, and
`{"stage": "generating"}` just before the LLM call. The pipeline deliberately
does not catch reporter exceptions; the job layer's reporter is the one that
swallows failures (see [RAGJob](#ragjob)).

LLM-backed stages may add two optional, LLM-authored keys to any payload:
`message` (a short user-facing sentence) and `justification` (a short
rationale). `LLMQueryTransformation` emits a `transforming` update when the
model supplies them; the pipeline forwards the transformation narrative in the
initial `retrieving` payload; and the agentic retrievers emit additional
`retrieving` updates after each valid verdict. Those retriever updates omit
`queries` because a retriever only knows the single query it is working on.
When the model supplies no narrative, no extra keys or events are emitted, so
the stage-only payloads above remain unchanged.

## RAGJob

Uses `SetupService.build_pipeline()` instead of manual wiring:

```python
setup_service = SetupService(db, component_registry, config["RAG_PATH"])
model = setup_service.build_pipeline(pipeline_config)
```

Since the chunk-set signature makes indexing idempotent, this is a cache hit
for a session that was already indexed, and remains the fallback for one that
was not.

Before building the config the job filters the session's stored parameters down
to a whitelist, `_RAG_PARAM_KEYS = RAG_PARAM_KEYS | RAG_OPTIONAL_MODEL_KEYS`, so
only pipeline-shaped keys (including the optional `query_transformation` stage)
reach `RAGPipelineConfig`.

`run()` deliberately uses **two** database sessions so a connection is never
held open during LLM inference, which may take minutes:

1. **Session 1** loads the process/session, builds the pipeline, prepares the
   input and marks the process started.
2. **No session**: the generation call runs, receiving a best-effort progress
   reporter.
3. **Session 2** re-opens a session to persist the output rows and mark the
   process finished.

The progress reporter (`_make_progress_reporter`) opens a short-lived session
per progress event (pipeline stage or LLM narrative update), stores the payload
on `GenerativeProcess.progress` and commits, so a polling frontend sees the
current stage. A write is ignored unless the process is still `STARTED`, so a
late event cannot revive progress on a finished, errored or cancelled process.
Reporting is best-effort: any failure
is logged as a warning and swallowed, because a transient DB error must never
fail the chat turn (the pipeline itself does not catch reporter exceptions).
The process's `progress` is cleared on finish and on error. Cleanup runs on
every failure path too: setup, generation and output persistence all release
the pipeline models and clear the process progress before the job is marked
errored.

## RAGIndexJob

Indexing runs up front rather than as a side effect of the first message, so a
user who has just uploaded a document is not paying for it on their first
question.

```python
POST /api/v1/rag/sessions/{id}/index   → enqueues RAGIndexJob(session_id=...)
GET  /api/v1/rag/sessions/{id}/index-status
```

The endpoint is idempotent and coalescing: no documents, already indexed, and
already indexing all return the current state without enqueueing. Callers
therefore fire it after *any* change rather than deciding for themselves which
settings invalidate the index, since the chunk-set signature already owns that rule.

`GenerativeSession.index_job_id` points at the run. It is only a pointer: the
queue's `task_copy` table stays authoritative for whether that job is alive, so
a stale id resolves to nothing and is overwritten by the next request. The
queue's watchdog flips a dead job to `killed` within ~10s, so nothing gets
stuck.

Four write routes cancel a live run *before* mutating, because
`CleanupService` would otherwise delete the very rows the job is writing:
`PUT /generative-session/{id}/parameters`, `DELETE /generative-session/{id}`,
and the session's document attach/detach routes (`POST` / `DELETE`
`/api/v1/rag/sessions/{id}/documents`). Uploading a document into the Data
module does not cancel anything; the session is only touched by the attach
call that follows the parse.

## RAGPipelineConfig

Validated parameter dataclass. Used by `SetupService` and `RAGJob`. Parses the
raw kwargs dict once into typed fields and raises `RAGPipelineConfigError` on
missing required keys, malformed `{component, params}` refs, or unknown keys.
Reads parameter keys from `RAG_constants.py` (`RAG_INFRA_KEYS`,
`RAG_MODEL_KEYS`, `RAG_PARAM_KEYS`, `RAG_PARAM_QUERY_TRANSFORMATION`, and
`RAG_PARAM_KEYS_ALL` for the unknown-key guard).

`query_transformation` is an optional `ModelRef`: `from_kwargs()` parses it when
present, treats an absent key or a `None` value as "stage disabled", and rejects
any other non-dict value. The unknown-keys guard accepts exactly
`RAG_PARAM_KEYS_ALL` (the infra, model and optional-model keys); anything else
raises rather than being silently ignored.

## Retriever Architecture

### Class Hierarchy

```
BaseRetriever (ABC, DashAI Component)
  ├── ChunkScorer (ABC, scoring subtype: scores a pool of chunks)
  │     └── ChunkVectorScorer (ABC, also returns chunk vectors; MMR's child)
  │         (ChunkScorer and ChunkVectorScorer are defined in retrievers/capabilities.py)
  ├── UnitRetriever (ABC, leaf node)
  │     ├── SparseRetriever (ABC)
  │     │     ├── TFIDFRetriever           (ChunkVectorScorer)
  │     │     └── BM25Retriever            (ChunkVectorScorer)
  │     └── DenseEmbeddingRetriever        (ChunkVectorScorer, any TextEmbeddingConverter)
  └── CompositeRetriever (ABC, composite node)
        ├── SequentialRetriever            (ChunkScorer)
        ├── ParallelRetriever
        ├── MMRRerankerRetriever           (ChunkScorer; child is a ChunkVectorScorer)
        ├── CrossEncoderRetriever (ABC)    (ChunkVectorScorer; any child) ← re-ranker over a child
        │     └── SentenceTransformerCrossEncoderRetriever (17 checkpoints)
        └── LLMJudgedComposite (ABC)       ← a language model judges the chunks
              ├── AgenticRerankerRetriever (ChunkScorer)   ← LLM picks the chunks
              └── AgenticRetriever (ABC)                   ← pool + verdict loop
                    ├── AgenticSingleRetriever             (not a scorer; any child)
                    └── AgenticEnsembleRetriever           (not a scorer)
```

`ChunkScorer` is a `BaseRetriever` subtype: a scoring retriever derives from it
in addition to its family base, and the class hierarchy is the only way a
scorer is recognized. It declares the abstract `score_chunks` and
`retrieval_top_k`, and provides `rerank_chunks`. `ParallelRetriever` and
`AgenticEnsembleRetriever` are not scorers: they fuse children whose scores need
not cover the same chunks. `AgenticSingleRetriever` is not one either: its pool
is built across rounds from the model's verdicts, not from its child's ranking
alone. Schema fields that need a scorer declare it with
`component_field(parent="ChunkScorer")`. Each composite declares the class its
children must derive from (`CHILD_PARENT`, read through
`CompositeRetriever.child_parent`). The rule is enforced once, in
`CompositeRetriever.check_child_class`, which the constructor, `add()` and
`validate_children` all call, so every construction path is checked. The
config-level check (`RetrieverFactory.validate_composite`, through
`validate_children`) runs before any child is built, and the constructor check
guards the built instances. `BaseRetriever.validate_tree` walks a whole
reference tree with the same rule. A concrete composite without `CHILD_PARENT`
fails at class definition.

The child rules per composite, as declared in each class body:

- `SequentialRetriever`: the first child may be any `BaseRetriever`; every later
  child must be a `ChunkScorer` (`child_parent(index)` picks the rule by position).
- `MMRRerankerRetriever`: every child must be a `ChunkVectorScorer`.
- `AgenticRerankerRetriever`: every child must be a `ChunkScorer`.
- `ParallelRetriever`, `CrossEncoderRetriever` and its subclasses,
  `AgenticSingleRetriever` and `AgenticEnsembleRetriever`: any `BaseRetriever`.

Each concrete retriever declares `HONORS_TOP_K` in its own class body (the full table is
in [10-retrievers.md](10-retrievers.md) §2.4): `True`
when its `retrieve` applies a `top_k` override, `False` when it does not (a
`False` retriever raises `RAGRetrieverError` on an override). A class that
defines `retrieve` without declaring it fails at class definition.
`CompositeRetriever.retrieve_child` refuses a size its child cannot apply. The
agentic loops use `BaseRetriever.effective_size`, which gives the size a child applies,
and record it in their trace as `applied_top_k`.

Third-party retrievers (plugins) follow the same contract: they must declare
`HONORS_TOP_K` in their own body, and a composite must declare `CHILD_PARENT` (or override `child_parent`) in
the same body.
Otherwise the class definition raises `TypeError` as soon as the plugin module
is imported.

Nested component references (`llm_model`, `prompt`, a transformer's `reranker`)
are declared once, in the schema: a field built with `component_field(parent="<Family>")`
names the family its components must derive from. The family selects a strategy
in `DashAI/back/models/RAG/nested_components.py` that validates and defaults the
reference. The retriever factory builds it through `build_component_fields`
(`DashAI/back/core/schema_fields/utils.py`). A prompt's template rules live on the
prompt class. Third-party retrievers declare each nested component as a schema field
with its family as the parent. A field whose family
has no registered strategy fails when the retriever is validated or built; it is
not skipped.

Files are organized in subdirectories (`dense/`, `sparse/`, `composite/`,
`cross_encoder/`) within the `retrievers/` package. Utilities include
`retrievers/enums.py` for the `MergeStrategy` enum (ROUND_ROBIN, INTERLEAVE for
parallel retriever merging) and `retrievers/persistence.py` for
`SparsePersistence` / `DensePersistence` dataclasses.

- **Unit retrievers** are leaf nodes — they perform actual retrieval against
  their index. Every unit retriever, built-in or from a plugin, implements
  `init_model`, which the setup service calls during setup; the base class raises
  `NotImplementedError` for it. `save` and `load` belong to the families that persist
  through them: the sparse retrievers implement both, the base class raises
  `NotImplementedError` for both, and the dense retriever persists through
  `DensePersistence` and `save_rows` instead.
- **Composite retrievers** wrap one or more child retrievers and combine their
  results via a strategy (sequential cascade, parallel merge, MMR re-ranking).
- **Cross-encoder retrievers** are re-rankers: a first-stage child retriever
  (ranker) retrieves candidates using its own `top_k`, and the cross-encoder
  (reranker) scores each (query, chunk) pair and returns the top `k` re-ranked
  results. The child's `top_k` controls the candidate set size (no separate
  `retrieval_factor` parameter).

**Construction is double dispatch.** `RetrieverFactory.create` and
`RetrieverSetupService.setup` hand the class to its own `build_with` /
`setup_with`; the family (unit or composite) picks the factory or service path,
so no caller inspects the class hierarchy. Each family declares
`PERSISTENCE_TYPE`: `DensePersistence` or `SparsePersistence` for units, and
`CompositePersistence` for composites. A composite persists nothing yet and
receives `None`; any persistence of another type is rejected when it is injected.

Every retriever's `retrieve(query, top_k=None)` returns a `RetrievalResult`
(a frozen dataclass with `chunks: List[Chunk]` and `trace: TraceNode`); there is
no optional/parallel API and callers read `.chunks` and `.trace`. The trace is a
JSON-serializable node `{"name": <class name>, "chunks": [<refs in retrieval
order>], "children": [<child nodes>], ...}`, typed as `TraceNode` in
`retrieval_result.py` and built by `BaseRetriever.build_trace_node(chunks,
extension=None)`, which renders the class's own description and representation
and its schema summary. Composites finish through `CompositeRetriever._result`,
which finalizes the chunks once and builds the node. Chunk refs use
`trace_utils.chunk_ref` — the single source of the `"<document_id>_<position>"`
format that also keys the pipeline's `Dict` row. `children` is always a list
(even for single-child composites) and is omitted for unit retrievers. Techniques
add their keys through `TraceExtension` (a `TypedDict` with `total=False`):
`children`, `applied_top_k` (agentic reranker), `rounds` (agentic loops),
`scores` (cross-encoder), `selection` (agentic reranker) and `pool` (pool
reranker).
Schema summaries and representations are resolved only from the factory's raw
construction snapshot, stored by `set_trace_params`. A retriever built without
the factory (a direct constructor or a plugin) has no snapshot: its
representation is `None` and its summary omits every parameter. A summary label
whose value is unresolved or `None` is omitted, never filled with a default.
Before `inject_infra`, a retriever's chunk store is `None`; reading the corpus
(`collect_corpus`) or retrieving raises `RAGRetrieverError`. Concrete retrievers
must declare `DESCRIPTION`, which `__init_subclass__` enforces.
Composites capture their children's nodes while keeping their merge/rerank
mathematics unchanged. The agentic retrievers add a `rounds` list. A
post-round verdict entry carries the canonical `call_retrievers`,
`request_specific_chunks`, `discard_specific_chunks` and `dropped_operations`
keys. The ensemble's first (planning-only) entry instead carries the consulted
`calls` plus `planning_dropped_operations`; its `call_retrievers` map is empty
unless a post-round verdict also exists in that round. `dropped_operations`
lists the parser/evaluator drops followed by the pool's drops from applying the
verdict, so a reviewer can see which invalid operations were discarded without
aborting the round. Both drop lists are capped at 50 entries; excess drops
collapse into a final `Dropped N more invalid operation(s).` summary. Entries
may also carry the verdict's
`message`/`justification`. The ensemble's planning verdict uses
`planning_message`, `planning_justification` and `planning_dropped_operations`
so a later post-round verdict cannot overwrite them.
The first ensemble round also records the planning map as
`planning_call_retrievers`; each `calls` entry includes its 1-based child
`index`, so two children of the same class remain distinguishable.

Agentic retrievers ask the model for *additional* chunks, so their per-call
trace entries distinguish three counts: `requested_top_k` is the actual
cumulative size delegated to the child (identities it already contributed plus
the new request), `returned` is the raw child response length and `added` is how
much the pool actually grew. Depth rounds record them at the round level;
ensemble rounds record them per consulted child, and an ensemble child is never
asked for more new chunks than the round can still use. A child that honours the
requested size returns a prefix of its ranking, so the new suffix of that prefix
is what enters the pool. A child that ignores the requested size or reorders its
results contributes the highest-ranked **unseen** identities of the response it
did return, in response order (never the tail), so ranking fidelity is
preserved as far as the response allows and the child is never starved. A
response that repeats only already-contributed identities adds nothing (`added`
is `0`); the retriever does not retry on its own, never invents chunks, and
still stops at its bounded `max_iters`. Child identity histories are per
retriever and cumulative; chunk identity itself is the single
`(document_id, document_position)` helper shared by the pool, the retrievers and
the evaluator. The pool still caps `materialize()` at `max_chunks`.

### Dense Retriever Two-Layer Design

The dense retriever separates concerns into two layers:

1. **Embedding layer** (`TextEmbeddingConverter` subclasses, in
   `converters/hugging_face/text_embedding/`): Handle model loading,
   tokenization, pooling, and vector generation. They are converters
   (Advanced Preprocessing, not document converters) registered in the component
   registry through `TEXT_EMBEDDING_CONVERTERS`, one subclass per Hugging Face
   checkpoint. Registered today:
   `AllMiniLML6V2Embedding`, `AllMpnetBaseV2Embedding`,
   `MultiQAMiniLML6CosV1Embedding`, `MultiQAMpnetBaseCosV1Embedding`,
   `ParaphraseMultilingualMiniLML12V2Embedding`,
   `ParaphraseMultilingualMpnetBaseV2Embedding`, `LaBSEEmbedding`,
   `MultilingualE5SmallEmbedding`, `MultilingualE5BaseEmbedding`,
   `MultilingualE5LargeEmbedding`, `Qwen3Embedding06B`,
   `HarrierOSS270MEmbedding`, `HarrierOSS06BEmbedding`,
   `InstructorLargeEmbedding`, `DistilBERTEmbedding`, `RoBERTaEmbedding` and
   `E5MistralGGUFEmbedding`. `TextEmbeddingConverter` is the shared base
   class; `SentenceTransformerTextEmbedding`, `TransformerTextEmbedding`,
   `E5TextEmbedding` and `InstructorTextEmbedding` sit between it and most
   checkpoint subclasses (`E5MistralGGUFEmbedding` extends it directly), and
   the first three supply the query/passage prompts where a checkpoint needs
   them.
2. **Retriever layer** (`DenseEmbeddingRetriever`, a `UnitRetriever` in
   `dense/dense_embedding_retriever.py`): Accepts any
   `TextEmbeddingConverter` through the `embedding_model` schema parameter
   (`component_field(parent="TextEmbeddingConverter")`), so the embedding model
   is selected at configuration time. It encodes chunks with the `passage` role
   and queries with the `query` role. There is no separate dense base class:
   `DenseEmbeddingRetriever` derives from `UnitRetriever` and `ChunkScorer` directly.

### Retriever Persistence

All retriever SQL is isolated in `RetrieverDBService`. It owns every query,
INSERT, and DB-model construction related to retrievers.

The `rag_retriever` table acts as a **bridge**: every retriever (unit,
composite, dense, sparse) gets one canonical identity record here. Sub-tables
(`rag_sparse_retriever`, `rag_dense_retriever`) hold type-specific details.
Composite child links are stored in `rag_retriever_child`.

## Chunk Set Caching

`ChunkingService.build_chunk_set_signature` computes a deterministic SHA-256
hash of:

- The owning `session_id`
- Sorted document IDs
- Sorted chunking configuration (e.g., chunking model component + params)

The signature is UNIQUE, so a session that asks again with the same documents
and the same chunking configuration reuses its chunk set (re-chunking is
avoided), while two sessions over the same Data documents still get separate
chunk sets because the owner is part of the hash. The chunks themselves are not
database rows: each document's chunks are stored as
`<RAG_PATH>/chunk_sets/<chunk_set_id>/<document_id>/text.arrow` plus a
`document.json` sidecar, and `rag_chunk_set_document` records the membership and
chunk count.

`ChunkingService` is the only writer of those rows and files. It resolves the
chunking model row by `(class_name, parameters)`, so sessions configured the
same way share it, and it commits the chunk-set row before the membership rows:
a failure between the two leaves an orphan set, which the next run reuses.

**Note:** `get_or_create_chunk_set()` uses SELECT-then-INSERT without a lock.
A concurrent race cannot persist duplicate signatures; the losing request
surfaces a database error instead.

### Artifact identity (fitted state)

The chunk-set signature identifies *rows* (it includes `session_id`, so two
sessions never share a chunk set). Fitted artifacts use a different, content-only
identity so they *are* shared. Each folder name is an `identity_token`
(`models/RAG/utils.py`): the first 16 hex characters of the SHA-256 of the
key-sorted payload listed below.

- `services/RAG/utils.build_corpus_content_hash` hashes the corpus content:
  documents sorted by id, chunks sorted by position, each contributing its
  `document_id`, `document_position` and text hash. Chunk database ids are
  excluded on purpose; they are per-session rowids.
- **Sparse state** (`sparse_retrievers/sparse_retriever_id-<hash>`) hashes the
  retriever class, the corpus hash, the chunking configuration and the parameters
  that shape the fitted matrix (vectorizer settings, `k1`/`b`/`delta`, the TF-IDF
  settings). `top_k`, `similarity_function` and the retrieve-then-expand options
  are query-time only and therefore excluded. Different chunking always yields a
  different folder, even if it happens to produce identical chunks.
- **Embedding matrices** (`embeddings/doc_id-<id>__content-<hash>__embedding_model_id-<id>`)
  hash one document's chunks, the chunking configuration and the embedding model.
  The second session finds `embeddings.npy` already there and
  `compute_missing_embeddings` skips it.

- **Vector indexes** (`vector_indexes/vector_index-<hash>`) are saved by the
  vector databases that persist their index (the FAISS ones). Unlike the two
  above they are not shared: the folder hashes the chunk set id, the corpus,
  the chunking configuration, the embedding model and the vector database's
  persistence signature (index type, metric and index-shaping parameters;
  `ef_search` and `nprobe` are query-time only). The index addresses vectors by
  chunk ordinal, which is session-local, so the folder also stores a `keys.npy`
  with the `(document id, position)` of every row; a load that finds other keys
  fails instead of answering with the wrong text. The folder is recorded in
  `rag_dense_retriever.vector_index_folder` and removed with that row.

The two shared paths above contain neither a `chunk_set_id` nor a `session_id`. Each session still owns
its own `rag_sparse_retriever` / `rag_embedding_matrix` row pointing at the shared
folder, and cleanup only deletes a folder when no other row references it. A
sparse retriever loading another session's state rebinds the persisted row→chunk
map to its own `Chunk` objects, so retrieval returns the current session's chunk
ids; a map whose positions or text hashes differ is rejected and refitted.

## Document Loaders

Documents are uploaded and parsed by the **Data module**, not by RAG. Parsing
is a `DocumentDataLoader` component (`dataloaders/classes/`) selected at
upload time. The six registered loaders are `PlainTextDocumentDataLoader`
(txt, md, rst, tex, csv), `PypdfDocumentDataLoader`,
`PdfPlumberDocumentDataLoader` and `PdfMinerDocumentDataLoader` (pdf),
`PythonDocxDocumentDataLoader` (docx) and `UnstructuredDocumentDataLoader`
(docx, pptx, xlsx, html, htm, md, eml, msg). A loader turns one file into a
`DashAIDocument`, an ordered list of `Text` / `DashAIImage` items with pages,
and RAG keeps only the `Text` items. `DocumentBatchService`
(`services/documents/document_batch_service.py`) validates and stores a whole
folder's placeholders in one transaction, and `folder_lock.py` serializes the
writes that file a document into an existing folder with SQLite's write lock,
because foreign keys (and therefore `ondelete="SET NULL"`) are not enforced. See
[`06-document-processing.md`](./06-document-processing.md) for the loader
parameters, storage layout, upload flow, and the document endpoints.

## Parameters Hash

`RAGPrompt` and `RAGGenerationModel` use a deterministic SHA-256
`parameters_hash` column for deduplication instead of fragile
`(class_name, parameters)` JSON comparisons on SQLite. The hash is computed
via `build_parameters_hash()` in `services/RAG/utils.py`
(`json.dumps(params, sort_keys=True)` → SHA-256).

The old `UniqueConstraint("class_name", "parameters")` has been removed from
both tables. Only prompt and generation model tables use this pattern;
chunking, embedding, and retriever tables still use class_name + parameters
JSON comparison (pending migration).

## Job Layer (`RAG_job.py`, `generative_job.py`)

A chat turn is dispatched by **workflow**, not by task:

- **`GenerativeJob`** (`job/generative_job.py`) is the generic entry point. It
  opens a short-lived session, reads `session.workflow_name`, asks
  `services/workflows/__init__.py::job_name_for()` for the job class registered for that
  workflow and instantiates it with the same kwargs. A workflow without a job
  raises a configuration error before any model is loaded. The session is
  closed before the turn is handed over, because the workflow job opens its own
  sessions.
- **`RAGJob`** (`DashAI/back/job/RAG_job.py`) is the job registered for
  `RAGWorkflow`. It builds the `RAGPipeline` with all dependencies and runs
  generate/save/output in a background Huey task. It is a standalone `BaseJob`
  subclass (not a subclass of `GenerativeJob`), though it duplicates some
  status-update methods; see
  [known limitations](./05-known-limitations.md#code-duplication) for the
  rationale, and [16-jobs-and-model-lifecycle.md](./16-jobs-and-model-lifecycle.md)
  for the full lifecycle.
- **`InferenceWorkflow`** keeps the generic generative path; there is no
  `RAGTask` class any more. The name survives only in
  `generative_package/load.py` as `LEGACY_RAG_TASK`, so sessions exported
  before the workflow refactor can still be imported.

## Workflow Layer (`RAGWorkflow`)

`RAGWorkflow` (`workflows/RAG_workflow.py`) extends
`BaseGenerativeWorkflow` and is the class that makes a session "a RAG session":
it declares the components a RAG session may use (`COMPATIBLE_COMPONENTS`:
`TextToTextGenerationTask`, the three chunkers, all retrievers, the generation
prompts and the three query transformers) and implements `process_output()`,
which turns a `RAGGenerationOutput` into five typed `ProcessData` rows in
pipeline order:

- `Queries`: JSON list of the queries retrieval ran over. Always emitted;
  without the transformation stage it is the one-element `[input message]`.
- `Dict`: JSON map of the retrieved chunks, keyed by
  `"<document_id>_<position>"`.
- `Trace`: JSON list of per-query retriever nodes plus an optional trailing
  rerank entry.
- `Timings`: JSON object with exactly `transformation_ms`, `retrieval_ms`,
  `generation_ms` and `total_ms`; `transformation_ms` is `0.0` when the stage is
  disabled.
- `str`: the answer message.

The component-type constants live in `models/RAG/RAG_constants.py`
(`RAG_OUTPUT_QUERIES_TYPE`, `RAG_OUTPUT_CHUNKS_TYPE`, `RAG_OUTPUT_TRACE_TYPE`,
`RAG_OUTPUT_TIMINGS_TYPE`, `RAG_OUTPUT_MESSAGE_TYPE`), so the pipeline, the
workflow and the frontend share one spelling. History folding is a property of
the task (`BaseGenerativeTask`), not of the workflow.

## Typed Return Values

The pipeline uses typed dataclasses instead of raw dicts or lists:

| Dataclass             | Purpose                                          |
| --------------------- | ------------------------------------------------ |
| `RAGPipelineConfig`   | Validated pipeline parameters                    |
| `ModelRef`            | Parsed `{component, params}` reference           |
| `ChunkReference`      | A single retrieved chunk with document info      |
| `RAGGenerationOutput` | Typed pipeline output (message + chunks + queries + trace + timings; `queries` feeds the `Queries` output row, `trace` feeds the `Trace` row and `timings` feeds the `Timings` row) |
| `PipelineStageTimings` | Per-stage wall-clock milliseconds (`transformation_ms`, `retrieval_ms`, `generation_ms`, `total_ms`); `to_dict()` serializes them for the `Timings` output row |
| `QueryTransformationResult` | Typed transformer output; `queries` is the list retrieval runs over (one element for rewriting) |
| `*FactoryResult`      | Each factory returns a typed result              |
| `SparsePersistence`   | On-disk reference for sparse retrievers          |
| `DensePersistence`    | Embedding matrix references for dense retrievers |
