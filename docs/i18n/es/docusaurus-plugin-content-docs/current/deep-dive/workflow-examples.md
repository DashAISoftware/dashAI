---
title: Ejemplos de Flujo de Trabajo
sidebar_label: Ejemplos de Flujo de Trabajo
---

## Entrenar un Modelo

Este ejemplo recorre el proceso completo de entrenamiento de un modelo de clasificación tabular sobre el dataset Iris, desde la interacción del usuario hasta los resultados finales.

### Paso 1: Crear una Sesión de Modelo

El usuario selecciona un dataset, una tarea, el rol de cada columna, una estrategia de evaluación, métricas y divisiones de datos en el frontend. El frontend envía:

```
POST /api/v1/model-session/
{
    "dataset_id": 1,
    "task_name": "TabularClassificationTask",
    "name": "Experimento Iris",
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

`splits` es un string JSON. Una sesión también puede llevar una lista `preprocessing` de pasos de converters, que un `PreprocessingJob` ajusta antes de entrenar cualquier modelo. La API crea un registro `ModelSession` en la base de datos y lo devuelve con su ID.

### Paso 2: Crear una Ejecución

El usuario selecciona un modelo, configura sus parámetros y, opcionalmente, selecciona un optimizador de hiperparámetros. El frontend envía:

```
POST /api/v1/run/
{
    "model_session_id": 1,
    "model_name": "KNeighborsClassifier",
    "name": "Ejecución KNN",
    "parameters": { "n_neighbors": 3, "weights": "uniform", "algorithm": "auto" },
    "optimizer_name": "",
    "optimizer_parameters": {},
    "goal_metric": ""
}
```

Un `optimizer_name` vacío entrena el modelo una sola vez con los parámetros dados. La API crea un registro `Run` con estado `NOT_STARTED`.

### Paso 3: Encolar el Trabajo de Entrenamiento

El frontend solicita la ejecución del trabajo con datos de formulario multipart:

```
POST /api/v1/job/
job_type: ModelJob
kwargs:   {"run_id": 1}
```

La API instancia un `ModelJob` con el `run_id` dado, llama a `job_queue.put(job)` y devuelve el ID del trabajo Huey al frontend de inmediato.

### Paso 4: Ejecución en Segundo Plano

El consumidor Huey recoge el `ModelJob` y lo ejecuta en el proceso worker. El trabajo carga los registros `Run` y `ModelSession` y ejecuta una secuencia de unidades:

1. `LoadDatasetUnit` carga el dataset desde su archivo Arrow.
2. `BuildModelUnit` instancia el modelo (p. ej., `KNeighborsClassifier`) con los parámetros del usuario.
3. `PrepareAndSplitUnit` prepara los datos para la tarea y los divide en subconjuntos de entrenamiento/validación/test, según la estrategia de evaluación y las divisiones de la sesión. Con validación cruzada, `PrepareAndFoldUnit` construye los folds en su lugar. Una vez preparados los datos, el trabajo marca la ejecución como `STARTED`.
4. `FitModelUnit` entrena el modelo llamando a `model.train(x_train, y_train, x_validation, y_validation)`. Si hay un optimizador de hiperparámetros configurado, primero ejecuta las pruebas del optimizador, registra métricas por prueba (`LevelEnum.TRIAL`) y guarda los gráficos de optimización (historial, corte, contorno, importancia).
5. `EvaluateModelUnit` calcula las métricas seleccionadas para cada división y las almacena en la tabla `Metric`.
6. `SaveModelUnit` guarda el modelo entrenado en `~/.DashAI/runs/`.

Luego el trabajo actualiza el estado de `Run` a `FINISHED`. Las tareas de clustering y de pronóstico usan sus propias unidades (por ejemplo `FitWithoutTargetUnit` o `BacktestForecasterUnit`).

### Paso 5: Recuperar Resultados

El frontend sigue el trabajo y recupera los resultados:

```
GET /api/v1/job/changes                    # Se consulta cada segundo hasta que el trabajo termina
GET /api/v1/run/{run_id}                   # Obtener detalles de la ejecución
GET /api/v1/run/{run_id}/plots/{view}      # Obtener gráficos de optimización (si aplica)
```

El frontend muestra las métricas y cualquier visualización de optimización al usuario.

---

## Crear un Gráfico para un Dataset

Este ejemplo muestra cómo un usuario crea una exploración de gráfico de dispersión en un Notebook.

### Paso 1: Seleccionar un Explorador

El frontend obtiene los exploradores disponibles del registro:

```
GET /api/v1/component/?select_types=["Explorer"]
```

La respuesta incluye los esquemas de los componentes, de modo que el frontend puede renderizar formularios de configuración dinámicamente. El usuario selecciona `ScatterPlotExplorer`.

### Paso 2: Configurar y Lanzar la Exploración

El usuario selecciona columnas y define parámetros (p. ej., la columna que colorea los puntos). El frontend crea el explorador:

```
POST /api/v1/explorer/
{
    "notebook_id": 1,
    "exploration_type": "ScatterPlotExplorer",
    "columns": [{"columnName": "SepalLengthCm"}, {"columnName": "SepalWidthCm"}],
    "parameters": { "color_column": "Species" }
}
```

La API valida los parámetros contra el esquema del explorador y crea un registro `Explorer`. Luego el frontend encola la exploración:

```
POST /api/v1/job/
job_type: ExplorerJob
kwargs:   {"explorer_id": 1}
```

### Paso 3: Ejecución en Segundo Plano

El consumidor Huey recoge el `ExplorerJob`, que ejecuta estas unidades:

1. `LoadDatasetUnit` carga la copia del dataset del Notebook.
2. `RunExplorationUnit` llama a `explorer.launch_exploration()`, que genera la visualización.
3. `SaveExplorationUnit` llama a `explorer.save_notebook()`, que guarda la figura Plotly como JSON en la carpeta del notebook.

Luego el trabajo actualiza el estado de `Explorer` a `FINISHED`.

### Paso 4: Mostrar Resultados

El frontend obtiene los resultados de la exploración:

```
POST /api/v1/explorer/{explorer_id}/results/
```

La respuesta contiene los datos del gráfico (una especificación JSON de Plotly), que el frontend renderiza como una visualización interactiva.
