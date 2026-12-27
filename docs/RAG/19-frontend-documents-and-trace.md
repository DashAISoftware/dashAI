# Frontend: Documents Manager, Upload Flow and Retrieval Trace

This page is the reference for two large frontend areas of the RAG module:

1. **The document manager**: how a session gets its documents (picking from
   Data, uploading local files, detaching, previewing) and how that triggers
   indexing.
2. **The retrieval trace visualization**: how the "Sources" block under an
   answer turns the backend trace and the chunk reference map into the
   *Chunks* and *Pipeline* views.

It documents the code as it is, including the decisions behind it and the
pitfalls a new developer will hit. The overall frontend map lives in
[03-frontend-architecture.md](03-frontend-architecture.md); the backend side of
parsing is in [06-document-processing.md](06-document-processing.md); indexing
is in [09-session-lifecycle-and-indexing.md](09-session-lifecycle-and-indexing.md);
the backend producers of the trace are in
[10-retrievers.md](10-retrievers.md),
[11-composite-and-agentic-retrievers.md](11-composite-and-agentic-retrievers.md)
and [12-query-transformation.md](12-query-transformation.md); the HTTP
contracts are in [15-rest-api-reference.md](15-rest-api-reference.md) and the
job/model plumbing in [16-jobs-and-model-lifecycle.md](16-jobs-and-model-lifecycle.md).

Unless stated otherwise, paths are relative to the repo root and component
files live in `DashAI/front/src/components/generative/RAG/` (written `RAG/`
below). The upload dialog's files live in `RAG/upload/`. Several files were
migrated to `.tsx`; the names used here are the current ones.

---

## Part 1. The document manager

### 1.1 The big picture

Documents are owned by the **Data** module. A RAG session only *references*
them. That single decision explains the whole UI:

- There is no RAG-owned upload and no standalone "RAG documents" page. The
  session's left panel has two entry points: **Add from Data** (pick documents
  or folders that already exist) and **Upload to Data** (upload local files,
  then attach them).
- Uploading creates ordinary Data documents (parsed through the generic job
  queue); the dialog ends by attaching the parsed ones to the session.
- Detaching only removes the link. The document stays in Data.

```mermaid
flowchart LR
    subgraph Session page
        DB[DocumentsSection]
        PK[AddFromDataDialog<br/>pick existing]
        UP[RAGDocumentUpload<br/>upload local]
    end
    DB -- opens --> PK
    DB -- opens --> UP
    PK -- onConfirm(ids) --> HA[DocumentsSection.handleAttach]
    UP -- onReady(ids) --> HA
    HA -- POST /rag/sessions/id/documents --> API[(Backend)]
    HA -- onDocumentChange --> SI[RAGSessionPage.startIndexing]
    SI -- POST /rag/sessions/id/index --> API
    SI -- poll index-status 1.5 s --> DB
```

### 1.2 Component map

| Piece | File | Role |
| --- | --- | --- |
| Session document panel | `RAG/DocumentsSection.tsx` | Left panel: attached documents grouped by Data folder, the two entry buttons, detach, preview, per-document index chip. Owns `handleAttach`, the single attach path used by both pickers. |
| Grouping and rows | `RAG/DocumentsSection.tsx` (`groupDocuments()`, internal `DocumentRow`) | Loose documents first, then one collapsible section per folder, everything sorted by natural, case-insensitive name. |
| Add-from-Data picker | `RAG/AddFromDataDialog.jsx`, `RAG/DocumentPickerDialog.jsx` (dialog shell), `RAG/DocumentFolderPicker.jsx` (tree), `RAG/useDocumentFolderSelection.js` (selection model), `RAG/documentStatusChip.js` | Pick Data documents/folders and attach them. |
| Upload dialog | `RAG/RAGDocumentUpload.jsx` and `RAG/upload/*` | Upload local files/folders into Data, then attach the parsed ones. |
| Source picker (local files) | `RAG/upload/DocumentSourcePicker.jsx`, `RAG/upload/fileSelection.js` | Drop zone, file/folder inputs, filtering rules. |
| Parser configuration | `RAG/upload/ExtensionParserConfig.jsx` | Extension to loader mapping and one parameter form per loader. |
| Converter pipeline | `RAG/upload/DocumentPipelineEditor.jsx`, `RAG/upload/PipelineStepCard.jsx` | Optional batch-wide converter steps. |
| Upload state machine | `RAG/upload/useDocumentUpload.js` | Phases, per-file statuses, abort, attach/retry. |
| Progress | `RAG/upload/UploadProgressPanel.jsx`, `RAG/upload/CloseUploadConfirmDialog.tsx`, `RAG/upload/LargeSelectionDialog.tsx`, `RAG/upload/uploadConstants.js` | Progress UI, confirmations, shared enums/limits. |
| Previews | `RAG/DocumentPreviewModal.jsx`, `RAG/DocumentSourcePreviewDialog.jsx`, the local preview inside `DocumentSourcePicker.jsx` | Three different previewers, see 1.8. |

Document status integers (`hooks/datasets/useDocuments.js`, `DOCUMENT_STATUS`):
`NOT_STARTED 0, DELIVERED 1, STARTED 2, FINISHED 3, ERROR 4, CANCELLED 5`. The RAG UI always
compares against this frozen enum, never against raw numbers.

### 1.3 `DocumentsSection`: what it owns and what it calls

`pages/generative/RAGSession/RAGSessionPage.tsx` mounts
`<DocumentsSection sessionId indexStatus onDocumentChange={startIndexing} searchQuery onCountChange />`
in the top 55 % of the left column (see
[03-frontend-architecture.md](03-frontend-architecture.md)).

**State and data sources**

| Source | What |
| --- | --- |
| Own state | `documents` (rows from `GET /api/v1/rag/sessions/{id}/documents`), `status` (loading/ready/error), `pickerOpen`, `uploadOpen`, `previewDoc`, `pendingDetach`, `collapsedFolders`. |
| `indexStatus` prop | From `GET .../index-status`, polled by the page every 1500 ms while `status === "indexing"`. Converted into `indexStateByDocument` = `{document_id: {...entry, indexing}}`. `indexing` is a *session-wide* boolean (`indexStatus.status === "indexing"`), copied onto each entry. |
| Data context | `useDatasetsAndNotebooks()`. `DocumentsSection` uses only `fetchFolders`. `AddFromDataDialog` reads the global Data `documents` and `folders` from the same context and throws if the provider is missing. |

**Row shape.** `toRow` maps the backend row `{id, name, file_name, file_type,
status, total_pages, content_counts, folder_id, folder_name, created}`
(`_session_document_row` in `DashAI/back/api/api_v1/endpoints/rag.py`) to
`{id, name, status, totalPages, created, folderId, folderName}`. TypeScript
type: `types/sessionDocument.ts` (`ISessionDocument`).

**Loading.** `fetchDocuments` uses a monotonically increasing `requestIdRef` so
only the latest response wins (a slow response for a previous session cannot
overwrite the current one). Changing `sessionId` empties the list first. A load
error shows a `Callout` with a Retry button.

**Header.** Title, the document count, and two icon buttons:
*Add from Data* and *Upload to Data*. The same two actions repeat as buttons in
the empty state.

**Rows.**

- Rows are keyboard operable (`role="button"`, Enter/Space) and clicking opens
  the preview (`DocumentPreviewModal`).
- The **detach button** (a `RemoveCircleOutline` icon button) is always shown:
  at 55 % opacity from the medium breakpoint up, fully opaque on small screens,
  and raised to full opacity when the row is hovered or focused. Its click stops
  propagation, so pressing it does not also open the preview.
- Folder sections (in `DocumentsSection.tsx`): loose documents first as a flat
  list, then one collapsible section per Data folder (a `ButtonBase` with
  `aria-expanded`, body in `Collapse unmountOnExit`). Folders start open;
  collapsed ids are kept in `collapsedFolders`. A folder with an empty name
  renders the `documentsBar.untitledFolder` label. While a search is active every
  folder is open and its toggle is disabled.

**The index chip** (`DocumentRow`): shown only when the document has an
`indexState`. Priority:

1. `indexing` (info colour, `rag.index.indexing`)
2. indexed (success colour, `rag.index.chunkCount` with `indexState.chunks`)
3. otherwise `rag.index.notIndexed`.

The reason indexing wins over indexed: while a re-index runs, the old chunk
count belongs to the configuration being replaced, so showing "N chunks" would
promise an answer the pipeline cannot give yet.

**Search.** The search box is the left panel's shared `LeftBarSearch` in
`RAGSessionPage.tsx`. Its text arrives as `searchQuery` and filters document
names case-insensitively.

### 1.4 Attach and detach, and how they trigger indexing

#### Attach: `DocumentsSection.handleAttach(documentIds)`

