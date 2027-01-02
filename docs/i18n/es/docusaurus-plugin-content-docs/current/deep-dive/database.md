---
title: Base de Datos
sidebar_label: Base de Datos
---

La base de datos de dashAI es **SQLite** (almacenada en `~/.DashAI/db.sqlite`), con **SQLAlchemy** como ORM y **Alembic** para las migraciones de esquema. Los modelos están definidos en `DashAI/back/dependencies/database/models.py`.

## Tablas Principales

### Datos

| Tabla          | Propósito                                                                                                                                                       |
| -------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `Folder`       | Carpeta del módulo Data que agrupa datasets y documentos.                                                                                                       |
| `Dataset`      | Dataset cargado: nombre, ruta del archivo Arrow, número de filas y columnas, carpeta, estado de carga y marcas de tiempo.                                       |
| `DataDocument` | Documento cargado en el módulo Data (PDF, DOCX, texto): origen, dataloader que lo procesó, ruta del contenido procesado y estado.                               |
| `Datafile`     | Archivo descargado de una fuente externa (Data Hub), con su estado de descarga.                                                                                 |
| `Notebook`     | Sesión de trabajo sobre una copia privada de una fuente, un dataset o un documento. Los Explorers y Converters se aplican sobre esa copia.                      |
| `Explorer`     | Registro de visualización dentro de un Notebook: tipo de explorador, columnas seleccionadas, parámetros, ruta a los resultados guardados y estado de ejecución. |
| `Converter`    | Paso de converter aplicado a la copia de un Notebook: tipo de converter, parámetros, estado de ejecución y tiempos. Varios registros forman un pipeline.        |

### Modelos

| Tabla             | Propósito                                                                                                                                                                                                                 |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ModelSession`    | Configuración del experimento: dataset, nombre de la tarea, roles de columnas, estrategia de evaluación, divisiones, preprocesamiento y métricas seleccionadas por división.                                              |
| `Run`             | Ejecución de entrenamiento individual dentro de una ModelSession: nombre del modelo, parámetros, configuración del optimizador, métrica objetivo, artefactos, ruta del modelo entrenado, y estado y tiempos de ejecución. |
| `RunPlot`         | Gráficos guardados de una vista de una ejecución (optimización de hiperparámetros o pronósticos), con los cambios de estilo hechos en la interfaz.                                                                        |
| `Metric`          | Medición individual de una métrica: nombre, valor, división, nivel, paso e índices de fold. Vinculada a una Run.                                                                                                          |
| `Prediction`      | Predicción que vincula una Run entrenada con un Dataset de entrada, registra el estado y los tiempos de ejecución, y almacena la ruta a los resultados.                                                                   |
| `GlobalExplainer` | Explicación global del modelo: tipo de explicador, Run vinculada, parámetros, rutas a los datos de la explicación y al gráfico, y estado de ejecución. Cubre el modelo en su conjunto.                                    |
| `LocalExplainer`  | Explicación local (por instancia): tipo de explicador, Run y Dataset vinculados, parámetros, parámetros de ajuste, alcance, rutas de resultados y estado de ejecución.                                                    |
| `Report`          | Reporte de evaluación de una ejecución (matriz de confusión, curva ROC y otros), con un grupo de artefactos por cada división evaluada.                                                                                   |
| `StatisticalTest` | Resultado guardado de una prueba estadística que compara ejecuciones.                                                                                                                                                     |

### Modelos Generativos y RAG

| Tabla                               | Propósito                                                                                                                                                                                   |
| ----------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GenerativeSession`                 | Sesión de modelo generativo: tipo de tarea, nombre del modelo, parámetros actuales, y un nombre y descripción legibles. Contiene un historial de instantáneas de parámetros y sus procesos. |
| `GenerativeProcess`                 | Invocación individual de una GenerativeSession que registra el estado y los tiempos de ejecución. Vinculada a registros ProcessData que contienen las entradas y salidas.                   |
| `ProcessData`                       | Entrada o salida de un GenerativeProcess: valor serializado, tipo de dato (texto, imagen, etc.) y un indicador `is_input` para distinguir entradas de salidas.                              |
| `GenerativeSessionParameterHistory` | Instantánea inmutable de los parámetros de una GenerativeSession, capturada en cada cambio, que conserva el historial completo de su evolución.                                             |
| `LoadedModel`                       | Modelo que el worker de trabajos mantiene cargado en memoria, para que la API pueda listarlo y liberarlo.                                                                                   |
| Tablas `RAG*`                       | Configuración y estado de las sesiones RAG: pipeline, documentos, fragmentación, embeddings, recuperadores y prompts.                                                                       |

### Aplicación

| Tabla        | Propósito                                                                                                                            |
| ------------ | ------------------------------------------------------------------------------------------------------------------------------------ |
| `Plugin`     | Plugin instalado: nombre, autor, versiones instalada y más reciente, estado, resumen y descripción completa. Contiene registros Tag. |
| `Tag`        | Etiqueta de clasificación de un Plugin (p. ej., `Model`, `Task`, `Metric`), usada para filtrar y descubrir plugins.                  |
| `Credential` | Credenciales cifradas para plataformas externas, como Hugging Face o Kaggle.                                                         |

## Enumeraciones Importantes

- **`RunStatus`**: `NOT_STARTED` → `DELIVERED` → `STARTED` → `FINISHED` | `ERROR` | `CANCELLED`. Los exploradores, converters, explicadores y reportes usan los mismos valores.
- **`SplitEnum`**: `TRAIN`, `VALIDATION`, `TEST`, `FULL` (el dataset completo)
- **`LevelEnum`**: `LAST` (valor final), `STEP`, `EPOCH`, `TRIAL` (para optimización), `FOLD`, `OUTER_FOLD` y `LAST_OUTER` (para validación cruzada)

## Almacenamiento de Datos

- Los **datasets** se almacenan en formato Apache Arrow IPC (columnar, eficiente para cargas de trabajo de ML).
- Los **modelos entrenados** se guardan en `~/.DashAI/runs/`, en el formato que elige el método `save` de cada modelo (joblib para los modelos de scikit-learn).
- Los **gráficos** de una ejecución se almacenan como figuras Plotly serializadas, referenciadas desde la tabla `RunPlot`.
- Las **series temporales de métricas** (por paso, época, prueba o fold) se almacenan en la tabla `Metric` para rastrear el progreso del entrenamiento.
