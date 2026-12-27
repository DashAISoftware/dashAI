# Jobs and Model Lifecycle

A chat turn and an indexing run are background jobs. This page describes how a
turn is dispatched to the right job class, what `RAGJob` and `RAGIndexJob`
actually do, how the LLM objects they use are loaded and released, how the
model cache keeps a model warm between turns, and how a session travels in and
out of DashAI as a `.dashai` package.

Sources of truth:

- `DashAI/back/job/generative_job.py`
- `DashAI/back/job/RAG_job.py`
- `DashAI/back/job/RAG_index_job.py`
- `DashAI/back/job/base_job.py`
- `DashAI/back/job/generative_failure.py`
- `DashAI/back/services/workflows/__init__.py`
- `DashAI/back/services/RAG/llm_service.py`
- `DashAI/back/services/RAG/retrieval_llm_service.py`
- `DashAI/back/models/lazy_llm.py`
- `DashAI/back/dependencies/model_cache.py`
- `DashAI/back/generative_package/export.py`
- `DashAI/back/generative_package/load.py`
- `DashAI/back/dependencies/database/models.py`

Related pages: [Backend Architecture](./02-backend-architecture.md),
[End-to-End Execution Flow](./04-execution-flow.md),
[REST API Reference](./15-rest-api-reference.md),
[Database Schema](./17-database-schema.md).

## Workflow job dispatch

A turn is dispatched by **workflow**, not by task. The process row names only
the session; the session names the workflow.

```
POST /api/v1/job/  job_type="GenerativeJob"  kwargs={"generative_process_id": id}
        │
        ▼
GenerativeJob.run()
  open a short-lived DB session
  process = GenerativeProcess(id)
  session = GenerativeSession(process.session_id)
  workflow_name = session.workflow_name
        │
        ├─ job_name_for(workflow_name) == "GenerativeJob"
        │     → run the inference path in this instance
        │
        └─ otherwise: resolve the job class in the registry,
              close the DB session, then run it inside the model-cache
              job scope
```

### The mapping

`DashAI/back/services/workflows/__init__.py` holds one registry:

```python
_SERVICES = {
    RAG_WORKFLOW_NAME: RAGWorkflowSessionService,
}

def job_name_for(workflow_name: str) -> str:
    return _SERVICES.get(workflow_name, WorkflowSessionService).JOB
```

`WorkflowSessionService.JOB = "GenerativeJob"`;
`RAGWorkflowSessionService.JOB = "RAGJob"`. Therefore:

| `session.workflow_name` | Session service | Job |
|---|---|---|
| `"RAGWorkflow"` | `RAGWorkflowSessionService` | `"RAGJob"` |
| `"InferenceWorkflow"` | `WorkflowSessionService` (default) | `"GenerativeJob"` |
| any other registered workflow without a service | `WorkflowSessionService` | `"GenerativeJob"` |
| an unregistered workflow | n/a | `GenerativeJob` refuses it (below) |

`GenerativeJob.run()` (`DashAI/back/job/generative_job.py`) performs the
hand-over explicitly:

1. Open `session_factory()` and load the process and its session.
2. If `session.workflow_name not in component_registry`:
   `process.set_status_as_error()`, commit, and raise
   `JobError("Workflow '{name}' is not registered.")`.
3. `job_name = job_name_for(session.workflow_name)`.
4. If `job_name != type(self).__name__` (anything other than `"GenerativeJob"`):
   - if the job name is not in the registry:
     `process.set_status_as_error()`, commit, and raise
     `JobError("Job '{name}' is not registered.")`;
   - resolve `component_registry[job_name]["class"]` and instantiate it with
     the **same kwargs**: `job_class(**self.kwargs)`, i.e.
     `RAGJob(generative_process_id=...)`.
5. Close the session **before** running the workflow job. The docstring is
   explicit: the workflow's job opens its own sessions and must not inherit a
   connection held open for the whole turn.
6. `with get_model_cache().job_scope():` run the delegated job and return.

The delegated job's exception is not caught here. `RAGJob` marks its own
process failed (`_fail` → `fail_process`) and re-raises, so the turn still ends
`ERROR` with its detail stored. `GenerativeJob` only wraps the call in the
model-cache scope, which discards cache entries on an exception.

### What `GenerativeJob` still runs itself

The inference path (reached when the workflow maps to `GenerativeJob`) is a
complete plain-chat turn, unchanged from the generic generative module:

1. Load process and session; failures store
   `"Error retrieving generative process."` / `"Error retrieving generative session."`.
2. Resolve `session.model_name`; `REQUIRES_DOWNLOAD` and not downloaded →
   `JobError("Model {name} is not downloaded. Download it before use.")`.
3. If the model class is `CACHEABLE`, acquire it from the model cache under
   slot `"llm"` (`cache.acquire("llm", cache_key(...), ..., on_miss=...)`), then
   `set_generation_params(**validated_generation_params(...))`. Otherwise clear
   the slot and build it directly.
4. Instantiate `session.task_name` and prepare the input, with history when
   `task_class.USE_HISTORY`.
5. `set_status_as_started()`, commit.
6. `model.generate_result(input_data)` → `result.to_outputs()` →
   `task.process_output(output, images_path=config["IMAGES_PATH"])`; each
   output must be a `(data, type)` pair; write `ProcessData(is_input=False)`
   rows and `generation_metadata`; `set_status_as_finished()`.
7. On any stage failure: `fail_process(...)` with a fixed message, then
   `JobError`. Cleanup (drop the model, release frames, `gc.collect()`,
   `torch.cuda.empty_cache()`) runs after the `except` block, then the original
   failure is re-raised.

### The legacy `RAGTask` import path

There is no `RAGTask` class any more, and no job is registered under that
name. The string survives in exactly two places:

- `DashAI/back/generative_package/load.py`
  (`LEGACY_RAG_TASK = "RAGTask"`), where `_upgrade_session` converts an old
  package: a session with no `workflow_name` and task `RAGTask` becomes
  `workflow_name="RAGWorkflow"`, `task_name="TextToTextGenerationTask"` and
  `model_name = parameters["generation_model"]["component"]` (falling back to
  the stored model name). Any other legacy file becomes `InferenceWorkflow`.
- migration `a7f3c9e2d5b8_generative_sessions_get_workflows.py`, which performs
  the same conversion in the database: sessions stored as task `RAGTask` with
  the placeholder model `RAGPipeline` become text-to-text sessions run by
  `RAGWorkflow`, and each parameter-history entry gets the generator it used.

