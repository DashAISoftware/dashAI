---
title: API
sidebar_label: API
---

The RESTful API of dashAI is at `/api/v1`. Most endpoints return JSON. The API is built
with **FastAPI**, and its interactive documentation is at `/api/v1/docs` (Swagger UI) and
`/api/v1/redoc`.

## Authentication

The API has no login, but every request must carry the secret of the current launch.
dashAI generates a random secret each time it starts and gives it to its own frontend in
an `HttpOnly` cookie when it serves the app, and refuses requests without it.
Scripts and server deployments send it in an `Authorization: Bearer <secret>` header;
set the `API_TOKEN` setting to make it a fixed value. Requests without the secret get a
`401` response.

Besides, requests that change something (`POST`, `PUT`, `PATCH`, `DELETE`) and WebSocket
connections are refused with a `403` when their `Origin` is a site other than the one
serving dashAI, unless that origin is listed in the `CORS_ALLOWED_ORIGINS` setting.
Requests without an `Origin` header, such as those of scripts, are not affected.

## Router Structure

| Router file             | Resource                     | Purpose                                                        |
| ----------------------- | ---------------------------- | -------------------------------------------------------------- |
| `components.py`         | `/api/v1/component`          | List and filter registered components                          |
| `datasets.py`           | `/api/v1/dataset`            | Create, list, preview, and edit datasets                       |
| `data_documents.py`     | `/api/v1/documents`          | Documents (PDF, DOCX, text) of the Data module                 |
| `folders.py`            | `/api/v1/folder`             | Folders that organize the items of the Data module             |
| `dataset_source.py`     | `/api/v1/dataset-source`     | Search and import datasets from external sources (Data Hub)    |
| `datafile.py`           | `/api/v1/datafile`           | Files downloaded from external sources                         |
| `notebook.py`           | `/api/v1/notebook`           | Notebooks, with their explorers and converters                 |
| `explorers.py`          | `/api/v1/explorer`           | Data explorations and their results                            |
| `converters.py`         | `/api/v1/converter`          | Data transformations applied in a notebook                     |
| `model_sessions.py`     | `/api/v1/model-session`      | Model sessions, with export and import                         |
| `splitters.py`          | `/api/v1/splitter`           | Preview of how a dataset will be split                         |
| `runs.py`               | `/api/v1/run`                | Training runs, metrics, plots, and model export                |
| `metrics.py`            | `/api/v1/metrics`            | Live training metrics (WebSocket)                              |
| `explainers.py`         | `/api/v1/explainer`          | Global and local explanations                                  |
| `predict.py`            | `/api/v1/predict`            | Predictions on new data                                        |
| `reports.py`            | `/api/v1/report`             | Evaluation reports (confusion matrix, ROC, and others)         |
| `statistical_tests.py`  | `/api/v1/statistical-tests`  | Statistical tests to compare runs                              |
| `jobs.py`               | `/api/v1/job`                | Enqueue jobs and follow their status                           |
| `generative_session.py` | `/api/v1/generative-session` | Generative sessions, their parameters, export, and import      |
| `generative_process.py` | `/api/v1/generative-process` | Each generation inside a generative session                    |
| `prompts.py`            | `/api/v1/prompt`             | Prompt library for generative and RAG sessions                 |
| `rag.py`                | `/api/v1/rag`                | RAG presets, configuration, documents, and index               |
| `loaded_models.py`      | `/api/v1/loaded-models`      | Models kept loaded in memory, and unloading them               |
| `plugins.py`            | `/api/v1/plugin`             | Search, install, upgrade, and remove plugins                   |
| `credentials.py`        | `/api/v1/credential`         | Credentials for external services (Hugging Face, Kaggle, etc.) |
| `hardware.py`           | `/api/v1/hardware`           | System resource usage                                          |
| `system.py`             | `/api/v1/system`             | Check, download, and install updates                           |
| `app_config.py`         | `/api/v1/app-config`         | Options the frontend reads on load                             |
| `auth.py`               | `/api/v1/auth`               | Gives the launch secret to the development frontend            |

## Key Endpoints

### Components

```http
GET /api/v1/component/
GET /api/v1/component/?select_types=["Model","Metric"]
```

Returns all registered components with their schemas and metadata. Accepts an optional
`select_types` query parameter to filter by component category. The frontend uses this
response to render configuration forms dynamically.

### Datasets

