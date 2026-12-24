---
title: Sistema de Trabajos
sidebar_label: Sistema de Trabajos
---

## Cola de Trabajos

La **Cola de Trabajos** maneja la ejecución asíncrona de tareas de larga duración. DashAI usa **Huey**, una cola de tareas Python ligera, respaldada por una base de datos SQLite.

### Arquitectura

| Capa                    | Implementación                                                    |
| ----------------------- | ----------------------------------------------------------------- |
| Base abstracta          | `BaseJobQueue` (`back/dependencies/job_queues/base_job_queue.py`) |
| Implementación concreta | `HueyJobQueue` (`back/dependencies/job_queues/huey_job_queue.py`) |
| Almacenamiento          | SQLite en `~/.DashAI/job_queue.db` (separado de la BD principal)  |
| Serialización           | `dill` (maneja objetos Python complejos como lambdas)             |

### Cómo Funciona la Cola

1. Un endpoint de la API llama a `job_queue.put(job)`, que encola el trabajo y devuelve un ID de trabajo de inmediato.
2. El consumidor de Huey recoge el trabajo. Al iniciarse, dashAI lanza el consumidor como un proceso aparte; en las versiones de escritorio se ejecuta como un hilo del proceso principal.
3. El consumidor ejecuta el trabajo en un **proceso worker persistente**. El worker mantiene los modelos cargados entre trabajos (listados en la tabla `LoadedModel`), y cancelar un trabajo en ejecución lo termina. Los trabajos con `ISOLATED = False` se ejecutan dentro del consumidor.
4. El ciclo de vida del trabajo se rastrea mediante señales de Huey y una tabla `task_copy`:

   | Señal              | Actualización de estado |
   | ------------------ | ----------------------- |
   | `SIGNAL_ENQUEUED`  | `not_started`           |
   | `SIGNAL_EXECUTING` | `started`               |
   | `SIGNAL_COMPLETE`  | `finished`              |
   | `SIGNAL_ERROR`     | `error`                 |

   Un trabajo cancelado termina como `cancelled`, o `killed` si hubo que terminar su worker. La tabla también guarda el progreso de cada trabajo, que los trabajos informan mientras se ejecutan.

5. El frontend consulta `GET /api/v1/job/changes` cada segundo para seguir el progreso.

### Métodos Principales

| Método                 | Descripción                                     |
| ---------------------- | ----------------------------------------------- |
| `put(job)`             | Encola un trabajo y devuelve su ID              |
| `get(job_id)`          | Obtiene el estado y los metadatos del trabajo   |
| `peek()`               | Ve el siguiente trabajo sin sacarlo de la cola  |
| `is_empty()`           | Verifica si la cola tiene trabajos pendientes   |
| `to_list()`            | Lista los trabajos de la cola                   |
| `cancel(job_id)`       | Cancela un trabajo encolado o en ejecución      |
| `report_progress(...)` | Registra el progreso de un trabajo en ejecución |

El backend SQLite usa el modo Write-Ahead Logging (WAL) para un acceso concurrente seguro entre el proceso de la API y el consumidor de Huey.

---

## Trabajos

Un **Trabajo** encapsula una unidad de trabajo en segundo plano. Todos los trabajos heredan de `BaseJob` (`back/job/base_job.py`).

### Interfaz Base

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

### Tipos de Trabajos

El frontend puede encolar estos trabajos mediante `POST /api/v1/job/`:

| Clase de trabajo | Propósito                                                       |
| ---------------- | --------------------------------------------------------------- |
| `DatasetJob`     | Cargar un archivo subido como dataset                           |
| `DocumentJob`    | Procesar un documento (PDF, DOCX, texto) y guardar el resultado |
| `DatafileJob`    | Descargar un archivo de una fuente externa (Data Hub)           |
| `ExplorerJob`    | Ejecutar una exploración/visualización de datos                 |
| `ConverterJob`   | Aplicar transformaciones de datos a la copia de un Notebook     |
| `ModelJob`       | Entrenar un modelo y calcular métricas                          |
| `PredictJob`     | Ejecutar predicciones sobre nuevos datos                        |
| `ExplainerJob`   | Generar explicaciones del modelo (SHAP, etc.)                   |
| `ReportJob`      | Calcular un reporte de evaluación de una ejecución              |
| `GenerativeJob`  | Ejecutar un modelo generativo                                   |

dashAI también usa trabajos internos: `PreprocessingJob` (ajusta el preprocesamiento de una sesión de modelos antes del entrenamiento), `RAGJob` y `RAGIndexJob` (sesiones RAG y su índice), `ComponentDownloadJob` (descarga los archivos que necesita un componente), `SyncComponentsJob` (registra en el consumidor los plugins recién instalados) y `UpdateDownloadJob` (descarga una nueva versión de dashAI).

Cada tipo de trabajo gestiona sus propias transiciones de estado en la base de datos y el manejo de errores. Cuando un trabajo falla, registra el mensaje de error en la base de datos y actualiza el estado de la entidad correspondiente a `ERROR`.

### Unidades

Muchos trabajos se componen de **unidades**, pasos pequeños y reutilizables que heredan de `BaseUnit` (`back/units/`). Cada unidad declara las claves de contexto que necesita (`REQUIRES`) y las que produce (`PROVIDES`), y las unidades se pasan resultados a través de un `ExecutionContext` compartido. Por ejemplo, `ModelJob` ejecuta `LoadDatasetUnit`, `BuildModelUnit`, `FitModelUnit` y `EvaluateModelUnit`, entre otras. El trabajo mantiene las transacciones de base de datos, las transiciones de estado y el reporte de progreso.
