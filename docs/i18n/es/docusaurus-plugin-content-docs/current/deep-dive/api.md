---
title: API
sidebar_label: API
---

La API RESTful de dashAI está en `/api/v1`. La mayoría de los endpoints devuelven JSON. La API está construida con **FastAPI**, y su documentación interactiva está en `/api/v1/docs` (Swagger UI) y `/api/v1/redoc`.

## Autenticación

La API no tiene inicio de sesión, pero cada solicitud debe llevar el secreto de la ejecución actual. dashAI genera un secreto aleatorio cada vez que se inicia y se lo entrega a su propio frontend en una cookie `HttpOnly` al servir la aplicación y rechaza las solicitudes que no la traen. Los scripts y los despliegues en servidor lo envían en el encabezado `Authorization: Bearer <secreto>`; la opción `API_TOKEN` permite fijar su valor. Las solicitudes sin el secreto reciben una respuesta `401`.

Además, las solicitudes que cambian algo (`POST`, `PUT`, `PATCH`, `DELETE`) y las conexiones WebSocket se rechazan con un `403` cuando su `Origin` es un sitio distinto del que sirve dashAI, salvo que ese origen esté en la opción `CORS_ALLOWED_ORIGINS`. Las solicitudes sin encabezado `Origin`, como las de los scripts, no se ven afectadas.

## Estructura de Rutas

| Archivo del router      | Recurso                      | Propósito                                                                 |
| ----------------------- | ---------------------------- | ------------------------------------------------------------------------- |
| `components.py`         | `/api/v1/component`          | Listar y filtrar los componentes registrados                              |
| `datasets.py`           | `/api/v1/dataset`            | Crear, listar, previsualizar y editar datasets                            |
| `data_documents.py`     | `/api/v1/documents`          | Documentos (PDF, DOCX, texto) del módulo Data                             |
| `folders.py`            | `/api/v1/folder`             | Carpetas que organizan los elementos del módulo Data                      |
| `dataset_source.py`     | `/api/v1/dataset-source`     | Buscar e importar datasets de fuentes externas (Data Hub)                 |
| `datafile.py`           | `/api/v1/datafile`           | Archivos descargados de fuentes externas                                  |
| `notebook.py`           | `/api/v1/notebook`           | Notebooks, con sus exploradores y converters                              |
| `explorers.py`          | `/api/v1/explorer`           | Exploraciones de datos y sus resultados                                   |
| `converters.py`         | `/api/v1/converter`          | Transformaciones de datos aplicadas en un notebook                        |
| `model_sessions.py`     | `/api/v1/model-session`      | Sesiones de modelos, con exportación e importación                        |
| `splitters.py`          | `/api/v1/splitter`           | Vista previa de cómo se dividirá un dataset                               |
| `runs.py`               | `/api/v1/run`                | Ejecuciones de entrenamiento, métricas, gráficos y exportación del modelo |
| `metrics.py`            | `/api/v1/metrics`            | Métricas de entrenamiento en vivo (WebSocket)                             |
| `explainers.py`         | `/api/v1/explainer`          | Explicaciones globales y locales                                          |
| `predict.py`            | `/api/v1/predict`            | Predicciones sobre datos nuevos                                           |
| `reports.py`            | `/api/v1/report`             | Reportes de evaluación (matriz de confusión, ROC y otros)                 |
| `statistical_tests.py`  | `/api/v1/statistical-tests`  | Pruebas estadísticas para comparar ejecuciones                            |
| `jobs.py`               | `/api/v1/job`                | Encolar trabajos y seguir su estado                                       |
| `generative_session.py` | `/api/v1/generative-session` | Sesiones generativas, sus parámetros, exportación e importación           |
| `generative_process.py` | `/api/v1/generative-process` | Cada generación dentro de una sesión generativa                           |
| `prompts.py`            | `/api/v1/prompt`             | Biblioteca de prompts para sesiones generativas y RAG                     |
| `rag.py`                | `/api/v1/rag`                | Ajustes predefinidos, configuración, documentos e índice de RAG           |
| `loaded_models.py`      | `/api/v1/loaded-models`      | Modelos que se mantienen cargados en memoria, y su liberación             |
| `plugins.py`            | `/api/v1/plugin`             | Buscar, instalar, actualizar y eliminar plugins                           |
| `credentials.py`        | `/api/v1/credential`         | Credenciales para servicios externos (Hugging Face, Kaggle, etc.)         |
| `hardware.py`           | `/api/v1/hardware`           | Uso de recursos del sistema                                               |
| `system.py`             | `/api/v1/system`             | Buscar, descargar e instalar actualizaciones                              |
| `app_config.py`         | `/api/v1/app-config`         | Opciones que el frontend lee al cargar                                    |
| `auth.py`               | `/api/v1/auth`               | Entrega el secreto de ejecución al frontend de desarrollo                 |

