# REST API Reference

This page is the HTTP contract of the RAG module: the endpoints a client uses
to create a session, attach documents, index them, run a chat turn and read the
result. Every path, field, default, status code and message below is the one
the code implements.

Sources of truth for this page:

- `DashAI/back/api/api_v1/api.py` (router mounting)
- `DashAI/back/api/api_v1/endpoints/generative_session.py`
- `DashAI/back/api/api_v1/endpoints/generative_process.py`
- `DashAI/back/api/api_v1/endpoints/rag.py`
- `DashAI/back/api/api_v1/endpoints/prompts.py`
- `DashAI/back/api/api_v1/endpoints/data_documents.py`
- `DashAI/back/api/api_v1/endpoints/jobs.py`
- `DashAI/back/api/api_v1/schemas/`
- `DashAI/back/services/workflows/` and `DashAI/back/services/RAG/`

Related pages: [Backend Architecture](./02-backend-architecture.md),
[End-to-End Execution Flow](./04-execution-flow.md),
[Jobs and Model Lifecycle](./16-jobs-and-model-lifecycle.md),
[Database Schema](./17-database-schema.md).

## Conventions

### Base prefix and mounting

`api_v1.api_router_v1` is mounted under `/api/v1`. Each router adds its own
prefix (`DashAI/back/api/api_v1/api.py`):

| Router | Prefix | Full base path |
|---|---|---|
| `generative_session` | `/generative-session` | `/api/v1/generative-session` |
| `generative_process` | `/generative-process` | `/api/v1/generative-process` |
| `rag` | `/rag` | `/api/v1/rag` |
| `prompts` | `/prompt` | `/api/v1/prompt` |
| `data_documents` | `/documents` | `/api/v1/documents` |
| `jobs` | `/job` | `/api/v1/job` |

No authentication or authorization dependency appears in any of these routers.
FastAPI `Depends` is used only for dependency injection: `di["session_factory"]`,
`di["component_registry"]`, `di["job_queue"]`, `di["config"]`.

### Bodies, languages, responses

- Bodies are JSON unless stated otherwise. The two exceptions are
  `POST /api/v1/job/` (multipart or form data) and
  `POST /api/v1/generative-session/import` and
  `POST /api/v1/generative-session/{id}/export` (upload / file download).
- `Accept-Language` is read by the endpoints that return labels (`rag.py`,
  session create, session import). Every returned `display_name`,
  `description` and status `message` is already localized; the client renders
  it as-is.
- There is no pagination anywhere in this module. List endpoints return every
  row (sessions ordered `created` ascending, prompts and documents ordered by
  `id`).
- RAG session create accepts an optional `prompts` map next to `parameters`
  (slot path → prompt input); its entries win over prompts embedded in the
  parameters.

### Error envelope

FastAPI serializes every `HTTPException` as:

```json
{ "detail": <string or object> }
```

Most errors carry a plain string. Two delete endpoints deliberately return an
object so the UI can list what depends on the row:

- `DELETE /api/v1/prompt/{id}` (in use, no option given):
  `{"detail": {"detail": "<message>", "sessions": [{"id", "name"}]}}`.
- `DELETE /api/v1/documents/{id}` (in use, no cascade):
  `{"detail": {"detail": "<message>", "sessions": [{"id", "name"}],
  "notebooks": [{"id", "name"}]}}`.

Status codes used by the module:

| Code | Meaning in this module |
|---|---|
| 200 | Read, update, or a job whose work is already done. |
| 201 | Row created: session, document, prompt, fork, job, import. |
| 202 | `POST /api/v1/rag/sessions/{id}/index` only; also returned when the endpoint short-circuits. |
| 204 | Deleted (session, document, prompt, process, job cancel). |
| 304 | `PATCH /api/v1/generative-session/{id}` with nothing to change. |
| 400 | Workflow rejected the request (bad parameters, wrong task/model, invalid stage, both delete options). |
| 404 | Unknown session, process, document, prompt, folder, job, or unregistered task/workflow. |
| 409 | Name conflict, in-use resource, component not downloaded, unreadable stored prompt, retry of a turn that did not fail. |
| 422 | Pydantic validation, empty name, unsupported content type, invalid `top_k`. |
| 500 | Storage/DB failure. Messages are generic (`"Internal database error"`) or the service message. |

`500` handlers usually log the exception and return a generic detail; the two
exceptions that return the service message verbatim are the prompt list
endpoints (`RAGDatabaseError`) and the Data-document delete fallback.

---

## Generative session endpoints

Router: `DashAI/back/api/api_v1/endpoints/generative_session.py`.
All session-level lifecycle work is delegated to the workflow's
`WorkflowSessionService` (`session_service_for(workflow_name, ...)`); for
`RAGWorkflow` that is `RAGWorkflowSessionService`.

### Request schemas

```python
GenerativeSessionParams            # POST /
  workflow_name: Optional[str] = None
  model_name:    Optional[str] = None
  task_name:     Optional[str] = None
  parameters:    dict                    # required
  name:          str                     # required
  description:   Union[str, None] = None
  prompts:       Optional[Dict[str, Any]] = None
  # model_validator: without workflow_name, task_name and model_name are required

GenerativeSessionBulkDeleteParams  # DELETE /
  ids: List[int]

GenerativeSessionExportParams      # POST /{id}/export
  include_conversation: bool = False
```

Without `workflow_name`, the validator raises
`"Provide task_name and model_name, or the workflow_name that derives them."`
(FastAPI 422).

### Endpoint table

| # | Method | Path | Status | Body / query | Success body |
|---|---|---|---|---|---|
| S1 | POST | `/api/v1/generative-session/` | 201 | `GenerativeSessionParams` | session payload + `display_name` |
| S2 | GET | `/api/v1/generative-session/{session_id}` | 200 | path id | session payload |
| S3 | GET | `/api/v1/generative-session/` | 200 | query `task_name?`, `workflow_name?` | `list[session payload]` |
| S4 | DELETE | `/api/v1/generative-session/` | 204 | `GenerativeSessionBulkDeleteParams` | empty |
| S5 | DELETE | `/api/v1/generative-session/{session_id}` | 204 | path id | empty |
| S6 | PATCH | `/api/v1/generative-session/{session_id}` | 200 | **query** `name?`, `description?`, `model_name?` | session payload |
| S7 | PUT | `/api/v1/generative-session/{session_id}/parameters` | 200 | partial params, or `{parameters, prompts}` | `{id, parameters, prompts?}` |
| S8 | GET | `/api/v1/generative-session/{session_id}/parameters-history` | 200 | path id | `list[{id, session_id, parameters, prompt_bindings, modified_at}]` |
| S9 | GET | `/api/v1/generative-session/parameters-history/{session_id}` | 200 | path id | `list[{id, timestamp, changes[]}]` |
| S10 | POST | `/api/v1/generative-session/import` | 201 | multipart `file` | import report |
| S11 | GET | `/api/v1/generative-session/{session_id}/export/preview` | 200 | path id | export preview |
| S12 | POST | `/api/v1/generative-session/{session_id}/export` | 200 | optional `GenerativeSessionExportParams` | `application/zip` attachment |