1. An empty list returns `true` immediately.
2. `POST /api/v1/rag/sessions/{id}/documents` with `{ "document_ids": [int,...] }`
   (`attachSessionDocuments` in `api/rag.ts`). The backend is idempotent and
   answers 404 (unknown session/document), 409 (a document is not `FINISHED`,
   `DocumentNotReadyError`), 400 (not a RAG session) or 422 (empty list). The
   response is the **full** list of the session's documents afterwards, not only
   the new ones, and the bar replaces its state with it (`setDocuments(data.map(toRow))`).
3. On success: success snackbar `documentsBar.attached` (count) and
   `onDocumentChange?.()`. In the page that callback is `startIndexing`, which
   calls `POST /rag/sessions/{id}/index`. The backend decides whether anything
   needs to be done; if the call fails the page falls back to
   `refreshIndexStatus`. The page then polls `index-status` every 1.5 s while the
   status is `indexing`.
4. On failure: error snackbar with `getApiErrorMessage(error, t("documentsBar.failedAttach"))`
   and **returns `false`**.
5. `finally`: always `fetchFolders?.()` (errors swallowed). A batch upload
   creates its Data folder before its jobs finish, and the app-level folder list
   has to learn about it for "Add from Data".

**Why it returns a boolean and never throws.** One contract serves both callers:
`AddFromDataDialog` stays open on `false` (selection intact), and the upload
hook marks its attach step `failed` on `false` (and offers Retry). The function
shows its own snackbars, so neither caller duplicates messages.

#### Detach

Trash icon sets `pendingDetach`, which opens the generic `DeleteConfirmationModal`
(`content = doc.name`, `warning = documentsBar.detachWarning`). Confirming calls
`DELETE /api/v1/rag/sessions/{id}/documents/{docId}` (`api/rag.ts` throws unless
the status is 204), removes the row locally, shows `documentsBar.detached` and
calls `onDocumentChange?.()`. The document stays in Data.

On the backend, attach and detach cancel the session's live indexing job and
discard its indexes; the frontend then starts indexing again through the same
`startIndexing` callback (see
[09-session-lifecycle-and-indexing.md](09-session-lifecycle-and-indexing.md)).
This is why the upload dialog attaches **once at the end** (decision D6 below):
every attach resets indexing.

```mermaid
sequenceDiagram
    participant U as User
    participant DB as DocumentsSection
    participant P as RAGSessionPage
    participant API as Backend
    U->>DB: confirm attach / detach
    DB->>API: POST or DELETE /rag/sessions/{id}/documents
    API-->>DB: full document list (attach) or 204 (detach)
    DB->>P: onDocumentChange() = startIndexing
    P->>API: POST /rag/sessions/{id}/index
    loop every 1500 ms while status == indexing
        P->>API: GET .../index-status
        API-->>P: per-document {indexed, chunks}, overall status
        P-->>DB: indexStatus prop -> index chips update
    end
```

### 1.5 The "Add from Data" picker

Files: `AddFromDataDialog.jsx`, `DocumentPickerDialog.jsx`,
`DocumentFolderPicker.jsx`, `useDocumentFolderSelection.js`,
`documentStatusChip.js`. It is mounted only while `pickerOpen` is true, so its
selection state is destroyed on close by unmounting.

**Layout.** `DocumentPickerDialog` is a `RAGAdvancedDialog` (shared shell, 80vh,
`maxWidth="lg"`, Cancel + confirm). While `confirming` it blocks close/Escape
and shows a loading button (no spinner under reduced motion). Body: left 3/4 the
folder tree, right 1/4 a details panel (stacked on small screens). The JSDoc
that mentions "creating a session" as a second entry point is stale: only
`AddFromDataDialog` uses it now.

**Selection model (`useDocumentFolderSelection`).**

- The single source of truth is a `selectedIds` `Set` of document ids. A folder
  checkbox is *derived* on every render (checked = all selectable ids selected;
  indeterminate = some; disabled = none selectable). A folder never stores its
  own selection, so stale rows can never keep selecting vanished documents.
  Selecting a folder is therefore a **snapshot of its current contents**, not a
  live link to the folder.
- **Selectable** = `status === FINISHED && !attachedIds.has(id)`. Documents that
  are still parsing (`NOT_STARTED/DELIVERED/STARTED`), documents that **errored**,
  and documents already attached are all visible but disabled. (Older docs said
  only "attached or still parsing".)
- Groups: one per folder that currently has at least one document (empty folders
  omitted), sorted by natural name. Documents with no folder, or with a
  `folder_id` that is not in the folder list, go to a "loose" group placed
  **first** (`LOOSE_GROUP_KEY = "loose"`).
- `toggleFolder`: if every selectable id is selected, deselect them all;
  otherwise select all. `toggleDocument` is a no-op for non-selectable ids.
- `selectedIds` may retain ids that stopped being selectable (for example a
  document that got attached elsewhere); `selectedIdsArray` (the filtered
  intersection) is what is sent and what `selectedCount` counts.
- `selectedFolderCount` and the `initialSelectedIds` option are returned but
  have no consumers (dead API surface).

**Chips** come from `documentStatusChip(doc, attached, t)`:

| Condition | Chip |
| --- | --- |
| already attached | success, `alreadyAttached` |
| `status === ERROR` | error, `error` |
| `status === CANCELLED` | default, `common:cancelled` |
| `status !== FINISHED` | info, `processing` |
| otherwise | none (selectable) |

**Search.** The search box is auto-focused; matching is case-insensitive
substring on the document name. While a search is active every visible group is forced open and
the collapse buttons and **folder checkboxes are disabled** (tooltip
`documentPicker.clearSearchToSelectFolder`), because a folder checkbox would
otherwise select documents hidden by the filter.

**Row interaction.** Clicking a row focuses and toggles it; the checkbox stops
click propagation but also calls the same handler through `onChange`; focusing
the checkbox also focuses the document so keyboard users see its details.
Non-selectable rows render at 0.75 opacity with a chip, and the accessible label
is "name, chip label". Messages: `documentPicker.noDocuments` (empty library),
`documentPicker.noResults` (no search matches), and a live "N selected" caption.

**Details panel** (`DocumentDetails` in `AddFromDataDialog.jsx`): the focused
document, else the first selected, else the hint `selectToSeeDetails`. It shows
file name, loader, pages/text/image counts (only if `FINISHED`), created and last
modified dates, plus the status chip, with the Data module's `datasets:document.*`
translation keys.

**Confirm flow.** `handleConfirm` copies the ids, sets `submitting`, awaits
`onConfirm(ids)` (= `DocumentsSection.handleAttach`). If it returned `false` the
dialog stays open with the selection intact; otherwise `selection.clear()` then
`onClose()`. Close is ignored while submitting. The confirm button reads "Select
documents" when nothing is selected and "Add N selected" otherwise.

**How the picker sees freshly uploaded documents.** The Data `useDocuments` hook
subscribes to the global job poller and refreshes the document list whenever a
`DocumentJob` reaches a terminal status. The first event of a burst refreshes
immediately; the rest are folded into one trailing refresh after
`DOCUMENT_REFRESH_DEBOUNCE_MS = 500`, so a 300-file upload does not fire 300
GETs. That is why documents uploaded from the RAG dialog appear in the picker
without a manual refresh.

### 1.6 The upload dialog

`RAG/RAGDocumentUpload.jsx` is the shell (a `RAGAdvancedDialog`, 90vh,
`maxWidth min(1680px, 95vw)`, left 3/5 file picker, right 2/5 configuration:
parsers first, then the pipeline; column layout on small screens). It stays
mounted with an `open` flag and **resets itself through an effect on every open**
(`reset()`), unlike `AddFromDataDialog` which is conditionally mounted. The batch and
job lifecycle lives in the `useDocumentUpload` hook. The dialog itself holds the
parser and pipeline state, the `canUpload` gate, the image guard, the
folder-name auto-fill and the close flow.

#### 1.6.1 Phases (the state machine)

`UPLOAD_PHASE`: `selecting -> uploading -> processing -> done`.

```mermaid
stateDiagram-v2
    [*] --> selecting
    selecting --> uploading: start()
    uploading --> processing: all files enqueued
    uploading --> done: validation failure / batch error / zero jobs enqueued / abort
    processing --> done: all jobs settled and final attach attempted / abort
    done --> selecting: reset()
    selecting --> selecting: reset() on open and close
```

| Phase | What the body shows | What is happening |
| --- | --- | --- |
| `selecting` | Source picker + parser config + pipeline editor | The user chooses; the Upload button is gated (1.6.7). |
| `uploading` | `UploadProgressPanel` | Batch rows created, then one multipart request per file, sequentially. |
| `processing` | `UploadProgressPanel` (indeterminate bar) | Waiting for the parse jobs to finish. |
| `done` | `UploadProgressPanel` with the summary | Final attach attempted. The primary button disappears; Cancel becomes Close. |

