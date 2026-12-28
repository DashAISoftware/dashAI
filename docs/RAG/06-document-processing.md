# Document Processing

This document describes how the RAG module obtains the text it indexes: the
_Document Loading_ stage of the pipeline. Documents are owned by the **Data
module** and parsed there once; RAG sessions only reference them. This page
covers the document loaders that turn a file into structured text, the storage
model, the upload and parsing flow, the RAG loading stage, how a session
attaches documents, the REST API, and the frontend document manager.

## Ownership

**A document belongs to the Data module, not to a RAG session.** The
`data_document` row is the document; a session only records that it uses one, by
inserting a row in `rag_session_document` (`session_id`, `data_document_id`,
unique together). Several sessions may use the same document and none may change
it, so detaching (or deleting the session) deletes the link, never the
document. `GenerativeSession.document_links` carries the `all, delete-orphan`
cascade that removes those links when the session goes.

The session's JSON list `parameters["documents"]` still holds the ids the
pipeline, the chunk-set signature, the chat guard and the parameter history read.
`SessionDocumentService.sync_session_documents()` rebuilds it from the links and
appends a `GenerativeSessionParameterHistory` entry whenever it changes: the
links are the authority, the list is derived.

Two consequences worth knowing:

- **Chunk sets are not shared between sessions.**
  `ChunkingService.build_chunk_set_signature` hashes the owning `session_id`, the
  document ids and the chunking configuration, so two sessions over the same Data
  documents each get their own chunk set (and their own chunk rows). Ownership
  stays per session, but the *fitted artifacts* are content-addressed and shared:
  a sparse retriever's fitted state and a document's embedding matrix are stored
  under a hash of the corpus content (document ids, chunk positions and chunk
  text hashes) plus the chunking configuration and the parameters that shape
  them, so the second session loads what the first one fitted instead of
  re-fitting or re-embedding. Different chunking always gets its own folder,
  even if it happens to produce identical chunks. Cleanup keeps a shared folder
  until the last row referencing it is deleted.
- **A document cannot be deleted while a RAG session uses it.**
  `DELETE /api/v1/documents/{id}` returns `409` and lists the sessions (and the
  notebooks deleted with it). The `data_document_id` foreign key's
  `ondelete="RESTRICT"` encodes the same rule, though SQLite does not enforce it
  in this application.

## Supported File Types

The types a document can have come from the **document data loaders** registered
in `get_initial_components()`. Each loader declares `SUPPORTED_EXTENSIONS` and
parses one file into a `DashAIDocument`:

| Loader                          | Extensions                     | Library        |
| ------------------------------- | ------------------------------ | -------------- |
| `PlainTextDocumentDataLoader`   | txt, md, rst, tex, csv         | stdlib         |
| `PypdfDocumentDataLoader`       | pdf                            | `pypdf`        |
| `PdfPlumberDocumentDataLoader`  | pdf                            | `pdfplumber`   |
| `PdfMinerDocumentDataLoader`    | pdf                            | `pdfminer.six` |
| `PythonDocxDocumentDataLoader`  | docx                           | `python-docx`  |
| `UnstructuredDocumentDataLoader`| docx, pptx, xlsx, html, htm, md, eml, msg | `unstructured` (+ pinned `en_core_web_sm` wheel) |

Several loaders can declare the same extension (three claim `pdf`, two claim
`docx`, two claim `md`); the upload dialog lets the user pick one parser per
extension, and the loader chosen is stored on the document. `Unstructured`
additionally needs its pinned spaCy model, which is a component download
(`DOWNLOAD_SIZE_BYTES = 12_806_118`) and refuses to parse until present; its
usage analytics and startup notice are disabled through environment variables.

A parsed document is not a single string: it is an ordered list of **items**
that are either `Text` or `DashAIImage`, each carrying its page and an element
`kind`. RAG keeps only the `Text` items. CSV files go through the plain-text
loader and are treated as free text, not structured data. This is a known limitation
(see [`05-known-limitations.md`](./05-known-limitations.md)).