Session payload keys (`_session_payload`):

```
id, task_name, model_name, workflow_name, parameters, name, description,
created, last_modified, index_job_id, needs_reindex,
prompts?          # present when the workflow has prompt bindings (always for RAG)
display_name      # create only
prompt_error?     # list only, when stored prompts cannot be resolved
```

For a RAG session the payload's `parameters` are **prompt-free** plus a
`prompts` bindings map; the endpoint materializes the bound prompt references
back into `parameters` on read.

### S1: create a session

`POST /api/v1/generative-session/`

Sequence (RAG-relevant):

1. `workflow_name or "InferenceWorkflow"` is resolved in the registry; unknown
   or wrong type → 400 `"Workflow {name} is not registered."`.
2. The workflow's related `GenerativeTask` components decide `task_name`; when
   the workflow runs exactly one task it may be omitted (`RAGWorkflow` runs
   only `TextToTextGenerationTask`). No task and several candidates → 400
   `"Workflow {name} needs a task_name."`.
3. `service.prepare_parameters(parameters, accept_language, prompts)`; for RAG
   this applies the prompt map and runs
   `SessionValidationService.prepare_RAG_params`, filling chunking, retriever
   and prompt defaults. `WorkflowSessionError` → 400.
4. `model_name = service.model_name_from(parameters) or params.model_name`.
   For RAG the model is `parameters["generation_model"]["component"]`. A
   client-sent `model_name` that disagrees → 400
   `"Model {x} is not the model the session parameters name, {y}."`; neither →
   400 `"Workflow {name} needs a model_name."`.
5. Model checks: registered → 400; `REQUIRES_DOWNLOAD` and not downloaded →
   **409** `"Model {name} must be downloaded before use."`; not a
   `BaseGenerativeModel` → 400.
6. Task checks: registered → 400; task in the workflow's related tasks → else
   400 `"Workflow {w} does not run task {t}; it runs {list}."`; model related
   to task → else 400 `"Model {m} is not a model of task {t}."`.
7. Nested component references that need a download →
   **409** `"These components must be downloaded before use: {names}."`.
8. `service.check_parameters(...)` (a deliberate no-op for RAG; each
   component was already validated). `ValueError` → 400
   `"Invalid parameters for model {m}: {e}"`.
9. Insert the session, `flush`; duplicate name → rollback + **409**
   `"Generative session with name '{name}' already exists."`.
10. `bind_new_session` (RAG: prompt bindings) and `client_parameters`
    (materialize prompts) run **before** commit, so an unrenderable prompt
    fails the request rather than the next read.
11. First `GenerativeSessionParameterHistory` row is inserted with
    `prompt_bindings`; commit.
12. Response adds `display_name`: the task's label for `InferenceWorkflow`, the
    workflow's own label otherwise (for RAG: `RAGWorkflow`).

Error funnel: `HTTPException` → rollback + re-raise; `WorkflowConflictError` →
409; `WorkflowStorageError` → 500 `"Internal database error"`;
`ValueError`/`LookupError` → 400; `SQLAlchemyError` → 500.

### S2: get a session

`GET /api/v1/generative-session/{session_id}`

- 404 `"Generative session {id} does not exist in DB."`.
- `read_parameters(session)` returns `(parameters_with_prompts, bindings)`; a
  stored prompt that cannot be resolved raises `WorkflowConflictError` → **409**.
- DB error → 500.

### S3: list sessions

`GET /api/v1/generative-session/?task_name=&workflow_name=`

- Both query params optional; the backend applies them (the RAG entry point
  passes `workflow_name=RAGWorkflow` through its scoped provider).
- Ordered by `created` ascending.
- A session whose stored prompts cannot be resolved does not fail the list: it
  is returned with its stored `parameters`, `prompts: {}` and an extra
  `prompt_error` string; the failure is logged as a warning.

### S4: bulk delete

`DELETE /api/v1/generative-session/` with `{"ids": [1, 2]}`.

- Unknown ids are silently skipped.
- Each session's workflow `delete()` runs inside the same transaction; for RAG
  that is `SessionDocumentService.delete_session(commit=False)`.
- 204 on success; 500 `"Internal database error"` or `"Internal server error"`.

### S5: delete a session

`DELETE /api/v1/generative-session/{session_id}`

- 404 `"Generative session {id} does not exist in DB."`.
- RAG cascade (uncommitted, one transaction): stop the live index, delete
  processes and their data, parameter history, document links, prompt
  bindings, chunk sets and the pipeline, then the session.
- 204; 500 otherwise.

### S6: update name, description or model

`PATCH /api/v1/generative-session/{session_id}?name=&description=&model_name=`

The parameters are **query parameters**, not a body.

