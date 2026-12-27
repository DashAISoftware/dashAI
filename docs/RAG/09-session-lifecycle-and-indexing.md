# Session Lifecycle and Indexing

This page is the reference for the part of the RAG backend that most developers
touch first: **what a session is**, how one is created, how its configuration is
validated and resolved, how documents are attached, and how the index is built
and reported.

It documents the code as it is, including the reasoning behind each decision and
the sharp edges a new developer will hit. Unless stated otherwise, paths are
relative to the repo root and services live in `DashAI/back/services/RAG/`.

Two rules frame everything on this page:

- **Configuration is content-addressed.** "Is this the same configuration?" is
  answered by hashes (a chunk-set SHA-256 signature, a retriever's persistence
  signature, a prompt `parameters_hash`), never by comparing raw dicts.
- **The links and the queue are the authorities.** `parameters["documents"]` is
  derived from `rag_session_document`, and `GenerativeSession.index_job_id` is
  only a pointer; the job queue decides whether an index run is alive.

---

## 1. What a RAG session is

### 1.1 The `generative_session` row

A session is one row in `generative_session`
(`DashAI/back/dependencies/database/models.py`). Sessions are a generic
generative concept; the RAG module only fills the row a specific way.

| Column            | Type / default                          | Meaning for a RAG session |
| ----------------- | --------------------------------------- | ------------------------- |
| `id`              | PK                                      | Session id used by every route and every RAG row. |
| `created`         | `DateTime`, default `datetime.now`      | Creation timestamp. |
| `last_modified`   | `DateTime`, default/onupdate `now`      | Bumped on every parameter save. |
| `task_name`       | `String`, NOT NULL                      | The generative task the workflow runs: `TextToTextGenerationTask`, the only `GenerativeTask` listed in `RAGWorkflow.COMPATIBLE_COMPONENTS`. |
| `model_name`      | `String`                                | The **generation LLM component** (`parameters.generation_model.component`, e.g. `Qwen3_8B`). The create/PUT endpoints derive it via `RAGWorkflowSessionService.model_name_from()`. |
| `parameters`      | `JSON`                                  | The prompt-free RAG configuration (see 1.3). |
| `workflow_name`   | `String`, NOT NULL, server default `"InferenceWorkflow"` | `RAGWorkflow`. This single column decides that the RAG session service is used (`session_service_for()`) and that `RAGJob` runs turns (`job_name_for()`). |
| `name`            | `String`, UNIQUE, NOT NULL              | User-facing name; the UNIQUE index is the only duplicate guard (a clash is a 409 at create). |
| `description`     | `String`, nullable                      | Free text. |
| `index_job_id`    | `String`, nullable                      | Pointer to the most recently started `RAGIndexJob` (1.4). |
| `needs_reindex`   | `Boolean`, NOT NULL, default `False`, server default `"0"` | Set by the startup backfills, cleared once an index is built (8.4). |

`workflow_name` is the discriminator that makes a session "a RAG session".
Everything else is derived:

```python
# DashAI/back/services/workflows/__init__.py
_SERVICES: Dict[str, Type[WorkflowSessionService]] = {
    RAG_WORKFLOW_NAME: RAGWorkflowSessionService,   # RAG_WORKFLOW_NAME == "RAGWorkflow"
}
```

`session_service_for("RAGWorkflow", db, registry, job_queue)` therefore returns
`RAGWorkflowSessionService`, whose `JOB = "RAGJob"` is what `job_name_for()`
reports to the chat endpoint. A session with any other workflow never touches
the RAG tables.

### 1.2 The tables around it

| Table | Key columns | Role |
| ----- | ----------- | ---- |
| `rag_pipeline` | `id`, `session_id` FK → `generative_session.id` (`CASCADE`), `name`, `description`, `parameters` (JSON), `chunking_model_id` FK (`CASCADE`), `prompt_id` FK (`SET NULL`), `generation_model_id` FK (`CASCADE`) | One row per session in practice. Created as a **placeholder** by `SetupService._ensure_db_record()` with `name=""`, `description=None`, `parameters=None` and the three FKs `NULL`; the FKs are patched by `_update_db_record()` during a full pipeline build. There is no UNIQUE on `session_id`; lookups use `filter_by(session_id=…).first()`. `prompt_id` is only a last-build snapshot, never the source of truth for prompts. |
| `rag_session_prompt` | PK `(session_id, slot_path)`, `prompt_id` FK → `rag_prompt.id` (`RESTRICT`), `language` | The session's **prompt slots**. `slot_path` is `generation` for the top-level prompt, or a component path such as `query_transformation.prompt` or `retriever_model.children[0].prompt`. `language` records the selected default template language. |
| `parameter_history` (`GenerativeSessionParameterHistory`) | `id`, `session_id` FK (`CASCADE`), `parameters` (JSON, NOT NULL), `prompt_bindings` (JSON, nullable), `model_name` (nullable), `modified_at` | Append-only snapshots: one row on create, one per real update, one per document-list change. `prompt_bindings` is the per-slot prompt snapshot, so a history entry renders with the prompts it actually used. |
| `rag_session_document` | `id`, `session_id` FK (`CASCADE`), `data_document_id` FK → `data_document.id` (`RESTRICT`), `created`, UNIQUE `(session_id, data_document_id)` | The session ↔ Data-document links. The documents themselves belong to the Data module (see [06-document-processing.md](./06-document-processing.md)). |
| `rag_chunk_set` | `id`, `signature` (String, UNIQUE), `parameters` (JSON), `session_id` FK (`CASCADE`, nullable) | The identity of the chunks a session built over one document set and one chunking configuration. `rag_chunk_set_document` holds membership with `path` and `n_chunks` per document, UNIQUE `(chunk_set_id, document_id)`. |

Two more tables matter but are not owned by the session: `rag_chunking_model` is
shared **by configuration** (`class_name` + `parameters`), and `rag_retriever`
(plus its dense/sparse sub-tables) holds the fitted retriever rows scoped to the
session's chunk set.

### 1.3 `parameters` is prompt-free

A session's `parameters` JSON holds only pipeline keys:

```json
{
  "chunking_model":   {"component": "CharacterChunkModel", "params": {"chunk_size": 500, "chunk_overlap": 50}},
  "retriever_model":  {"component": "BM25Retriever", "params": {"...": "..."}},
  "generation_model": {"component": "Qwen3_8B", "params": {"...": "..."}},
  "documents": [3, 7],
  "query_transformation": {"component": "LLMQueryRewriter", "params": {"...": "..."}}
}
```

`query_transformation` is absent (or an explicit `null`) when the stage is
disabled. `prompt` is **not** part of the stored dict: prompts live in
`rag_session_prompt` and are injected on read
(`PromptService.materialize_session_parameters`) and split off on write
(`PromptService.split_prompts`). Legacy rows that still embed a `prompt` ref are
read correctly (the ref is split in memory and injected as an override), but
new writes never produce one.

Why this split: prompts are content-addressed rows shared by many sessions, and
editing one must not look like a change to the retrieval configuration. Keeping
them out of `parameters` makes "prompt-only edit" structurally identifiable,
which is what lets the index survive it (5.4).

`parameters["documents"]` is a derived list. The links are the authority;
`SessionDocumentService.sync_session_documents()` rebuilds the list from them
(6.3).

### 1.4 `index_job_id` is a pointer, not a status

`generative_session.index_job_id` stores the id of the last `RAGIndexJob`
enqueued for the session. It is written by the endpoint, cleared by
`index_job_service.cancel_live_index_job()`, and never trusted as truth:

```python
# Condensed from DashAI/back/services/RAG/index_job_service.py
_LIVE_STATUSES = ("not_started", "started")

# get_index_job()
if job_queue is None or not session.index_job_id:
    return None
try:
    return job_queue.status(session.index_job_id)
except JobQueueError:
    # Dismissed from task_copy: the job is gone, and so is any record of it.
    return None
```

The queue's `task_copy` table is authoritative. A stale pointer simply resolves
to nothing, and the queue's watchdog flips a dead job to `killed` within
seconds, so nothing gets stuck reporting `indexing` forever.

---

## 2. Session creation, end to end

### 2.1 Route and payload

`POST /api/v1/generative-session/` (201). The RAG creation panel sends a name, a
description, a generation model and optionally a `prompt_id`; nothing else is
required.

```json
{
  "name": "Thesis questions",
  "description": null,
  "workflow_name": "RAGWorkflow",
  "task_name": "TextToTextGenerationTask",
  "model_name": null,
  "parameters": {
    "generation_model": {"component": "Qwen3_8B", "params": {"...": "..."}}
  },
  "prompts": null
}
```

`task_name` may be omitted when the workflow runs exactly one task; the endpoint
fills it from `_workflow_tasks(workflow_name, registry)`. `model_name` may be
omitted: when the workflow service can derive it from `parameters`
(`model_name_from()`), the derived value wins, and an explicitly sent
`model_name` that disagrees is a 400:

```
Model {params.model_name} is not the model the session parameters name,
{model_name}.
```

### 2.2 The sequence

`DashAI/back/api/api_v1/endpoints/generative_session.py::upload_generative_session`:

1. Resolve the workflow class (`InferenceWorkflow` when `workflow_name` is
   absent) and the task name; unknown workflow/task, or a task the workflow does
   not run, is a 400.
2. `service = session_service_for(workflow_name, db, component_registry, job_queue)`
   → `RAGWorkflowSessionService`.
3. `service.prepare_parameters(params.parameters, accept_language, params.prompts)`
   → `apply_prompt_map()` (when a `prompts` slot map is sent) →
   `SessionValidationService.prepare_RAG_params()`. `WorkflowSessionError`
   becomes a 400 with the validator's message.
4. Model checks: registered (400), `REQUIRES_DOWNLOAD` satisfied, reconciled
   with `registry.refresh_download_status()` so a worker-side download is seen
   without a restart (409 `Model {name} must be downloaded before use.`),
   `issubclass(model_class, BaseGenerativeModel)` (400),
   `_check_model_fits_task()` (400).
5. `missing_downloads(parameters, registry)` walks the finished configuration
   for nested components that still need a download → 409
   `These components must be downloaded before use: {names}.`
6. `service.check_parameters(model_class, parameters)`: for RAG this is a
   deliberate **no-op**: `prepare_RAG_params` already validated every component
   against its own schema, and the LLM's own schema only covers
   `generation_model`.
7. `stored_parameters = service.stored_parameters(parameters)`: prompts are
   split out, so the row stores the prompt-free dict (§1.3).
8. Insert `GenerativeSession(model_name, task_name, workflow_name,
   parameters=stored_parameters, name, description, created, last_modified)` and
   `db.flush()`. An `IntegrityError` (the UNIQUE `name`) rolls back and returns
   409 `Generative session with name '{name}' already exists.`
9. `service.bind_new_session(session, parameters, params.prompts)` →
   `PromptService.sync_session_bindings()`, which creates or reuses each prompt
   row and writes the `rag_session_prompt` bindings for the new session id.
10. `service.client_parameters(session, stored_parameters)` injects the bound
    prompts **before** the commit, so an unrenderable prompt fails the request
    instead of the next read.
11. Insert the first `GenerativeSessionParameterHistory(session_id,
    parameters=stored_parameters, prompt_bindings=prompt_snapshot,
    model_name, modified_at)`.
12. One `db.commit()`; the session, its bindings and its first history row are
    now durable together. Refresh and serialize, adding `display_name`
    localized from the workflow.

Failure mapping: `HTTPException` passes through; `WorkflowConflictError` → 409;
`WorkflowStorageError` → 500 `Internal database error`; `(ValueError, LookupError)`
→ 400; `SQLAlchemyError` → 500. Every path rolls back.

### 2.3 What `RAGWorkflowSessionService` adds

`DashAI/back/services/workflows/RAG_workflow_session_service.py` is the workflow
half of the session lifecycle. The base class
(`services/workflows/base.py`) is a pass-through; the RAG subclass overrides:

| Hook | RAG behaviour |
| ---- | ------------- |
| `model_name_from(parameters)` | Returns `parameters.generation_model.component` (a non-empty string) or `None`. |
| `prepare_parameters(...)` | Folds the `prompts` map into the parameters, then `prepare_RAG_params()`. |
| `stored_parameters(parameters)` | `PromptService.split_prompts()` drops prompt slots. |
| `bind_new_session(...)` | `PromptService.sync_session_bindings()`; returns the bindings snapshot. |
| `client_parameters(...)` | `PromptService.inject_prompt_slots()` materializes the bound prompts. |
| `read_parameters(session)` | Materializes prompts from storage (or from legacy parameters) and returns `(parameters, bindings)`. |
| `validate_update(...)` | Folds the `prompts` map into a candidate config, keeps only the touched top-level keys, then `validate_update_payload()` (§5). |
| `is_unchanged(...)` | `configs_equal()` on prompt-free parameters plus a prompt preview/snapshot comparison (5.3). |
| `apply_update(...)` | Cancels the live index, runs `CleanupService.cleanup_orphaned_resources(..., commit=False)`, re-syncs bindings. No commit. |
| `check_ready(session)` | Refuses a turn with no documents: `Add at least one document to this session before sending a message.` |
| `check_parameters(...)` | No-op (documented: validation already happened component by component). |
| `delete(session)` | `SessionDocumentService.delete_session(session.id, commit=False)` (§10). |

---

## 3. Defaults, and where they come from

### 3.1 `build_default_parameters()`

`DashAI/back/services/RAG/session_defaults_service.py` is the single source of
the defaults. `schema_field` never sets a pydantic default: every field is
required and `placeholder` is only a UI hint, so the backend resolves a
complete configuration server-side:

```python
def build_default_parameters(registry, accept_language=None):
    prompt_params = resolve_component_defaults(DEFAULT_PROMPT, registry)
    prompt_params["language"] = _resolve_prompt_language(accept_language)
    return {
        RAG_PARAM_CHUNKING_MODEL:  get_default_chunking(registry),
        RAG_PARAM_RETRIEVER_MODEL: get_default_retriever(registry),
        RAG_PARAM_PROMPT: {"component": DEFAULT_PROMPT, "params": prompt_params},
    }
```