## Document Loaders

Loaders subclass `DocumentDataLoader` (`dataloaders/classes/document_dataloader.py`),
itself a `DataLoader` with `DATA_KIND = "document"`, and implement
`load_document(file_path: str, params) -> DashAIDocument`. `resolve_params` fills
omitted fields from the schema placeholders, so a payload that omits a field
validates exactly as the submitted form would. The `SCHEMA` drives the Data
module's upload form.

The six concrete loaders and their parameters (defaults in parentheses):

| Loader                         | Extensions             | Parameters                                                                                              |
| ------------------------------ | ---------------------- | ------------------------------------------------------------------------------------------------------- |
| `PlainTextDocumentDataLoader`  | txt, md, rst, tex, csv | `encoding` (utf-8), `split_paragraphs` (False)                                                           |
| `PypdfDocumentDataLoader`      | pdf                    | `strict` (True), `granularity` (block), `extract_images` (False)                                         |
| `PdfPlumberDocumentDataLoader` | pdf                    | `password` (None), `x_tolerance` (3.0), `y_tolerance` (3.0), `layout` (False), `extract_tables` (False), `granularity` (block), `block_gap` (0.6), `detect_headings` (True) |
| `PdfMinerDocumentDataLoader`   | pdf                    | `password` (None), `line_margin` (0.5), `char_margin` (2.0), `boxes_flow` (0.5), `detect_vertical` (False), `granularity` (block), `detect_headings` (True) |
| `PythonDocxDocumentDataLoader` | docx                   | `extract_images` (True), `include_headers_footers` (False)                                               |
| `UnstructuredDocumentDataLoader` | docx, pptx, xlsx, html, htm, md, eml, msg | `include_headers_footers` (False)                                              |

`granularity` is `block` or `page`: whether one text item spans a layout block
or a whole page. Parameters named in `SENSITIVE_PARAMS` (the PDF `password`) are
blanked by `redact_params` before they are stored or returned.

`PythonDocxDocumentDataLoader` maps Word styles to item kinds: Title, Heading 1
to 9 and outline levels become headings, Quote and Caption become quotes and
captions, HTML Preformatted becomes code, and numbered paragraphs become list
items (ordered unless the numbering level draws bullets). Tables keep their rows
and a repeated header row marks the table as headed. Embedded images are stored
right after the paragraph that contains them when `extract_images` is on.

`UnstructuredDocumentDataLoader` maps every element `unstructured` returns to a
kind: `Title` becomes a `heading` (level from the category depth, capped at
1 to 6), `ListItem` a `list_item`, a `Table` with HTML a `table` item carrying
its rows and header row, `Header` and `Footer` become `page_header` and
`page_footer`, `FigureCaption` a `caption`, `CodeSnippet` a `code` item, and
everything else a paragraph. It skips `PageBreak` and `Image` elements, and
uses the slide or sheet number as the page. Heading levels and list depths are
counted from the shallowest element in the file.

## Storage Model

- **`data_document`**: the document: `id`, `name` (unique), `file_name`,
  `file_type`, `file_hash`, `file_path`, `dataloader`, `dataloader_params`
  (JSON), `converter_pipeline` (JSON), `content_counts` (JSON), `total_pages`,
  `folder_id`, `huey_id`, `status`, plus timestamps. `name` is unique across
  the Data module; `file_path` is filled when parsing starts and `file_hash`
  when it finishes, so both are empty while the row is `NOT_STARTED`.
- **`rag_session_document`**: one row per (session, document) link: `session_id`
  FK → `generative_session.id` (`ondelete=CASCADE`), `data_document_id` FK →
  `data_document.id` (`ondelete=RESTRICT`), unique on the pair.