- 404 `"Generative session not found"`.
- **RAG model refusal:** when the workflow names its model in the parameters
  (`model_name_from(...) is not None`, true for RAG's `generation_model`), a
  `model_name` change is refused with 400
  `"The model of a {workflow} session is named in its parameters; change them
  instead."` A RAG model is therefore changed only through `PUT /parameters`.
- `name`: blank or whitespace-only → 422 `"Name cannot be empty"`;
  a different, trimmed name already used → 409
  `"Generative session name already exists"`.
- `description`: assigned verbatim.
- If a model change is allowed (inference sessions): must be registered (400),
  a `BaseGenerativeModel` (400); parameters come from the most recent history
  entry with that `model_name` (ordered `modified_at DESC`) or from the model
  schema's `placeholder` values; a history entry is appended with a prompt
  snapshot.
- Nothing supplied → **304** `"Record not modified"`.
- 409 on integrity conflicts, 500 on DB errors.

### S7: update parameters (the RAG save path)

`PUT /api/v1/generative-session/{session_id}/parameters`

Accepted body shapes (`_split_parameters_body`):

1. bare partial parameters: `{"retriever_model": {...}, "top_k": ...}`,
   i.e. any subset of the five RAG keys;
2. a wrapper: `{"parameters": {...}, "prompts": {"<slot>": <input>}}`;
3. bare parameters plus a sibling `prompts` key.

`parameters` not an object → 400
`"'parameters' must be an object of session parameters."`;
`prompts` not an object → 400
`"'prompts' must be an object keyed by prompt slot path."`.

RAG flow:

1. 404 unknown session; task unregistered → 404
   `"Task '{t}' is not registered in the component registry."`; workflow
   unregistered → 404.
2. `service.validate_update(...)` validates only the keys present (plus the
   slots a `prompts` map touches), recursively against each component schema.
   `WorkflowSessionError` → 400.
3. Nested missing downloads → **409**
   `"These components must be downloaded before use: {names}."`.
4. `old_parameters` are prompt-free; `updated_parameters` is a **shallow**
   merge, so a sent component reference replaces the stored one wholesale.
5. `service.is_unchanged(...)` (configuration equality + prompt bindings
   preview) → no history row, response mirrors the stored state.
6. `derived_model = model_name_from(updated_parameters)`; a different generator
   is checked against the task and becomes `session.model_name`.
7. `apply_update` runs for RAG: cancel the live index job, clean up orphaned
   resources (`commit=False`), sync prompt bindings. Nothing is committed in
   the service.
8. Append a history row with `prompt_bindings`, set `session.parameters`,
   `last_modified`, commit.
9. Response: `{id, parameters, prompts?}`.

Errors: 400 invalid payload, **409** conflict/unreadable prompt, 500 storage or
DB. A save that changes nothing is a 200, not a 304.

### S8: parameter history entries

`GET /api/v1/generative-session/{session_id}/parameters-history`

- Ordered `modified_at` ascending.
- Each entry: `{id, session_id, parameters, prompt_bindings, modified_at}`,
  where `parameters` are materialized using **that entry's** recorded prompt
  bindings (`materialize_history_parameters`), so a later prompt edit cannot
  rewrite history.
- Unreadable recorded prompt → 409.
- Unknown session → 404.

### S9: parameter diff events

`GET /api/v1/generative-session/parameters-history/{session_id}`

- Returns one event per history entry after the first:
  `{id, timestamp, changes: [{parameter, oldValue, newValue}]}`.
- Values are compared with the backend `configs_equal` contract (mirrored by
  the frontend `configEquality.js`).
- On a workflow whose model is **not** a parameter, a model switch emits a
  single `{"parameter": "model", ...}` change instead of the raw parameter
  diff. For RAG the model *is* a parameter, so its change appears as a normal
  `generation_model` change.
- The loop iterates the current entry's keys, so a key removed between entries
  is not reported as a deletion.
- Unknown session → 404; unreadable recorded prompt → 409.

### S10: import a session package

`POST /api/v1/generative-session/import` (multipart `file: UploadFile`)

- Creates a new session from a `.dashai` file.
- 201 with the import report:
  `{session_id, workflow_name, task_name, session_name, renamed, warnings,
  message_count, document_count, reused_document_count,
  needs_download: [{name, display_name}]}`.
- 409 `UnsupportedPackageFormatError` / `MissingPluginError` (detail produced
  by `model_sessions._import_error_detail`).
- 400 other `ModelPackageError`.
- 500 `"Error importing the session"`.
- An imported RAG session is marked `needs_reindex` when it carries documents;
  the session page starts indexing on open.

### S11: export preview

`GET /api/v1/generative-session/{session_id}/export/preview`

```
{session_name, message_count, unfinished_count, media_size_bytes,
 document_count, documents_size_bytes}
```

`message_count` counts finished processes, `unfinished_count` is total minus
finished. 404 `"Session not found"`.

### S12: export a session

`POST /api/v1/generative-session/{session_id}/export` with an optional
`{"include_conversation": bool}` body.

- 200 `FileResponse`, `media_type="application/zip"`, filename from
  `generative_session_filename(manifest["info"]["session_name"])`, temp
  directory removed by a background task.
- Without a body (or `false`) the file holds only the configuration.
- 404 `"Session not found"`; any other failure → 500
  `"Error exporting the session"`.

---

## Generative process endpoints

Router: `DashAI/back/api/api_v1/endpoints/generative_process.py`.
One process row is one chat turn.

| # | Method | Path | Status | Request | Success body |
|---|---|---|---|---|---|
| P1 | POST | `/api/v1/generative-process/` | 201 | multipart/form: `session_id` + indexed `text_0`, `file_1`, … | process dict + processed `input` |
| P2 | GET | `/api/v1/generative-process/{process_id}` | 200 | path id | one process dict |
| P3 | DELETE | `/api/v1/generative-process/{process_id}` | 204 | path id | empty |
| P4 | POST | `/api/v1/generative-process/{process_id}/retry` | 200 | path id | reset process dict |
| P5 | GET | `/api/v1/generative-process/session/{session_id}` | 200 | path id | `list[process dict]` |
| P6 | GET | `/api/v1/generative-process/file/{filename}` | 200 | path | file bytes |

### P1: create a turn

- The handler parses the form itself: keys containing `_` whose second segment
  is a digit are collected, sorted by that index; `UploadFile` values are read
  as raw bytes, everything else is `str(value)`.
- Unknown session → 404 `"Session with ID {id} does not exist."`.
- The session's workflow service `check_ready(session)` runs first. For RAG it
  refuses a session with no documents with 400
  `"Add at least one document to this session before sending a message."`.
- A `GenerativeProcess` row is inserted with the model default status
  (`NOT_STARTED`), then `task.prepare_input_for_database(input_items,
  images_path=config["IMAGES_PATH"])` produces `(data, data_type)` pairs, each
  stored as `ProcessData(is_input=True)`.
- Response: the process `__dict__` (columns plus relationships) with `input`
  transformed by `task.process_input_from_database`.
- DB error → 500 `"Internal database error"`.
- The endpoint does **not** enqueue the job; the client then calls
  `POST /api/v1/job/` with `job_type="GenerativeJob"` and
  `kwargs={"generative_process_id": id}`.

### P2: get one turn

- 404 `"Generative process with ID {id} does not exist."`.
- Returns one dict with `input` and `output` transformed by the session task's
  `process_input_from_database` / `process_output_from_database`.
- No fallback if the process's session or task is missing: the task lookup can
  raise *(derived, not guarded in this handler)*.

### P3: delete one turn

- 404 as above.
- Deletes every `ProcessData` of the process, then the process row, then
  commits.
- 204; 500 on DB error.

### P4: retry a failed turn

- 404 unknown process.
- **409** `"Only a failed generative process can be retried."` unless
  `status == RunStatus.ERROR`.
- Deletes every **non-input** `ProcessData` (the error detail row), resets
  `status = NOT_STARTED`, clears `delivery_time`, `start_time`, `end_time`,
  `progress` and `generation_metadata`, commits.
- Returns `GET /{process_id}`'s payload.
- The turn keeps its id, its input and its place in the conversation; the
  client re-enqueues its job.

### P5: list a session's turns

- 404 `"Generative session {id} does not exist in DB."` when the session is
  missing.
- 404 `"Task '{task}' is not registered in the component registry."` when the
  task cannot be resolved.
- Returns every process of the session (no explicit ordering in the query),
  each with transformed `input` and `output`.

### P6: serve generated media

- Resolves `<IMAGES_PATH>/<filename>` (the filename may include a relative
  path).
- 404 `"File not found"`.
- Media type guessed from the extension, falling back to
  `application/octet-stream`.
- Serves every modality (image, audio, video).

---

## RAG helper endpoints

Router: `DashAI/back/api/api_v1/endpoints/rag.py`. The module docstring states
the contract: "Every response here is already localized and already resolved:
the frontend renders what it receives instead of keeping its own preset tables,
default values or class-name-to-label mappings."

| # | Method | Path | Status | Request | Success body |
|---|---|---|---|---|---|
| R1 | GET | `/api/v1/rag/retriever-presets` | 200 | query `top_k` (default 10, `ge=1`), `Accept-Language` | `list[{key, display_name, description, component, params}]` |
| R2 | GET | `/api/v1/rag/query-transformation-presets` | 200 | `Accept-Language` | `list[{key, display_name, description, what_it_does, recommended_for, component, params}]` |
| R3 | GET | `/api/v1/rag/chunking-presets` | 200 | `Accept-Language` | `list[{key, display_name, description, component, params}]` |
| R4 | GET | `/api/v1/rag/session-defaults` | 200 | `Accept-Language` | `{chunking_model, retriever_model, prompt}`, each `{component, params, display_name}` |
| R5 | GET | `/api/v1/rag/sessions/{session_id}/configuration` | 200 | path id, `Accept-Language` | one section per component + `context_budget` |
| R6 | GET | `/api/v1/rag/sessions/{session_id}/index-status` | 200 | path id, `Accept-Language` | index status object |
| R7 | POST | `/api/v1/rag/sessions/{session_id}/index` | 202 | path id, `Accept-Language` | index status object |
| R8 | GET | `/api/v1/rag/sessions/{session_id}/documents` | 200 | path id | `list[document row]` |
| R9 | POST | `/api/v1/rag/sessions/{session_id}/documents` | 200 | `{"document_ids": [int, ...]}`, `min_length=1` | `list[document row]` |
| R10 | DELETE | `/api/v1/rag/sessions/{session_id}/documents/{document_id}` | 204 | path ids | empty |

### R1–R3: presets

- `R1` calls `resolve_retriever_presets(top_k, component_registry)`; `top_k`
  is the slider value (1–20 in the UI; the endpoint only enforces `>= 1`, so
  `top_k=0` is a FastAPI 422).
- `R2` returns one preset per transformation technique. The recipe is "the
  shape a session stores for the stage, minus the nested language model, which
  the user picks separately"; each entry adds `what_it_does` and
  `recommended_for`.
- `R3` returns the chunking presets.
- All three pass through `localize(presets, accept_language)`.
- No endpoint-level error handling: an unexpected service failure becomes a
  500.

### R4: session defaults

`build_default_parameters(component_registry, accept_language)` produces the
exact dict the backend applies on create. The endpoint adds `display_name` per
top-level reference (registry label, falling back to the component name), then
localizes. Only top-level keys get a `display_name`; nested refs do not.

### R5: resolved configuration

`SessionConfigurationService(db, component_registry).get_configuration(id)`.

- 404 `RAGSessionNotFoundError`.
- 422 `ValueError` / `RAGPipelineConfigError` with the raw message.
- Read-only, no commit. Response localized in full.

Each section carries the fields the panel reads:

```
section_name, component, display_name, description, registered,
params: [{name, label, description, value, is_component}],
preset_key, preset_display_name,      # chunking and retrieval
summary,                              # chunking
top_k,                                # retrieval
requires_download, downloaded,
credentials_satisfied, required_credentials   # generation model
```

The query-transformation section carries `enabled` (false when the stage is off)
instead of the chunking and retrieval fields.

`context_budget`:

```
context_window, max_tokens, used_by_chunks, used_by_prompt, available, is_valid
```

### R6: index status

Strictly read-only: "never chunks, embeds or enqueues, so it is safe to poll
while an indexing job runs."

```
{
  "status": "no_documents" | "not_indexed" | "stale" | "indexing" | "indexed",
  "reindexing": bool,
  "chunk_set_id": int | null,
  "total_chunks": int,                  # sum of n_chunks over the chunk set
  "retriever_ready": bool,
  "documents": [
    {"document_id", "name", "file_name", "chunks", "indexed"}
  ],
  "message": <localized string>,        # localized by the endpoint
  "needs_reindex": bool,                # session.needs_reindex
  "job_id": str | null,                 # session.index_job_id when a job exists
  "job": {"status", "progress", "progress_message", "error"} | null
}
```

- `documents` is built from `session.parameters["documents"]`, not the ORM
  relationship, so it compares against the historized parameters.
- Unknown session (`ValueError`) → 404.
- `needs_reindex` is the flag import and the legacy backfill set; a successful
  index build clears it.

### R7: start indexing

`POST /api/v1/rag/sessions/{session_id}/index`

The endpoint is idempotent and coalescing; the frontend may call it after every
change.

1. `get_status(id)`; `ValueError` → 404.
2. If status is `no_documents`, `indexed` or `indexing`, return the state
   immediately (still 202, because 202 is declared on the decorator).
3. Load the session; materialize prompts. An unusable stored prompt
   (`RAGPromptValidationError`) → **409**.
4. `missing = RAG_PARAM_KEYS - set(parameters)`; non-empty → **409**
   `"Session {id} is missing configuration: {sorted(missing)}."`
5. `validate_stored_retriever(parameters)`; `ValueError` → **422**.
6. `job = RAGIndexJob(session_id=session_id)`;
   `session.index_job_id = str(job_queue.put(job).id)`; commit. The endpoint
   does **not** call `set_status_as_delivered()`: the queue owns the index
   job's lifecycle.
7. Return `get_status(id)` again, so the payload already says `indexing`.

### R8: list session documents

`SessionDocumentService(db).list_documents(id)`; each row:

```
{id, name, file_name, file_type, status, total_pages, content_counts,
 folder_id, folder_name, created}
```

`status` is the integer `DocumentStatus.value`; `folder_name` is null for a
loose document. 404 unknown session, 400 for a non-RAG session. The
`DocumentNotReadyError` branch of the shared error mapper is unreachable on
this route (documents are only read).

### R9: attach documents

- Body `AttachDocumentsBody{document_ids: List[int]}` with `min_length=1`; an
  empty list is a FastAPI 422.
- Idempotent: already-attached ids are skipped. A real change cancels the live
  index job and discards the session's indexes; the caller re-indexes.
- Returns every document the session uses afterwards (same row shape as R8).
- 404 unknown session/document; **409** document still parsing; 400 non-RAG
  session or bad value.

### R10: detach a document

- Removes the `rag_session_document` link; the Data document is untouched.
- 204 with an explicit empty `Response`.
- 404 unknown session or a document the session does not use; 400 otherwise.

---

## Prompt endpoints

Router: `DashAI/back/api/api_v1/endpoints/prompts.py`.
`rag_prompt` has three scopes (see
[Database Schema](./17-database-schema.md)): `is_default` (immutable built-in),
`is_library` (user-owned, editable) and draft (neither flag; internal and
content-addressed).

### Request schemas

```python
RAGPromptSchema        # POST /
  class_name: str
  name: str
  parameters: Optional[Dict[str, Any]] = None

RAGPromptUpdateSchema  # PATCH /{id}
  name: Optional[str] = None            # None keeps the stored name
  parameters: Optional[Dict[str, Any]] = None   # None keeps stored parameters

RAGPromptForkSchema    # POST /{id}/fork
  name: str
  parameters: Optional[Dict[str, Any]] = None   # None reuses the source content
```

`PromptResponse` (returned by every read endpoint):

```
id, class_name, name, parameters, created, last_modified,
is_library, is_default, based_on_id, origin ("default" | "library" | "draft"),
prompt_type, prompt_subtype, sessions: [{id, name}]
```

### Endpoint table

| # | Method | Path | Status | Body / query | Success body |
|---|---|---|---|---|---|
| PR1 | POST | `/api/v1/prompt/` | 201 | `RAGPromptSchema` | `{"id": int}` |
| PR2 | GET | `/api/v1/prompt/` | 200 | n/a | `list[PromptResponse]` |
| PR3 | GET | `/api/v1/prompt/library` | 200 | n/a | `list[PromptResponse]` |
| PR4 | GET | `/api/v1/prompt/{prompt_id}` | 200 | path id | `PromptResponse` |
| PR5 | PATCH | `/api/v1/prompt/{prompt_id}` | 200 | `RAGPromptUpdateSchema` | `PromptResponse` |
| PR6 | POST | `/api/v1/prompt/{prompt_id}/fork` | 201 | `RAGPromptForkSchema` | `PromptResponse` |
| PR7 | DELETE | `/api/v1/prompt/{prompt_id}` | 204 | query `cascade_sessions=false`, `detach=false` | empty |

### PR1: create a library prompt

- `parameters or {}` is passed to `PromptService.create(class_name, name,
  parameters)`; the row is `is_library=True`, `is_default=False`.
- 201 `{"id": ...}`.
- 409 `PromptConflictError` (duplicate content).
- 400 `RAGPromptValidationError` (invalid template/parameters) or
  `RAGPromptError`.
- 500 `"Could not create the prompt."` (generic DB failure; comments explain
  that conflicts are the 409 above, not a duplicate signal).

### PR2: all prompts

`PromptService.get_all()`; an unfiltered list (defaults, library, drafts) used
internally. No error mapping beyond the service.

### PR3: the library list

- Calls `_ensure_default_prompts()` first, then returns rows where
  `is_library` **or** `is_default`, ordered by `id`. Internal drafts are
  hidden ("deleting one of those would break a session that never chose it").
- Each row reports the sessions using it.
- 500 with the service message on `RAGDatabaseError`.

### PR4: one prompt

- 404 when missing (`LookupError`, message
  `"Prompt with ID {id} does not exist."`).
- **409** for an internal draft:
  `"Prompt {id} is an internal draft and is not addressable on its own."`
  Drafts belong to one session's binding.
- 500 on DB error.

### PR5: edit a library prompt

- Defaults are refused: **409**
  `"Built-in default prompts cannot be edited; fork them to make a library
  copy."`
- Non-library rows (drafts) are refused: **409**
  `"Only prompts created from the prompt library can be edited."`
- Otherwise `update_library_prompt(id, name=..., parameters=...)`.
- 404 unknown; 409 duplicate content (class-aware `parameters_hash`);
  400 invalid parameters; 500 DB.

### PR6: fork a prompt

- Creates a user-owned copy. Forking a default switches to its `Custom*`
  counterpart (e.g. `CustomRAGGenerationPrompt`) and seeds the copy with the
  default's active template; `based_on_id` records lineage. Forking a library
  row keeps its class and content.
- Idempotent on content: an existing draft is promoted; an existing library
  row is returned. Requesting a different name for content already owned by a
  library row raises 409.
- 201 with the new, promoted or existing prompt.
- 404 unknown source; 409 `PromptConflictError` for an internal draft
  (`"Prompt {id} is an internal draft and cannot be forked. Save it to the
  library instead."`) or conflicting content; 400 invalid parameters;
  500 DB.
- Because rows are keyed by content, forking the same content twice returns
  the same row; the frontend reports that case separately.

### PR7: delete a prompt

Query flags:

- `detach=false`, `cascade_sessions=false` (defaults): delete only when no
  session uses the prompt.
- `detach=true`: keep the sessions; copy the prompt content into an internal
  draft row and repoint every binding (and pipeline snapshot) before deleting
  the library row.
- `cascade_sessions=true`: delete the sessions that use the prompt with it.

Rules and errors:

- Both options together → **400**
  `"Choose either detach or cascade_sessions, not both."` (checked before the
  DB work).
- 404 unknown prompt.
- Defaults → 409 `"Built-in default prompts cannot be deleted."`
- Drafts → 409 `"Only prompts created from the prompt library can be deleted."`
- In use with neither option → **409** with
  `{"detail": {"detail": "<message>", "sessions": [{"id", "name"}]}}`.
- `cascade_sessions` requires the session service; missing → 409
  `"Deleting a prompt in use requires the session service."` (the endpoint
  always passes it).
- 500 `RAGDatabaseError`.
- 204 on success.

---

## Data document endpoints used by RAG

Router: `DashAI/back/api/api_v1/endpoints/data_documents.py`, mounted at
`/api/v1/documents`. A `DataDocument` is created as a `NOT_STARTED`
placeholder; its bytes are uploaded afterwards through a `DocumentJob`
(`POST /api/v1/job/`). RAG never parses documents itself.

| # | Method | Path | Status | Request | Success body |
|---|---|---|---|---|---|
| D1 | POST | `/api/v1/documents/` | 201 | `DataDocumentCreateParams` | `DataDocumentSchema` |
| D2 | POST | `/api/v1/documents/batch` | 201 | `DataDocumentBatchCreateParams` | `{folder, documents}` |
| D3 | POST | `/api/v1/documents/from-notebook` | 201 | `{name, notebook_id}` | `DataDocumentSchema` |
| D4 | GET | `/api/v1/documents/` | 200 | n/a | `list[DataDocumentSchema]` |
| D5 | GET | `/api/v1/documents/{id}` | 200 | path id | `DataDocumentSchema` |
| D6 | PATCH | `/api/v1/documents/{id}` | 200 | `{name?, folder_id?}` | `DataDocumentSchema` |
| D7 | DELETE | `/api/v1/documents/{id}` | 204 | query `cascade_sessions=false` | empty |
| D8 | GET | `/api/v1/documents/{id}/content` | 200 | query `content_type`, `offset`, `limit` | content page |
| D9 | GET | `/api/v1/documents/{id}/outline` | 200 | path id | outline |
| D10 | GET | `/api/v1/documents/{id}/images/{position}` | 200 | path ids | image bytes |
| D11 | GET | `/api/v1/documents/{id}/source` | 200 | path id | file attachment |
| D12 | GET | `/api/v1/documents/{id}/source/view` | 200 | path id | file inline |

`DataDocumentSchema` fields:

```
id, name, file_name, file_type, file_path, dataloader, dataloader_params,
content_counts, converter_pipeline, total_pages, folder_id, status,
created, last_modified, sessions: [{id, name}]
```

`dataloader_params` is redacted (`redact_params`) so passwords never leave the
API.

### D1: create a placeholder

Body (`DataDocumentCreateParams`, inherited fields first):

```
name:              str, max length 255
file_name:         str, max length 255
dataloader:        str
dataloader_params: Dict[str, Any] = {}
folder_id:         Optional[int] = None, strict (true and "1" rejected)
converter_pipeline: Optional[List[{converter: str, params: Dict}]] = None
```

- 404 unknown folder (checked first, "even when the rest of the body is
  invalid").
- 409 name taken, loader still to download, converter still to download.
- 422 empty or invisible-only name, unknown/non-document loader, unsupported
  extension, invalid loader parameters, invalid pipeline.
- 500 `DocumentStorageError`.
- 201 with the row (`file_path=""`, `content_counts={}`, `status=NOT_STARTED`).

### D2: batch create a folder and documents

Body:

```
folder_name: Optional[str] = None (max 255)
files: List[{name, file_name, dataloader, dataloader_params}]  (min 1)
converter_pipeline: Optional[List[{converter, params}]] = None
```

- Atomic: folder and rows commit together.
- 409 duplicate folder/document name, a name repeated inside the batch, a
  loader or converter still to download.
- 422 empty folder name, empty file name, wrong loader, unsupported extension,
  invalid parameters or pipeline.
- 500 database error.
- 201 `{folder: Folder | null, documents: [...]}` in request order.

### D3: save a document notebook

- 422 empty name; 404 unknown notebook; 422 a non-document notebook; 409 a
  converter of the notebook still running; 409 name taken; 500 copy or DB
  failure.
- Copies the notebook's parsed working copy into a new folder, sets
  `metadata.derived_from`, and returns a `FINISHED` row. It has no source
  file, so `D11`/`D12` answer 404 later.

### D4/D5: list and get

- Ordered by `id`; each row's `sessions` lists the RAG sessions using it
  (`SessionDocumentService.sessions_by_document` / `sessions_using`).
- 404 `"Document not found"` on get.

### D6: rename or move

- 404 unknown document; 422 empty name; 409 name taken; 404 unknown folder;
  500 DB.
- `folder_id` follows `model_fields_set`: omitted keeps the current folder,
  explicit `null` clears it.

### D7: delete

- 409 while the document is `DELIVERED` or `STARTED`:
  `"The document is still being parsed. Cancel its job before deleting it."`
- Without `cascade_sessions`, any RAG session using it → **409** with the
  nested detail listing `sessions` and `notebooks`.
- With `cascade_sessions=true`: deletes those sessions (and their rows) in the
  same transaction, then the document and its notebooks.
- 404 `"Document not found"`; 500 otherwise.

### D8: content page

Query: `content_type` = `"all"` (default) / `"Text"` / `"Image"`;
`offset >= 0` default 0; `limit` 1–500 default 50.

- 422 unknown type (`"Unknown content type '{x}'. Use all, Text or Image."`).
- 404 unknown document; **409** `"The document has not finished parsing."`
  while its status is not `FINISHED`.
- Response:

```
{"document_id", "content_type", "total", "offset", "limit",
 "items": [
   {"type": "Text", "position", "page", "kind", "attrs", "content"}
   | {"type": "Image", "position", "page", "kind", "attrs", "url"}
 ]}
```

Items are sorted by `position`; image bytes are never read (the URL points at
`D10`).

### D9: outline

- Same 404/409 rules as `D8`.
- `{document_id, total, items: [{position, type, kind, page, level, label}]}`.
- `label` is a whitespace-collapsed 120-character excerpt for kinds `title`,
  `heading`, `caption`, else null; images have `level` and `label` null.

### D10: one image

- Same 404/409 rules; **404** `"Image not found"` when no Image item sits at
  that position.
- Serves only that item's bytes, media type detected with Pillow
  (`application/octet-stream` when unknown).

### D11/D12: source file

- 404 unknown document; 409 while parsing; **404** `"Source file not found"`
  when the row has no `file_name` or the file is missing.
- Media type `application/pdf` for `pdf`, else
  `text/plain; charset=utf-8`.
- `Content-Disposition` is `attachment` for `D11` and `inline` for `D12`;
  both send `Cache-Control: no-cache` (ids are reused after deletion).

---

## Job endpoints

Router: `DashAI/back/api/api_v1/endpoints/jobs.py`.
Jobs are enqueued with `POST /api/v1/job/`; the frontend polls
`GET /api/v1/job/changes` while work is in flight.

| # | Method | Path | Status | Purpose |
|---|---|---|---|---|
| J1 | POST | `/api/v1/job/` | 201 | Enqueue a job |
| J2 | GET | `/api/v1/job/changes` | 200 | Changed jobs since a cursor |
| J3 | GET | `/api/v1/job/{job_id}` | 200 | One job (`peek`) |
| J4 | GET | `/api/v1/job/status/{task_id}` | 200 | Queue status |
| J5 | GET | `/api/v1/job/` | 200 | All jobs |
| J6 | GET | `/api/v1/job/{job_id}/details` | 200 | Job plus its entity |
| J7 | DELETE | `/api/v1/job/{job_id}` | 204 | Cancel one job |
| J8 | DELETE | `/api/v1/job/all` | 200 | Cancel all jobs |
| J9 | GET | `/api/v1/job/is_empty` | 200 | Queue emptiness |
| J10 | PATCH | `/api/v1/job/` | 501 | Not implemented |

### J1: enqueue

Two accepted encodings:

1. **Multipart with a file.** Requires `Content-Type: multipart/form-data` and
   a `filename` header. The file is streamed to a temp directory with a 4 GB
   cap (`MAX_FILE_SIZE = 4 * 1024**3`). Form fields: `job_type`, `kwargs`
   (JSON string), optional `n_sample`. `kwargs` gains `file_path`, `temp_dir`,
   `filename` and `n_sample`.
2. **Form data without a file.** `job_type` and `kwargs` (JSON string). For
   manual predictions, `kwargs.manual_input_data` may reference form fields
   named `file_<row>_<column>`, which are written to a temp directory and
   replaced by `{"__image_file__": path}`.

- Missing `job_type` or `kwargs` → 422 `"Missing job_type or kwargs"`.
- The job class is resolved from the registry (`component_registry[job_type]`)
  and instantiated with `**kwargs`.
- `job.set_status_as_delivered()` is called **before** enqueueing. For
  process-backed jobs this moves the `GenerativeProcess` to `DELIVERED`; a
  failure here → 500 `"Job not delivered"`.
- `job_queue.put(job).id` is returned as 201 `{"id": "<huey id>"}`.
- Queue failure → 500 `"Job not enqueued: {error}"`; the job's
  `set_status_as_error()` is attempted. Any other failure → 500
  `"Unexpected error: {error}"`.

RAG usage:

```json
{
  "job_type": "GenerativeJob",
  "kwargs": "{\"generative_process_id\": 42}"
}
```

`GenerativeJob` then reads the session's workflow and delegates to `RAGJob` (or
runs the inference path). Document parsing uses
`{"job_type": "DocumentJob", "kwargs": "{\"document_id\": 7, \"name\": \"...\"}"}`
plus the file part.

### J2: poll changes

`GET /api/v1/job/changes?since=YYYY-MM-DD HH:MM:SS.ffffff`

- `since` defaults to `1970-01-01 00:00:00.000000`; it is URL-decoded.
- Returns:

```
{"jobs": [...], "cursor": "<now>", "server_now": "<now>",
 "queue_empty": bool, "recently_completed": bool}
```

`recently_completed` is true when any returned job is `finished`, `error`,
`cancelled` or `killed`. The cursor has millisecond precision.
- On any failure the endpoint still answers 200 with `jobs: []`, a fresh
  cursor, `queue_empty: true`, `recently_completed: false` and `error`.

### J3–J9: the rest

- `J3` returns `job_queue.peek(job_id)`; 404 `"Job not found"`.
- `J4` returns `job_queue.status(task_id)`; `JobQueueError` → 404 with its
  message.
- `J5` returns `job_queue.to_list()`; any failure → 500
  `"Failed to retrieve jobs: {error}"`.
- `J6` resolves the job's entity (`find_entity_by_huey_id`), merges
  `job_queue.status`, and returns `{"id", "no_entity": true}` when there is
  none.
- `J7` cancels through `asyncio.to_thread(job_queue.cancel, id)`; 204 on
  success, 404 `"Job not found"` when nothing was cancelled, 500 on error.
- `J8` cancels queued jobs first, then the running one; skips jobs already
  terminal (`finished`, `error`, `cancelled`, `killed`, `deleted`); returns
  `{"cancelled": n}`.
- `J9` returns `{"is_empty": bool}`, or `{"is_empty": true, "error": ...}` on
  failure.

Note: cancelling is process-kill based. `RAGJob` does not override
`on_cancel`; `RAGIndexJob.set_status_as_error` only logs, because the queue's
`task_copy` row holds the error that `index-status` reports.

---

## Worked sequence: create → attach → index → chat → read

The following uses only the endpoints above.

### 1. Create the RAG session

```http
POST /api/v1/generative-session/
Content-Type: application/json
Accept-Language: en

{
  "name": "My RAG session",
  "description": "",
  "workflow_name": "RAGWorkflow",
  "parameters": {
    "generation_model": {"component": "LlamaCppModel", "params": {}}
  }
}
```

Response 201. RAG derives `task_name = "TextToTextGenerationTask"`, fills
`chunking_model`, `retriever_model` and `prompt` from the session defaults,
stores prompts as bindings, sets `model_name` from
`generation_model.component`, and returns `parameters` (materialized) plus
`prompts`. Remember the `id`.

A refused model (not downloaded, not related to the task, not a generative
model) is a 400 or 409 here, not later.

### 2. Attach documents

Documents must already exist in the Data module and be `FINISHED`.

```http
GET  /api/v1/documents/                 # find parsed ids
POST /api/v1/rag/sessions/1/documents
Content-Type: application/json

{"document_ids": [3, 4]}
```

The response lists every document the session uses. The call cancels a
live index job, discards the old index and updates
`parameters["documents"]` with a history entry. The session page then fires
`POST /api/v1/rag/sessions/1/index`.

If the user uploaded new files instead: `POST /api/v1/documents/batch`, then
one `POST /api/v1/job/` (`DocumentJob`) per file, then the attach call once
they report `FINISHED`.

### 3. Index

```http
POST /api/v1/rag/sessions/1/index
```

202 with the index status (`status: "indexing"`, `job_id`). The endpoint is
coalescing: calling it again while indexing, while indexed, or with no
documents returns the current state and enqueues nothing.

Poll:

```http
GET /api/v1/rag/sessions/1/index-status
GET /api/v1/job/changes?since=<cursor>
```

`index-status` is safe to poll; it never writes. A successful build clears
`needs_reindex` and reports `status: "indexed"`, `retriever_ready: true` and
the chunk count.

### 4. Send a message

```http
POST /api/v1/generative-process/
Content-Type: multipart/form-data

session_id=1
text_0=What does the report say about revenue?
```

201 with the process (`id`, `status: 0`, transformed `input`). Then:

```http
POST /api/v1/job/
Content-Type: application/x-www-form-urlencoded

job_type=GenerativeJob
kwargs={"generative_process_id": 12}
```

201 `{"id": "<huey id>"}`. The process moves `DELIVERED` at enqueue time, then
`STARTED` once the RAG job's setup commits.

While it runs, poll:

```http
GET /api/v1/generative-process/12
GET /api/v1/job/changes?since=<cursor>
```

`process.progress` carries `{"stage": "transforming"}` (only with a
transformation stage), `{"stage": "retrieving", "queries": [...]}` and
`{"stage": "generating"}`, optionally decorated with `message` and
`justification`.

### 5. Read the output

```http
GET /api/v1/generative-process/12
```

For a finished RAG turn, `output` holds five rows in pipeline order:

| `data_type` | Meaning |
|---|---|
| `Queries` | JSON array of the queries retrieval ran over |
| `Dict` | JSON map `"<document_id>_<position>"` → chunk reference |
| `Trace` | JSON array of per-query retriever nodes (+ optional rerank node) |
| `Timings` | `{transformation_ms, retrieval_ms, generation_ms, total_ms}` |
| `str` | The answer text |

A failed turn instead has `status = 4` and a single `str` output row holding
the error detail (at most 500 characters). `POST
/api/v1/generative-process/12/retry` resets it for another run with the same
input.

To re-read the configuration the answer used, `GET
/api/v1/generative-session/1` returns the materialized parameters and
`GET /api/v1/generative-session/1/parameters-history` returns every snapshot.

---

## Design decisions

| Decision | Why |
|---|---|
| Session lifecycle is delegated to a per-workflow service, not hard-coded in the endpoint | The same endpoints serve inference and RAG sessions; RAG adds prompt bindings, strict per-component validation, index cleanup and a document requirement. |
| `parameters` on the wire always use the canonical `{component, params}` reference | One shape for the API, the database and the frontend form values; the legacy `properties.params.comp` wrapper is accepted only on read. |
| Prompts are stored as slot bindings, not inside `session.parameters` | Two sessions can share a prompt row by content hash; a session-local edit becomes an immutable draft instead of rewriting other sessions. |
| `GET /parameters-history/{id}` returns diffs, not snapshots | The UI shows "what changed when"; snapshots stay available from the sibling endpoint. |
| `PATCH /{id}` takes **query** parameters | It predates the parameter endpoints; the RAG save path is the body-based `PUT /parameters`. |
| `PATCH` refuses to change a RAG `model_name` | For RAG the model *is* `generation_model.component`; changing the session column would desynchronize it from the configuration. |
| A broken stored prompt is 409, not 500 | It is a state conflict the user can fix by choosing another prompt; the list endpoint degrades to `prompt_error` instead of hiding every session. |
| `POST /rag/sessions/{id}/index` is idempotent and coalescing, and declares 202 | Callers may fire it after every change; the chunk-set signature owns the invalidation rule, so a second opinion in the endpoint could only drift. |
| Index reads and index writes are separate endpoints | `index-status` never chunks or enqueues, so the UI can poll it at 1.5 s while `index` starts work. |
| Documents are Data-module resources; RAG links them | Parsing happens once at upload; detaching or deleting a session never deletes the document, and a document still linked cannot be deleted from Data (`ON DELETE RESTRICT`). |
| Data-document creation is a two-step placeholder + job upload | Large files stream through `POST /job/`; the row exists first so the job can report progress and be retried, and the batch endpoint can create a folder atomically. |
| Prompt library delete has two explicit modes | Deleting sessions is irreversible; `detach` keeps them with a draft copy and is the safe default the UI emphasises. |
| Enqueue marks the job delivered before putting it in the queue | The entity's status is `DELIVERED` even if the queue is momentarily down, which is what the chat poller expects. |
| No pagination | The module's lists are small (one user's sessions, prompts, documents); every caller asks for the whole list and filters client-side. |

