---
title: Características principales
sidebar_label: Características principales
sidebar_position: 2
---

# Características principales

## Gestión de datasets

Carga y gestiona datasets en múltiples formatos: CSV, Excel, JSON, ARFF e imágenes. Cada dataset muestra un resumen de filas, columnas, tipos de datos y distribuciones. Desde la vista del dataset puedes iniciar exploraciones de EDA y aplicar converters de datos directamente. También se pueden cargar documentos (PDF, DOCX y archivos de texto), para explorarlos o usarlos en sesiones RAG.

**Formatos compatibles:** `.csv`, `.xlsx` / `.xls`, `.json`, `.arff` y carpetas de imágenes en `.zip`; para documentos, `.pdf`, `.docx`, `.pptx`, `.txt`, `.md` y `.html`

## Exploración de datos (EDA)

Analiza tus datos visualmente con exploradores integrados antes de comprometerte con un modelo. Hay 27 exploradores, en ocho categorías que incluyen análisis de clustering, series de tiempo, texto y complejidad de los datos. Algunos de ellos:

| Explorador                | Propósito                                                             |
| ------------------------- | --------------------------------------------------------------------- |
| BoxPlotExplorer           | Distribución de valores por columna                                   |
| CorrelationMatrixExplorer | Correlación entre variables (Pearson, Kendall, Spearman)              |
| DescribeExplorer          | Estadísticas descriptivas (media, mediana, desviación estándar, etc.) |
| ScatterPlotExplorer       | Relación visual entre pares de variables                              |
| HistogramPlotExplorer     | Distribuciones de frecuencia                                          |
| WordcloudExplorer         | Frecuencia de palabras para columnas de texto                         |

## Entrenamiento de modelos

Crea experimentos que asocian un dataset con una tarea, luego entrena uno o más modelos en paralelo. Configura los hiperparámetros mediante formularios generados automáticamente, sin necesidad de escribir archivos de esquema. Tareas compatibles:

- **Clasificación tabular**: predice una categoría a partir de datos estructurados
- **Regresión**: predice un valor continuo
- **Clasificación de texto**: asigna categorías a texto
- **Clasificación de imágenes**: asigna categorías a imágenes
- **Traducción**: traducción de lenguaje secuencia a secuencia
- **Clustering**: agrupa filas similares sin columna objetivo
- **Pronóstico**: predice valores futuros de una serie de tiempo
- **Generación de texto a imagen**: síntesis generativa de imágenes
- **Generación de texto a texto**: modelos conversacionales y de resumen

## Converters de datos

Transforma tus datos con una biblioteca de más de 80 converters antes del entrenamiento: normalización, codificación, reducción de dimensionalidad, imputación, ingeniería de características, embeddings de texto, procesamiento de documentos y más. Los converters son componibles en cadenas y están impulsados por Scikit-learn, imbalanced-learn y modelos de Hugging Face.

## Predicciones

Una vez entrenado un modelo, ejecuta predicciones sobre nuevos datos y descarga los resultados. La interfaz de predicción funciona para todas las tareas compatibles.

## Explicabilidad

Comprende las decisiones del modelo con herramientas de explicabilidad integradas:

- **Kernel SHAP**: contribuciones de características por instancia
- **Permutation Feature Importance**: ranking global de características mediante permutación
- **Partial Dependence Plots**: relación entre una característica y la salida del modelo
- **Contrafactuales** (Nearest Counterfactual, DiCE): ejemplos que cambiarían la predicción
- **Explicadores de texto** (LIME, Token Ablation): la contribución de cada palabra
- **Explicadores de imágenes** (Grad-CAM, Occlusion Saliency): las regiones de la imagen detrás de una predicción

## Optimización de hiperparámetros

Busca automáticamente la mejor configuración de hiperparámetros usando los optimizadores Optuna o HyperOpt. Se generan gráficos del historial de optimización, de corte, de contorno y de importancia de parámetros por cada ejecución.

## Sistema de plugins

Extiende dashAI con plugins de terceros distribuidos como paquetes de PyPI. Instálalos directamente desde la interfaz, y los nuevos componentes aparecen automáticamente en sus secciones correspondientes.
