---
title: Database
sidebar_label: Database
---

The database of dashAI is **SQLite** (stored at `~/.DashAI/db.sqlite`), with
**SQLAlchemy** as ORM and **Alembic** for schema migrations. The models are defined in
`DashAI/back/dependencies/database/models.py`.

## Key Tables

### Data

| Table          | Purpose                                                                                                                                        |
| -------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| `Folder`       | Folder of the Data module that groups datasets and documents.                                                                                  |
| `Dataset`      | Loaded dataset: name, Arrow file path, number of rows and columns, folder, loading status, and timestamps.                                     |
| `DataDocument` | Document loaded in the Data module (PDF, DOCX, text): source, dataloader that parsed it, path to the parsed content, and status.               |
| `Datafile`     | File downloaded from an external source (Data Hub), with its download status.                                                                  |
| `Notebook`     | Working session on a private copy of one source, a dataset or a document. Explorers and Converters are applied to that copy.                   |
| `Explorer`     | Visualization record within a Notebook: explorer type, selected columns, parameters, path to saved results, and execution status.              |
| `Converter`    | Single converter step applied to a Notebook's copy: converter type, parameters, execution status, and timing. Several records form a pipeline. |

### Models

| Table             | Purpose                                                                                                                                                                                |
| ----------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ModelSession`    | Experiment configuration: dataset, task name, column roles, evaluation strategy, splits, preprocessing, and selected metrics per split.                                                |
| `Run`             | Individual training execution within a ModelSession: model name, parameters, optimizer config, goal metric, run artifacts, path to the trained model, and execution status and timing. |
| `RunPlot`         | Saved plots of one view of a run (hyperparameter optimization or forecasts), with the style changes made in the interface.                                                             |
| `Metric`          | Single metric measurement: name, value, split, level, step, and fold indexes. Linked to a Run.                                                                                         |
| `Prediction`      | Prediction that links a trained Run to an input Dataset, tracks execution status and timing, and stores the path to output results.                                                    |
| `GlobalExplainer` | Global model explanation: explainer type, linked Run, parameters, paths to explanation data and plot, and execution status. Covers the model as a whole.                               |
| `LocalExplainer`  | Local (per instance) explanation: explainer type, linked Run and Dataset, parameters, fit parameters, scope, result paths, and execution status.                                       |
| `Report`          | Evaluation report of a run (confusion matrix, ROC curve, and others), with one group of artifacts per evaluated split.                                                                 |
| `StatisticalTest` | Saved result of a statistical test that compares runs.                                                                                                                                 |

### Generative Models and RAG

| Table                               | Purpose                                                                                                                                                                  |
| ----------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `GenerativeSession`                 | Generative model session: task type, model name, current parameters, and a human readable name and description. Owns a history of parameter snapshots and its processes. |
| `GenerativeProcess`                 | Single invocation of a GenerativeSession that tracks execution status and timing. Linked to ProcessData records that hold the input and output payloads.                 |
| `ProcessData`                       | Input or output payload for a GenerativeProcess: serialized data value, data type (text, image, etc.), and an `is_input` flag to distinguish inputs from outputs.        |
| `GenerativeSessionParameterHistory` | Immutable snapshot of a GenerativeSession's parameters captured at each change, providing a full audit trail of parameter evolution over time.                           |
| `LoadedModel`                       | Model that the job worker currently keeps loaded in memory, so the API can list it and unload it.                                                                        |
| `RAG*` tables                       | Configuration and state of RAG sessions: pipeline, documents, chunking, embeddings, retrievers, and prompts.                                                             |

### Application

| Table        | Purpose                                                                                                                 |
| ------------ | ----------------------------------------------------------------------------------------------------------------------- |
| `Plugin`     | Installed plugin: name, author, installed and latest versions, status, summary, and full description. Owns Tag records. |
| `Tag`        | Classification tag for a Plugin (e.g., `Model`, `Task`, `Metric`), used for filtering and discovery.                    |
| `Credential` | Encrypted credentials for external platforms, such as Hugging Face or Kaggle.                                           |

## Important Enums

- **`RunStatus`**: `NOT_STARTED` → `DELIVERED` → `STARTED` → `FINISHED` | `ERROR` |
  `CANCELLED`. Explorers, converters, explainers, and reports use the same values.
- **`SplitEnum`**: `TRAIN`, `VALIDATION`, `TEST`, `FULL` (the whole dataset)
- **`LevelEnum`**: `LAST` (final value), `STEP`, `EPOCH`, `TRIAL` (for optimization),
  `FOLD`, `OUTER_FOLD`, and `LAST_OUTER` (for cross-validation)

## Data Storage

- **Datasets** are stored in Apache Arrow IPC format (columnar, efficient for ML
  workloads).
- **Trained models** are saved under `~/.DashAI/runs/`, in the format that the
  `save` method of each model chooses (joblib for scikit-learn models).
- **Plots** of a run are stored as serialized Plotly figures, referenced from the
  `RunPlot` table.
- **Metric time series** (per step, epoch, trial, or fold) are stored in the `Metric`
  table for tracking training progress.