```http
GET    /api/v1/dataset/
POST   /api/v1/dataset/
DELETE /api/v1/dataset/
GET    /api/v1/dataset/{dataset_id}
PATCH  /api/v1/dataset/{dataset_id}
DELETE /api/v1/dataset/{dataset_id}
GET    /api/v1/dataset/{dataset_id}/sample
GET    /api/v1/dataset/{dataset_id}/info
GET    /api/v1/dataset/{dataset_id}/types
GET    /api/v1/dataset/{dataset_id}/model-sessions-exist
GET    /api/v1/dataset/filter/
POST   /api/v1/dataset/copy
POST   /api/v1/dataset/preview_with_types
POST   /api/v1/dataset/validate_type_changes
PATCH  /api/v1/dataset/{dataset_id}/columns/rename
PATCH  /api/v1/dataset/{dataset_id}/columns/{column_name}/encoder
GET    /api/v1/dataset/{dataset_id}/export/csv
```

`POST /` creates a dataset entry with status `NOT_STARTED`; the file is then sent as
multipart form data with a `DatasetJob` (`POST /api/v1/job/`), which loads it.
`POST /preview_with_types` reads an uploaded file and returns a preview with the
inferred column types, before the dataset is created. `PATCH` renames a dataset, and
`DELETE /` removes several at once. The `/sample` endpoint returns 10 representative
rows; `/info` returns schema and column metadata; `/types` returns per column data
types. `/filter/` supports pagination and column filtering for the frontend data grid.
`POST /copy` duplicates an existing dataset. `/export/csv` downloads the dataset as a CSV
file.

### Model Sessions

```http
GET    /api/v1/model-session/
POST   /api/v1/model-session/
DELETE /api/v1/model-session/
GET    /api/v1/model-session/{session_id}
PATCH  /api/v1/model-session/{session_id}
DELETE /api/v1/model-session/{session_id}
POST   /api/v1/model-session/validation
POST   /api/v1/model-session/preprocessing/structure
POST   /api/v1/model-session/{session_id}/export
GET    /api/v1/model-session/{session_id}/export/preview
POST   /api/v1/model-session/import
```

A ModelSession captures the experiment configuration: dataset, task, column roles,
evaluation strategy, splits, preprocessing, and selected metrics. `POST /validation`
checks that the selected dataset columns are compatible with the chosen task before the
session is created. `POST /{session_id}/export` writes the session to a `.dashai` file,
and `POST /import` creates a session from one.

### Runs

```http
GET    /api/v1/run/
POST   /api/v1/run/
GET    /api/v1/run/{run_id}
PATCH  /api/v1/run/{run_id}
PATCH  /api/v1/run/{run_id}/reset
DELETE /api/v1/run/{run_id}
DELETE /api/v1/run/{run_id}/operations
GET    /api/v1/run/{run_id}/operations/count
GET    /api/v1/run/{run_id}/plots/{view}
PUT    /api/v1/run/{run_id}/plots/{view}/override
GET    /api/v1/run/{run_id}/fold-metrics
GET    /api/v1/run/{run_id}/forecasts
GET    /api/v1/run/{run_id}/export
```

Each Run belongs to a ModelSession and holds the model name, parameters, optimizer
config, and training artifacts. `PATCH /{run_id}/reset` resets a run back to
`NOT_STARTED`. `/operations/count` returns the number of explainers and predictions
associated with a run; `DELETE /operations` removes them all. `/plots/{view}` returns
the hyperparameter optimization plots (history, slice, contour, and importance), stored
in the `RunPlot` table; `PUT /plots/{view}/override` saves style changes made in the
interface. `/fold-metrics` returns the metrics of each cross-validation fold, and
`/export` downloads the trained model as a `.dashai-model` file.

### Jobs

```http
POST   /api/v1/job/
GET    /api/v1/job/
GET    /api/v1/job/changes
GET    /api/v1/job/status/{task_id}
GET    /api/v1/job/{job_id}
GET    /api/v1/job/{job_id}/details
GET    /api/v1/job/is_empty
PATCH  /api/v1/job/
DELETE /api/v1/job/{job_id}
DELETE /api/v1/job/all
```

All long running operations (loading data, training, exploration, conversion,
prediction, explanations, reports, generation) are submitted as jobs. `POST` takes
multipart form data with the `job_type` and its arguments, enqueues the job, and returns
its ID immediately. The frontend polls `GET /changes` every second, which returns only
the jobs that changed since a given time. `DELETE /{job_id}` cancels a job.

### Explorers

```http
GET    /api/v1/explorer/
POST   /api/v1/explorer/
GET    /api/v1/explorer/{explorer_id}/
PATCH  /api/v1/explorer/{explorer_id}/
DELETE /api/v1/explorer/{explorer_id}/
POST   /api/v1/explorer/{explorer_id}/results/
PUT    /api/v1/explorer/{explorer_id}/results/
```

