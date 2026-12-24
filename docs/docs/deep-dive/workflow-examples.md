---
title: Workflow Examples
sidebar_label: Workflow Examples
---

## Training a Model

This example walks through the entire process of training a tabular classification
model on the Iris dataset, from user interaction to final results.

### Step 1: Create a Model Session

The user selects a dataset, a task, the role of each column, an evaluation strategy,
metrics, and data splits in the frontend. The frontend sends:

```
POST /api/v1/model-session/
{
    "dataset_id": 1,
    "task_name": "TabularClassificationTask",
    "name": "Iris experiment",
    "column_roles": {
        "features": [
            {"kind": "raw", "name": "SepalLengthCm"},
            {"kind": "raw", "name": "PetalLengthCm"}
        ],
        "target": [{"kind": "raw", "name": "Species"}]
    },
    "train_metrics": ["Accuracy", "F1"],
    "validation_metrics": ["Accuracy"],
    "test_metrics": ["Accuracy"],
    "evaluation_strategy": "HoldoutEvaluationStrategy",
    "splits": "{\"train\": 0.7, \"validation\": 0.15, \"test\": 0.15, \"seed\": 42, \"shuffle\": true, \"stratify\": false}"
}
```

`splits` is a JSON string. A session can also carry a `preprocessing` list of converter
steps, which a `PreprocessingJob` fits before any model is trained. The API creates a
`ModelSession` record in the database and returns it with its ID.

### Step 2: Create a Run

The user selects a model, configures its parameters, and optionally selects a
hyperparameter optimizer. The frontend sends:

```
POST /api/v1/run/
{
    "model_session_id": 1,
    "model_name": "KNeighborsClassifier",
    "name": "KNN run",
    "parameters": { "n_neighbors": 3, "weights": "uniform", "algorithm": "auto" },
    "optimizer_name": "",
    "optimizer_parameters": {},
    "goal_metric": ""
}
```

An empty `optimizer_name` trains the model once with the given parameters. The API
creates a `Run` record with status `NOT_STARTED`.

### Step 3: Enqueue the Training Job

The frontend requests job execution with multipart form data:

```
POST /api/v1/job/
job_type: ModelJob
kwargs:   {"run_id": 1}
```

The API instantiates a `ModelJob` with the given `run_id`, calls `job_queue.put(job)`,
and returns the Huey job ID to the frontend immediately.

### Step 4: Background Execution

The Huey consumer picks up the `ModelJob` and runs it in the worker process. The job
loads the `Run` and `ModelSession` records and runs a sequence of units:

1. `LoadDatasetUnit` loads the dataset from its Arrow file.
2. `BuildModelUnit` instantiates the model (e.g., `KNeighborsClassifier`) with the
   user's parameters.
3. `PrepareAndSplitUnit` prepares the data for the task and splits it into
   train/validation/test subsets, as the evaluation strategy and the session's splits
   define. With cross-validation, `PrepareAndFoldUnit` builds the folds instead. Once
   the data is prepared, the job sets the run as `STARTED`.
4. `FitModelUnit` trains the model, calling
   `model.train(x_train, y_train, x_validation, y_validation)`. If a hyperparameter
   optimizer is configured, it runs the optimizer's trials first, records per trial
   metrics (`LevelEnum.TRIAL`), and saves the optimization plots (history, slice,
   contour, importance).
5. `EvaluateModelUnit` computes the selected metrics for each split and stores them in
   the `Metric` table.
6. `SaveModelUnit` saves the trained model under `~/.DashAI/runs/`.

The job then updates the `Run` status to `FINISHED`. Clustering and forecasting tasks
use their own units (for example `FitWithoutTargetUnit` or `BacktestForecasterUnit`).

### Step 5: Retrieve Results

The frontend follows the job and retrieves the results:

```
GET /api/v1/job/changes                    # Polled every second until the job finishes
GET /api/v1/run/{run_id}                   # Get run details
GET /api/v1/run/{run_id}/plots/{view}      # Get optimization plots (if applicable)
```

The frontend displays the metrics and any optimization visualizations to the user.

---

## Creating a Plot for a Dataset

This example shows how a user creates a scatter plot exploration in a Notebook.

### Step 1: Select an Explorer

The frontend fetches available explorers from the registry:

```
GET /api/v1/component/?select_types=["Explorer"]
```

The response includes component schemas, so the frontend can render configuration forms
dynamically. The user selects `ScatterPlotExplorer`.

### Step 2: Configure and Launch the Exploration

The user selects columns and sets parameters (e.g., the column that colors the points).
The frontend creates the explorer:

```
POST /api/v1/explorer/
{
    "notebook_id": 1,
    "exploration_type": "ScatterPlotExplorer",
    "columns": [{"columnName": "SepalLengthCm"}, {"columnName": "SepalWidthCm"}],
    "parameters": { "color_column": "Species" }
}
```

The API validates the parameters against the explorer's schema and creates an
`Explorer` record. The frontend then enqueues the exploration:

```
POST /api/v1/job/
job_type: ExplorerJob
kwargs:   {"explorer_id": 1}
```

### Step 3: Background Execution

The Huey consumer picks up the `ExplorerJob`, which runs these units:

1. `LoadDatasetUnit` loads the Notebook's copy of the dataset.
2. `RunExplorationUnit` calls `explorer.launch_exploration()`, which generates the
   visualization.
3. `SaveExplorationUnit` calls `explorer.save_notebook()`, which saves the Plotly figure
   as JSON in the notebook's folder.

The job then updates the `Explorer` status to `FINISHED`.

### Step 4: Display Results

The frontend retrieves the exploration results:

```
POST /api/v1/explorer/{explorer_id}/results/
```

The response contains the plot data (a Plotly JSON specification), which the frontend
renders as an interactive visualization.