- **`rag_chunk_set` / `rag_chunk_set_document`**: the identity of the chunks a
  session built over a set of documents. `rag_chunk_set.session_id` is the owner
  (NULL only for chunk sets built before sessions owned them, which the startup
  backfill deletes), `signature` is unique and `parameters` stores the resolved
  chunking configuration; `rag_chunk_set_document` is the membership with
  `path` and `n_chunks` per document, unique on `(chunk_set_id, document_id)`.
  There is **no chunk table**: the chunks themselves are stored on disk under
  `<RAG_PATH>/chunk_sets/<chunk_set_id>/<document_id>/` as `text.arrow` plus a
  `document.json` sidecar. See
  [13-chunking-and-embeddings.md](./13-chunking-and-embeddings.md).

### Files on disk

Each document owns a folder `<DOCUMENTS_PATH>/<uuid>/`:

- `source/<file_name>`: the uploaded file, copied verbatim.
- `document/document.json`: the format version, metadata and `content_counts`.
- `document/text.arrow`, `document/image.arrow`: one Arrow IPC file per content
  type present, with `content`, `position`, `page`, `kind` and `attrs` columns.

`save_document` replaces the `document/` directory atomically, so no file from a
previous version survives. `file_hash` is the SHA-256 of the source file,
computed by the job when it parses it; unlike the retired session-owned design,
files are **not** content-addressed, so two documents with identical bytes get
separate folders.

## Upload and Parsing

Uploading a document is a Data-module flow, not a RAG one. A single file uses
two calls:

1. `POST /api/v1/documents/` creates a `NOT_STARTED` row, resolving the loader
   and validating that the file extension is supported and that the loader
   parameters validate. The optional `folder_id` files the document in an
   existing Data folder. A taken `name` is `409`; an unknown folder is `404`; an
   empty name, an unknown loader, an unsupported extension or invalid parameters
   are `422`.
2. `POST /api/v1/job/` with `job_type=DocumentJob` and the file as multipart runs
   the parse. `DocumentJob` copies the upload to `source/`, hashes it, calls
   `load_document`, saves the parsed document under `document/`, fills
   `file_name`, `file_type`, `file_hash`, `content_counts`, `total_pages` and the
   redacted loader parameters, and marks the row `FINISHED`. Any failure deletes
   the partial folder and marks the row `ERROR`.

A whole folder (or a multi-file selection) uses one **atomic** batch instead:

`POST /api/v1/documents/batch` with
`{"folder_name": "thesis" | null, "files": [{name, file_name, dataloader,
dataloader_params}, ...]}` validates every file and the folder name before
writing, then creates the optional `Folder` row plus one `NOT_STARTED`
`DataDocument` per file in a single transaction. It returns
`{"folder": {...} | null, "documents": [...]}` in request order. Any conflict
(taken folder or document name) is `409`; an invalid loader, extension or
parameter set is `422`; nothing is written in either case. There is no hard
per-batch file limit (the dialog asks for confirmation above 100 files) and each
file is still capped at 4 GiB by `POST /api/v1/job/`. A name lookup is chunked
(500 names) so a very large batch cannot exceed SQLite's bound-parameter limit.

The batch service (`services/documents/document_batch_service.py`) owns the
validation, uniqueness checks and transaction; the endpoint only parses and maps
errors. It also takes SQLite's write lock before filing a document into an
existing folder (`services/documents/folder_lock.py`), and `DELETE /folder/{id}`
takes the same lock before reading its documents. That closes a race where a
document could keep a `folder_id` pointing at a folder deleted concurrently,
since the app does not enable `PRAGMA foreign_keys` and the model's
`ondelete="SET NULL"` is therefore not enforced by SQLite.

Subfolders inside an uploaded folder are flattened: the files keep their
relative path in the upload dialog for readability, but they all become direct
members of the one folder requested in the batch.

### Converter pipelines

Both create endpoints accept an optional `converter_pipeline`: an ordered list
of `{"converter": "<component name>", "params": {...}}` steps, with unknown
step keys rejected. The pipeline is **batch-level**: the same steps run on every
document of the request, and each `data_document` row stores the list in its
`converter_pipeline` JSON column (returned by the document schemas).