**Hook state:** `phase`, `progress {completed, total, items[]}`, `failures[]`,
`skipped[]`, `busy`, `attach {status: idle|pending|done|failed, ids, failure}`,
`resolvedFolderName`, `renamedCount`.
**Refs:** `mountedRef`, `runningRef` (re-entrancy guard), `runIdRef` (run token),
`pendingJobsRef` (Map `jobId -> {timer, resolve}`), `readyIdsRef` (finished
document ids not yet attached), `attachNowRef`, `progressRef`.

**Per-file status** (`FILE_STATUS`): `pending -> uploading -> queued -> ready | error`.
`FILE_STATUS.PROCESSING` exists in the enum, the colour map and the label map but
the hook **never sets it**: there is no per-file "parsing" state, and "queued"
covers everything from enqueue to terminal.

**`start({mode, folderName, entries, skipped, parsers, pipeline})`**
(`useDocumentUpload.js`):

1. No-op if `entries` is empty or a run is active. A new `runId` is created;
   `busy = true`; phase `UPLOADING`; one progress item per entry with
   `FILE_STATUS.PENDING`, keyed `"${relativePath}#${index}"`.
2. **Local validation before any request:** folder mode with a blank name fails
   with `FAILURE_CODE.FOLDER_NAME`; any extension without a parser fails with
   `FAILURE_CODE.PARSER`. `failSelection` marks every item `error` and jumps to
   `done`.
3. `createBatchWithRetry` (1.6.2). If the run is not current when it
   returns, the whole batch (documents and folder) is discarded.
4. `enqueueAll` (1.6.3). If aborted meanwhile, documents that were created but
   never enqueued are deleted, and the folder is deleted only if **no** job was
   enqueued.
5. If zero jobs were enqueued (every file failed at enqueue): delete the folder,
   record the failures, phase `done`.
6. Phase `processing`; `waitForJobs` (1.6.4).
7. `setFailures([...enqueueFailures, ...processingFailures])`, then **one** attach
   call for all finished ids (`attachFinished(ids, isCurrent)` -> `onReady(ids)`);
   on success `readyIdsRef` is cleared. Phase `done`.
8. Any exception in the try block -> `failSelection(FAILURE_CODE.BATCH, getApiErrorMessage(error, ""))`.
   The `finally` resets `runningRef`/`busy` only if the run token still matches.

Failure codes (`FAILURE_CODE`): `parseFailed`, `cancelled`, `enqueueFailed`,
`batchFailed`, `folderNameRequired`, `parserRequired`, `timeout`, `attachFailed`.

#### 1.6.2 Batch creation: names, folder, retry

Creating the Data rows is **one atomic request** (`POST /api/v1/documents/batch`,
`createDocumentsBatch` in `api/documents.ts`):

```json
{ "folder_name": "thesis",
  "files": [ { "name": "report.pdf", "file_name": "report.pdf",
               "dataloader": "PypdfDocumentDataLoader",
               "dataloader_params": { } } ],
  "converter_pipeline": [ { "converter": "OCRConverter", "params": { } } ] }
```

Response: `201 { "folder": {id, name, ...} | null, "documents": [DataDocument...] }`
with documents in request order. `folder_name` is `null` in file mode.
`converter_pipeline` is `null` when the editor is empty and otherwise
**batch-wide**: identical for every file. Validation errors are 409 (name clash,
or a loader/converter whose weights must still be downloaded) and 422 (invalid
loader, extension, parameters, pipeline). Because the batch is validated and
written atomically server-side, the client never rolls back after a failed
create.

- `buildBatchPayload` is given fresh `documents` and `folders`. For each entry it
  finds the parser by lowercase extension (throws `No parser configured for "<file>"`
  otherwise) and computes `name = uniqueName(file.name, usedNames)` (suffix
  " (1)", " (2)", via `getNextAvailableName` in `utils/nameGenerator.js`). The
  chosen name is added to the set so duplicates **inside the same selection** are
  also disambiguated. The number of renames is counted (`renamedCount`) and shown
  in the final summary. In folder mode the folder name is made unique against
  existing folder names the same way.
- `createBatchWithRetry`: every attempt first runs
  `Promise.all([getDocuments(), getFolders()])` (full lists from the server, not
  the cached context), so names are resolved against fresh data. On error it
  retries **exactly once**, and only when `status === 409` and
  `detail.includes(NAME_CONFLICT_DETAIL)` (`"already exists"`,
  `upload/uploadConstants.js`). The reasoning: a 409 may be a name clash (retry
  against fresh data fixes a race) or a missing-model-download (retrying is
  pointless; the error is thrown). The backend messages that match are "A
  document with the name 'X' already exists" and "A folder with the name 'X'
  already exists" (`document_batch_service.py`).

#### 1.6.3 Uploading the bytes: one request per file, sequential, no byte progress

There is **no chunked or resumable upload and no client-side concurrency for the
bytes**. "Batch" refers only to creating the metadata rows; contents travel one
file at a time.

- `enqueueAll` loops `for index ...` and `await`s each
  `enqueueDocumentJob(document.id, document.name, entry.file)` before starting the
  next file.
- `enqueueDocumentJob` (`api/documents.ts`) builds a `FormData` with
  `job_type="DocumentJob"`, `kwargs=JSON.stringify({document_id, name})` and
  `file=<File>`; headers: `Content-Type: multipart/form-data` plus a custom
  `filename=<encodeURIComponent(file.name)>` header (the backend takes the
  streaming multipart branch only when `filename` is present).
  `POST /api/v1/job/` answers `201 {id: <job id>}`. The server
  (`DashAI/back/api/api_v1/endpoints/jobs.py`) streams the body through
  `StreamingFormDataParser` into a temp directory with
  `MaxSizeValidator(4 * 1024**3)`, the real 4 GiB cap that matches the client
  constant `MAX_FILE_SIZE_BYTES`.
- There is **no byte-level upload progress**. An item goes
  `pending -> uploading` (with its `document` attached to the item so it can be
  previewed later) `-> queued`. `progress.completed` counts files whose enqueue
  was *attempted*, **not** files parsed, so during `processing` the summary
  already reads N/N.
- One failed enqueue: its placeholder document is deleted
  (`deleteDocument(document.id).catch(() => {})`), the item becomes `error` with
  `{code: enqueueFailed, detail}`, and the loop continues with the next file.
- A file whose document cannot be matched in the batch response (`matchDocument`:
  by name, else by index) becomes `error` with `FAILURE_CODE.BATCH`.
- After each await the loop re-checks `isCurrent()`. On abort it returns
  `{jobs, failures, unstarted}`; `unstarted` are created-but-never-enqueued
  documents, which the caller deletes.

#### 1.6.4 Waiting for the parses: `waitForJobs`

- One promise per queued job, all waiting concurrently. The *actual* parse
  concurrency is whatever the backend queue allows (a single Huey worker, see
  [16-jobs-and-model-lifecycle.md](16-jobs-and-model-lifecycle.md) and
  [05-known-limitations.md](05-known-limitations.md)), so parses are effectively
  sequential.
- Completion detection: `startJobPolling(jobId, onSuccess, onError)` from
  `utils/jobPoller.js`, a global poller (`POLL_INTERVAL = 1000 ms`, cursor-based
  `getJobChanges`) with per-job watchers. `finished` is success;
  `error | cancelled | killed` (`FAILED_JOB_STATUSES`) is failure;
  `CANCELLED_JOB_STATUSES` distinguishes "stopped" from "failed".
- **Wait timer.** Each waiter arms `setTimeout(JOB_TIMEOUT_MS = 20 min)` when
  waiting starts, **all timers starting together**. On expiry polling stops and
  the document is re-read once (`getDocument`): `FINISHED` is treated as success,
  `ERROR` as `parseFailed`, anything else as `timedOut` (failure code `timeout`).
- Failure mapping: document ended `ERROR` -> `PARSE`; `timedOut` -> `TIMEOUT`;
  job `cancelled/killed` -> `CANCELLED`; anything else -> `PARSE`.
- Success: `readyIdsRef.add(id)`, item -> `ready`.
- Cleanup asymmetry: a document that **failed to parse is not deleted**; it stays
  in Data with status `ERROR` and the panel tells the user
  (`failedDocumentsInData`). An **enqueue** failure *is* deleted.

#### 1.6.5 Attach, retry, abort, close

- `attachFinished(ids, isCurrent)`: no ids or no `onReady` -> `true`. Otherwise
  `attach = {status: pending, ids}`, calls `onReady(ids)` (= `DocumentsSection.handleAttach`,
  which already shows snackbars). `false` or a throw -> `attach.status = failed`
  with `FAILURE_CODE.ATTACH` and the error detail; otherwise `done`.