## Sharp edges

- **Two RAG 409 shapes look alike.** Prompt delete and document delete return
  `detail` as an object (`{detail, sessions[, notebooks]}`); every other 409
  returns a string. A client that assumes `detail` is a string will show
  `[object Object]`.
- **`PATCH /generative-session/{id}` can answer 304**, which many HTTP clients
  treat as "not modified" and skip the body. It carries a `detail` string but
  no payload.
- **`POST /generative-session/` can fail *after* the session row is flushed**
  (prompt materialization, bindings). The transaction rolls back, but the id
  the client would have received is not reusable.
- **`POST /rag/sessions/{id}/index` returns 202 even when it did nothing.**
  Check the body (`status`) rather than the code.
- **`index_job_id` is a pointer, not the truth.** A stale id resolves to
  nothing; the queue's `task_copy` is authoritative.
- **`PUT /parameters` merges shallowly.** Sending
  `{"retriever_model": {...}}` replaces the whole reference; partial nested
  edits must send the complete `params` object.
- **`is_unchanged` can record an update as unchanged** when the configuration
  compares equal and the prompt bindings preview matches; the response then
  reports the stored state, not the sent one.
- **The model download gate is duplicated** at session create (409) and at
  run time (`JobError`), and the frontend also gates Create client-side. A
  model can be selected while downloaded and deleted afterwards.