Order matters. The steps run one after the other, and each step sees the
document the previous steps produced. Scope is **automatic**: a step runs on
every content type its converter declares (`document_allowed_types` when
present, otherwise `allowed_types`; a converter declaring neither runs on every
content type the document has). There is no manual scope to send. When the
document has none of a step's content types, the step is **skipped**, not
failed: for example, an `OCRConverter` step on a parse that extracted no
images does nothing to a text-only document. The per-step result is recorded in
the saved document's `metadata["converter_pipeline"]` as
`{converter, status: "applied" | "skipped", content_types, reason?}`; skipped
steps carry the reason. `drop_source_columns` is accepted for compatibility with
notebook converter payloads and ignored: a document pipeline rewrites items, not
columns.

Converter parameters are stored and returned like notebook converter
parameters. A component must not declare secrets in its schema; the document
response only redacts the loader parameters it already knows as sensitive.

Validation happens before any row is written. A converter that is unknown,
runs on datasets, is supervised, changes the row count without being a
`DocumentConverter`, or has invalid parameters answers `422` and creates
nothing. A converter whose weights are not downloaded answers `409`, like a
document loader that still has to be downloaded. `DocumentJob` applies the
pipeline after parsing and before saving, so `content_counts`, the saved
`document/` folder and the row all reflect the converted items; a failing step
marks the row `ERROR` and removes the partial folder. OCR needs a loader that
actually extracts images (for example a PDF loader with image extraction on):
scanning a text-only parse finds no `Image` items and the step is skipped.

`OCRConverter` is the other OCR step: it reads each Image item with GOT-OCR 2.0
(`stepfun-ai/GOT-OCR-2.0-hf`, about 1.1 GB, a component download). Both
converters keep the image by default (`keep_image`) and insert the recognised
text right after it.

`SuryaOCRConverter` is an alternative to `OCRConverter`. It runs Surya's
`datalab-to/surya-ocr-2.5` checkpoint in-process with Transformers and PyTorch,
using only the packages DashAI already installs through `pip` or `uv sync`. No
Docker, inference server, or extra executable is needed, and it adds no packages
of its own. Download the converter's model in DashAI's component manager before
processing (about 1.4 GB). The download fetches only the files Transformers
loads: the weights, the configs, the tokenizer, the processor and the chat
template.

Each page is read with Surya's whole-page OCR prompt. The page image is scaled
to at most 6,291,456 pixels, the full-page reference size. `Maximum tokens per
page` (`max_tokens`, default 12,288, allowed range 128 to 16,384) caps the
output. A page whose output reaches that cap is cut off, so the step fails with
an error instead of saving partial text; raise the limit for dense pages. A page
that degenerates into a repetition loop also fails the step. A failing page
fails the whole document conversion; pages are not skipped, so inspect the
document and adjust the budget before
retrying. Each page becomes one paragraph item holding its text in reading
order. Layout labels, coordinates, and HTML tags are not stored; prompt-like
special tokens that occur literally in the page text are removed too.

Surya's weights use the OpenRAIL-M model license (the converter only downloads
them; DashAI's own code remains MIT). The checkpoint is about 1.4 GB and CPU
inference is slow, so a GPU or a small page batch is strongly recommended.

The device selector uses PyTorch's CUDA detection, unlike GGUF LLMs, which use
llama.cpp's device detection. If PyTorch was installed as a CPU-only build,
install CUDA-enabled PyTorch (with `uv sync --extra cuda`) and restart DashAI;
then the GPU options will appear.

The status moves `NOT_STARTED → DELIVERED → STARTED → FINISHED` (or `ERROR`);
`DELIVERED` and `STARTED` are the "busy" states that block deletion. A failed
parse leaves an `ERROR` row in the Data module so the user can inspect or delete
it; it is never attached to a session.