A package imported through this path is then a normal `RAGWorkflow` session.

## `RAGJob`

`class RAGJob(BaseJob)` in `DashAI/back/job/RAG_job.py`.

### Flags and kwargs

| Item | Value |
|---|---|
| `TYPE` | `"Job"` (inherited) |
| `ISOLATED` | `True` (inherited, not overridden) |
| `RESETS_WORKER` | `False` (inherited) |
| `USES_MODEL_CACHE` | `True` (set here) |
| Required kwargs | `generative_process_id` |
| `on_cancel` | not overridden (default no-op) |

`run()` raises `JobError("RAGJob requires 'generative_process_id' in
kwargs.")` before any DB work when the id is missing.

`BaseJob.__init__(**kwargs)` merges a nested `kwargs` dict:

```python
job_kwargs = kwargs.pop("kwargs", {})
self.kwargs = {**kwargs, **job_kwargs}
```

so both `RAGJob(generative_process_id=1)` and
`RAGJob(kwargs={"generative_process_id": 1})` work.

Status hooks:

- `set_status_as_delivered()`: loads the process; missing →
  `JobError("Generative process {id} does not exist in DB.")`; sets delivered,
  commits. (Unlike `GenerativeJob`, it does not clear `progress` here.)
- `set_status_as_error()`: tolerant: a missing id logs a warning and returns;
  a missing process returns; otherwise sets `ERROR` and clears `progress`; DB
  errors are logged, not raised.
- `get_job_name()`: `"RAG: {session.name}"`, else
  `"RAG Process #{id}"`, else `"RAG Process"`; exceptions are logged and the
  fallback returned.

### Lifecycle: two DB sessions around inference

```python
component_registry = di["component_registry"]
session_factory = di["session_factory"]
config = di["config"]
require kwargs["generative_process_id"]

model = None
failure = None
try:
    model, input_data, process_id, workflow = self._run_setup(...)   # DB session 1
    output = self._run_generation(session_factory, model, input_data, process_id)
    self._run_save(session_factory, workflow, output, process_id, config)  # DB session 2
except BaseException as error:
    failure = error

model = None
_release_run_resources(failure)      # frames → gc.collect() → CUDA empty_cache()
if failure is not None:
    raise failure
```

Reasons, verbatim in the code: "Uses two separate DB sessions to avoid holding
a connection open during LLM inference (which may take minutes)", and "while a
failure is propagating its traceback still pins the model (and the half-built
pipeline), so cleanup must run after the except block."

### Stage 1: setup

`_run_setup` wraps `_prepare_turn` and maps failures:

- `JobError` → `_fail(error)` then re-raise the same error;
- any other `Exception` → `_stage_error("Error during RAG pipeline setup", e)`
  (logs the traceback, truncates the message), `_fail(error)`, raise from `e`.

`_prepare_turn(db, registry, config, process_id)`:

1. `_load_turn_rows`: the process must exist
   (`"Generative process {id} not found in DB."`), its session must exist
   (`"Session {id} not found in DB."`), and the session must be RAG:
   `"Session {id} is run by {workflow}, not RAGWorkflow."`.
2. `_build_turn_pipeline`: materialize prompts, whitelist parameters, build
   the `RAGPipelineConfig`, call `SetupService.build_pipeline`, and clean up
   after a rebuild (see below).
3. `input_data = process.input`: the `selectin`-loaded input `ProcessData`
   rows.
4. Instantiate the task (`registry[session.task_name]["class"]()`) and the
   workflow (`registry[session.workflow_name]["class"]()`) fresh per turn.
5. `_load_history`.
6. `input_data = task.prepare_for_task(input_data, history=history)`.
7. `process.set_status_as_started()` (`status = STARTED`,
   `start_time = now`), `process.set_progress(None)`, commit. This commit is
   what publishes the turn to the UI before generation starts.

