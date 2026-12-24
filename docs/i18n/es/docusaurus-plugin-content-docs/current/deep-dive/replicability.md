---
title: Replicabilidad y Exportación
sidebar_label: Replicabilidad y Exportación
sidebar_position: 5
---

# Replicabilidad y Exportación

## El Principio de Replicabilidad

El diseño de dashAI asegura que cualquier experimento pueda reproducirse. Esto es fundamental tanto para la enseñanza (un instructor puede repetir actividades entre cohortes) como para la investigación (los resultados deben ser verificables).

## Qué se Registra

Cada experimento en dashAI registra:

- **Configuración completa**: tarea, dataset, roles de columnas, estrategia de evaluación, divisiones y preprocesamiento
- **Parámetros del modelo**: todos los hiperparámetros para cada ejecución
- **Métricas de evaluación**: por ejecución, por división y por nivel (paso, época, prueba o fold)
- **Transformaciones de datos**: la cadena de converters aplicada al dataset

Estos datos se almacenan en SQLite (`~/.DashAI/db.sqlite`) con historial completo.

## Trazabilidad

Cada acción en dashAI deja un registro. Esto permite:

- Comparar ejecuciones con diferentes configuraciones ("¿qué cambié entre la ejecución 1 y la ejecución 2?")
- Auditar decisiones metodológicas
- Comunicar el proceso a terceros (revisores, colegas, supervisores)

El esquema de base de datos separa `ModelSession` (configuración del experimento) de `Run` (ejecución individual de entrenamiento), `Metric` (resultados de evaluación) y `Prediction` (salidas de inferencia).

## Exportación de Resultados

Puedes exportar resultados para su uso fuera de la plataforma:

- **Sesiones de modelos**: una sesión completa puede exportarse como archivo `.dashai`, un zip con la receta de la sesión y las métricas como JSON legible, el dataset y, opcionalmente, los modelos entrenados y el preprocesamiento ajustado. Otra instalación de dashAI puede importarlo y volver a entrenar sus ejecuciones.
- **Modelos entrenados**: una ejecución finalizada puede exportarse como archivo `.dashai-model`, con el modelo entrenado, el preprocesamiento ajustado y los tipos de las columnas de entrenamiento. Puede predecir fuera de la aplicación con `DashAI.load_model`.
- **Sesiones generativas**: las sesiones generativas y RAG también pueden exportarse e importarse como archivos `.dashai`.
- **Resultados de predicción**: descargables desde la vista de Predicciones
- **Datasets**: descargables como archivos CSV
- **Gráficos de exploración**: generados por Exploradores dentro de un Notebook y disponibles para descargar como imágenes PNG o SVG directamente desde la interfaz

:::info ¿Qué es un Notebook?
Un Notebook en dashAI es una sesión de trabajo con una copia mutable de un dataset. Agrupa Exploradores (visualizaciones) y Converters (transformaciones) aplicados a esa copia. El dataset original nunca se modifica. Consulta [Diseño del Sistema → Notebook](/deep-dive/notebook) para más detalles.
:::

## Detalles del Almacenamiento de Datos

| Artefacto                 | Ubicación de almacenamiento                                                                          |
| ------------------------- | ---------------------------------------------------------------------------------------------------- |
| Datasets                  | Archivos Apache Arrow IPC en `~/.DashAI/`                                                            |
| Modelos entrenados        | Archivos en `~/.DashAI/runs/`, en el formato que elige el método `save` de cada modelo               |
| Gráficos de optimización  | Figuras Plotly serializadas, referenciadas por la tabla `RunPlot`                                    |
| Métricas                  | Tabla `Metric` en `db.sqlite`                                                                        |
| Resultados de exploración | Figuras Plotly guardadas como JSON en la carpeta del notebook, referenciadas por la tabla `Explorer` |