## The RAG Loading Stage

`DocumentService.load(document_ids)` (`services/RAG/document_service.py`) turns
finished rows into the parsed content the chunkers read:

1. Looks each `DataDocument` up; a missing row or one whose status is not
   `FINISHED` raises `ValueError`.
2. Calls `load_document(<file_path>/document)` (the stored `DashAIDocument`) and
   wraps it in a `SourceDocument(id, file_name, content)`
   (`models/RAG/documents/source_document.py`), keyed by document id.

Nothing is extracted again here. `BaseChunkingModel.chunk()` keeps only the
`Text` items of `content` (images are ignored), joins them with `"\n\n"` and
records each chunk's pages and source items (see
[13-chunking-and-embeddings.md](./13-chunking-and-embeddings.md) §1.2). The
pipeline loads these once per run (`SetupService` calls
`DocumentService.load(config.documents)`). Documents never change after parsing,
so every session using a document sees the same text.

## Attaching Documents to a Session

`SessionDocumentService` (`services/RAG/session_document_service.py`) owns the
links:

- `attach(session_id, document_ids)`: validates that the session is a RAG
  session and that every document exists and is `FINISHED` (an unfinished one
  raises `DocumentNotReadyError`, surfaced as `409`). Documents already linked
  are skipped. When anything new is linked it discards the session's indexes,
  inserts the links, rebuilds `parameters["documents"]` with a history entry, and
  commits once.
- `detach(session_id, document_id)`: discards the indexes, deletes the single
  link and rebuilds the list. The document stays in the Data module.
- `list_documents`, `sessions_using` and `linked_document_ids` read the links.

## Invalidation

Changing a session's documents, updating its parameters, or deleting the session
calls `CleanupService.invalidate_session_artifacts(session_id)`, which deletes
every `rag_chunk_set` the session owns together with everything fitted on it: its
chunking model (once no other pipeline references it), its retrievers, its
embedding matrices and their on-disk storage folders, and the chunks and
membership rows themselves. Chunk sets carry their owner, so this never reaches
another session's index. Nothing is eagerly recomputed: the next pipeline run
re-chunks and rebuilds retrieval automatically.

The method takes `commit=False` so a caller can make it part of a larger unit of
work; on-disk paths are queued with `remove_after_commit` and removed only after
the transaction commits, since an `rmtree` cannot be rolled back.

## API

Data-module document endpoints (`api_v1/endpoints/data_documents.py`, prefix
`/api/v1/documents`):

| Method | Path                                         | Purpose                                                        |
| ------ | -------------------------------------------- | -------------------------------------------------------------- |
| POST   | `/api/v1/documents/`                         | Create the placeholder row (201)                               |
| POST   | `/api/v1/documents/batch`                    | Create an optional folder + N placeholder rows atomically (201) |
| POST   | `/api/v1/documents/from-notebook`            | Save a document notebook as a new document (201)               |
| GET    | `/api/v1/documents/`                         | List every document                                            |
| GET    | `/api/v1/documents/{id}`                     | One document                                                   |
| PATCH  | `/api/v1/documents/{id}`                     | Rename and/or move to a folder                                 |
| DELETE | `/api/v1/documents/{id}`                     | Delete (204; 409 while parsing or in use by a RAG session)     |
| GET    | `/api/v1/documents/{id}/content`             | A page of items in reading order                               |
| GET    | `/api/v1/documents/{id}/outline`             | Structure without content                                      |
| GET    | `/api/v1/documents/{id}/images/{position}`   | One image item                                                 |
| GET    | `/api/v1/documents/{id}/source`              | Download the original file                                     |
| GET    | `/api/v1/documents/{id}/source/view`         | Original file inline                                           |

The upload file itself is sent to the generic job endpoint
(`POST /api/v1/job/`, `job_type=DocumentJob`), which is what
`RAGDocumentUpload` calls.