## Endpoints Clave

### Componentes

```http
GET /api/v1/component/
GET /api/v1/component/?select_types=["Model","Metric"]
```

Devuelve todos los componentes registrados con sus esquemas y metadatos. Acepta un parámetro de consulta opcional `select_types` para filtrar por categoría de componente. El frontend usa esta respuesta para renderizar formularios de configuración dinámicamente.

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

`POST /` crea una entrada de dataset con estado `NOT_STARTED`; luego el archivo se envía como datos de formulario multipart con un `DatasetJob` (`POST /api/v1/job/`), que lo carga. `POST /preview_with_types` lee un archivo subido y devuelve una vista previa con los tipos de columna inferidos, antes de crear el dataset. `PATCH` renombra un dataset, y `DELETE /` elimina varios a la vez. El endpoint `/sample` devuelve 10 filas representativas; `/info` devuelve el esquema y los metadatos de las columnas; `/types` devuelve los tipos de datos por columna. `/filter/` soporta paginación y filtrado de columnas para la grilla de datos del frontend. `POST /copy` duplica un dataset existente. `/export/csv` descarga el dataset como archivo CSV.

### Sesiones de Modelos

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

Una ModelSession captura la configuración del experimento: dataset, tarea, roles de columnas, estrategia de evaluación, divisiones, preprocesamiento y métricas seleccionadas. `POST /validation` verifica que las columnas seleccionadas del dataset sean compatibles con la tarea elegida antes de crear la sesión. `POST /{session_id}/export` guarda la sesión en un archivo `.dashai`, y `POST /import` crea una sesión a partir de uno.

### Ejecuciones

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

Cada Run pertenece a una ModelSession y contiene el nombre del modelo, los parámetros, la configuración del optimizador y los artefactos de entrenamiento. `PATCH /{run_id}/reset` devuelve una ejecución al estado `NOT_STARTED`. `/operations/count` devuelve el número de explicadores y predicciones asociados a una ejecución; `DELETE /operations` los elimina todos. `/plots/{view}` devuelve los gráficos de optimización de hiperparámetros (historial, corte, contorno e importancia), guardados en la tabla `RunPlot`; `PUT /plots/{view}/override` guarda los cambios de estilo hechos en la interfaz. `/fold-metrics` devuelve las métricas de cada fold de la validación cruzada, y `/export` descarga el modelo entrenado como archivo `.dashai-model`.

### Trabajos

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

Todas las operaciones de larga duración (carga de datos, entrenamiento, exploración, conversión, predicción, explicaciones, reportes, generación) se envían como trabajos. `POST` recibe datos de formulario multipart con el `job_type` y sus argumentos, encola el trabajo y devuelve su ID de inmediato. El frontend consulta `GET /changes` cada segundo, que devuelve solo los trabajos que cambiaron desde un momento dado. `DELETE /{job_id}` cancela un trabajo.

### Exploradores

```http
GET    /api/v1/explorer/
POST   /api/v1/explorer/
GET    /api/v1/explorer/{explorer_id}/
PATCH  /api/v1/explorer/{explorer_id}/
DELETE /api/v1/explorer/{explorer_id}/
POST   /api/v1/explorer/{explorer_id}/results/
PUT    /api/v1/explorer/{explorer_id}/results/
```