- `retryAttach`: the panel's Retry button; guarded by `attachNowRef` against
  double firing; re-attaches `attach.ids`; clears `readyIdsRef` on success.
- `attachReadyNow`: used only by the close flow; it **ignores the run token**
  ("the run is about to be abandoned") and attaches whatever is in `readyIdsRef`.
- `abort()`: bumps `runId` (invalidating every in-flight continuation), resolves
  all pending waiters as `{failed, aborted}` and stops their polling, clears
  `readyIdsRef`, marks every non-terminal item (`pending/uploading/queued/processing`)
  as `error` with code `CANCELLED`, appends them to `failures`, sets phase `done`.
- `reset()` = `abort()` + restore all state. The dialog calls it on every open
  and on close. Unmounting marks the hook unmounted, bumps the run id and aborts
  pending waiters.

**Abort semantics versus server jobs (important).** `abort()` **does not cancel
the backend jobs**: no cancel request is sent. Files already sent keep parsing and
become normal Data documents; they are simply not attached to the session. The
"cancelled" label is the UI's view, not the server's. The close-confirmation text
says the files keep processing in Data.

**Close flow** (`RAGDocumentUpload.handleClose`): if `uploadLocked` (phase is
`uploading` or `processing`), `CloseUploadConfirmDialog` opens (warning-coloured
action). Confirming runs `Promise.race([upload.attachReadyNow(), timeout(ATTACH_CLOSE_TIMEOUT_MS = 10 s)])`,
then `abort()`, `reset()`, `onClose()`. The 10 s cap stops a hung attach from
trapping the user. If not locked (selecting or done), it simply resets and
closes with no confirmation. Consequence: closing a `done` dialog whose attach
**failed** silently drops the finished ids; the documents remain in Data and can
be added with "Add from Data".

#### 1.6.6 The local source picker and file filtering

`upload/DocumentSourcePicker.jsx` handles **local files only**. "Existing Data
documents" is the separate `AddFromDataDialog`; they are two buttons in
`DocumentsSection`, not two tabs of one dialog.

- A mode toggle (`UPLOAD_MODE.FILE | FOLDER`), a drop zone, and two buttons
  ("Select files", "Select folder") driving two hidden `<input type="file" multiple>`.
  The folder input gets `webkitdirectory`/`directory` set imperatively in an
  effect (React does not forward them reliably). The input value is cleared after
  each read so the same selection can be picked again; a cancelled pick does not
  discard the previous selection.
- A drop that contains a directory switches the dialog to FOLDER mode
  (`selection.hasDirectory`). Each new selection **replaces** the previous one.
- The selected-file list shows name and relative path; PDFs are clickable and open
  a local preview (blob URL in an iframe, revoked on change/unmount).
- Folder mode extras: a required "Folder name" field (error shown only when files
  exist); an informational alert `multipleRootFolders` when the selection has
  several root folders (they are **merged into one Data folder** and subfolders
  are flattened); captions for the detected root and for the "typed name wins"
  case.
- A skipped-files panel lists `relativePath - reason`.
- Folder-name auto-fill: in folder mode the field follows the selection's root
  folder name while it still equals the previous root; a name the user typed
  (`folderNameTouched`) is preserved when a new selection arrives.

`upload/fileSelection.js` rules. An entry is `{file, relativePath}`
(`webkitRelativePath || file.name`). `filterEntries` drops, with a `SKIP_REASON`:

| Reason | Rule |
| --- | --- |
| `hidden` | any path segment starting with "." |
| `system` | `~$` Office lock prefix, `thumbs.db`, `desktop.ini` (case-insensitive) |
| `empty` | `size === 0` |
| `tooLarge` | larger than 4 GiB |
| `unsupported` | **not decided here**; computed by `RAGDocumentUpload` after loaders load: no document loader declares the extension in `metadata.supported_extensions`. While loaders are loading or failed nothing is classified unsupported (and Upload stays disabled). Files with no extension are unsupported. |
| `readError` | an unreadable file or directory during a folder drop |

`readDroppedEntries` calls `webkitGetAsEntry()` **synchronously** (after the first
`await` the DataTransfer items are emptied), walks directories recursively, and
drains `readEntries` in a loop because it returns at most 100 children per call;
an unreadable item becomes a `readError` skip rather than failing the drop; with
no entries API it falls back to the flat `dataTransfer.files`.

**Selection limits.**

| Limit | Value | Behaviour |
| --- | --- | --- |
| Per-file size | 4 GiB | Client skips (`tooLarge`); server enforces the same cap. |
| Number of files | none | Above `UPLOAD_WARNING_THRESHOLD = 100` accepted files, `LargeSelectionDialog` asks for confirmation (not a block; says files are processed one at a time). |
| Total size | none | Everything is sent file by file. |
| Parse wait | 20 min per job | See 1.6.4. |

#### 1.6.7 Extension to parser configuration

`upload/ExtensionParserConfig.jsx`:

- `RAGDocumentUpload` fetches the loaders with
  `getComponents({selectTypes:["DataLoader"]})`, guarded by request-id counters
  and `mountedRef`; `LOADERS_STATUS` is loading/ready/error with a retry alert.
  They are filtered with `loadsDataKind(component, "document")`
  (`utils/dataKinds.js`: reads `metadata.data_kinds`; absent means dataset, i.e.
  **not** document). `ExtensionParserConfig` renders them.
- For every distinct extension in the supported selection an `ExtensionRow` shows
  the extension (or `extensionNone`), the file count and a select of compatible
  loaders (those whose `supported_extensions` include it). An auto-selection
  effect keeps the previous choice if still compatible, otherwise picks the
  **first compatible loader in registry order**.