History (`_load_history`) reads processes of the same session with
`status == RunStatus.FINISHED` and `id < process_id`, ordered by id. For each,
`task.extract_message_from_output(prior.output)` returns the first `str` row
anywhere in the output, or `None`; `None` is skipped with a debug log
("Skipping process %d from history: no %r output row."). Each pair is
`(prior.input[0].data, message)`. The invariant: "A retried turn keeps its
place in the conversation (#969), so later turns are not its history. Each
prior answer is resolved by its row type, not its position, and a finished
process with no message row is skipped."

### How the pipeline is built for the turn

`_build_turn_pipeline`:

1. A session with `parameters is None` →
   `JobError("Session {id} has no stored parameters.")`.
2. `PromptService(db, registry).materialize_session_parameters(session.id,
   dict(session.parameters))` writes the bound prompts back into the
   configuration.
3. Whitelist: `_RAG_PARAM_KEYS = RAG_PARAM_KEYS | RAG_OPTIONAL_MODEL_KEYS`,
   i.e. `{documents, prompt, chunking_model, retriever_model,
   generation_model, query_transformation}`. Any extra stored key is logged at
   debug and dropped by `filter_pipeline_params`, never fatal.
4. `RAGPipelineConfig.from_kwargs(db=..., component_registry=...,
   session_id=..., env_RAG_path=config["RAG_PATH"], **clean_params)`, which raises
   `RAGPipelineConfigError` on missing/extra keys or malformed refs.
5. `footprint_before = capture_index_footprint(db, session.id)` and
   `SetupService(db, registry, config["RAG_PATH"]).build_pipeline(...)`.
6. `_run_cleanup_if_rebuilt`: capture the footprint again; if it is unchanged
   and `has_stale_index_rows(...)` is false, return; otherwise
   `run_post_index_cleanup(db, registry, session_id,
   model.retriever.get_id(), config["RAG_PATH"], _reranker_root_id(model))`.
   The comment: "The build reuses the stored index unless its configuration
   changed. Only a build that created rows can leave stale ones behind."
7. `_reranker_root_id(model)` returns
   `model.query_transformation.reranker.get_id()` when the stage and its
   reranker exist, else `None`.

`build_pipeline` is `build_index` plus LLM, prompt and the optional
transformer (see [Backend Architecture](./02-backend-architecture.md)).
Indexing is content-addressed, so an already-indexed session is a cache hit.

### Stage 2: generation (no DB session)

`_run_generation` builds
`reporter = _make_progress_reporter(session_factory, process_id)` and calls:

```python
output = model.generate(input_data, progress_callback=reporter)
```

Any exception → `_stage_error("Error during RAG pipeline execution", e)`,
`_fail(error)`, raise from `e`.

### Stage 3: save

`_run_save` calls `_save_turn_output`, which:

1. Loads the process; missing →
   `JobError("Generative process {id} not found when saving output.")`.
2. `output_data = workflow.process_output(output,
   images_path=config["IMAGES_PATH"])`. For RAG the workflow ignores
   `images_path` and returns five rows.
3. Each item must be a `(data, type)` tuple, else
   `JobError("Output from task must be a list of tuples (data, type).")`.
   Rows are `ProcessData(data=..., data_type=..., process_id=...,
   is_input=False)`; commit **rows first**.
4. `db.refresh(process)`; `set_progress(None)`; `set_status_as_finished()`
   (`end_time = now`); commit.

Two commits, so the answer is visible even if the status write fails
*(derived from the ordering)*.

### Progress reporter

`_make_progress_reporter(session_factory, process_id)` returns a closure. Each
call:

1. opens a short-lived session,
2. loads the process,
3. **returns without writing unless `process.status == RunStatus.STARTED`**
   ("a late event cannot revive progress on a terminal … process"),
4. `process.set_progress(progress)` and commits.

Every failure is logged as a warning and swallowed: "A transient DB error must
never fail the chat turn". The guard lives here because the pipeline
"deliberately does not catch reporter exceptions".

Payload shapes (`RAG_constants.py`):

```
{"stage": "transforming"}                             # only with a transformer
{"stage": "retrieving", "queries": ["q1", "q2"]}       # resolved queries
{"stage": "generating"}                                # before the prompt is built
# optional decoration on LLM-backed stages:
{"stage": ..., "message": "...", "justification": "..."}
```

Stage values: `transforming`, `retrieving`, `generating`; the constants also
define `loading_model`, which `GenerativeJob` writes on a cache miss while
loading the generation model. The optional keys are omitted entirely when the
model says nothing, so the stage-only payloads are unchanged. Agentic
retriever narrative updates omit `queries` because a retriever only knows the
single query it is working on. `progress` is cleared on finish and on error.

### Failure, truncation and cleanup

- `_fail(error)` opens a session, loads the process and calls
  `fail_process(db, process, str(error))`.
- `fail_process` (`DashAI/back/job/generative_failure.py`):
  1. returns immediately when the process is `None`;
  2. `db.rollback()` first: "a failed database call leaves the session
     unusable until rolled back, and nothing pending at a failure point is
     worth keeping";
  3. `detail = f"{message} {cause}"` when a cause is given;
  4. truncates to `ERROR_DETAIL_MAX_LENGTH = 500`
     (`detail[:497] + "..."`);
  5. `set_status_as_error()`, `set_progress(None)`;
  6. appends `ProcessData(data=detail, data_type="str", is_input=False)`;
  7. commits.
  The chat renders that row in the failed turn's error bubble (#969); the
  traceback itself stays in the log.
- Job-boundary truncation: `_JOB_ERROR_DETAIL_MAX_CHARS = 2000`, applied by
  `_job_error` with a trailing `…`. So an error can be 2000 characters on the
  process and 500 in the stored row.
- Stage prefixes: `"Error during RAG pipeline setup"`,
  `"Error during RAG pipeline execution"`,
  `"Error processing and saving RAG generation output"`.
- `_release_run_resources(failure)`:
  `_release_frames(failure)` → `gc.collect()` → `_empty_accelerator_cache()`
  (best-effort `torch.cuda.empty_cache()`; a missing torch or a failed clear
  "must never replace the failure that ended the job").
  `_release_frames` walks `__cause__`/`__context__` and calls
  `traceback.clear_frames` on each traceback, keeping file/line information so
  logging still works; without it the persistent worker would keep model
  weights alive through the frames.

### Status transitions

`RunStatus` (`DashAI/back/core/enums/status.py`): `NOT_STARTED = 0`,
`DELIVERED = 1`, `STARTED = 2`, `FINISHED = 3`, `ERROR = 4`, `CANCELLED = 5`.

```
insert            NOT_STARTED   (GenerativeProcess default)
POST /job/        DELIVERED     (job.set_status_as_delivered(), delivery_time)
setup commit      STARTED       (start_time)
save commit       FINISHED      (end_time)
failure           ERROR         (fail_process, error detail row, progress cleared)
cancel            CANCELLED     (set_status_as_cancelled(), user cancel path; clears progress)
retry             NOT_STARTED   (output rows deleted, all times/progress/metadata cleared)
```

### Retry

`POST /api/v1/generative-process/{id}/retry` accepts `ERROR` and `CANCELLED`
(409 otherwise). It keeps the id, the input and the conversation position,
deletes every non-input `ProcessData` (the error detail), clears
`delivery_time`, `start_time`, `end_time`, `progress` and
`generation_metadata`, and returns the process. The client re-enqueues the
same `generative_process_id`. Because history is `id < process_id`, the retried
turn still sees the turns that preceded it and not the ones that came after.

### Cancellation and kill

`RAGJob` does not override `on_cancel()` (default no-op). When the user cancels,
the queue calls the job's `set_status_as_cancelled()`, which writes `CANCELLED`
on the process and clears its `progress`. When the job fails or is killed without
a user cancel, the queue calls `set_status_as_error()`, which writes `ERROR`.
Because setup and save are separate committed stages, these status hooks are the
writers that move a turn out of `STARTED` on a cancel path.

## `RAGIndexJob`

`class RAGIndexJob(BaseJob)` in `DashAI/back/job/RAG_index_job.py`.

The module docstring states the motivation: "The chat job indexes lazily, as a
side effect of answering the first message, which makes that message pay for
the whole chunking and embedding run. This job does the same work up front,
when a document is uploaded, or when a configuration change invalidates the
index, so the chat stays fast and the progress is something the user can
actually watch."

Flags:

- `ISOLATED` stays `True`: "this loads embedding models, and the subprocess
  boundary is what frees their memory once the job is done".
- `RESETS_WORKER` is not set.
- No model-cache flag; the indexing job "deliberately never builds the
  generation model: indexing must not load LLM weights it will not use."

Hooks:

- `set_status_as_delivered()`: logs only. "Indexing has no entity: the index
  *is* the chunk and retriever rows, so there is nothing to move, and the
  endpoint does not call it."
- `set_status_as_error()`: logs only and must never raise, because the queue
  calls it on cancel, kill and delete. There is no status column to write; the
  queue keeps the error in `task_copy`, which is what the index-status
  endpoint reports.
- `get_job_name()`: `"Indexing: {session.name}"`, else
  `"Indexing session #{id}"`, else `"Indexing documents"`.

### `run()`: exact steps

```
di["component_registry"], di["session_factory"], di["config"]
require kwargs["session_id"]
    else JobError("RAGIndexJob requires 'session_id' in kwargs.")

with session_factory() as db:
    session = db.get(GenerativeSession, session_id)
        missing -> JobError("Session {id} not found in DB.")
    session.parameters is None
        -> JobError("Session {id} has no stored parameters.")
    raw_params = PromptService(...).materialize_session_parameters(session_id, parameters)
    clean_params = filter_pipeline_params(raw_params, RAG_PARAM_KEYS)
    not (clean_params.get("documents") or [])
        -> JobError("Session {id} has no documents to index.")
    SessionValidationService(...).validate_stored_retriever(clean_params)
        ValueError -> JobError(str(e))
    pipeline_config = RAGPipelineConfig.from_kwargs(..., **clean_params)
    result = SetupService(...).build_index(pipeline_config,
                                           progress=self.report_progress)
    try:
        return _cleanup_and_summarize(...)
    finally:
        SetupService.release_index(result)
except JobError:
    self.set_status_as_error(); raise
except Exception as e:
    log.exception(e); self.set_status_as_error()
    raise JobError(f"Error indexing session {session_id}.") from e
finally:
    import torch; if cuda available: torch.cuda.empty_cache()
    gc.collect()
```

**The whitelist is required keys only** (`RAG_PARAM_KEYS`, no
`RAG_OPTIONAL_MODEL_KEYS`), so a `query_transformation` reference is dropped
before `RAGPipelineConfig` is built and the reranker stage is never configured
by the index job.

### What `build_index` writes

`SetupService.build_index` (`DashAI/back/services/RAG/setup_service.py`):

1. `report(0.02, "Preparing the index")`; get or create the `rag_pipeline`
   row for the session.
2. `report(0.08, "Loading documents")`; `DocumentService.load(config.documents)`.
3. `ChunkingService.get_or_create_chunk_set(session_id, documents,
   {"chunking_model": {"component", "params"}})`: identity by SHA-256
   signature.
4. `report(0.20, "Splitting documents into chunks")`;
   `ChunkingService.create(...)` persists chunk files and
   `rag_chunking_model` / `rag_chunk_set_document` rows.
5. `report(0.45, "Building the retriever")`;
   `RetrieverSetupService(...).setup(component, params)` writes
   `rag_retriever` (+ sparse/dense detail rows, embedding matrices,
   `rag_retriever_chunk_set`).
6. `_build_reranker(...)`: `report(0.85, "Building the reranker")` only when
   the transformation stage declares a `reranker`; a non-`ChunkScorer`
   reranker or non-dict params raises `RAGTransformationConfigError`.
7. `_clear_reindex_flag(session_id)` (clears `needs_reindex`),
   `report(1.0, "Index ready")`, and returns an `IndexResult`:
   `pipeline_id`, `chunk_set_id`, `documents`, `chunking_model_id`,
   `chunking`, `retriever`, `total_chunks`, `reranker` (None or a
   `RetrieverSetupResult`).

`IndexResult`'s docstring: "Deliberately holds no generation model… this is
the widest result a caller can get without one."

### Cleanup, return value, partial failure

`_cleanup_and_summarize` reads `chunk_set_id`, `total_chunks`,
`root_bridge_id = result.retriever.db_record_id` and
`reranker_bridge_id = result.reranker.db_record_id` **before** cleanup (which
may roll the session back), calls `run_post_index_cleanup(db, registry,
session_id, root_bridge_id, rag_path, reranker_bridge_id)`, logs a debug line
and returns:

```python
{"chunk_set_id": int, "total_chunks": int}
```

The return value is stored by the queue as the task result; callers read the
index through `IndexStatusService`, not through the job. A cleanup failure is
logged by the cleanup service and never fails the job, "since the index is
complete by now".

Progress comes from `BaseJob.report_progress(fraction, message)`, which clamps
0–1, multiplies by 100, and calls
`di["job_queue"].report_progress(huey_id, progress, message)`; it is a no-op
without `kwargs["huey_id"]` (immediate/test mode) and never raises.

Retry/resume: every step is content-addressed, so re-running after a failure
reuses whatever already exists; there is no checkpoint. Partial failure:
`build_index` closes the reranker and the retriever before propagating, "so a
failed run leaves nothing loaded"; already-written rows and folders remain and
are reused or cleaned by the next successful build. `release_index(result)`
always runs before the outer `finally` that frees CUDA and calls
`gc.collect()`.

### Sharp edge in the index job

The outer `finally` does a bare `import torch` (`RAG_index_job.py`). If torch
cannot be imported, the `ImportError` raised there replaces the original
failure. `RAGJob` avoids this with the try/except inside
`_empty_accelerator_cache`. This is the one place where a cleanup step can mask
the real error.

## `GenerativeProcess` and `ProcessData`

`generative_process` (`DashAI/back/dependencies/database/models.py`):

| Column | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `created` | DateTime | default `datetime.now` |
| `last_modified` | DateTime | default now, `onupdate=now` |
| `session_id` | FK `generative_session.id` | `ON DELETE CASCADE`, not null |
| `status` | Enum(`RunStatus`) | not null, default `NOT_STARTED` |
| `delivery_time` | DateTime nullable | set by `set_status_as_delivered` |
| `start_time` | DateTime nullable | set by `set_status_as_started` |
| `end_time` | DateTime nullable | set by `set_status_as_finished` |
| `progress` | JSON nullable | live stage payload, cleared on finish/error |
| `generation_metadata` | JSON nullable | usage, finish reason, non-text parts |

Relationships `input` and `output` are two `ProcessData` views filtered by
`is_input`, `lazy="selectin"`, ordered by `ProcessData.id`.

`process_data`:

| Column | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `data` | String | not null |
| `data_type` | String | not null |
| `process_id` | FK `generative_process.id` | `ON DELETE CASCADE`, not null |
| `is_input` | Boolean | **default `True`** |

A row is one modality payload of one turn. A new turn gets one input row per
form item; a finished RAG turn gets five output rows in pipeline order:

| Order | `data_type` | `data` layout |
|---|---|---|
| 1 | `Queries` | JSON array of the queries retrieval ran over (`[input_message]` when the transformation stage is off) |
| 2 | `Dict` | JSON object `{"<document_id>_<position>": ChunkReference}` |
| 3 | `Trace` | JSON array, one node per query `{"query", "retriever"}`, plus an optional trailing `{"stage": "rerank", "reranker"}` |
| 4 | `Timings` | JSON object `{"transformation_ms", "retrieval_ms", "generation_ms", "total_ms"}`, milliseconds |
| 5 | `str` | The answer text |

`ChunkReference.to_dict()` pins the `Dict` value shape:

```json
{"document_id": 3, "document_name": "report.pdf",
 "document_position": 17, "text": "...", "page": 4,
 "source_positions": [12, 13]}
```

Trace chunk references are keyed with the same
`"<document_id>_<position>"` strings, from the shared `trace_utils.chunk_ref`
helper, so the UI can join the two rows.

Reading back: `task.process_output_from_database(p["output"])` /
`process_input_from_database(p["input"])` transform the ORM rows for the API.
The task's `extract_message_from_output` finds the first `str` row wherever it
sits, which is why a five-row RAG output folds into history like a plain
answer.

A failed turn has `status = ERROR`, a cleared `progress`, and exactly one
non-input row: `data_type="str"`, the truncated detail.

## Lazy LLM lifecycle

Every RAG stage LLM is a `LazyLLM` proxy: the query-transformation model, the
retriever's evaluation model and the generation model. Their configuration is
resolved, hashed, persisted and schema-validated during assembly; the real
backend is constructed on first use and released when the stage ends.

### `LazyLLM`

`DashAI/back/models/lazy_llm.py`:

- Subclasses `TextToTextGenerationTaskModel`; deliberately skips the abstract
  base `__init__` and owns no backend state until the factory runs.
- Fields: `_factory`, `_label`, `_supports_function_calling`, `_release`,
  `_model`.
- `is_loaded`: whether the real model is constructed and not closed.
- `_ensure_model`: builds through the factory on first use and type-checks the
  result (`TypeError` naming the label when it is not a
  `TextToTextGenerationTaskModel`).
- `generate(prompt)` and `generate_function_call(messages, functions)` delegate
  and therefore load on first call.
- `supports_function_calling()` returns the flag captured at proxy creation and
  never loads the model.
- `close()`:
  1. keeps the model locally, sets `_model = None`;
  2. if absent, returns (idempotent);
  3. uses `_release(model)` when given (hand back to the model cache) or calls
     the model's own `close()`;
  4. swallows and logs every error, "so cleanup cannot mask the error that
     ended the stage";
  5. drops the bound `close` method, deletes the local reference, `gc.collect()`,
     then `torch.cuda.empty_cache()` when available (best-effort).
- `__getattr__` delegates any public attribute to the real model, loading it on
  first access; private names raise `AttributeError` so proxy internals cannot
  recurse.
- `__repr__` reports `label` and `loaded` without constructing the model.

### `LLMService.get_or_create_lazy`

`DashAI/back/services/RAG/llm_service.py`:

1. `normalize_params(params)`.
2. `build_parameters_hash({"__class__": component_name, **sorted_params})`:
   SHA-256; the class name is part of the hash so two LLM components with the
   same parameters get distinct rows.
3. Look up `(class_name, parameters_hash)` in `rag_generation_model`.
4. Validate: registered component (`RAGComponentNotFoundError`), subclass of
   `TextToTextGenerationTaskModel` (`RAGGenerationModelError`), and
   `SCHEMA(**params)`: for a stored row the *stored* parameters are validated
   too, because they may predate a schema change.
5. If missing, the record is committed **before** any construction; a bad
   configuration therefore leaves no row, and a later load failure leaves the
   valid row for reuse.
6. Build the factory/release pair and return
   `LLMServiceResult(db_record_id, model=LazyLLM(...))`.

The factory (`_build_lazy_factory`) captures `class_name` and `params`:

- Outside a job scope, or for a non-`CACHEABLE` class, it builds a fresh model
  (`RAGModelsFactory(registry).create_llm(...).model`) and returns it with no
  release hook, so `LazyLLM.close()` closes it directly.
- Inside a job scope with a `CACHEABLE` class, it splits load vs generation
  parameters (`split_params`), acquires the `"llm"` cache slot with
  `cache_key(model_class, load_params)`, applies
  `validated_generation_params(...)` to the possibly reused object, and returns
  a release hook that hands the entry back to the cache.

`RetrievalLLMService` (`retrieval_llm_service.py`) inherits the same class with
`db_model=RAGRetrievalModel` and `result_class=RetrievalLLMServiceResult`: the
agentic retrievers' evaluation LLM is a distinct role and is persisted in its
own `rag_retrieval_model` table, deduplicated by the same hash rules.

### Per-stage load and release

The pipeline (see [Backend Architecture](./02-backend-architecture.md)):

- **Transformation**: `_resolve_queries` loads the transformer's LLM if the
  technique needs it; `query_transformation.close()` runs once
  `transformation_ms` has been taken.
- **Retrieval**: the retriever's evaluation LLM loads on its first query;
  `retriever.close()` runs once `retrieval_ms` has been taken. Composite
  retrievers close every child, and agentic retrievers close their own
  evaluation LLM before delegating to the base.
- **Generation**: the generation LLM loads on `_generate_answer` and is closed
  once `generation_ms` (and `total_ms`) have been taken.

An outer `finally` releases all three again as a safety net, so an early
failure cannot leak a loaded model. Releases are idempotent and suppress
cleanup errors, so teardown never masks the stage failure. The proxies survive
the call: closing drops the real backend, and the next stage or turn
reconstructs it.

Peak memory is the largest **top-level** stage model, not the sum of the
three: the generation model, the retriever's evaluation model and the
transformer are never resident simultaneously. A nested agentic retriever can
still keep its parent and child evaluation models live together (a known
limitation).

Timing semantics: stage timings include the first-use model construction inside
that stage and exclude that stage's teardown; `total_ms` includes all
teardowns.

## Model cache and pinning

`DashAI/back/dependencies/model_cache.py` is a process-wide, in-memory cache
that keeps generative models loaded between jobs. It is what makes consecutive
chat messages reuse the same object instead of reloading weights.

### Shape

- `ModelCache(enabled, idle_seconds, reporter=None, clock=...)`.
- One entry per **slot**. RAG and the generic job use the slot `"llm"`.
- `CacheEntry`: `slot`, `key`, `label`, `obj`, `load_params`, `cached`,
  `in_use`, `loaded_at`, `last_used`, `ram_bytes`, `gpu_bytes`.
- `cache_key(model_class, load_params)` =
  `"<module>.<qualname>:" + json.dumps(load_params, sort_keys=True, default=str)`.
- `split_params(model_class, params)` splits on the class's
  `GENERATION_PARAMS` set: load params reload the object; generation params can
  change without a reload.
- `validated_generation_params(model_class, params)` validates the full
  parameter set through `SCHEMA.model_validate` + `fill_objects`, then keeps
  the generation half: a reused object skips `__init__`, so this is where type
  coercion still happens.

### `acquire`, `release`, `job_scope`

`acquire(slot, key, build, label, load_params, on_miss=None)`:

- If caching is enabled and the slot holds an entry:
  - entry **in use** → build a private, uncached object (`cached = False`);
  - same key → reuse, mark in use, report `on_use`;
  - different key → unload the old entry with reason `params_changed`.
- Otherwise call `on_miss()` (the job uses it to write the `loading_model`
  progress stage), build, and store the entry when it is cached.

`release(entry)`:

- uncached → close the object and reclaim memory;
- cached → mark not in use, update `last_used`.

`discard(entry, reason)` unloads an entry (for example after its model
failed). `clear(reason, slot=None)` unloads every entry that is not in use.
`evict_idle()` unloads entries unused for longer than `idle_seconds`.

`job_scope()` is a thread-local context manager that records every entry
acquired inside it:

- on an exception, every acquired entry is **discarded** (unloaded);
- on exit, entries still in use are released;
- `in_job_scope()` tells callers whether to use the cache at all.

Both jobs use it: `GenerativeJob` wraps both the delegated workflow job and its
own inference path in `get_model_cache().job_scope()`, and
`_build_lazy_factory` checks `in_job_scope()` before acquiring.

`prepare_cache_for_job(job, cache)` unloads cached models before a job that
does not set `USES_MODEL_CACHE` (reason `other_job`), so an embedding/index job
does not run with an LLM still pinned.

The singleton reads `MODEL_CACHE_ENABLED` and `MODEL_CACHE_IDLE_SECONDS` from
`DefaultSettings`, then from `di["config"]` when available. `reset_model_cache()`
discards every entry (reason `reset`) and drops the singleton.

Pinning summary:

| Job | `USES_MODEL_CACHE` | Effect |
|---|---|---|
| `RAGJob` | `True` | Generation LLM stays in slot `"llm"` between turns when enabled. |
| `GenerativeJob` | `True` | Same for the inference path; also wraps the delegated `RAGJob`. |
| `RAGIndexJob` | unset (False) | `prepare_cache_for_job` clears the cache; indexing loads embedding models, which are not cached here. |
| Other jobs | unset | Clear the cache before running. |

## Download gates

Three layers check that a component's weights are present:

1. **Session create** (`POST /generative-session/`): a `REQUIRES_DOWNLOAD`
   model that is not downloaded is a 409
   `"Model {name} must be downloaded before use."`; nested component refs that
   need a download are a 409
   `"These components must be downloaded before use: {names}."` (checked after
   the workflow filled defaults, so it sees the final configuration).
2. **Run time** (`GenerativeJob`): `REQUIRES_DOWNLOAD` and
   `not model_class.is_downloaded()` →
   `JobError("Model {name} is not downloaded. Download it before use.")`,
   stored on the turn.
3. **Index job**: loaders and embedding models may themselves need a download;
   their failures surface as the job's `JobError` and the process `job.error`.
   Document upload has its own gate: a `DocumentDataLoader` that requires a
   download is a 409 at `POST /documents/` / `/batch`.

`registry.refresh_download_status(name)` reconciles against the filesystem so a
model downloaded after startup (in the worker) is recognised without an API
restart. The frontend also gates Create on the model's `downloaded` flag and
credentials, but the backend checks are authoritative.

## Failure classes

| Failure | Where | Carrier |
|---|---|---|
| `JobError` | any job stage | queue task error, and for turns a stored `str` output row via `fail_process` |
| `WorkflowSessionError(ValueError)` | workflow session service | 400 at the endpoint |
| `WorkflowConflictError` | prompt collisions, unusable stored prompts | 409 |
| `WorkflowStorageError(RuntimeError)` | RAG row read/write failure | 500 |
| `RAGPipelineConfigError` | malformed/missing pipeline parameters | `JobError` inside the job, 422 in `GET configuration` |
| `RAGPromptValidationError` | bad template/parameters | 400 (or 409 in delete/read contexts) |
| `PromptConflictError` | duplicate content, draft fork | 409 |
| `PromptInUseError` | delete without `detach`/`cascade_sessions` | 409 with the sessions list |
| `DocumentBusyError` | delete while parsing | 409 |
| `DocumentInUseError` | delete a document used by sessions | 409 with sessions and notebooks |
| `DocumentNotReadyError` | attach a document that is not `FINISHED` | 409 |
| `JobQueueError` | enqueue/peek/status/cancel | 404 or 500, per endpoint |

`fail_process` is the only place a turn's failure becomes user-visible data.
Everything else either raises through the endpoint or is logged.

## Export and import of a RAG session

A session is exported as a `.dashai` file: a zip built in a temporary
directory (`DashAI/back/generative_package/export.py`).

### What the package contains

Constants:

```
GENERATIVE_FORMAT_VERSION = 1
KIND_GENERATIVE_SESSION  = "generative_session"
SESSION_ENTRY            = "generative_session.json"
MEDIA_ENTRY              = "media"
DOCUMENTS_ENTRY          = "documents"
MEDIA_TYPES              = {"Image", "Audio", "Video"}
```

- `SESSION_FIELDS = ("name", "description", "workflow_name", "task_name",
  "model_name", "parameters")`: **ids stay out**.
- `DOCUMENT_FIELDS = ("name", "file_name", "file_type", "file_hash",
  "dataloader", "dataloader_params", "converter_pipeline", "content_counts",
  "total_pages")`.
- `recipe` = `{"session": ..., "processes": [...]?, "documents": [...]?}`.
- `session["parameters"]` is the workflow service's
  `read_parameters(session)[0]`: prompts **materialized back in** as component
  references, "so the file holds their content and not catalog ids that mean
  nothing in another DashAI".
- Then `parameters["documents"] = []`: a RAG session's document ids are
  written empty because they are meaningless on import.
- Documents: every exportable document folder is copied to
  `documents/<index>`; a document is exportable when
  `status == DocumentStatus.FINISHED`, it has a `file_path`, and that path is a
  directory. Each entry is `{ref: document.id, ...DOCUMENT_FIELDS, entry}`.
- Conversation (optional): only finished processes, each
  `{"created", "start_time", "end_time", "input": [...], "output": [...]}`
  with ISO dates. A non-media row is `{"data", "data_type"}`; a media row is
  `{"data_type", "media_entry"}` with the file copied to
  `media/<n><suffix>`. A media row whose file is gone is left out.
- Manifest: `{"format_version", "kind", "versions": current_versions(),
  "plugins": plugin_distributions(provider_classes), "contents": [...],
  "info": {"session_name", "workflow_name", "task_name", "model_name",
  "message_count", "document_count", "exported_at"}}`. `provider_classes`
  resolves the workflow, task, model and every nested `{component, params}`
  reference found by `find_component_refs`.
- `export_preview(...)` returns `{"session_name", "message_count" (finished),
  "unfinished_count", "media_size_bytes", "document_count",
  "documents_size_bytes"}`.

### What import does

`DashAI/back/generative_package/load.py`:

1. **Read and verify.** Requires `manifest.json` and
   `generative_session.json`; `safe_extract`; `check_manifest(manifest,
   "generative_session", 1)` collects warnings as notes; unknown `contents`
  entries become "This file has parts this DashAI does not know and skipped:
  …". Every `SESSION_FIELD` except `workflow_name` must be present and
  `parameters` must be a dict. Conversation rows go through `_check_row`
  (media rows must resolve inside `media/`; other rows must have a `str`
  `data`). Documents go through `_check_document` (all `DOCUMENT_FIELDS` plus
   `ref` and `entry`, and `<entry>/document` must be a directory).
2. **Upgrade legacy files.** See the `RAGTask` section above.
3. **Check components.** Missing ones raise `MissingComponentError` naming the
   component and telling the user to install the plugin.
4. **Validate parameters** with "the same checks as
   `POST /generative-session/` except the download gate": workflow type, task
   subclass, model subclass, task ∈ workflow relations, model ∈ task relations,
   `service.prepare_parameters`, `model_name_from` must match or be `None`,
   `service.check_parameters`. Failures are `InvalidSessionParametersError`
   (code `invalid_parameters`).
5. **Reuse or copy documents.** `_reusable_documents` reuses a finished
   `DataDocument` with the same **`file_hash`, `dataloader`,
   `dataloader_params` and `converter_pipeline`**. Otherwise the folder is
   copied to `DOCUMENTS_PATH/<uuid>` and a new `DataDocument` is inserted with
   `status=FINISHED`, `file_path=os.path.realpath(...)` and a unique name.
6. **Insert the session** with
   `needs_reindex = is_rag and bool(document_ids)`: "The documents arrive
   parsed but never indexed here: the mark has the session page start indexing
   on open." Insert `RAGSessionDocument` links for
   `sorted(set(document_ids.values()))`, bind prompts through
   `bind_new_session` and a `client_parameters` round-trip ("makes an unusable
   prompt fail here and not on the session's first read"), and write the first
   `GenerativeSessionParameterHistory` row.
7. **Replay the conversation.** One `GenerativeProcess(session_id,
   status=FINISHED, start_time, end_time)` per entry (keeping `created` when
   present), then the `ProcessData` rows; media rows map `media_entry` to the
   new uuid filename; RAG non-media rows go through
   `remap_citations(data_type, data, citation_map)`.
8. **Remap citations.** `CHUNK_REF = ^(\d+)_(\d+)$`; `CITATION_TYPES =
   ("Dict", "Trace")`. A `Dict` value's `document_id` is replaced by the new
   id or `None`; an unmapped reference becomes
   `"missing-<old>_<pos>"` so "its citation never names an unrelated document
   here". `_remap_trace` walks dicts/lists/strings and skips the value of a
   `"query"` key.
9. **Failure** rolls back and removes every path created before the
   transaction (each under a fresh uuid) in reverse; the temp workdir is always
   removed.
10. **Return**: `{"session_id", "workflow_name", "task_name", "session_name",
    "renamed", "warnings", "message_count", "document_count",
    "reused_document_count", "needs_download": [{"name", "display_name"}]}`.

Consequences for RAG: the package carries parsed documents, not indexes;
import never indexes; `needs_reindex` drives indexing on open; prompts travel
as content, so no prompt-catalog ids cross installations; document reuse is
content-addressed by `file_hash` (plus loader configuration), so importing the
same package twice does not duplicate documents.

## Design decisions

| Decision | Why |
|---|---|
| Dispatch by workflow, with `GenerativeJob` as the generic entry point | One queue job type serves every workflow; adding a workflow means registering its service and its job, not changing the enqueue endpoint. |
| The workflow job is instantiated with the same kwargs | The process id is the only routing data a turn needs; both jobs accept `generative_process_id`. |
| The session is closed before the delegated job runs | The RAG job opens its own short sessions; inheriting an open SQLite connection for a multi-minute generation would block writers. |
| Two committed DB sessions around inference | Setup publishes `STARTED` before the model runs; save publishes the answer after. A connection is never held during generation. |
| `RAGJob` is a standalone `BaseJob`, not a `GenerativeJob` subclass | It duplicates three small status hooks instead of inheriting an inference path it never uses (see [Known Limitations](./05-known-limitations.md)). |
| Prompt materialization happens inside the job | Prompts live in `rag_session_prompt`; the pipeline config must see the same references the endpoint returns. |
| Whitelist filtering before `RAGPipelineConfig` | A stored session may carry keys a newer/older schema does not know; dropping them with a debug log is safer than failing the turn. |
| Cleanup only after a rebuild | A chat turn that reuses the index does no cleanup I/O; the footprint comparison detects an actual rebuild. |
| Progress writes require `STARTED` and swallow errors | A late event cannot resurrect a terminal turn, and a transient DB error cannot fail a chat turn. |
| Two error budgets (2000 at the job, 500 in the row) | The log gets a useful detail while the chat bubble stays readable and bounded. |
| Cleanup after the `except` block | While an exception propagates, its traceback pins the model and half-built pipeline; frames must be cleared before `gc.collect()` and `empty_cache()` can free VRAM. |
| Indexing is a separate job with no generation model | Up-front indexing keeps the first chat message fast, and the subprocess boundary frees embedding memory when it ends. |
| Index job uses required keys only | Indexing must not configure a reranker or load an LLM; the optional stage is irrelevant to chunks and embeddings. |
| Lazy LLM proxies per stage | Only one top-level stage model is resident at a time; peak memory is the largest model, not the sum. |
| Capability queries are answered without loading | The pipeline chooses the function-calling route during assembly; it must not load weights to ask. |
| The configuration record is committed before the model is built | A load failure leaves a valid, reusable configuration row; a rejected configuration leaves none. |
| Model cache keyed on load params only | Generation params can change without reloading weights; `GENERATION_PARAMS` draws the line. |
| `job_scope` discards entries on failure | A model that failed mid-generation is not handed to the next turn as healthy. |
| Export writes prompts as content and documents as folders | A package must be self-contained; catalog ids and indexes are meaningless in another installation. |
| Import marks RAG sessions `needs_reindex` instead of indexing | Import is a request-path operation; indexing belongs to the session page / index job. |

## Sharp edges

- **A workflow registered without a job fails at turn time, not at session
  creation.** `job_name_for` always answers a name; `GenerativeJob` then raises
  `"Job '{name}' is not registered."` and marks the process errored.
- **An unregistered workflow cannot even be created**, but a session created
  before the workflow was uninstalled fails on its next turn with
  `"Workflow '{name}' is not registered."`.
- **`RAGJob.set_status_as_delivered` does not clear `progress`**, while
  `set_status_as_error` does. A retry resets `progress` explicitly.
- **A turn can stay `STARTED` if no status hook runs.** Cancel and error paths
  reach `RAGJob`'s status hooks through the queue; a worker that dies before the
  queue calls them would leave the process `STARTED` with its last `progress`
  payload. This path was not verified against a live kill.
- **`prior.input[0]` assumes a non-empty input list** in `_load_history`; a
  process with zero input rows raises `IndexError`.
- **`ProcessData.is_input` defaults to `True`.** Any insert that forgets
  `is_input=False` silently becomes an input row and pollutes history.
- **The index job's `finally` imports torch unguarded.** An `ImportError`
  there replaces the original failure (contrast with `RAGJob`'s guarded
  `_empty_accelerator_cache`).
- **The index job drops `query_transformation`.** Its whitelist is
  `RAG_PARAM_KEYS` only, so the index build never configures the reranker; a
  reranker is only created by the chat job's `build_pipeline`.
- **`needs_reindex` is only cleared by a successful `build_index`.**
  `build_pipeline` (chat) reuses or builds the index but the flag is the index
  job's responsibility; a session imported with documents stays flagged until
  `POST /index` runs.
- **An exported session's `parameters["documents"]` is always empty.** The
  document list lives in `documents/*` entries; do not read the parameter as
  the set of documents in the package.
- **Import reuses a document only on four matching fields**
  (`file_hash`, `dataloader`, `dataloader_params`, `converter_pipeline`); the
  same bytes parsed by a different converter pipeline become a second
  `DataDocument`.
- **Citation remap is type-driven.** Only `Dict` and `Trace` are rewritten;
  any other row that embeds a chunk key (a future output type) would keep the
  old id.
- **The cache is per process.** A multi-worker deployment gets one cache per
  worker; "reuse between turns" holds only when the same worker picks up the
  next job.
- **A busy slot builds an uncached model.** Two concurrent turns using the
  same slot do not share; the second pays a load and closes it on release.
- **`cache_key` serialises with `default=str`.** A parameter that is not
  JSON-serialisable is stringified; two different objects with the same `str`
  would collide.
- **`LazyLLM.__getattr__` loads the model for any public attribute.** Reading
  a metadata property is not free; only `supports_function_calling`, `close`,
  `generate`, `generate_function_call` and `is_loaded` avoid construction.
- **`fail_process` rolls back the caller's session.** Any pending writes at
  the failure point are discarded; callers must have committed what they want
  to keep.
- **The 500-character detail includes the cause's `str`.** A verbose exception
  can spend the whole budget before reaching the useful part.

## Where to change what

| Change | File |
|---|---|
| Job dispatched for a workflow | `JOB` on the session service + `_SERVICES` in `DashAI/back/services/workflows/__init__.py` |
| Dispatch logic / error paths | `GenerativeJob.run` in `DashAI/back/job/generative_job.py` |
| RAG turn lifecycle, error prefixes, cleanup | `DashAI/back/job/RAG_job.py` |
| Stored failure detail and truncation | `DashAI/back/job/generative_failure.py` |
| Base job flags, progress reporting, `on_cancel` | `DashAI/back/job/base_job.py` |
| Indexing job steps, whitelist, return value | `DashAI/back/job/RAG_index_job.py` |
| Chunk/retriever/reranker building, progress fractions | `DashAI/back/services/RAG/setup_service.py` |
| Lazy proxy behaviour | `DashAI/back/models/lazy_llm.py` |
| LLM lookup/hash/validation, lazy factory | `DashAI/back/services/RAG/llm_service.py` |
| Retrieval LLM table binding | `DashAI/back/services/RAG/retrieval_llm_service.py` |
| Cache eviction, slots, job scope | `DashAI/back/dependencies/model_cache.py` |
| Progress payload vocabulary | `DashAI/back/models/RAG/RAG_constants.py` |
| Process/process-data columns and status setters | `DashAI/back/dependencies/database/models.py` |
| Retry/reset semantics | `DashAI/back/api/api_v1/endpoints/generative_process.py` |
| Export contents and manifest | `DashAI/back/generative_package/export.py` |
| Import upgrade, document reuse, citation remap | `DashAI/back/generative_package/load.py` |
| Legacy `RAGTask` conversion | `generative_package/load.py` and migration `a7f3c9e2d5b8` |