Los exploradores ejecutan visualizaciones (gráficos de dispersión, histogramas, etc.) sobre el dataset de un Notebook. `POST /` valida los parámetros y crea un registro Explorer; la exploración en sí se ejecuta como un `ExplorerJob` encolado con `POST /api/v1/job/`. `POST /{explorer_id}/results/` obtiene el resultado calculado; `PUT` lo actualiza. Los resultados se almacenan como especificaciones JSON de Plotly.

### Converters

```http
POST   /api/v1/converter/
GET    /api/v1/converter/{converter_list_id}
GET    /api/v1/converter/notebook/{notebook_id}
DELETE /api/v1/converter/{converter_list_id}
```

`POST` guarda un paso de converter en un Notebook. `GET /notebook/{notebook_id}` devuelve todos los registros de converters finalizados de ese Notebook. `DELETE` revierte el dataset del Notebook al estado anterior al converter eliminado y vuelve a encolar todos los converters anteriores.

### Explicadores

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

Los explicadores **globales** (p. ej., Permutation Feature Importance) producen una única explicación que cubre todo el modelo. Los explicadores **locales** (p. ej., Kernel SHAP) producen explicaciones por instancia. Ambos tienen un endpoint `/plot` que devuelve la visualización. `POST /local/validate-dataset` verifica que un dataset de entrada sea compatible con la ejecución entrenada antes de crear un explicador local, y `/explainable-splits/{run_id}` lista las divisiones de datos de una ejecución que se pueden explicar.

### Predicciones

```http
GET    /api/v1/predict/
POST   /api/v1/predict/
DELETE /api/v1/predict/{prediction_id}
GET    /api/v1/predict/filter_datasets
GET    /api/v1/predict/splits/{run_id}
POST   /api/v1/predict/preview
```

`POST /` crea una predicción persistida vinculada a una Run entrenada. `GET /filter_datasets` devuelve solo los datasets cuyo esquema de columnas es compatible con el dataset de entrenamiento de la ejecución, y `/splits/{run_id}` lista las divisiones del dataset de entrenamiento que se pueden predecir. `POST /preview` ejecuta una predicción síncrona y devuelve el resultado de inmediato sin persistirlo, lo que es útil para inferencias interactivas rápidas.

### Sesiones y Procesos Generativos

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

Una **GenerativeSession** almacena el modelo y los parámetros de un flujo generativo (texto a texto, texto a imagen, ControlNet, RAG). `PATCH` cambia su nombre, descripción o modelo; `PUT /parameters` actualiza los parámetros y registra una instantánea en el historial de parámetros. Cada invocación crea un registro **GenerativeProcess** que sigue el estado y almacena las entradas y salidas mediante registros `ProcessData`. `GET /generative-process/{process_id}` devuelve el proceso con su salida una vez que termina, y `/session/{session_id}` lista todos los procesos de una sesión.

## Inyección de Dependencias

Los endpoints reciben dependencias a través del mecanismo `Depends` de FastAPI combinado con el contenedor `di` de Kink:

```python
@router.post("/")
@inject
async def enqueue_job(
    request: Request,
    component_registry: "ComponentRegistry" = Depends(lambda: di["component_registry"]),
    job_queue: "BaseJobQueue" = Depends(lambda: di["job_queue"]),
): ...
```

## Internacionalización

La API soporta respuestas multilingües. Los nombres de visualización y descripciones de los componentes se almacenan como objetos `MultilingualString`, y la API los filtra según el encabezado `Accept-Language`.

## Documentación Interactiva

Al ejecutar dashAI localmente, puedes explorar la API completa de forma interactiva:

- **Swagger UI**: `http://localhost:8000/api/v1/docs`
- **ReDoc**: `http://localhost:8000/api/v1/redoc`

Ábrelas en el navegador donde se está ejecutando dashAI, para que la solicitud lleve el secreto de ejecución (ver [Autenticación](#autenticación)).