Explorers run visualizations (scatter plots, histograms, etc.) on a Notebook's dataset.
`POST /` validates the parameters and creates an Explorer record; the exploration itself
runs as an `ExplorerJob` enqueued with `POST /api/v1/job/`.
`POST /{explorer_id}/results/` retrieves the computed result; `PUT` updates it. Results
are stored as Plotly JSON specifications.

### Converters

```http
POST   /api/v1/converter/
GET    /api/v1/converter/{converter_list_id}
GET    /api/v1/converter/notebook/{notebook_id}
DELETE /api/v1/converter/{converter_list_id}
```

`POST` saves a single converter step to a Notebook. `GET /notebook/{notebook_id}` returns
all finished converter records for that Notebook. `DELETE` reverts the Notebook dataset
to the state before the deleted converter and reenqueues all preceding converters.

### Explainers

```http
GET    /api/v1/explainer/global
POST   /api/v1/explainer/global
GET    /api/v1/explainer/global/{explainer_id}
GET    /api/v1/explainer/global/plot/{explainer_id}
DELETE /api/v1/explainer/global/{explainer_id}

GET    /api/v1/explainer/local
POST   /api/v1/explainer/local
GET    /api/v1/explainer/local/{explainer_id}
GET    /api/v1/explainer/local/plot/{explainer_id}
DELETE /api/v1/explainer/local/{explainer_id}
POST   /api/v1/explainer/local/validate-dataset

GET    /api/v1/explainer/explainable-splits/{run_id}
PATCH  /api/v1/explainer/
```

**Global** explainers (e.g., Permutation Feature Importance) produce a single explanation
covering the whole model. **Local** explainers (e.g., Kernel SHAP) produce per instance
explanations. Both support a `/plot` endpoint that returns the visualization.
`POST /local/validate-dataset` checks that an input dataset is compatible with the
trained run before creating a local explainer, and `/explainable-splits/{run_id}` lists
the data splits of a run that can be explained.

### Predictions

```http
GET    /api/v1/predict/
POST   /api/v1/predict/
DELETE /api/v1/predict/{prediction_id}
GET    /api/v1/predict/filter_datasets
GET    /api/v1/predict/splits/{run_id}
POST   /api/v1/predict/preview
```

`POST /` creates a persisted prediction linked to a trained Run. `GET /filter_datasets`
returns only those datasets whose column schema is compatible with the run's training
dataset, and `/splits/{run_id}` lists the splits of the training dataset that can be
predicted. `POST /preview` runs a synchronous prediction and returns the result
immediately without persisting it, which is useful for quick interactive inference.

### Generative Sessions and Processes

```http
GET    /api/v1/generative-session/
POST   /api/v1/generative-session/
GET    /api/v1/generative-session/{session_id}
PATCH  /api/v1/generative-session/{session_id}
DELETE /api/v1/generative-session/{session_id}
PUT    /api/v1/generative-session/{session_id}/parameters
GET    /api/v1/generative-session/{session_id}/parameters-history
POST   /api/v1/generative-session/{session_id}/export
POST   /api/v1/generative-session/import

POST   /api/v1/generative-process/
GET    /api/v1/generative-process/{process_id}
DELETE /api/v1/generative-process/{process_id}
POST   /api/v1/generative-process/{process_id}/retry
GET    /api/v1/generative-process/session/{session_id}
```

A **GenerativeSession** stores the model and parameters for a generative workflow
(text-to-text, text-to-image, ControlNet, RAG). `PATCH` changes its name, description,
or model; `PUT /parameters` updates the parameters and records a snapshot in the
parameter history. Each invocation creates a **GenerativeProcess** record that tracks
status and stores input/output payloads via `ProcessData` records.
`GET /generative-process/{process_id}` returns the process with its output once it
completes, and `/session/{session_id}` lists all the processes of a session.

## Dependency Injection

Endpoints receive dependencies through FastAPI's `Depends` mechanism combined with
Kink's `di` container:

```python
@router.post("/")
@inject
async def enqueue_job(
    request: Request,
    component_registry: "ComponentRegistry" = Depends(lambda: di["component_registry"]),
    job_queue: "BaseJobQueue" = Depends(lambda: di["job_queue"]),
): ...
```

## Internationalization

The API supports multilingual responses. Component display names and descriptions are
stored as `MultilingualString` objects, and the API filters them based on the
`Accept-Language` header.

## Interactive Docs

When running dashAI locally, you can explore the full API interactively:

- **Swagger UI**: `http://localhost:8000/api/v1/docs`
- **ReDoc**: `http://localhost:8000/api/v1/redoc`

Open them in the browser where dashAI is running, so the request carries the launch
secret (see [Authentication](#authentication)).