- **`GET /generative-process/{id}` does not tolerate a missing task.** The
  session's task class is instantiated to transform input/output; an
  unregistered task raises rather than returning a 404.
- **`POST /generative-process/` does not check model availability.** A turn
  can be created for a model that was deleted from disk; the job then fails
  and stores the error on the turn.
- **Document content/outline/source all require `FINISHED`.** A `NOT_STARTED`
  row (placeholder created seconds ago) answers 409, not an empty page.
- **Deleting a document while it is queued or parsing is a 409**, and
  cancelling the job moves it to `ERROR`, after which deletion works.
- **`DELETE /job/all` reports only a count.** It skips terminal jobs, so the
  count is not "all jobs in the list".
- **`GET /job/changes` swallows its own failures** into a 200 with `error` and
  an empty list; a poller must inspect `error`.

## Where to change what

| Change | File |
|---|---|
| Add or alter a session endpoint | `DashAI/back/api/api_v1/endpoints/generative_session.py` |
| Change session request validation | `DashAI/back/api/api_v1/schemas/generative_session_params.py` |
| Change per-workflow session behaviour | `DashAI/back/services/workflows/RAG_workflow_session_service.py` (and `base.py`) |
| Change the job a workflow runs | `JOB` in the service class and `_SERVICES` in `DashAI/back/services/workflows/__init__.py` |
| Add a RAG helper endpoint or response key | `DashAI/back/api/api_v1/endpoints/rag.py` |
| Change index-status semantics | `DashAI/back/services/RAG/index_status_service.py` |
| Change index start/coalescing | `rag.py` (`start_session_indexing`) and `DashAI/back/services/RAG/index_job_service.py` |
| Change prompt endpoint rules | `DashAI/back/api/api_v1/endpoints/prompts.py` and `DashAI/back/services/RAG/prompt_service.py` |
| Change prompt request bodies | `DashAI/back/api/api_v1/schemas/RAG_prompt.py` |
| Change document endpoints | `DashAI/back/api/api_v1/endpoints/data_documents.py` and `DashAI/back/api/api_v1/schemas/data_documents_params.py` |
| Change document upload validation | `DashAI/back/services/documents/document_batch_service.py` |
| Change job enqueue or polling | `DashAI/back/api/api_v1/endpoints/jobs.py` |
| Change process retry/reset | `DashAI/back/api/api_v1/endpoints/generative_process.py` |
| Change error text or status mapping | the endpoint's `except` ladder; service exceptions live in `DashAI/back/services/workflows/base.py` and `DashAI/back/services/RAG/exceptions.py` |