RAG session-document endpoints (`api_v1/endpoints/rag.py`, prefix `/api/v1/rag`):

| Method | Path                                                       | Purpose                                           |
| ------ | ---------------------------------------------------------- | ------------------------------------------------- |
| GET    | `/api/v1/rag/sessions/{session_id}/documents`              | Documents the session uses                        |
| POST   | `/api/v1/rag/sessions/{session_id}/documents`              | Attach documents (`{"document_ids": [...]}`)      |
| DELETE | `/api/v1/rag/sessions/{session_id}/documents/{document_id}`| Detach (204)                                      |

The session-scoped `/api/v1/document` router (upload, per-document
extractor and `related-sessions`) is not part of the API; documents are handled by the Data
module. There is no global RAG document list.

## Frontend

Documents are managed from inside the session, in its left panel
(`DocumentsSection.tsx`, mounted by `RAGSessionPage.tsx`). There is no standalone
RAG documents page: `/app/generative/rag/documents` redirects to the RAG home.

Under `components/generative/RAG/` (`RAGSessionPage` lives in
`pages/generative/RAGSession/`):

- `DocumentsSection.tsx`: the session's document panel: the list with loose
  documents first and one collapsible section per Data folder (grouping and
  rows are internal to this file, in `groupDocuments` and `DocumentRow`), the
  "add from Data" picker, the upload button, and per-row preview and detach.
- `AddFromDataDialog.jsx`: the "Data documents" picker: a folder-and-document tree
  (`DocumentFolderPicker.jsx`) that selects whole folders and loose documents
  together, disables documents already attached or still parsing, shows the
  focused document's details on the right, and attaches the resulting id set.
  It uses `DocumentPickerDialog.jsx` and `DocumentStatusTag.tsx`.
- `useDocumentFolderSelection.js`: the selection model: a single set of document
  ids, with each folder's checked/indeterminate state derived from its
  selectable documents, so a folder selection is the snapshot of its current
  contents.
- `RAGDocumentUpload.jsx`: uploads one folder or several loose files into the Data
  module in a single pass. It reads file and directory drops
  (`webkitRelativePath`/`webkitGetAsEntry`), groups the selection by extension,
  lets the user pick one parser per extension, creates the folder and the
  placeholders with `POST /api/v1/documents/batch`, enqueues one `DocumentJob`
  per file, and attaches every parsed document once at the end. Files with no
  compatible parser, hidden/system files, empty files and files over 4 GiB are
  reported as skipped. The run can be aborted: pending job polling is stopped
  and the documents that already finished are attached before the dialog closes.
  Its helpers live in `upload/` (`DocumentSourcePicker.jsx`, `useDocumentUpload.js`).
  The same dialog carries the optional **processing pipeline** editor
  (`upload/DocumentPipelineEditor.jsx` / `upload/PipelineStepCard.jsx`): an ordered
  list of document converters (OCR, text splitting, filters) configured once and
  applied to every uploaded file. Each step shows the content types its converter
  declares, its download control and its parameter form; the upload stays disabled
  while a step's form is invalid or one of its required downloads is missing.
- `DocumentPreviewModal.jsx`: the "show me the document" view on row click; it
  fetches the Data document, renders it with the shared `DocumentRenderer`
  (`components/documents/`), and links to `/app/data/documents/{id}`.
  `DocumentSourcePreviewDialog.jsx` previews the original file.

The API clients are `api/rag.ts` (`listSessionDocuments`,
`attachSessionDocuments`, `detachSessionDocument`) and `api/documents.ts`
(`createDocument`, `createDocumentsBatch`, `enqueueDocumentJob`, `getDocument`,
and the content, outline and source helpers).

## Related Docs

- [`01-overview.md`](./01-overview.md): module overview and component types.
- [`02-backend-architecture.md`](./02-backend-architecture.md): service layer,
  chunking, and pipeline architecture.
- [`05-known-limitations.md`](./05-known-limitations.md): known limitations and
  operational notes.