`generation_model` is absent on purpose ("no sensible default, so it stays
required"), and so is `documents` ("a session starts empty and gains documents
as they are uploaded into it").

### 3.2 The exact defaults

| Key | Default | Source |
| --- | ------- | ------ |
| `chunking_model` | `CharacterChunkModel` with `chunk_size = 500`, `chunk_overlap = 50` (the `paragraph` preset; those values are also the schema placeholders). Preset keys: `small` 250/25, `paragraph` 500/50, `page` 2000/200, `large` 4000/400. | `chunking_presets.get_default_chunking()`, `DEFAULT_PRESET_KEY = "paragraph"` |
| `retriever_model` | `BM25Retriever` (the `keyword` preset): `vectorizer` = `BagOfWordsConverter` (`max_features=None`, `lowercase=True`, `analyzer="word"`, `ngrams 1..1`, `min_df=0.0`, `max_df=1.0`, …), `k1=1.5`, `b=0.75`, `delta=0.0`, `similarity_function` = `CosineSimilarity`, `top_k=10`, plus the retrieve-then-expand schema defaults `enable_retrieve_then_expand=False`, `expand_window=3`. | `retriever_presets.get_default_retriever()`, `DEFAULT_PRESET_KEY = KEYWORD_PRESET_KEY`, `DEFAULT_TOP_K = 10` |
| `prompt` | `DefaultRAGGenerationPrompt` with its schema placeholders plus `language`: `en`, `es` or `pt`, first match from `Accept-Language`, else `en`. | `session_defaults_service.build_default_parameters()` |
| `generation_model` | **No default.** When the caller picks one, its schema placeholders are resolved for that model and the caller's values win. There are no RAG-specific overrides for `context_window` or `max_tokens`. | `_apply_generation_model_defaults()` (`session_validation_service.py`) |
| `documents` | `[]`, always. | `prepare_RAG_params()` |
| `query_transformation` | Absent → stage disabled. | n/a |

Retrieval defaults to **keyword** on purpose: it is the only paradigm that needs
no model download, so it is "the one default that can never make session
creation fail with a 'must be downloaded first' conflict"
(`retriever_presets.py`). The semantic preset would embed with
`paraphrase-multilingual-MiniLM-L12-v2`; the hybrid preset is a
`ParallelRetriever` with a keyword child at `max(1, ceil(top_k/2))` and a
semantic child at `max(1, floor(top_k/2))`.

The help-stage LLMs (query transformation, agentic retrievers) default to the
registered Qwen3 8B function-calling model (`default_function_calling_llm()` in
`RAG_defaults.py`), with `temperature = 0.1` and `enable_thinking = False`. Every
other parameter of that model resolves to its own schema placeholder.
`merge_rag_helper_llm_params()` applies the temperature only when the model's
schema declares one, and a value the caller sends always wins.

### 3.3 Precedence

The merge order is fixed and always the same:

```
schema placeholders  <  caller value
```

- `prepare_RAG_params` merges `defaults` **under** the payload:
  `{**defaults, **normalized}`: anything sent explicitly wins, including an
  explicit `None`, which is then rejected by structure validation.
- `_apply_generation_model_defaults` fills only the keys the caller omitted,
  from the generation model's schema placeholders.
- The help-stage LLMs merge through `merge_rag_helper_llm_params()`:
  `{**schema_defaults, temperature, **caller_params}`.

### 3.4 `prompt_id`

`prompt_id` is an alternative to sending a full `prompt` reference. It is
resolved **before** structure validation so the resolved ref is validated like
any other:

```python
# SessionValidationService.prepare_RAG_params
if "prompt_id" in normalized:
    self._prompt_service.validate_prompt_exists(normalized["prompt_id"])
    prompt_id = normalized["prompt_id"]
    prompt = self._prompt_service.resolve_prompt_id_to_component(prompt_id)
    normalized["prompt"] = {**prompt, "prompt_id": prompt_id}
```

Two details matter:

- The default prompt is suppressed first (`defaults.pop("prompt", None)`), so an
  explicit `prompt_id` is never overwritten by the `DefaultRAGGenerationPrompt`
  default.
- The `prompt_id` key is kept inside the resolved ref. It is transient (the
  prompt-free `parameters` never stores it), but the binding sync reads it to
  tell an explicit selection (which must pass the draft-ownership guard) from a
  content-addressed edit.

`resolve_prompt_id_to_component()` degrades gracefully: a row whose class is a
registered default but whose parameters carry no usable text (a legacy
`{"language": "en"}` body) falls back to the component's
`metadata["templates"]`, selecting the binding language and defaulting to `en`.

### 3.5 What `prepare_RAG_params` does, in order

1. `normalize_payload(dict(raw_params))`: unwraps the frontend
   `{"properties": {...}}` form into `{component, params}` recursively.
2. `_reject_unknown_keys()`: any top-level key outside
   `{documents, prompt, chunking_model, retriever_model, generation_model,
   query_transformation, prompt_id, prompts}` is a 400:
   `Unknown session parameter(s): 'retreiver_model'.` A typo would otherwise be
   stored, silently ignored by the pipeline, and disappear from the session.
3. Defaults merged under the payload; `prompt_id` resolved (§3.4).
4. `_validate_model_keys(require_all=True)`: every model key must be a
   `{component, params}` mapping. Exact messages: `Missing required parameter
   'prompt'.`, `'retriever_model' must be a dict, got str.`, `Missing 'component'
   in 'chunking_model'.`, `Missing 'params' in 'chunking_model'.`, `'params' of
   'chunking_model' must be a dict, got list.`
5. `QueryTransformationValidationService.validate()`: structure and class
   checks for the optional stage.
6. `RetrieverEvaluationValidationService.validate_recursive()`: the nested
   `prompt`/`llm_model` refs of every agentic retriever.
7. `validate_component_refs()`: `Component 'X' at 'retriever_model' is not
   registered.`
8. Generation-model defaults, transformation defaults, agentic defaults.
9. `_validate_component_params()` is the strict pass: every `{component, params}`
   ref is validated against its own `SCHEMA`. Errors are joined with `"; "` into
   one 400. Children are processed before parents so a child's normalised types
   survive the parent's `model_dump`. Only code-owned default prompts may arrive
   with a blank template: their language template is injected from
   `metadata["templates"]` and written back, so an empty template can never be
   persisted (it would fail later in `Prompt.format`).
10. `documents` forced to `[]`; a non-empty list is a 400:
    `'documents' is managed by the session documents endpoints: attach a Data
    document to the session instead of setting this list.`
11. Prompt template placeholders validated when an explicit template is sent.

---

## 4. The resolved configuration the panel renders

### 4.1 Route

`GET /api/v1/rag/sessions/{session_id}/configuration`
(`DashAI/back/api/api_v1/endpoints/rag.py`). Read-only; it never mutates a
session. 404 for an unknown session, 422 for a stored configuration that cannot
be resolved. The payload is passed through `localize()`, so every
`MultilingualString` is already a string and the frontend never holds language
objects.

### 4.2 Response shape

```json
{
  "chunking_model": {
    "section_name": "Chunking",
    "component": "CharacterChunkModel",
    "display_name": "Character Chunker",
    "description": "...",
    "registered": true,
    "params": [{"name": "chunk_size", "label": "Chunk size", "description": "...",
                "value": 500, "is_component": false}],
    "preset_key": "paragraph",
    "preset_display_name": "Paragraph length",
    "summary": "500 characters ≈ 125 tokens"
  },
  "retriever_model": { "...": "...", "preset_key": "keyword",
                       "preset_display_name": "Keyword", "top_k": 10 },
  "prompt":          { "...": "..." },
  "generation_model": { "...": "...", "requires_download": true,
                        "downloaded": true, "credentials_satisfied": true,
                        "required_credentials": [] },
  "query_transformation": { "...": "...", "enabled": false },
  "context_budget": {"context_window": 10000, "max_tokens": 1000,
                     "used_by_chunks": 1250, "used_by_prompt": 96,
                     "available": 7654, "is_valid": true}
}
```

`SessionConfigurationService.get_configuration()`
(`DashAI/back/services/RAG/session_configuration_service.py`) first materializes
the stored parameters (prompts injected), then builds one section per key.

### 4.3 Section fields

Common fields (`_describe_component`):

| Field | Value |
| ----- | ----- |
| `section_name` | Localized label: *Chunking*, *Retrieval*, *Prompt*, *Model*, *Query Transformation*. |
| `component` | The stored class name, or `""`. |
| `display_name` | `registry[component]["display_name"]`, falling back to the raw component name. A class name surfacing here is the one place it may, and only when nothing better exists. |
| `description` | The registry description, or `null`. |
| `registered` | `false` when the component is unknown (uninstalled plugin, renamed class). The page degrades instead of failing. |
| `params` | One entry per **stored** parameter: `{name, label, description, value, is_component}`. `label` is the schema `title` (fed by `schema_field`'s `alias`), so the UI never prettifies snake_case. `is_component` is `true` for nested refs. |

Per-section extras:

- **Chunking**: `preset_key` and `preset_display_name` from
  `chunking_presets.match_preset_key()` (`null`/`null` for a custom
  configuration), and `summary`, a localized `"N characters ≈ M tokens"` (or
  `"N tokens"` when the chunker's `CHUNK_UNIT` is `tokens`). The estimate is
  `ceil(chars / 4)`.
- **Retrieval**: `preset_key`, `preset_display_name` from
  `retriever_presets.match_preset_key()` (ignoring `top_k` at every level), and
  `top_k = effective_top_k(component, params)` (own `top_k`, else
  `max_chunks`, else the children's sum, else `0`).
- **Generation**: `requires_download` from the class's
  `REQUIRES_DOWNLOAD`, `downloaded` from
  `registry.refresh_download_status(component)` (or `true` when no download is
  needed), `credentials_satisfied`, `required_credentials`. These are the same
  facts the model picker gates on, so the session view cannot disagree with it.
- **Query transformation**: always present; `enabled` is `false` with every
  resolved field `null` when the stage is absent, `true` otherwise (and the
  transformer is described through the same component path, so an uninstalled
  transformer degrades to `registered: false`).

### 4.4 Context budget

The budget is computed server-side because computing it in the frontend would take
two duplicated components, and one of them, if fed zeroes, would always
report "valid":

```
chunk_count    = _retrieval_chunk_count(retriever, transformation)
used_by_chunks = _chunk_tokens(chunking) * chunk_count
used_by_prompt = len(prompt_template) // 4
available      = context_window - used_by_chunks - used_by_prompt - max_tokens
is_valid       = available > 0 or context_window is not an integer
```

with `context_window`/`max_tokens` read from `generation_model.params` (a value
that is not an integer counts as 0; a `context_window` that is not an integer
cannot be measured, so the session stays valid, while a non-integer `max_tokens`
only reduces the budget to 0 for that term), and
`"available": max(0, available)` in the payload.

`_retrieval_chunk_count()` prices the transformation stage honestly: retrieval
runs once per emitted query and merges the lists, so
`merged = retrieved * queries`; a configured reranker trims the pool to its own
`top_k` units, each as wide as the retriever's expansion window
(`capped = cap * max_expansion_factor`), giving `min(merged, capped)`, or
exactly `capped` when a decomposition lifts `max_subqueries` to `null`, because
the model then decides how many queries it emits.

Malformed stored configuration raises instead of producing a bogus budget:
`Stored 'params' of component 'X' is not a dict, got str.`, `Stored query
transformation 'LLMQueryRewriter' has no 'params' dict.`, `Stored 'n_queries' of
'LLMQueryExpander' must be a positive integer or null, got '3'.`, `Prompt
reference 'X' has no string template.`, surfaced as 422.

### 4.5 Download gates and the index notice

The panel combines two endpoints. The configuration payload carries the
download/credential gates above; the index notice comes from
`GET /api/v1/rag/sessions/{id}/index-status` (§8), whose `message` is a
localized sentence per status and whose `documents` list marks each document
`indexed` or not. Neither endpoint mutates anything, so both are safe to poll
while a job runs.

---

## 5. Updating the configuration (PUT)

### 5.1 Merge semantics

`PUT /api/v1/generative-session/{id}/parameters` is a **partial** update. The
body is either the bare partial parameters, a wrapper
`{"parameters": {...}, "prompts": {...}}`, or bare parameters next to `prompts`;
`_split_parameters_body()` accepts all three and rejects a non-object
`parameters`/`prompts` with 400.

Only the keys present are validated. The merge happens in two steps:

```python
old_parameters     = service.stored_parameters(dict(session.parameters or {}))
updated_parameters = {**old_parameters, **service.stored_parameters(normalized)}
```

so `query_transformation: null` disables an existing stage, and a key the
payload omits is untouched.

### 5.2 Validation

`RAGWorkflowSessionService.validate_update()` folds a `prompts` slot map into a
candidate configuration first (so a prompt can be sent for a slot the request
does not repeat), keeps only the touched top-level keys
(`set(body) | {slot_top_level_key(path) for path in prompts}`), and calls
`SessionValidationService.validate_update_payload()`. That method follows the
create order of §3.5 with two deliberate differences:

- `_validate_model_keys(require_all=False)`: a missing key is simply not
  updated, so `{"generation_model": {"component": "Qwen3_8B", "params": {}}}`
  never demands the other keys.
- `documents` is rejected when present **at all**, even as `[]` (create only
  rejects a non-empty list). The links are the authority on both paths.

Everything else (`prompt_id` resolution before validation, the transformation
and agentic checks, the registry check, the defaults, the strict recursive
schema pass and the prompt-placeholder check) is the same code.

That validator is also the one used to check stored configurations:
`validate_stored_retriever(parameters)` re-runs `validate_update_payload` on the
stored retriever and converts any failure into the stable message

```
This session's retriever configuration uses components that do not exist or
have changed. Choose a retriever again.
```

which the index route maps to 422. Nothing is written back.

### 5.3 "Unchanged" detection

Before doing any side effect, the endpoint asks the workflow whether the save
would record nothing new:

```python
# RAGWorkflowSessionService.is_unchanged
same_configuration = configs_equal(old_parameters, updated_parameters)
if not same_configuration:
    return False
preview = self.prompts.preview_session_bindings(session.id, updated_parameters,
                                                self._prompt_inputs(changes, prompts),
                                                generation_default=changes.get("prompt"))
return preview == self.prompts.snapshot_bindings(session.id)
```

`configs_equal()` (`services/RAG/config_equality.py`) is the one comparison
standard for RAG configurations, and the frontend mirrors it against
`tests/shared/config_equality_cases.json`. Its contract:

- values are `null`, booleans, finite numbers, strings, arrays and
  string-keyed objects; anything else raises (`TypeError` for unsupported
  types, `ValueError` for non-finite numbers and numbers beyond `2**53 - 1`,
  which JavaScript cannot represent exactly);
- objects are equal iff they have exactly the same keys (key order irrelevant;
  an extra or missing key differs);
- arrays are equal in order;
- `True` never equals `1`, `False` never equals `0`, `null` never equals an
  absent key, `1` equals `1.0`;
- an optional `ignored_keys` collection is applied recursively at every object
  level.

Both inputs are validated before anything is compared, so a malformed value
raises even when the comparison would have stopped earlier. In
`is_unchanged`, a contract violation (`TypeError`/`ValueError`) is caught and
treated as **changed**: the save proceeds instead of failing the request.

An unchanged save returns 200 with the current parameters and prompt bindings,
records no history row, and, importantly, does **not** cancel the index.

### 5.4 Prompt-only edits never invalidate the index

`old_parameters` and `updated_parameters` are both prompt-free (§1.3), so
changing a prompt never changes the configuration compared by
`configs_equal()`. The prompt change is detected by the bindings preview
instead, and `apply_update()` still re-syncs the bindings. The consequence is
deliberate: retitling a template, switching its language, or editing its text
cannot invalidate a fitted retriever or a chunk set.

The same logic holds deeper: the retriever identity used by cleanup is the
persistence signature, which strips query-time parameters, so tuning `top_k`
or the similarity metric does not delete the fitted retriever either (§9).

### 5.5 Side effects: cancelling the index and cleanup

When the update is real, `apply_update()` runs three steps in this order and
commits nothing:

1. `cancel_live_index_job(session, self.job_queue)`: a running job writes the
   very rows the cleanup is about to delete.
2. `CleanupService.cleanup_orphaned_resources(session.id, old_parameters,
   updated_parameters, commit=False)`: releases the retriever and reranker rows
   a change replaced, and drops the session's `rag_chunking_model` row when the
   chunker changed **and** no other pipeline references it. Order is fixed:
   retriever cleanup before chunking cleanup, because retriever cleanup reads
   `chunking_model_id` from the pipeline and would find `NULL` if the chunking
   row went first.
3. `PromptService.sync_session_bindings(...)`: copy-on-write prompt rows and
   repointed bindings.

The endpoint then inserts the history row, assigns
`session.parameters = updated_parameters`, bumps `last_modified`, and commits
**once**. Update, bindings and history share one transaction; a failure rolls
all three back.

### 5.6 Status codes

| Condition | Status |
| --------- | ------ |
| Unknown session | 404 `Generative session {id} does not exist in DB.` |
| Task no longer registered | 404 |
| Invalid update (`WorkflowSessionError`) | 400 with the validator's message |
| A selected nested component is not downloaded | 409 `These components must be downloaded before use: {names}.` |
| A prompt conflicts with a stored one (`PromptConflictError`) | 409 |
| `WorkflowStorageError` / `SQLAlchemyError` | 500 `Internal database error` |

---

## 6. Attaching and detaching documents

This section covers the session side of the link. Loaders, parsing, the storage
layout and the upload flow are in
[06-document-processing.md](./06-document-processing.md); the loader details are
not repeated here.

### 6.1 Routes

| Method | Path | Result |
| ------ | ---- | ------ |
| `GET` | `/api/v1/rag/sessions/{id}/documents` | The session's documents, serialized as `{id, name, file_name, file_type, status, total_pages, content_counts, folder_id, folder_name, created}`. |
| `POST` | `/api/v1/rag/sessions/{id}/documents` | Body `{"document_ids": [1, 2]}` (at least one); returns every document the session uses afterwards. |
| `DELETE` | `/api/v1/rag/sessions/{id}/documents/{document_id}` | 204; the document stays in the Data module. |

### 6.2 The `FINISHED` gate

`attach()` first resolves the session (`get_rag_session`), then:

- dedupes the requested ids (`list(dict.fromkeys(...))`);
- missing ids → `LookupError("Documents with IDs 4, 9 not found.")` → 404;
- any document whose `status != DocumentStatus.FINISHED` →
  `DocumentNotReadyError("These documents are still being processed: a.pdf.")`
  → 409.

Only `FINISHED` is accepted. `NOT_STARTED`, `DELIVERED`, `STARTED` and `ERROR`
are all refused, so a half-parsed or failed document can never become part of a
session's index.

Non-RAG sessions are refused earlier:
`Session {id} is a 'InferenceWorkflow' session; only RAG sessions use documents.`
→ 400.

### 6.3 What a change does

Only when at least one requested id is not already linked:

```
_discard_indexes(session)            # cancel the live job, delete this session's chunk sets
insert rag_session_document rows
sync_session_documents(session)      # rebuild parameters["documents"], append history
commit
```

`_discard_indexes()` is
`cancel_live_index_job()` + `CleanupService.invalidate_session_artifacts(
session_id, commit=False)`, which deletes every chunk set the session owns and
everything fitted on it (retriever rows, embedding matrices, storage folders
queued through `remove_after_commit`). Chunk sets carry their owner, so this
never reaches another session's index even when both use the same Data
documents.

`sync_session_documents()` is the only writer of `parameters["documents"]`:

```python
self.db.flush()
document_ids = self.linked_document_ids(session.id)      # ascending
parameters = dict(session.parameters or {})
if parameters.get(RAG_PARAM_DOCUMENTS) == document_ids:
    return                                               # nothing changed: no history entry
parameters[RAG_PARAM_DOCUMENTS] = document_ids
session.parameters = parameters
self.db.add(GenerativeSessionParameterHistory(
    session_id=session.id, parameters=parameters,
    prompt_bindings=snapshot_session_bindings(self.db, session.id),
    model_name=session.model_name))
```

It does not commit; the caller does. Adding a document that is already linked is
a no-op: no cancellation, no cleanup, no history row.

`detach()` validates the link exists (`Document {id} is not attached to session
{id}.` → 404), discards the indexes, deletes the single link, rebuilds the list
and commits. The document row and its files are untouched.

### 6.4 Why the list is rebuilt rather than edited

Four readers depend on `parameters["documents"]`: the pipeline config, the
chunk-set signature, the chat guard (`check_ready`) and the parameter history.
Editing the list in one place and the links in another is how those four drift.
Rebuilding it from the links makes the invariant structural: the links are the
truth, the list is a projection.

The history entry is what lets the index status tell "changed the documents of a
working session" from "brand new session" (8.2): the old entry still names the
old document ids, which is enough to find the chunk set that existed.

---

## 7. Building the index

### 7.1 `SetupService.build_index()`

Called by `RAGIndexJob` (`DashAI/back/job/RAG_index_job.py`). It assembles
everything that makes documents retrievable and stops **before** the generation
model:

| Step | Code | Progress |
| ---- | ---- | -------- |
| 0 | `report = progress or (lambda fraction, message: None)` | n/a |
| 1 | `pipeline_id = self._ensure_db_record(config.session_id)`: get or create the `rag_pipeline` placeholder | `0.02`, `"Preparing the index"` |
| 2 | `documents = self._documents.load(config.documents)` | `0.08`, `"Loading documents"` |
| 3 | `chunk_set = self._chunking.get_or_create_chunk_set(session_id, documents, {"chunking_model": {...}})` | n/a |
| 4 | `chunking_record_id, chunking_result = self._chunking.create(documents, chunk_set.id, component, params)` | `0.20`, `"Splitting documents into chunks"` |
| 5 | `chunking_key = build_parameters_hash({"component": ..., "params": ...})`; build `RetrieverSetupService` over `chunking_result.chunks`, `chunk_set.id`, `pipeline_id`, `chunking_key`, `documents`; `retriever_result = retriever_service.setup(component, params)` | `0.45`, `"Building the retriever"` |
| 6 | `reranker = self._build_reranker(config, retriever_service, report)`; then `self._clear_reindex_flag(config.session_id)` | `0.85`, `"Building the reranker"` (only when one is built) |
| 7 | `IndexResult(...)` | `1.0`, `"Index ready"` |

The callback is `ProgressFn = Callable[[Optional[float], Optional[str]], None]`
with fractions 0–1 and message `None` when the remaining work is unknown. Keeping it
a plain callable is what makes the service independent of the job system; the
job passes `self.report_progress`.

### 7.2 `IndexResult`

```python
@dataclass(frozen=True)
class IndexResult:
    pipeline_id: int
    chunk_set_id: int
    documents: Dict[int, SourceDocument]
    chunking_model_id: int
    chunking: ChunkingFactoryResult
    retriever: RetrieverSetupResult
    total_chunks: int
    reranker: Optional[RetrieverSetupResult] = None
```

It deliberately holds **no** generation model: "an indexing run must not load
LLM weights, so this is the widest result a caller can get without one". The
indexing job passes `result.retriever.db_record_id` (and the reranker's, when
present) to `run_post_index_cleanup()`, then calls
`SetupService.release_index(result)` in a `finally` so the loaded matrices and
models do not outlive the run.

`total_chunks = sum(len(chunks) for chunks in chunking_result.chunks.values())`.

### 7.3 The reranker step

The optional query-transformation stage may name a `reranker` to order the
merged multi-query pool. It is a retriever, so it is built through the **same**
`RetrieverSetupService` over the same index:

- a stage with no reference (`null`/absent), or a transformer whose `SCHEMA` has
  no `reranker` field (the rewriter emits one query, so there is no pool), builds
  nothing;
- a reference without `params` is the minimal `{"component": name}` the form
  stores for a reranker chosen by name alone; the retriever setup then takes the
  schema defaults;
- non-dict `params` → `RAGTransformationConfigError("'params' of reranker 'X'
  must be a dict, got list.")`;
- after setup, the model must satisfy `ChunkScorer`, else it is closed and
  `RAGTransformationConfigError("Reranker 'X' does not have the ChunkScorer
  capability and cannot order a pool.")` is raised.

Building it during indexing makes its embedding work part of the indexing run
and its progress, instead of a silent cost of the first chat turn.

### 7.4 What is reused

Everything is content-addressed, so a rebuild with nothing changed is a cheap
no-op:

- the **chunk set** is found by
  `sha256(json.dumps({"session_id", "doc_ids": sorted, "config": sorted}, sort_keys=True))`;
  a document whose `rag_chunk_set_document.path` is an existing directory is not
  chunked again;
- the **chunking model row** is found by `(class_name, parameters)`;
- **retriever** rows are keyed by the persistence signature over the chunk set;
- **sparse state** and **embedding matrices** are stored under content hashes
  (corpus content + chunking key + model), so another session over the same
  documents reuses them.

After a build, `_clear_reindex_flag()` sets `needs_reindex = False` when it was
true.

### 7.5 `build_pipeline()`: the same path plus three stages

`RAGJob` uses `build_pipeline(config)`, which calls `build_index(config)` and
then `_pipeline_from_index(config, index)`:

1. `LLMService.get_or_create_lazy(...)`: the generation model's DB row is
   resolved now; a `LazyLLM` proxy is built and the weights load on first use.
2. `RAGModelsFactory.create_prompt(...)`: the prompt component.
3. Prompt persistence: `prompt_id_for_slot(session_id, GENERATION_SLOT_PATH)`
   (`GENERATION_SLOT_PATH == "generation"`) keeps the bound row as the pipeline's
   history; only a legacy session without a binding falls back to
   `get_or_create(class_name, name=f"pipeline_{session_id}_{component}",
   parameters)`, which would otherwise insert a duplicate draft for content the
   binding already stores.
4. The optional transformer is created and, when an index reranker exists,
   `transformation_model.reranker = index.reranker.model`.
5. `_update_db_record()` patches `chunking_model_id`, `prompt_id` and
   `generation_model_id`.
6. `RAGPipeline(...)` is constructed: attribute assignment only.

`build_pipeline` delegates instead of repeating the steps, so the indexing path
and the chat path cannot drift. If assembly fails after a successful index, the
retriever and reranker are released before the error propagates.

### 7.6 Failure behaviour

Only step 6 is guarded: a reranker failure closes the reranker and the retriever
and re-raises, so "a failed run leaves nothing loaded". Steps 1–5 are **not**
rolled back: each helper commits its own rows (chunk set, chunking model,
retriever), and the next run reuses them. That is deliberate: a partially built
index is still useful work, and every artifact is content-addressed.

`_close_model()` never masks the failure it is handling: a `close()` that raises
is logged (`"Error closing a retriever after a failure."`) and swallowed.

---

## 8. Index status and job dispatch

### 8.1 The five states

`IndexStatusService` (`services/RAG/index_status_service.py`) is read-only: "It
never chunks, embeds or writes, so it is safe to call on every page load."

| Status | Meaning | Message (English) |
| ------ | ------- | ----------------- |
| `no_documents` | The session holds no documents. | “Add a document to this session to start asking questions.” |
| `not_indexed` | Never indexed under any configuration. | “These documents are not indexed yet.” |
| `stale` | A previous configuration was indexed; the current one is not. | “The configuration changed, so the documents need to be re-indexed.” |
| `indexing` | An indexing job is running right now. | “Indexing the documents…” |
| `indexed` | Everything the pipeline needs is on disk and in the database. | “The documents are indexed and ready to answer questions.” |

All five messages are `MultilingualString` values in en/es/pt/de/zh, localized by
the endpoint.

### 8.2 Precedence

`_resolve_status()` applies a fixed order (this is the state machine):

```mermaid
stateDiagram-v2
    [*] --> no_documents
    no_documents --> not_indexed: attach a FINISHED document
    not_indexed --> indexing: POST /index enqueues RAGIndexJob
    indexing --> indexed: build succeeded
    indexing --> not_indexed: build failed, nothing was ever indexed
    indexing --> stale: build failed, an earlier config had chunks
    stale --> indexing: POST /index
    indexed --> stale: config change that keeps the old chunk set
    indexed --> not_indexed: attach/detach purged the chunk sets
    indexed --> no_documents: detach the last document
```

```python
if not has_documents:                       return STATUS_NO_DOCUMENTS
if is_indexing:                             return STATUS_INDEXING
if all_chunked and retriever_ready:         return STATUS_INDEXED
if self._was_indexed_before(...):           return STATUS_STALE
return STATUS_NOT_INDEXED
```

Two deliberate choices:

- `no_documents` wins over everything. Reporting "not indexed" would promise an
  indexing run that cannot happen and hide the one thing the user has to do.
- `indexing` beats `indexed`. A re-index of a stale configuration finds the old
  rows still in place; reporting it as done would invite a question the pipeline
  cannot yet answer.

### 8.3 How the inputs are computed

- `document_ids` comes from `parameters["documents"]` (truthy entries), not from
  the relationship: `_was_indexed_before` compares against historized
  parameters, and both sides must come from the same source.
- `chunk_set` = `RAGChunkSet` matching the signature computed from the **current**
  session id, documents and chunking config. `get_or_create` is not used: this
  service never creates.
- `counts` = `{document_id: n_chunks}` from `rag_chunk_set_document` with
  `n_chunks > 0`; `all_chunked` requires at least one document and every
  document with chunks.
- `retriever_ready` requires a chunk set **and** `_retriever_ready()`: the
  retriever's persistence signature must have a matching dense or sparse row.
  Composite retrievers are never cached, so a composite is ready exactly when
  all of its children are, and a composite with no children is **not** ready. A
  retriever that is neither dense nor sparse (a reranker with no children) has
  nothing persisted to check and is never a blocker.
- `is_indexing` = `get_live_index_job(session, job_queue) is not None` (queue
  status `not_started` or `started`). Without a queue the service simply never
  reports `indexing`.

`_was_indexed_before()` walks `parameter_history` newest first; entries whose
chunking config equals the current one are skipped; for any other entry it
recomputes that entry's chunk set from that entry's own document ids and returns
`True` if it exists **and** has non-zero chunk counts. That is the whole
difference between "changed the settings on a working session" and "brand new
session".

### 8.4 The payload

```json
{
  "status": "stale",
  "chunk_set_id": 12,
  "total_chunks": 84,
  "retriever_ready": true,
  "documents": [{"document_id": 3, "name": "thesis", "file_name": "thesis.pdf",
                 "chunks": 42, "indexed": true}],
  "message": "The configuration changed, so the documents need to be re-indexed.",
  "needs_reindex": false,
  "job_id": "1f0c…",
  "job": {"status": "finished", "progress": 100.0,
          "progress_message": "Index ready", "error": null}
}
```

- `chunk_set_id` is the chunk set for the **current** configuration, or `null`.
- `documents` keeps a row per configured document even when the `DataDocument`
  row is gone (`name`/`file_name` become `null`, `chunks` is `0`).
- `job` is resolved even when the run is over: a failed index has to stay
  visible after a reload, and the queue row is the only place holding the error
  message. `job_id` is `session.index_job_id` only while a job resolves.
- `needs_reindex` is a separate boolean, not a status. It is set to `True` by
  the two startup backfills (legacy documents converted; legacy retriever
  translated) and cleared by `SetupService._clear_reindex_flag()` after a
  successful build. It never influences `status`.

### 8.5 `POST /api/v1/rag/sessions/{id}/index`: dispatch rules

Returns 202 and the same payload as `/index-status`.

1. Compute the status. `ValueError` (unknown session) → 404.
2. **Return without enqueueing** when the status is `no_documents`, `indexed` or
   `indexing`. The route is idempotent and coalescing, which is exactly what
   lets callers fire it after *every* save without deciding for themselves which
   settings invalidate the index: "the chunk-set signature already owns that
   rule, and a second opinion could only drift from it".
3. Otherwise (`not_indexed`/`stale`): materialize prompts for the completeness
   check. `RAGPromptValidationError` → 409 (a prompt the user can fix).
4. Missing top-level keys of `RAG_PARAM_KEYS` → 409 `Session {id} is missing
   configuration: ['retriever_model'].` Documented as unreachable for sessions
   created through the API, but a legacy row would otherwise fail deep inside
   the job with a far less useful message.
5. `validate_stored_retriever(parameters)` → `ValueError` → 422.
6. `job = RAGIndexJob(session_id=session_id)`;
   `session.index_job_id = str(job_queue.put(job).id)`; one `db.commit()`.
   There is no `set_status_as_delivered()` call: that hook moves a job's own DB
   entity into "delivered", and indexing has none: the queue owns the lifecycle
   from here.

So an index run happens exactly when the current configuration has no chunk set
with chunks, or no fitted retriever row, and nothing is in flight.

### 8.6 Cancellation on writes

`cancel_live_index_job(session, job_queue)` must run **before** mutating
documents or parameters. Otherwise the request handler and the indexing worker
race over the same chunk, retriever and embedding rows, with the cleanup deleting
what the job is still writing.

It is called from:

- `RAGWorkflowSessionService.apply_update()` (PUT parameters);
- `SessionDocumentService._discard_indexes()` (attach and detach);
- `SessionDocumentService.delete_session()` (session delete, including the
  prompt and document delete cascades that call it with `commit=False`).

It clears `index_job_id` but does not commit ("the caller's own transaction is
what makes the change durable"), and a failing `cancel()` is logged and
swallowed, because a doomed job must not block the write.

Uploading a file into the Data module does **not** cancel anything; the session
is only touched by the attach call that follows the parse.

### 8.7 Status codes

| Route | Condition | Status |
| ----- | --------- | ------ |
| `GET /index-status` | unknown session | 404 |
| `POST /index` | unknown session | 404 |
| `POST /index` | unusable stored prompt | 409 |
| `POST /index` | missing configuration keys | 409 |
| `POST /index` | stale retriever configuration | 422 |
| `POST /index` | enqueued | 202 |

---

## 9. What invalidates an index, and what does not

Two independent identities decide this:

1. The **chunk-set signature**: `session_id` + sorted document ids + sorted
   chunking config. Only the chunking model and the document set affect it.
2. The **retriever persistence signature**: the retriever configuration minus
   every class's `NON_PERSISTENT_PARAMS`, resolved recursively through nested
   refs and children.

| Change | Chunk set | Retriever rows | Reported status | Re-index? |
| ------ | --------- | -------------- | --------------- | --------- |
| Edit a prompt (text, language, slot) | unchanged | unchanged | `indexed` | no |
| Change `generation_model` or its params | unchanged | unchanged | `indexed` | no |
| Toggle `query_transformation` or edit its prompt/LLM | unchanged | unchanged | `indexed` | no |
| Change the query-transformation reranker | unchanged | unchanged (status ignores it) | `indexed` | no (next turn builds it) |
| `top_k` / `max_chunks` | unchanged | unchanged (non-persistent) | `indexed` | no |
| `similarity_function` / `similarity_metric` | unchanged | unchanged (non-persistent) | `indexed` | no |
| `enable_retrieve_then_expand` / `expand_window` | unchanged | unchanged (non-persistent) | `indexed` | no |
| Composite `merge_strategy`, MMR `mmr_lambda` | unchanged | unchanged (non-persistent) | `indexed` | no |
| Change the embedding model, vectorizer, `k1`/`b`/`delta` | unchanged | new signature | `stale` | yes |
| Change the chunker or its params | new signature | n/a | `stale` | yes |
| Attach or detach documents | purged | purged | `not_indexed` | yes |

Notes that matter in practice:

- **A configuration change leaves the old chunk set in place** on a PUT:
  `cleanup_orphaned_resources()` releases retriever/reranker rows and the
  chunking model row, but not the chunk set. That is exactly what makes the
  status `stale` instead of `not_indexed`, because `_was_indexed_before()` can
  still find the old chunk set with chunks. The stale chunk set is removed by
  the **post-index cleanup** after the next successful build
  (`cleanup_after_reindex` → `_invalidate_stale_chunk_sets`).
- **Documents are different**: attach/detach calls
  `invalidate_session_artifacts()`, which deletes the chunk sets outright, so
  the status is `not_indexed`.
- **Preset matching is stricter than identity.** `top_k` is ignored when
  matching a retriever preset, but the retrieve-then-expand options must match
  exactly: a session stored before those options existed counts as a *custom*
  configuration, while explicitly stating the defaults matches. This affects
  only the friendly label in the panel (4.3), never invalidation.
- **The reranker is not part of the reported readiness.** `_retriever_ready()`
  checks `parameters["retriever_model"]` only; changing the reranker does not
  flip the status. The new reranker is built (or reused) by the next
  `build_index`.

---

## 10. Deleting a session

`DELETE /api/v1/generative-session/{id}` → `RAGWorkflowSessionService.delete()` →
`SessionDocumentService.delete_session(session_id, commit=False)`; the endpoint
commits. A bulk `DELETE /api/v1/generative-session/` uses the same service per
session, and `DocumentService` / `PromptService` cascades pass `commit=False` so
the sessions and the shared resource disappear in one transaction.

The cascade is written out by hand because **SQLite foreign keys are not
enforced** in this application, so every `ondelete="CASCADE"` is documentation
rather than behaviour. Order:

1. Load the session; `missing_ok` returns `False` instead of raising.
2. Capture `old_parameters` (the cleanup needs them).
3. `cancel_live_index_job()`: stop the work that would otherwise keep writing
   the rows deleted below; the pointer is cleared in the same transaction.
4. `_delete_processes()`: `ProcessData` rows (with
   `synchronize_session="fetch"`), then each `GenerativeProcess`. `fetch` matters:
   `False` leaves stale `ProcessData` objects that the later `delete(process)`
   tries to nullify, raising `StaleDataError`.
5. `CleanupService.invalidate_session_artifacts(session_id, commit=False)`:
   chunk sets and everything fitted on them.
6. `_delete_history()`: bulk delete `parameter_history`.
7. `_delete_document_links()`: bulk delete `rag_session_document` + `flush()`.
   The Data documents stay.
8. `_delete_prompt_bindings()`: bulk delete `rag_session_prompt` + `flush()`.
   A dangling binding would make the next session that reuses the id inherit
   another session's prompts.
9. `db.expire(session, ["document_links"])`: the bulk delete bypasses the
   identity map, and the `delete-orphan` cascade would otherwise try to delete
   those rows a second time.
10. `CleanupService.cleanup_orphaned_resources(session_id, old_parameters,
    commit=False)`: runs **while the pipeline still exists**, because it looks
    the pipeline up to know which retriever and chunking rows belong to the
    session.
11. Bulk delete `rag_pipeline` where `session_id = …`.
12. `db.delete(session)`; `commit()` when `commit=True`.

Any exception rolls back and logs `"Could not delete generative session %s"`
before re-raising. On-disk folders queued by steps 5 and 10 are removed only
after the commit (`remove_after_commit`, §11).

Deleting a **document** is the mirror image and lives in
`DocumentService.delete()`: it refuses while RAG sessions use it (409, listing
the sessions and the notebooks that would go with it), refuses while the
document is `DELIVERED` or `STARTED` (409), and with
`cascade_sessions=true` deletes each session with `commit=False` before deleting
the document and its notebooks.

---

## 11. Design decisions, sharp edges, and where to change what

### 11.1 Design decisions

| Decision | Why | Consequence |
| -------- | --- | ----------- |
| `parameters` is prompt-free; prompts live in `rag_session_prompt` | Prompts are shared, content-addressed rows; editing one must not look like a retriever change | Prompt-only edits structurally cannot invalidate an index; `parameters` needs materialization on every read |
| Prompts are snapshotted into `parameter_history.prompt_bindings` | A history entry must render with the prompts it actually used, not the session's current ones | History rows are self-contained; legacy rows with no snapshot fall back to their embedded refs |
| Defaults are expressed as named presets | Every default then matches a preset, so the panel can always show a friendly label | Changing a preset recipe changes what "default" means for new sessions only |
| The default retriever is keyword (BM25) | It needs no model download, so creating a session can never fail on a download gate | A default session uses no embedding model at all; semantic or hybrid retrieval is an explicit, download-gated choice |
| Indexing and generation are separate code paths sharing `build_index` | Indexing must never load LLM weights | `IndexResult` cannot represent a generation model; `build_pipeline` delegates |
| Every artifact is content-addressed | Rebuilding with nothing changed is a cheap no-op; two sessions share fitted state | A partial build leaves committed, reusable rows (no rollback) |
| The chunk-set signature includes `session_id` | Chunk sets are owned rows; sharing them would let one session's cleanup destroy another's index | No chunk-set sharing even for identical documents; only fitted artifacts are shared |
| `index_job_id` is a pointer, the queue is authoritative | A killed worker must not leave a session stuck in `indexing` | Every status read asks the queue; a stale id simply resolves to nothing |
| `indexing` outranks `indexed` in the status | A re-index of a stale config finds the old rows in place | The UI shows progress rather than a finished state that cannot answer yet |
| Writes cancel the live index before mutating | The cleanup deletes rows the job is still writing | A save or attach stops the run first, so cleanup never races a live index for the same rows |
| Deletion is an explicit cascade | SQLite FKs are not enforced here | Every dependant row is deleted by name, in a documented order |
| Filesystem removals are deferred to commit | `rmtree` cannot be rolled back; doing it by hand had caused the same bug three times | Paths are queued on the session and removed at the outermost committed transaction end |
| `configs_equal` is a strict, documented contract mirrored in the frontend | Two implementations of "same configuration" drift | The frontend compares with the same cases (`tests/shared/config_equality_cases.json`) |

### 11.2 Sharp edges

- **`deferred_fs` installs global event listeners on import.** Importing the
  module registers `after_commit` / `after_transaction_end` hooks on *every*
  SQLAlchemy `Session`. Removing a path happens exactly once per real
  transaction, at the parentless `after_transaction_end` that follows a commit;
  a savepoint release does not count.
- **A `PUT` leaves the previous chunk set behind.** That is what produces
  `stale`; it is also why disk usage does not drop until the next successful
  index (`cleanup_after_reindex`) or deletion.
- **`validate_stored_retriever()` reads the literal key `"retriever_model"`.**
  Any refactor of that constant must update the service too.
- **The nested minimal ref `{"component": "X"}` is invisible to
  `find_component_refs()`.** Such a nested ref escapes both the registry check
  and the recursive schema validation; only the four top-level model keys are
  structurally checked for a missing `params`.
- **`_build_reranker` indexes the registry before guarding.** An unregistered
  transformer raises `KeyError` (not in the documented `Raises` list), though
  the enclosing handler still releases the retriever.
- **`DocumentService.load()` sets `SourceDocument.file_name` from
  `record.name`,** not from `record.file_name`. Citations show the Data-module
  document name.
- **The status ignores the reranker.** A reranker change reports `indexed` and
  is only resolved on the next build.
- **`needs_reindex` is advisory.** It is a boolean flag, not a status; nothing
  derives the status from it, and only a successful `build_index` clears it.
- **`GET /configuration` can 422 on old rows.** A stored component that no
  longer validates raises instead of being rendered with an empty budget;
  unknown components degrade to `registered: false`, malformed params do not.
- **`index-status` is safe to poll, `POST /index` is not cheap on the first
  call.** The POST returns immediately after enqueueing, but the job's first run
  does the chunking and embedding synchronously in the worker.
- **Concurrency:** the queue currently runs a single worker, which is what makes
  the cleanup's per-configuration model release safe; the module documents
  multi-consumer caveats (see [05-known-limitations.md](./05-known-limitations.md)).
- **`post-index cleanup` never fails the job.** A cleanup exception is logged,
  the session is rolled back, and the index is kept.

### 11.3 Where to change what

| Goal | File |
| ---- | ---- |
| Change the defaults a new session gets | `DashAI/back/services/RAG/session_defaults_service.py`; preset recipes in `chunking_presets.py` / `retriever_presets.py`, shared constants in `DashAI/back/models/RAG/RAG_defaults.py` |
| Add or change a parameter-validation rule | `DashAI/back/services/RAG/session_validation_service.py` (`prepare_RAG_params`, `validate_update_payload`) |
| Change what the configuration panel receives | `DashAI/back/services/RAG/session_configuration_service.py` |
| Change the state machine or the status payload | `DashAI/back/services/RAG/index_status_service.py` |
| Change when a job is enqueued, or its guards | `DashAI/back/api/api_v1/endpoints/rag.py::start_session_indexing` |
| Change cancel/resolve semantics | `DashAI/back/services/RAG/index_job_service.py` |
| Change the indexing steps or their progress | `DashAI/back/services/RAG/setup_service.py`; the job wrapper in `DashAI/back/job/RAG_index_job.py` |
| Change what a session update does | `DashAI/back/services/workflows/RAG_workflow_session_service.py` and the PUT route in `api_v1/endpoints/generative_session.py` |
| Change the equality contract | `DashAI/back/services/RAG/config_equality.py` (+ `tests/shared/config_equality_cases.json`) |
| Change the delete cascade | `DashAI/back/services/RAG/session_document_service.py` (`delete_session`) |
| Change table columns | `DashAI/back/dependencies/database/models.py` (+ an Alembic migration) |

---

## 12. Related pages

- [04-execution-flow.md](./04-execution-flow.md): the same lifecycle from the
  request's point of view: create → add documents → send a message → job →
  answer.
- [06-document-processing.md](./06-document-processing.md): the Data module's
  loaders, storage layout, upload/parse flow, and the attach/detach contract.
- [13-chunking-and-embeddings.md](./13-chunking-and-embeddings.md): what
  `ChunkingService` writes, chunk folders, chunk-set membership and embedding
  matrices.
- [16-jobs-and-model-lifecycle.md](./16-jobs-and-model-lifecycle.md):
  `RAGIndexJob`/`RAGJob` execution, progress reporting, and the lazy LLM
  lifecycle.
- [03-frontend-architecture.md](./03-frontend-architecture.md): the frontend
  counterpart for the panels described here (session setup, configuration
  panel, index notices).
- [02-backend-architecture.md](./02-backend-architecture.md): the service layer
  overview and the pipeline this indexing feeds.
