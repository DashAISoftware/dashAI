---
title: Job System
sidebar_label: Job System
---

## Job Queue

The **Job Queue** handles asynchronous execution of long running tasks. DashAI uses
**Huey**, a lightweight Python task queue, backed by a SQLite database.

### Architecture

| Layer          | Implementation                                                    |
| -------------- | ----------------------------------------------------------------- |
| Abstract base  | `BaseJobQueue` (`back/dependencies/job_queues/base_job_queue.py`) |
| Concrete impl. | `HueyJobQueue` (`back/dependencies/job_queues/huey_job_queue.py`) |
| Storage        | SQLite at `~/.DashAI/job_queue.db` (separate from main DB)        |
| Serialization  | `dill` (handles complex Python objects like lambdas)              |

### How the Queue Works

1. An API endpoint calls `job_queue.put(job)`, which enqueues the job and returns a
   job ID immediately.
2. The Huey consumer picks up the job. When dashAI starts, it launches the consumer as a
   separate process; in the desktop builds it runs as a thread of the main process.
3. The consumer runs the job in a **persistent worker process**. The worker keeps
   models loaded between jobs (listed in the `LoadedModel` table), and cancelling a
   running job terminates it. Jobs that set `ISOLATED = False` run inside the consumer
   instead.
4. Job lifecycle is tracked via Huey signals and a `task_copy` table:

   | Signal             | Status update |
   | ------------------ | ------------- |
   | `SIGNAL_ENQUEUED`  | `not_started` |
   | `SIGNAL_EXECUTING` | `started`     |
   | `SIGNAL_COMPLETE`  | `finished`    |
   | `SIGNAL_ERROR`     | `error`       |

   A cancelled job ends as `cancelled`, or `killed` if its worker had to be terminated.
   The table also stores each job's progress, which jobs report as they run.

5. The frontend polls `GET /api/v1/job/changes` every second to track progress.

### Key Methods

| Method                 | Description                          |
| ---------------------- | ------------------------------------ |
| `put(job)`             | Enqueue a job, returns job ID        |
| `get(job_id)`          | Get job status and metadata          |
| `peek()`               | View the next job without dequeuing  |
| `is_empty()`           | Check if the queue has pending jobs  |
| `to_list()`            | List the jobs in the queue           |
| `cancel(job_id)`       | Cancel a queued or running job       |
| `report_progress(...)` | Record the progress of a running job |

The SQLite backend uses Write-Ahead Logging (WAL) mode for safe concurrent access
between the API process and the Huey consumer.

---

## Jobs

A **Job** encapsulates a unit of background work. All jobs inherit from `BaseJob`
(`back/job/base_job.py`).

### Base Interface

```python
class BaseJob(metaclass=ABCMeta):
    TYPE = "Job"
    ISOLATED = True

    @abstractmethod
    def run(self) -> None: ...

    @abstractmethod
    def set_status_as_delivered(self) -> None: ...

    @abstractmethod
    def set_status_as_error(self) -> None: ...

    @abstractmethod
    def get_job_name(self) -> str: ...
```

### Job Types

The frontend can enqueue these jobs through `POST /api/v1/job/`:

| Job class       | Purpose                                                 |
| --------------- | ------------------------------------------------------- |
| `DatasetJob`    | Load an uploaded file as a dataset                      |
| `DocumentJob`   | Parse a document (PDF, DOCX, text) and store the result |
| `DatafileJob`   | Download a file from an external source (Data Hub)      |
| `ExplorerJob`   | Execute a data exploration/visualization                |
| `ConverterJob`  | Apply data transformations to a Notebook's copy         |
| `ModelJob`      | Train a model and compute metrics                       |
| `PredictJob`    | Run predictions on new data                             |
| `ExplainerJob`  | Generate model explanations (SHAP, etc.)                |
| `ReportJob`     | Compute an evaluation report of a run                   |
| `GenerativeJob` | Run a generative model                                  |

dashAI also uses internal jobs: `PreprocessingJob` (fits the preprocessing of a model
session before training), `RAGJob` and `RAGIndexJob` (RAG sessions and their index),
`ComponentDownloadJob` (downloads the files a component needs), `SyncComponentsJob`
(registers newly installed plugins in the consumer), and `UpdateDownloadJob` (downloads
a new dashAI version).

Each job type manages its own database status transitions and error handling. When a job
fails, it records the error message in the database and updates the relevant entity's
status to `ERROR`.

### Units

Many jobs are composed of **units**, small reusable steps that subclass `BaseUnit`
(`back/units/`). Each unit declares the context keys it needs (`REQUIRES`) and the ones
it produces (`PROVIDES`), and units pass results to each other through a shared
`ExecutionContext`. For example, `ModelJob` runs `LoadDatasetUnit`, `BuildModelUnit`,
`FitModelUnit`, and `EvaluateModelUnit`, among others. The job keeps the database
transactions, status transitions, and progress reporting.