- Below the rows, one `LoaderParameters` per **distinct selected loader**:
  extensions sharing a parser share one form ("the parser owns the parameters,
  not the extension"). Each renders the label, `ComponentDownloadControl`, the
  description and a `FormSchema` (`autoSave`, `hideButtons`, `showBorder={false}`,
  `initialValues={{}}`, `formSubmitRef`) in a 320 px scroll box.
- **Values are read lazily at upload time** from `formRef.current.values`
  (`buildParsers`), so form state is not duplicated in React state.
- Gates reported upward per loader: `onFormErrorChange(loaderName, hasError)` and
  `onDownloadGateChange(loaderName, missing)` where `missing` is
  `useModelDownloadGate(loader).modelNotDownloaded` (`requires_download` and not
  downloaded/ready). Hooks cannot run in a loop, which is why each loader and
  each pipeline step is its own component.
- Redaction of sensitive parameters (a PDF `password`) is backend-side; the
  dialog sends what the form holds.

#### 1.6.8 The optional converter pipeline

`upload/DocumentPipelineEditor.jsx` and `PipelineStepCard.jsx`: an ordered list of
converters applied to **every** uploaded document after parsing (OCR, text
splitting, filters). See [06-document-processing.md](06-document-processing.md)
for what each converter does.

- Source list (fetched and filtered in `RAGDocumentUpload.jsx`):
  `getComponents({selectTypes:["Converter"], dataKind:"document"})`,
  then client-side drops `metadata.supervised === true` and converters that
  support neither Text nor Image (`supportsDocumentContent`; this duplicates
  `documentConverterTypes` in `uploadConstants.js`). After a reload, steps whose
  converter vanished are removed.
- Each converter runs only on the content types it declares
  (`metadata.document_allowed_types ?? metadata.allowed_types`, filtered to
  `["Text","Image"]`). A document with no matching items skips the step (server
  logic); the card only shows "Runs on: Image" or "runs on all".
- The editor: an "Add step" select (adds immediately and resets), cards with
  position number, label, runs-on caption, up/down/remove buttons, description,
  download control, and a `FormSchema` (240 px scroll, in `PipelineStepCard.jsx`) with
  `excludeFields={["drop_source_columns"]}` because a document pipeline rewrites
  items, not columns. Hints: skip hint, image hint, download hint.
- Step identity is `{key: "${converterName}-${counter}", name}`, so the same
  converter can appear twice and reordering keeps typed values (forms are keyed
  by `stepKey`).
- Submit shape: `[{converter, params}]` in list order (`buildPipeline` in `RAGDocumentUpload.jsx`); `null`
  when empty.
- **Image guard** (`imageParserError()` in `RAGDocumentUpload.jsx`, commit `f107aa465`): if any step's
  converter declares `Image` and a selected parser has `extract_images === false`
  (explicit form value, else the schema default; the pypdf loader defaults to
  false), the upload refuses with an error alert listing the extensions
  (`pipelineImageParserMismatch`). Without it the documents would parse with no
  Image items, the converter would silently skip them, and the user would get
  empty documents. The alert clears when a **parser** form value changes (editing
  a pipeline step form does not clear it; it clears on the next parser edit or the
  next start).

#### 1.6.9 Everything that gates the Upload button

`canUpload` requires: loaders ready; at least one supported entry and extension;
every extension has a parser; no parser form errors; no missing parser download
(selected loaders only); no pipeline form errors; no missing pipeline download;
converters available if steps exist; folder name non-blank in folder mode; not
busy. `handleUpload` additionally routes more than 100 files through
`LargeSelectionDialog`, then `startUpload` re-checks and runs the image guard.
Focus moves to the progress title when the phase becomes `uploading`; reduced
motion is respected everywhere.

#### 1.6.10 Progress panel

`UploadProgressPanel.jsx` (`role="status"`): a title (focus target), summary
`completed/total` (enqueue count), a `LinearProgress` (indeterminate in
`processing`; determinate with the ready percentage under reduced motion;
`completed/total` while uploading; ready/total when done). Each item row shows
name, relative path, error reason, a status chip (pending default;
uploading/queued/processing info; ready success; error error) and, for `ready`
PDFs, an eye icon that opens the original file (1.8). Alerts: folder renamed,
processing notice, attach pending, attach failed (with Retry and the backend
detail), and a final summary (ready count, failed count, "failed documents stay in
Data", renamed count) plus an info alert with the skipped count. Skipped files'
individual reasons are visible only in the `selecting` phase.

### 1.7 Backend contracts used by the document manager

| Call | Used by | Notes |
| --- | --- | --- |
| `GET /api/v1/rag/sessions/{id}/documents` | `DocumentsSection` | `ISessionDocument[]` |
| `POST /api/v1/rag/sessions/{id}/documents` | `handleAttach` | `{document_ids}`; returns the full list |
| `DELETE /api/v1/rag/sessions/{id}/documents/{docId}` | detach | 204 |
| `POST /api/v1/rag/sessions/{id}/index`, `GET .../index-status` | `RAGSessionPage` | per-document `{document_id, indexed, chunks}` plus overall `status` |
| `GET /api/v1/documents/`, `GET /api/v1/folder/` | upload hook (fresh names), Data context | `IDataDocument[]` (includes `sessions`) |
| `DELETE /api/v1/folder/{id}` | upload hook | only for abort / zero-jobs cleanup |
| `POST /api/v1/documents/batch` | upload hook | see 1.6.2 |
| `POST /api/v1/job/` (`DocumentJob`) | upload hook, per file | multipart, `filename` header, 4 GiB cap |
| job polling (`/api/v1/job/changes` via `jobPoller`) | upload hook, Data context | statuses |
| `GET /api/v1/documents/{id}` | preview, timeout reconciliation | includes `status`, `content_counts`, `total_pages` |
| `GET /api/v1/documents/{id}/content` | preview | paged items |
| `GET /api/v1/documents/{id}/source/view` | source preview | inline file |
| `DELETE /api/v1/documents/{id}` | discard placeholders | `cascade_sessions=false` always sent |
| `GET /api/v1/component/?select_types=DataLoader` and `...=Converter&data_kind=document` | upload dialog | `supported_extensions`, `data_kinds`, `document_allowed_types`/`allowed_types`, `supervised`, `requires_download`, schema |

RAG **always** uses the batch endpoint, even for a single file; `createDocument`
(the two-call `POST /documents/` then job flow) belongs to the Data module and no
RAG component calls it. i18n namespaces: `generative:documentsBar.*`,
`generative:documentPicker.*`, `generative:documentUpload.*`,
`generative:rag.documentPreview.*`, `datasets:document.*`, `common:*`; locales
en, es, pt, de, zh.

### 1.8 The three previewers (do not confuse them)

| Previewer | Shows | Source |
| --- | --- | --- |
| Local PDF preview in `DocumentSourcePicker` | The not-yet-uploaded `File` | Blob URL in an iframe (native viewer) |
| `DocumentSourcePreviewDialog` (upload progress list) | The **original** uploaded source file; the upload progress list offers it only for ready PDFs (`file_type === "pdf"`) | `FilePreviewDialog` on `/api/v1/documents/{id}/source/view` (`getDocumentSourceViewAbsoluteUrl`, API-base prefix handled for dev origin) |
| `DocumentPreviewModal` (session row click) | The **parsed** document | `getDocument(id)`, then paged content |

`DocumentPreviewModal` (portal to `document.body`) fetches
`getDocument(document.id)` with a cancel flag and renders by state: loading
spinner; fetch error `rag.documentPreview.loadFailed`; `ERROR` status
`datasets:document.errorMessage`; not `FINISHED` a spinner plus `processingTitle`;
`FINISHED` a `DocumentPreviewBody` (keyed by id). The body uses
`usePagedContent(fetchPage, "all", true)` from `components/documents/DocumentReader.tsx`
(100 items per page, `GET /api/v1/documents/{id}/content?content_type=all&offset&limit`)
and renders it with `DocumentRenderer mode="read"` in a centred 860 px card with a
`LoadMoreFooter`; an empty document shows `noContent`. Footer: "Open in Data"
(closes the modal, navigates to `/app/data/documents/{id}`) and Close.

It does **not** use the Data module's `DocumentView` (no outline, no tabs, no
notebook creation) and does not fetch the outline. The only frontend importer of `DocumentView` is
`components/notebooks/dataset/DatasetsCenterContent.jsx`. (Older docs claimed
it rendered `DocumentView`.)

### 1.9 Design decisions (document side)

| # | Decision | Why |
| --- | --- | --- |
| D1 | Documents belong to Data; the session only references them. Two buttons, no RAG upload page. | One document library for the whole app; avoids duplicate storage and a second upload path (commits `25ba9620a`, `c6b5b4ff4`, `e48cfb62e`). |
| D2 | Attach returns/replaces the whole server list; detach filters locally. | The panel can never drift from backend truth. |
| D3 | `handleAttach` returns a boolean and never throws; it shows its own snackbars. | One contract for two callers (picker stays open; upload marks attach failed with Retry). |
| D4 | Batch creation is atomic; names resolved against fresh server lists; retried once on 409 "already exists"; duplicates auto-suffixed and reported. | Cheap protection against a race without optimistic rollbacks. |
| D5 | Placeholder-first upload: create rows, then one normal `DocumentJob` per file. | Parsing reuses the Data module's machinery and survives closing the dialog. Cost: placeholders must be cleaned up (`discardBatch`, `discardDocuments`, folder deletion rules). |
| D6 | One attach at the end instead of one per document. | Each attach discards the session's indexes and triggers re-indexing; a storm of attaches would thrash. A failed final attach needs the explicit retry state. |
| D7 | Run token (`runIdRef`) and `isCurrent()` on every await. | The dialog can be aborted or closed at any moment; late async results must not mutate a new run or an unmounted component. |
| D8 | Abort never cancels server jobs. | Simpler and safe: documents are valid Data rows. The 10 s cap bounds the partial attach. |
| D9 | Each loader form and each pipeline step is its own component; the parent keeps maps keyed by loader name/step key and reads Formik values lazily. | Hooks cannot run in loops; avoids duplicating form state. |
| D10 | One parser per extension, one form per parser. | The parser owns the parameters. |
| D11 | Unsupported/hidden/system/empty/oversize files are skipped, not blocking. | The user always sees what was left out and why. |
| D12 | Folder drops use the entries API, read synchronously, draining `readEntries`. | DataTransfer items vanish after the first `await`; `readEntries` returns 100 at a time. |
| D13 | Image-converter plus no-image-parser guard. | Prevents silently empty documents. |

### 1.10 Pitfalls (document side)

- No byte progress and no resumable upload; `progress.completed` is the enqueue
  count and reaches N/N before parsing ends.
- **The 20-minute wait timer starts for all jobs at once.** With one Huey worker
  and a long queue (for example 100 large PDFs), later files can time out while
  still waiting. They are then reported as `timeout` failures even though they
  will finish later in Data; reconciliation re-reads the status only once.
- Aborted items are labelled "cancelled" although their server jobs continue.
- Closing a `done` dialog after a failed attach loses the ready ids with no
  warning.
- The name-conflict retry depends on the English substring `"already exists"` in
  the backend detail (`NAME_CONFLICT_DETAIL`). It is a named constant, but it
  couples retry logic to backend prose; a rewording silently disables the retry.
- Parse failure leaves an `ERROR` document in Data; enqueue failure deletes its
  placeholder. Two different cleanup policies on purpose.
- **A job that ends in error (neither cancelled nor timed out) is labelled as a
  parse failure.** In `useDocumentUpload.js` (`waitForJobs`), the `parseFailed`
  code is the fallback for every job failure that is not a cancel or a timeout,
  so an infrastructure failure reads like a bad file.
- **A malformed batch response can leak rows.** If `POST /documents/batch`
  answers 2xx with a `documents` value that is not an array, the error is thrown
  *after* the rows and folder were created, and the outer `catch` only calls
  `failSelection(BATCH)`; nothing calls `discardBatch`, so the placeholders stay
  in Data.
- `FILE_STATUS.PROCESSING` is never assigned (dead state).
- The folder-name effect omits `folderName`/`folderNameTouched` from its
  dependencies on purpose; it is fragile if someone "fixes" the lint warning.
- `DocumentFolderPicker`'s checkbox has both `onChange` and a row `onClick` with
  `stopPropagation`; it works but relies on that interplay.
- No automated test covers any of this area (see 1.11).

### 1.11 Tests

The whole frontend jest suite (including `SourcesDisplay.test.jsx`,
`GenerativeChat.test.jsx`, `TraceChunksPanel.test.jsx`, `traceUtils.test.js`)
was deleted in commit `df44e8459` ("feat: build the frontend with Vite"). There
is no `test` script (`package.json` has `start, build, preview, lint,
typecheck`), no test files and no `src/test-utils`. No test ever existed for the
document manager or upload components. Verify changes with `yarn lint`,
`yarn typecheck` and by running the app.

---

## Part 2. The retrieval trace visualization

### 2.1 Overview

Under each RAG answer, `components/generative/SourcesDisplay.tsx` offers two
toggles, **Chunks** and **Pipeline**, which open `RAG/TraceChunksPanel.jsx`:

- **Chunks view**: the chunks the model actually received, grouped by document.
- **Pipeline view**: what retrieval did: the queries, the retriever tree with
  each node's candidates, which candidates were dropped, and which node found
  each chunk.

The design principle: **the trace carries only chunk references; text lives once
in the references map.** The UI joins the two with a left-outer lookup.

### 2.2 End-to-end data flow

```mermaid
flowchart LR
    R[Retriever.retrieve] -- (chunks, trace node) --> MQ[RAGPipeline.multi_query_retrieval]
    MQ -- list of entries --> OUT[RAGWorkflow.process_output]
    OUT -- rows Queries/Dict/Trace/Timings/str --> JOB[job output]
    JOB --> GC[GenerativeChat]
    GC -- splitRAGOutputRows + parse --> SD[SourcesDisplay]
    SD -- trace, references, userMessage, sessionId --> TP[TraceChunksPanel]
    TP --> TU[traceUtils.js pure helpers]
    TP --> TT[RetrieverTraceTree]
```

Backend (`DashAI/back/models/RAG/RAG_pipeline.py`,
`DashAI/back/models/RAG/retrievers/trace_utils.py`): see
[10-retrievers.md](10-retrievers.md) and
[11-composite-and-agentic-retrievers.md](11-composite-and-agentic-retrievers.md)
for who adds which key.

Frontend: `GenerativeChat.jsx` partitions `process.output` by `data_type` with
`splitRAGOutputRows` (`components/generative/utils.ts`): `Queries`, `Dict`,
`Trace` and `Timings` rows are removed from the message rows; the **first** row of
each kind wins. `parseRAGTraceRow` is `JSON.parse` returning `null` on failure.
The `Dict` row is parsed with `JSON.parse`; if it starts with `{` but not `{"`, a
Python-dict repair is tried (quote replacement, `True/False/None` to JSON), and
finally a regex fallback that recovers only `document_id, document_name,
document_position, text`, **losing `page` and `source_positions`**. Messages get
`referenceOutput` (map or null) and `traceOutput` (parsed value or null). Some
comments in `GenerativeChat` still say the trace is "not rendered yet": stale
(the trace is rendered; the `Queries` row still is not).

`SourcesDisplay` renders when `referenceOutput || traceOutput`. It shows the
distinct document count (`referenceGroupKey` grouping, same as the panel) and the
two toggles. The Pipeline toggle is `aria-disabled` with a hint when
`filterRenderableEntries(trace).length === 0`; if the Pipeline view is active and
the trace stops being renderable it falls back to Chunks and refocuses. Toggling
the active view or pressing Escape closes the panel; focus returns to the last
toggle when the panel unmounts. The panel is mounted only while open, which is
why view and query selection reset when it is closed and reopened.

### 2.3 The payload contract

#### Top level (pipeline trace)

The trace is a **list**, built by `multi_query_retrieval`:

```json
[
  { "query": "first query text",  "retriever": { /* root trace node */ } },
  { "query": "second query text", "retriever": { /* root trace node */ } },
  { "stage": "rerank", "reranker": { /* node, no scores */ } }
]
```

- One `{query, retriever}` entry per query, in query order. With query
  transformation disabled there is exactly one entry whose `query` is the user
  message.
- The trailing `{stage: "rerank", reranker}` entry exists only when the
  query-transformation stage has a reranker **and** there are at least two
  queries (a single query keeps the retriever's own order). `TRACE_STAGE_RERANK =
  "rerank"` is mirrored in `constants/rag.js` and in the backend `RAG_constants.py`.
  The reranker node is built as `reranker.build_trace_node(reranked, {TRACE_POOL: pool_refs})`.

#### Node keys

| Key | Present | Meaning |
| --- | --- | --- |
| `name` | always | Class name of the retriever (`type(model).__name__`); shown untranslated. |
| `chunks` | always | Refs the retriever **returned**, in retrieval order. |
| `description` | only if the class declares its own `DESCRIPTION` | `{lang: text}` for en/es/pt/de/zh. Classes inheriting the generic base description emit none. |
| `representation` | when a template with at least one resolvable placeholder exists | `{lang: text}`, the class representation template rendered against the raw construction params (`model._trace_params`); `null`/absent if no placeholder resolves. |
| `schema_summary` | when the model exposes `get_schema_summary()` | Recursive `{class, params, children?}`. A broken summary fails the trace (no silent default). |
| `children` | composites (including single-child ones) | List of child nodes. Omitted for leaf retrievers. For agentic retrievers it holds the child nodes captured across **all** rounds, so a child class may repeat. |
| `scores` | cross-encoder only, and only when it actually re-scored (candidates greater than `top_k`) | `[{ref, score}]`: every scored candidate plus one entry per expanded unit carrying the maximum score of the positions it covers. Raw cross-encoder relevance, higher is better. When candidates are at most `top_k`, **no scores** are emitted. |
| `rounds` | agentic retrievers | Per-round summaries (round, name, requested_top_k, returned, added, verdict, call_retrievers, request/discard operations, applied, message, justification; the ensemble adds planning fields and per-call entries). |
| `selection` | agentic reranker | `{candidates, top_k, selected (1-based), llm_used, message, justification, dropped_operations}`. |
| `pool` | rerank entry's node only | Refs of every candidate the pool reranker received. |

Extras can never shadow the canonical keys `name, chunks, description,
representation, schema_summary` (`build_trace_node` raises `ValueError`).

#### Reference strings and the references map

`chunk_ref(chunk)` returns `"<document_id>_<document_position>"`. It is the
single source of truth for the join: the same string is the key of the `Dict`
output row (the references map), built in `_build_chunk_references`:

```json
{ "12_3": { "document_id": 12, "document_name": "report.pdf",
            "document_position": 3, "text": "...", "page": 2,
            "source_positions": null } }
```

`source_positions` is a list only for **retrieve-then-expand units**; the unit's
ref and `document_position` are those of its **first** covered chunk (the
expansion is built by `BaseRetriever._build_expanded_chunk`). The join is
**left-outer**: a trace ref missing from the map is not an error, it is a
candidate that did not reach the final answer.

#### What `RAGWorkflow.process_output` emits

Rows: `Queries`, `Dict` (references), `Trace` (the list above, JSON), `Timings`,
and the answer `str`.

### 2.4 `traceUtils.js`: the pure helpers

`RAG/traceUtils.js` has no React. Everything the panel derives goes through it:

| Helper | Behaviour |
| --- | --- |
| `asArray`, `isPlainObject`, `hasObjectRetriever` | Defensive coercion/checks. |
| `filterRenderableEntries(trace)` | Non-array gives `[]`; otherwise entries whose `retriever` is a plain object. This excludes the rerank entry (it has `reranker`, no `retriever`) and corrupt entries, so counts and discards ignore the rerank entry. |
| `findRerankNode(trace)` | First entry with `stage === "rerank"` and a plain-object `reranker`, else `null`. |
| `isQueryTransformed(entries, userMessage)` | More than one entry gives true; with 0 or 1 entries true only if the single `query` is a string different from the user message (an echo is indistinguishable from no transformation). |
| `getDocumentTitle(info, docId, t)` | Chain: `document_title`, `document_name`, `title`, `name`, then "Document {{id}}". The current backend emits only `document_name`; the rest is legacy tolerance. |
| `getSourcePositions(info)` | `source_positions` de-duplicated, finite, sorted; `null` if absent or empty. |
| `resolveChunkLabel(info, t)` | More than one position: contiguous gives a range ("Chunks 3-5"), otherwise a list ("Chunks 3, 5, 9"), each with or without "(page N)". Single: "Chunk N" using `document_position`. |
| `countCoveredChunks`, `describeChunkCount` | An expanded unit counts as its window size, a stored chunk as 1. Label is "N chunks" when units equal covered, else "N units (M chunks)". Unresolved refs count as 1. |
| `referenceGroupKey(ref, info)` | `String(document_id)` or, for a deleted document with no id, `name:<document_name or ref>`. |
| `groupReferencesByDocument(references)` | Preserves first-appearance order, skips non-object values, returns `[{key, docId|null, chunks:[{ref, ...info}]}]`. `docId = null` means "do not offer Open document". |
| `collectRefs(node)` | Recursive; the node's own chunks first, then children; de-duplicated. |
| `collectTraceStats(entries)` | `candidates` = ordered union of all refs of all queries; `perQuery[i].count` = recursive union size of that query's root. |
| `computeDiscardedRefs(entries, references)` | Candidates **not present as keys** in `references`. If `references` is not a plain object it returns `[]` (unknown: claim nothing); an explicit `{}` means everything is discarded. |
| `computeProvenance(entries)` | Map ref to `[{queryIndex (1-based), names[]}]`, attributing each ref to the **deepest** node(s) that listed it per query (siblings at equal depth are both named; refs only at the root name the root; nodes without a string `name` count for depth but add no name). |

### 2.5 `TraceChunksPanel`: structure and behaviour

**Module helpers.** `loadRetrieverComponents()` keeps one shared promise and a
module cache (`retrieverComponentsCache`) of `getRetrievalParadigm()` results
keyed by class name, retained across mounts (no flash on reopen). Failure returns
`{}` and resets the promise so a later mount retries. It exists because legacy
traces carry only the class name, and the registry is then the only source of
descriptions and representations. `toRetrieverConfig(section)` converts the
`retriever_model` section of `GET /rag/sessions/{id}/configuration`
(`{component, params:[{name,value}]}`) into `{component, params:{name:value}}`.
Constants: `TEXT_CLAMP_LENGTH = 480`, `TEXT_CLAMP_LINES = 8`.

**`buildTraceChunksModel`** derives everything from raw props: `entries`,
`groups`, `transformed`, `perQuery`, `discardedRefs`, `provenanceMap`,
`kept` (sum of validated reference chunks), `total = max(candidates.length, kept)`
(a corrupt or legacy trace can never claim more survivors than it renders),
`effectiveSelectedQuery` (an out-of-range index becomes `null` = "All", which
handles a trace replaced mid-poll), `selectedEntry`, `selectedChunkInfo`,
`rerankNode`.

**State:** `selectedQuery` (initially `null` = All if more than one entry, else
0, computed once), `highlightedRef`, `retrieverComponents` (initialised from the
module cache), `retrieverConfig` (fetched per `sessionId`; `null` on failure),
plus refs for scrolling/focus.

**Two views, both mounted, one `hidden`**, so query selection, expanded chunk
bodies and scroll position survive switching.

*Chunks view*: `UserMessageBlock` (quoted user message) and `FinalChunksPanel`:
the heading "Received chunks" with a count (chunks, documents), one
`DocumentGroup` per document (icon, title, per-group count via
`describeChunkCount`, an "Open document" icon only when `docId != null`), and a
`ChunkCard` per chunk (`Paper role="button" aria-pressed`): label
(`resolveChunkLabel`), provenance line ("Found by X (query N)"), copy button, and
`ChunkText` (clamped to 8 lines when over 480 chars with a per-card Show
more/less). Click/Enter/Space highlights the card (ignored if the user is
selecting text). No references gives `traceChunks.emptyState`. **No scores are
shown in this view.**

*Pipeline view*, in order:

1. `SelectedChunkPanel` (closable, with copy and provenance) or a hint
   (`selectedChunkHint`, only if references are usable).
2. `StoryStrip` (only when references exist): an intro ("Your message was
   rewritten into N search queries." or "The retriever searched with your message
   directly."), then a count ("X of Y retrieved chunks reached the answer." or
   "All N retrieved chunks reached the answer.", the `storyKept` / `storyKeptAll`
   keys in `generative.json`).
3. `PipelineViewContent`: if transformed, `QuerySummaryList` (one row per query:
   "Query N" chip, quoted text, candidate count) and `QuerySelectorChips` (an
   "All" chip only if more than one entry, one chip per query with the query
   text as tooltip, `aria-pressed`) and the quoted selected query; then
   `TraceTrees`; then `DiscardedBlock`.

`TraceTrees` renders a recessed box (`overflowX: auto`). "All" stacks every query
tree under a bold "Query N" heading (the heading "Query 1" also appears with a
single query / no transformation); a selected query renders just that tree. **In
the "All" view only**, after the query trees: if `rerankNode` exists and has both
`pool` and `chunks` arrays, a "Reranked the pool of P candidates, kept K" title
and a `RetrieverTraceTree` for the reranker node (no `configNode`, so no
config-derived captions); if the rerank entry exists but lacks `pool` or `chunks`,
an error alert `rerankMalformed` (commit `fc4279c8e`). The rerank node is **never**
shown when a single query is selected.

`DiscardedBlock`: muted monospace chips for candidates that never reached the
answer; clicking one raises the "discarded" warning snackbar.

**Interactions.**

- `handleChunkClick(ref)` (tree rows and discarded chips): if `references[ref]` is
  a plain object, `setHighlightedRef(ref)` (the final card highlights in Chunks
  view, the selected-chunk panel fills in Pipeline view, the active view scrolls
  it into view, smooth unless reduced motion); otherwise the warning snackbar
  `traceChunks.discarded`.
- `handleClearChunk` clears the highlight and moves focus to the panel body (the
  close button unmounts with the panel).
- `handleCopyChunk` uses `navigator.clipboard.writeText` with `\n` restored;
  success `common:copied`, failure `common:copyFailed` with the reason (commit
  `c9a9b23b7`: clipboard denial in webviews is otherwise silent).
- `handleOpenDocument(docId)` navigates to `/app/data/documents/{id}` and closes
  the panel.
- Effects: scroll the sources card into view on mount; reset body scrollTop on
  view/query change; load components; fetch the configuration.
- **Legacy (no renderable entries):** a single column with no tabs: the user
  message (no caption) and `FinalChunksPanel`; the panel title is "Chunks".
- Chrome: title, close X, `maxHeight: 60vh`, body a focusable scroll area.

### 2.6 `RetrieverTraceTree`: how nodes render

Geometry mirrors `pages/.../advanced/CompositeRetrieverBuilder` (`INDENT = 40px`,
chunk rows indented `CHUNK_INDENT = 28px` under their card, a vertical spine at
`cardX + INDENT/2` and a horizontal connector for non-root nodes).

**Only two node kinds are drawn.**

| Kind | Rule | Look |
| --- | --- | --- |
| Composite | node with at least one object child | teal border, `AccountTreeIcon` |
| Leaf | no children | brown border, `SchemaIcon` |

There is no special rendering for sequential, parallel, MMR, cross-encoder,
agentic or reranker nodes: they are all just composites with children. The
differences come only from the caption text and the optional score on chunk rows.

**Card content:** node `name` (class name, untranslated), a caption and the chunk
count label (`describeChunkCount` over the node's chunks resolved against
references).

**Caption precedence** (first non-empty wins):

1. `traceSchemaSummary`: rendered from `node.schema_summary`: "ClassName - label
   value - ..." for primitive params only; labels via `rag.schemaSummary.labels.<label>`;
   component-name values mapped to localized display names.
2. `configSchemaSummary`: computed from the session configuration and component
   metadata `schema_summary_parameters`, only if `configNode.component === node.name`.
3. `traceRepresentation`: `node.representation`, localized.
4. `configRepresentation`: component `metadata.representation` template plus
   config params.
5. `description`: `node.description` or the registry component description.
6. none.

So new traces are self-describing (decision D17), while old traces fall back to
the registry and the **current** session configuration, which may differ from what
actually ran.

**`configNode` mapping** (`resolveChildConfig`): a trace child is matched to a
configured child `{component, params}` by class name and **occurrence order**
among same-named siblings, reusing the last configured entry if the trace repeats
a child more than the configuration declares. This is how repeated agentic rounds
(which append the same child class repeatedly) still get a config caption.

**Chunk rows** (`TreeChunkRow`): a resolved ref shows "**document_name** - Chunk
label"; an unresolved ref shows the raw ref in a monospace chip.

**Score handling.** `node.scores` becomes a `Map(ref -> score)` (entries need a
string `ref`) and is printed as `score.toFixed(3)` right-aligned, only for finite
numbers, only for refs in that node's own `chunks`. There is no scale,
normalization or colouring. In practice only the **cross-encoder node** carries
scores; dense, BM25, TF-IDF, MMR, sequential, parallel and agentic nodes and the
pool reranker node show none. Scores are raw model outputs, not comparable across
nodes or queries, and absent when the child returned no more than `top_k`
candidates. Rows are `role="button"` (Enter/Space) only when the references map is
non-empty and `onChunkClick` is a function; a ref missing from a non-empty map is
still clickable (it triggers the discarded warning); with an empty or absent map
rows are inert.

### 2.7 Composite, agentic and reranker rendering, and what is not rendered

| Technique | Trace shape | What the UI draws |
| --- | --- | --- |
| Dense/BM25/TF-IDF leaf | no `children` | one brown leaf card with its chunks |
| Parallel | `children` = all children | teal card, one subtree per child |
| Sequential | `children` = `[first_node]` (the first stage) | teal card with the first-stage subtree |
| MMR, cross-encoder | `children` = `[child_node]` | teal card with one child subtree; cross-encoder rows show scores |
| Agentic single | `children` = child nodes across rounds, plus `rounds` | teal card with repeated child nodes; `rounds` ignored |
| Agentic ensemble | `children` = all consulted child nodes, plus `rounds` | teal card with several child nodes; `rounds` ignored |
| Agentic reranker | `children = [child_node]`, plus `selection` | teal card with one child; `selection` ignored |
| Pool reranker (query transformation) | separate trailing entry with `pool` | in "All" only: a titled tree for the reranker node with its kept chunks, no scores, no config captions |

**Not rendered at all by the UI:** `rounds`, `selection`, `calls`, per-round
verdict messages and justifications, `added/returned/requested_top_k`, the
content of `pool` (only its length appears in the rerank title), and the
`Queries` row. The agentic structure is visible only as repeated child nodes.
Live narrative (messages and justifications) appears during the turn through
`RAGChatProgress` (see [03-frontend-architecture.md](03-frontend-architecture.md)),
not in the post-hoc trace. This is a candidate improvement (see
[07-future-work.md](07-future-work.md)).

### 2.8 Degradation matrix

| Situation | Behaviour |
| --- | --- |
| No trace (legacy session) | Single-column Chunks panel, no tabs; Pipeline toggle disabled. |
| Trace with no object retrievers | Same as above. |
| References absent (`null`) | No discard claims (`[]`), no story strip, tree rows inert. |
| References `{}` | Every candidate shown as discarded. |
| Reference of a deleted document | Grouped by `name:<document_name>`, `docId = null`, no "Open document". |
| Trace shrinks while polling | Out-of-range `selectedQuery` falls back to "All". |
| Malformed rerank entry | `rerankMalformed` alert (All view only). |
| Trace grows after mount | Initial `selectedQuery` is **not** re-initialised (only shrink is handled). |
| `Dict` row not valid JSON | Python-dict repair, then a lossy regex fallback (loses `page`, `source_positions`). |
| Old trace without `schema_summary` / `representation` | Captions fall back to registry and the current session configuration. |

### 2.9 Design decisions (trace side)

| # | Decision | Why |
| --- | --- | --- |
| T1 | The trace carries only refs; text lives once in the references map; join is left-outer. | No duplicated payload; "discarded" is computed (candidates minus references), never stored. |
| T2 | History: modal "View chunks", then merged trace and chunks, then inline under the answer with two toggles (commits `f0e061f4e`, `5898efa6e`, `edc1b66bb`). | The sources belong to the answer. |
| T3 | Every helper tolerates null or malformed input; two intentional "unknown" semantics (absent map: claim nothing; empty map: all discarded). | Legacy sessions, trace shrinking while polling, deleted documents. |
| T4 | Provenance attributes a chunk to the deepest node that returned it. | "Found by BM25 (query 2)" names the real source, not the composite that forwarded it. |
| T5 | Nodes are self-describing: `description`, `representation`, `schema_summary` embedded per language by the backend. | An old answer still shows the configuration that produced it. Registry/session-config fallbacks exist only for older traces. |
| T6 | The rerank step is a separate trailing entry, not a child. | Existing per-query consumers are unaffected; the UI shows it only in "All". |
| T7 | Both views stay mounted; one is `hidden`. | Query selection, expanded bodies and scroll survive switching. |
| T8 | Accessibility conventions everywhere: reduced motion, `aria-expanded/controls`, keyboard operability, focus return after unmount, live summaries. | Consistent with the rest of the module. |
| T9 | Raw reference text only (no re-fetch of documents). | The Chunks view must work offline of the Data module and for deleted documents. |

### 2.10 Pitfalls and a verified bug (trace side)

#### Confirmed by code analysis: false "discarded" chips under retrieve-then-expand

Status: **confirmed by reading the code; not reproduced at runtime.**

The mechanism:

1. Retrieve-then-expand is applied **per retriever** by
   `BaseRetriever._apply_retrieval_expansion` at the end of each `retrieve()`
   (dense, BM25, TF-IDF, cross-encoder, MMR, sequential, parallel, agentic
   variants), only when that retriever has `enable_retrieve_then_expand` on.
2. An expanded unit is a synthetic `Chunk` whose `document_position` (hence its
   ref `"<doc>_<first_position>"`) is the **first** covered position, with
   `source_positions` listing all covered ones. The final references map is
   keyed by the refs of the chunks finally returned.
3. Case A: expansion is enabled only on an outer retriever, while its children
   do not expand. The child nodes' `chunks` list the **raw** refs
   (`doc_5`, `doc_6`, `doc_7`); the outer node returns the merged unit
   `doc_5` with `source_positions [5,6,7]`. Raw refs `doc_6` and `doc_7` are in
   the trace but are **not keys** of `references`.
4. Case B: a leaf expands and a parent expands again over the leaf's
   output: the parent's unit is anchored on the first chunk of its own windows,
   so a child's unit ref that starts elsewhere is not a key.

`computeDiscardedRefs` only tests `hasOwnProperty(references, ref)` and never
consults `source_positions`, so in both cases those raw refs appear in the
"discarded" block (and clicking them shows the "discarded" warning) even though
their text is inside a kept unit. It also inflates the candidate total in the
"Kept X of Y" strip (`kept` counts units; `candidates` counts raw refs), and the
tree rows for those refs are clickable but resolve to "discarded". When
expansion is enabled on the **same** retriever that produced the unit and
nothing merges above it, refs are consistent and no false chip appears. Fix idea:
treat a candidate as kept when it falls inside any reference's `source_positions`
for the same document.

#### Other pitfalls

- **Literal `\n` rewriting.** `ChunkText` and the copy handler apply
  `text.replace(/\\n/g, "\n")`, which rewrites every literal backslash-n
  sequence, including legitimate text such as LaTeX `\newcommand` or Windows
  paths in `.tex`/code documents (display and copy).
- Scores are raw, not comparable across nodes/queries, and absent when
  candidates are at most `top_k`.
- The pool reranker's caption never uses session config (no `configNode`).
- The initial `selectedQuery` ignores later trace growth.
- `getDocumentTitle` fallbacks (`document_title`, `title`, `name`) are legacy
  tolerance; the backend never emits them.
- The `Dict` regex fallback is lossy (loses `page`, `source_positions`).
- Old-trace captions use the **current** configuration, which can mislead if the
  configuration changed after the answer.
- The in-code comment "Queries/Trace ... not rendered yet" in `GenerativeChat` is
  stale.

### 2.11 Where to change what

| I want to... | Touch |
| --- | --- |
| Add a new key to a trace node | Backend `build_trace_node` extensions (never a canonical key), then render it in `RetrieverTraceTree`; document it in the table in 2.3. |
| Show agentic rounds/verdicts | New renderer fed by `node.rounds` / `node.selection`; today nothing reads them. |
| Change what counts as discarded | `computeDiscardedRefs` in `RAG/traceUtils.js` (and see the verified bug above). |
| Change chunk labels | `resolveChunkLabel` and the `generative:traceChunks.*` keys in all five locales. |
| Change what the upload accepts | `upload/fileSelection.js` (filters), `upload/uploadConstants.js` (limits, enums), and keep the server cap in `jobs.py` in sync. |
| Change upload timeouts | `JOB_TIMEOUT_MS`, `ATTACH_CLOSE_TIMEOUT_MS` in `upload/uploadConstants.js`. |
| Add a per-file "parsing" state | Wire `FILE_STATUS.PROCESSING` in `useDocumentUpload.waitForJobs` (the enum, colours and labels already exist). |
