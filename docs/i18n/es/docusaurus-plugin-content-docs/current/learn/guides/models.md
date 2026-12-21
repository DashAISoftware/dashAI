---
title: "Guía del Módulo: Modelos"
sidebar_label: Modelos
sidebar_position: 2
---

# Guía del Módulo: Modelos

El módulo de Modelos gestiona el ciclo completo de experimentación de ML: definir tareas, entrenar modelos, optimizar hiperparámetros, evaluar resultados, generar predicciones e interpretar el comportamiento del modelo mediante herramientas de explicabilidad. Todo está organizado alrededor de **Sesiones**, experimentos autocontenidos que agrupan modelos, métricas, predicciones y resultados de explicabilidad en un solo lugar.

---

## Conceptos Fundamentales

### Tareas

Una tarea define el tipo de problema de aprendizaje automático. Determina qué modelos están disponibles, qué tipos de columnas son válidos como entradas y salidas, y qué métricas de evaluación se calculan.

| Tarea                         | Tipos de entrada                                                    | Tipo de salida                 | Caso de uso                                                 |
| ----------------------------- | ------------------------------------------------------------------- | ------------------------------ | ----------------------------------------------------------- |
| **Clasificación Tabular**     | Float, Integer, Categorical                                         | Categorical (1 columna)        | Predecir una categoría a partir de datos estructurados      |
| **Clasificación de Texto**    | Texto                                                               | Categorical                    | Clasificar documentos, reseñas, mensajes                    |
| **Clasificación de Imágenes** | Imagen                                                              | Categorical                    | Asignar una clase a cada imagen                             |
| **Regresión**                 | Float, Integer, Categorical                                         | Float o Integer (1 columna)    | Predecir un valor continuo                                  |
| **Traducción**                | Texto                                                               | Texto                          | Convertir texto entre idiomas                               |
| **Clustering**                | Float, Integer                                                      | Ninguno (sin columna objetivo) | Agrupar filas similares sin etiquetas                       |
| **Pronóstico**                | Índice temporal (Date), serie (Float o Integer), variables exógenas | Valores futuros de la serie    | Pronosticar una serie de tiempo varios pasos hacia adelante |

### Sesiones

Una sesión une un dataset, una configuración de tarea (roles de columnas, estrategia de evaluación y preprocesamiento opcional) y todos los modelos entrenados dentro de ese contexto. Las sesiones son persistentes, por lo que cerrar dashAI y volver a abrirlo te regresa al mismo estado.

La barra lateral izquierda organiza las sesiones por tipo de tarea. Cada entrada de sesión muestra su nombre y el dataset desde el que fue creada. Puedes mantener múltiples sesiones para el mismo dataset y tarea para explorar diferentes configuraciones de columnas o estrategias de división.

### Estrategia de Evaluación

La estrategia de evaluación decide cómo se dividen los datos para entrenar y evaluar los modelos de una sesión. Las estrategias disponibles dependen de la tarea:

| Estrategia             | Tareas                               | Cómo funciona                                                                                            |
| ---------------------- | ------------------------------------ | -------------------------------------------------------------------------------------------------------- |
| **Holdout**            | Clasificación, regresión, traducción | Una división en subconjuntos de entrenamiento, validación y prueba                                       |
| **Validación Cruzada** | Clasificación, regresión, traducción | Varios pares de entrenamiento y validación (folds), más un conjunto de prueba opcional                   |
| **Dataset Completo**   | Clustering                           | El modelo se ajusta y evalúa sobre todas las filas                                                       |
| **Holdout Temporal**   | Pronóstico                           | Un corte en orden temporal: el modelo entrena con las filas más antiguas y se evalúa con las posteriores |
| **Origen Móvil**       | Pronóstico                           | El corte avanza a lo largo de la serie, y el modelo se vuelve a ajustar con más historia cada vez        |

#### Holdout

Una división holdout puede definirse de tres formas:

| Método                          | Cuándo usarla                                                               |
| ------------------------------- | --------------------------------------------------------------------------- |
| **Predefinida**                 | El dataset ya contiene la estructura tren/prueba/validación desde el origen |
| **Aleatoria por proporción**    | División estándar usando proporciones configurables (por defecto: 60/20/20) |
| **Manual por índices de filas** | Control total sobre qué filas van a cada subconjunto                        |

Para divisiones aleatorias, tres opciones adicionales refinan el comportamiento:

- **Mezclar**: aleatoriza el orden de las filas antes de dividir. Habilitado por defecto. Desactívalo solo cuando el orden de las filas sea significativo (p. ej., series de tiempo).
- **Estratificar**: preserva la distribución de clases de la columna de salida en cada división. Crítico para datasets desequilibrados donde las clases minoritarias podrían estar subrepresentadas en divisiones más pequeñas.
- **Semilla**: semilla aleatoria fija para reproducibilidad. El valor por defecto es 42. Establece un valor específico cuando necesitas comparar modelos entrenados en divisiones idénticas.

#### Validación Cruzada

La validación cruzada divide los datos en varios **folds**: grupos de filas de tamaño similar. Cada fold actúa por turno como conjunto de validación mientras el modelo entrena con los demás, de modo que cada fila se usa una vez para validar y el resultado no depende de una sola división favorable o desfavorable. Los métodos disponibles son K-Fold, Stratified K-Fold, Group K-Fold, Stratified Group K-Fold, Repeated K-Fold, Repeated Stratified K-Fold y Leave-One-Out.

- **Tamaño de prueba**: una parte de las filas se aparta como conjunto de prueba antes de formar los folds. Ningún fold ni búsqueda de hiperparámetros ve esas filas, por lo que entregan una evaluación final sin sesgo. Con 0, todas las filas se usan en los folds, y la ejecución queda sin métricas de prueba y sin datos para explicar.
- **Modelo final**: después de evaluar cada fold, el modelo se ajusta una vez más con todas las filas que usaron los folds. Ese es el modelo que se guarda y se usa para predecir.
- **Métricas por fold**: cada ejecución muestra su métrica en cada fold, y las pruebas estadísticas comparan ejecuciones usando esos valores.
- **Validación cruzada anidada**: cuando una ejecución optimiza hiperparámetros, los mismos folds eligen los parámetros y entregan la evaluación, por lo que el resultado puede ser optimista. La opción anidada ejecuta una búsqueda aparte dentro de cada fold y evalúa el resultado con filas que esa búsqueda nunca vio, lo que entrega una estimación más honesta.

---

## Modelos Disponibles---

## Modelos Disponibles

### Clasificación Tabular (Scikit-learn)

| Modelo                           | Notas                                                                                                                          |
| -------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| `SVC`                            | Clasificador de Vectores de Soporte. Efectivo en espacios de alta dimensionalidad. Opciones de kernel: lineal, rbf, polinomial |
| `LogisticRegression`             | Modelo lineal para clasificación binaria y multiclase. Rápido e interpretable                                                  |
| `RandomForestClassifier`         | Conjunto de árboles de decisión. Robusto ante el sobreajuste, maneja tipos de características mixtas                           |
| `DecisionTreeClassifier`         | Modelo de árbol único. Totalmente interpretable, propenso al sobreajuste sin límites de profundidad                            |
| `KNeighborsClassifier`           | Aprendizaje basado en instancias usando la distancia a los k vecinos más cercanos                                              |
| `HistGradientBoostingClassifier` | Gradient boosting basado en histogramas. Maneja grandes datasets eficientemente, admite valores NA nativos                     |
| `DummyClassifier`                | Modelo de línea base usando reglas simples (más frecuente, estratificado, etc.). Úsalo como piso de rendimiento                |

### Regresión (Scikit-learn)

| Modelo                   | Notas                                                               |
| ------------------------ | ------------------------------------------------------------------- |
| `LinearRegression`       | Mínimos cuadrados ordinarios. Simple, rápido, interpretable         |
| `LinearSVR`              | Regresión de Vectores de Soporte con kernel lineal                  |
| `RidgeRegression`        | Regresión lineal con regularización L2. Maneja la multicolinealidad |
| `RandomForestRegression` | Regresión por conjuntos. Maneja relaciones no lineales              |
| `GradientBoostingR`      | Conjunto secuencial. Alta precisión, más lento de entrenar          |
| `MLPRegression`          | Perceptrón multicapa. Modelo no lineal flexible                     |

### Clasificación de Texto (Hugging Face)

| Modelo                              | Notas                                                                                                           |
| ----------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| `DistilBertTransformer`             | BERT destilado, un transformador rápido y preciso para clasificación de texto. Requiere GPU para uso práctico   |
| `BagOfWordsTextClassificationModel` | Enfoque tradicional de vectores dispersos con un clasificador lineal. Rápido, interpretable, compatible con CPU |

### Traducción (Hugging Face)

| Modelo                  | Notas                                                                    |
| ----------------------- | ------------------------------------------------------------------------ |
| `OpusMtEnESTransformer` | Traducción del inglés al español usando los modelos Helsinki-NLP Opus-MT |

### Clasificación de Imágenes (PyTorch)

| Modelo                    | Notas                                                                      |
| ------------------------- | -------------------------------------------------------------------------- |
| `ResNet18ImageClassifier` | Red ResNet-18, que puede partir de pesos preentrenados en ImageNet         |
| `CNNImageClassifier`      | Red convolucional entrenada desde cero                                     |
| `MLPImageClassifier`      | Perceptrón multicapa sobre los píxeles de la imagen. Una línea base simple |

### Clustering (Scikit-learn)

| Modelo                    | Notas                                                                    |
| ------------------------- | ------------------------------------------------------------------------ |
| `KMeansClustering`        | Agrupa las filas en torno a un número elegido de centros                 |
| `DBSCANClustering`        | Encuentra regiones densas de filas y marca las filas aisladas como ruido |
| `AgglomerativeClustering` | Une las filas en clusters paso a paso, formando una jerarquía            |

### Pronóstico

| Modelo                 | Notas                                                                                |
| ---------------------- | ------------------------------------------------------------------------------------ |
| `NaiveForecaster`      | Repite el último valor observado. Úsalo como piso de rendimiento                     |
| `ARIMA`                | Modelo estadístico clásico para series con tendencia y autocorrelación               |
| `ExponentialSmoothing` | Promedio ponderado de los valores pasados, con tendencia y estacionalidad opcionales |

Estas tablas muestran una selección. La [Referencia de Componentes](/components) lista todos los modelos con sus parámetros.

---

## Configuración de Hiperparámetros

Cada modelo expone sus hiperparámetros configurables en el modal **Agregar Modelo**. Los parámetros varían según el algoritmo, y cada parámetro tiene un ícono de ayuda **?** con una descripción.

### Configuración Manual

Establece un valor fijo para cada parámetro. Este es el modo predeterminado, adecuado cuando tienes conocimiento previo sobre buenos valores o quieres probar configuraciones específicas.

### Optimización de Hiperparámetros

Cada parámetro numérico tiene un interruptor **Optimizar**. Habilitarlo le indica a dashAI que busque automáticamente el mejor valor para ese parámetro en lugar de usar el valor fijo. Puedes habilitar la optimización en cualquier subconjunto de parámetros simultáneamente.

Hay dos optimizadores disponibles:

| Optimizador           | Estrategia                                                                                                                                                        |
| --------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **OptunaOptimizer**   | Optimización bayesiana usando Optuna, con el muestreador TPE por defecto. Eficiente, ya que enfoca los ensayos en regiones prometedoras del espacio de parámetros |
| **HyperOptOptimizer** | Estimador de Parzen estructurado en árbol (TPE) a través de HyperOpt. Estrategia similar a Optuna                                                                 |

Durante la optimización, dashAI registra métricas por ensayo y genera gráficos de visualización:

- **Gráfico de historial**: valor de la métrica a través de todos los ensayos
- **Gráfico de corte**: efecto de parámetros individuales en la métrica
- **Gráfico de contorno**: cómo afectan a la métrica los pares de parámetros (con dos o más parámetros)
- **Gráfico de importancia**: qué parámetros tienen mayor influencia en el resultado

---

## Entrenamiento y Estado

Cada modelo en una sesión tiene un estado que refleja su estado actual:

| Estado          | Significado                                           |
| --------------- | ----------------------------------------------------- |
| **No iniciado** | El modelo ha sido agregado pero nunca entrenado       |
| **Enviado**     | El modelo está en la cola de entrenamiento            |
| **Iniciado**    | El entrenamiento está en curso                        |
| **Finalizado**  | El entrenamiento se completó exitosamente             |
| **Error**       | El entrenamiento falló; revisa los parámetros o datos |
| **Cancelado**   | El entrenamiento se canceló antes de terminar         |

Botones de acción por modelo:

- **ENTRENAR / RE-ENTRENAR**: iniciar o reiniciar el entrenamiento. Reentrenar sobreescribe los resultados de la ejecución anterior.
- **EDITAR**: modificar el nombre del modelo o los hiperparámetros antes de reentrenar.
- **EJECUTAR TODOS**: encola todos los modelos no entrenados en la sesión para ejecución secuencial.

El entrenamiento se ejecuta como un trabajo en segundo plano rastreado en la **Cola de Trabajos** (parte inferior derecha de la pantalla). Puedes monitorear el progreso y ver los detalles de errores ahí.

---

## Métricas de Evaluación

Las métricas se muestran en la pestaña **MÉTRICAS EN VIVO** de cada tarjeta de modelo, divididas en tres subpestañas: Entrenamiento, Validación y Prueba.

### Métricas de Clasificación

| Métrica                              | Qué mide                                                                                   |
| ------------------------------------ | ------------------------------------------------------------------------------------------ |
| **Accuracy**                         | Proporción de predicciones correctas en general                                            |
| **F1**                               | Media armónica de Precisión y Recall. Mejor que Accuracy para clases desequilibradas       |
| **Precision**                        | De todos los positivos predichos, cuántos eran realmente positivos                         |
| **Recall**                           | De todos los positivos reales, cuántos fueron correctamente predichos                      |
| **ROCAUC**                           | Área bajo la curva ROC. Mide la separabilidad en todos los umbrales de clasificación       |
| **LogLoss**                          | Penaliza las predicciones incorrectas con alta confianza. Menor es mejor                   |
| **HammingDistance**                  | Fracción de etiquetas que son incorrectamente predichas                                    |
| **CohenKappa**                       | Acuerdo entre predicciones y etiquetas verdaderas, corrigiendo por azar                    |
| **Balanced Accuracy**                | Promedio del recall de cada clase. No se infla por una clase mayoritaria                   |
| **Matthews Correlation Coefficient** | Correlación entre predicciones y etiquetas verdaderas. Robusta ante clases desequilibradas |

Estas métricas se aplican a la clasificación tabular, de texto y de imágenes.

### Métricas de Regresión

| Métrica                   | Qué mide                                                                                |
| ------------------------- | --------------------------------------------------------------------------------------- |
| **RMSE**                  | Error Cuadrático Medio, penaliza los errores grandes más que MAE                        |
| **MAE**                   | Error Absoluto Medio, la magnitud promedio de los errores                               |
| **MSE**                   | Error Cuadrático Medio sin raíz, el cuadrado de RMSE                                    |
| **R²**                    | Proporción de la varianza del objetivo que explica el modelo                            |
| **Explained Variance**    | Similar a R², pero ignora un sesgo constante en las predicciones                        |
| **Median Absolute Error** | Mediana de la magnitud de los errores. No se ve afectada por unos pocos errores grandes |
| **MAPE**                  | Error Porcentual Absoluto Medio, el error promedio relativo al valor real               |
| **SMAPE**                 | MAPE simétrico, que sigue definido cuando los valores reales son cercanos a cero        |

### Métricas de Traducción

| Métrica  | Qué mide                                                                                      |
| -------- | --------------------------------------------------------------------------------------------- |
| **BLEU** | Superposición de n-gramas entre traducciones generadas y de referencia                        |
| **TER**  | Tasa de Edición de Traducción, ediciones necesarias para coincidir con la referencia          |
| **chrF** | Superposición de n-gramas de caracteres. Menos sensible a las formas de las palabras que BLEU |

### Métricas de Clustering

El clustering no tiene etiquetas verdaderas, así que estas métricas miden qué tan compactos y separados están los clusters:

| Métrica                     | Qué mide                                                                                       |
| --------------------------- | ---------------------------------------------------------------------------------------------- |
| **Silhouette Score**        | Qué tan cerca está cada fila de su propio cluster comparado con el más cercano. Mayor es mejor |
| **Davies-Bouldin Index**    | Similitud promedio entre cada cluster y el más parecido a él. Menor es mejor                   |
| **Calinski-Harabasz Index** | Razón entre la dispersión entre clusters y la dispersión dentro de ellos. Mayor es mejor       |

### Métricas de Pronóstico

El pronóstico usa MAE, RMSE, MAPE y SMAPE, además de:

| Métrica               | Qué mide                                                                                 |
| --------------------- | ---------------------------------------------------------------------------------------- |
| **MASE**              | Error relativo a un pronóstico ingenuo estacional. Bajo 1 supera a ese pronóstico simple |
| **Interval Coverage** | Proporción de valores reales que caen dentro del intervalo de predicción del pronóstico  |

---

## Comparación de Modelos

El panel de **Comparación de Modelos** en la parte superior de cada sesión proporciona una vista unificada de todos los modelos y su rendimiento.

### Vista de Tabla

Todos los modelos de la sesión aparecen como filas con sus valores de métricas lado a lado. Cambia entre las divisiones de **ENTRENAMIENTO**, **VALIDACIÓN** y **PRUEBA** usando los botones en la parte superior. Los modelos que no han sido entrenados muestran `-` en las columnas de métricas.

Evalúa siempre la selección final del modelo en la división de **PRUEBA**, porque las métricas de entrenamiento y validación pueden no reflejar el verdadero rendimiento de generalización.

### Vista de Gráficos

Dos tipos de gráficos apoyan la comparación visual:

**Gráfico de barras**: agrupa métricas en el eje x con una barra por modelo por métrica. El mejor para comparar modelos en una sola métrica de un vistazo.

**Gráfico de radar**: cada eje es una métrica; cada modelo es un polígono. Un polígono más grande y regular indica un rendimiento consistentemente sólido en todas las métricas. Los polígonos irregulares revelan compensaciones. Un modelo fuerte en Accuracy pero débil en Recall, por ejemplo, crea una forma visiblemente irregular.

El panel de **Métricas** te permite seleccionar qué métricas aparecen en el gráfico. Usa **TODAS** / **NINGUNA** para alternar rápidamente.

---

## Predicciones

Después del entrenamiento, cada modelo puede generar predicciones en dos modos, a los que se accede desde la pestaña **PREDICCIONES** de la tarjeta del modelo.

### Predicciones sobre Dataset

Ejecuta el modelo contra un dataset completo cargado en dashAI. Útil para puntuación por lotes, como aplicar el modelo a un conjunto de validación, un conjunto de retención o nuevos datos entrantes.

El modal muestra una vista previa del dataset seleccionado con sus columnas de entrada y columna objetivo resaltadas, para que puedas verificar la compatibilidad antes de enviar. Los resultados están disponibles como vista previa en línea (primeras 100 filas) y como descarga CSV completa.

### Predicciones Manuales

Ingresa una o más filas de datos directamente, sin necesidad de ningún archivo. Las columnas categóricas aparecen como menús desplegables con valores válidos; las columnas numéricas son texto libre. Se pueden agregar múltiples filas con **Agregar Fila**.

Este modo es particularmente útil para:

- Demostrar el comportamiento del modelo en ejemplos específicos
- Probar casos límite y condiciones de frontera
- Contextos de aula o presentación donde quieres mostrar cómo las entradas individuales afectan las predicciones

---

## Explicabilidad

La pestaña **EXPLICABILIDAD** de cada modelo entrenado proporciona herramientas para comprender las decisiones del modelo. Hay dos tipos disponibles.

### Explicadores Globales

Analizan el comportamiento del modelo en todo el dataset: qué características importan más en general y cómo se relacionan con la salida del modelo.

| Explicador                         | Tareas                           | Qué produce                                                                                                                        |
| ---------------------------------- | -------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| **Permutation Feature Importance** | Clasificación tabular, regresión | Clasifica las características según cuánto disminuye el rendimiento del modelo cuando cada característica se mezcla aleatoriamente |
| **Partial Dependence**             | Clasificación tabular, regresión | Muestra cómo cambia en promedio la predicción cuando una característica recorre su rango                                           |

### Explicadores Locales

Analizan el comportamiento del modelo para una predicción específica: por qué el modelo produjo esta salida para esta entrada particular.

| Explicador                 | Tareas                                              | Qué produce                                                                                         |
| -------------------------- | --------------------------------------------------- | --------------------------------------------------------------------------------------------------- |
| **Kernel SHAP**            | Clasificación tabular, regresión                    | Valores SHAP para cada característica, cuantificando su contribución a una predicción específica    |
| **Contrastive SHAP**       | Clasificación tabular                               | Por qué el modelo predijo una clase en lugar de otra                                                |
| **Nearest Counterfactual** | Clasificación tabular                               | Los ejemplos reales más cercanos que el modelo clasifica de otra forma                              |
| **DiCE Counterfactuals**   | Clasificación tabular (modelos de Scikit-learn)     | Ejemplos sintéticos con cambios mínimos que llevan la predicción a una clase elegida                |
| **LIME (text)**            | Clasificación de texto                              | La contribución de cada palabra, estimada con un modelo local simple                                |
| **Token Ablation**         | Clasificación de texto                              | La caída en la probabilidad de la clase predicha al quitar cada palabra                             |
| **Occlusion Saliency**     | Clasificación de imágenes                           | Las regiones de la imagen cuya oclusión más reduce la probabilidad de la clase predicha             |
| **Grad-CAM**               | Clasificación de imágenes (modelos convolucionales) | Las regiones de la imagen que más influyeron en la predicción, a partir de los gradientes de la red |

Los explicadores locales ayudan a identificar comportamientos inesperados en instancias específicas, lo que es valioso tanto para depurar modelos como para explicar decisiones individuales a las partes interesadas.

---

## Consejos

- Incluye siempre un **DummyClassifier** (o equivalente de línea base) en cada sesión. Cualquier modelo que no supere al dummy necesita más ajuste.
- Habilita **Estratificar** siempre que tu columna objetivo tenga desequilibrio de clases, porque evita divisiones donde la clase minoritaria esté ausente o subrepresentada en validación o prueba.
- Usa una **Semilla** fija entre sesiones cuando compares enfoques, ya que las divisiones idénticas eliminan la variabilidad de datos como factor de confusión.
- Las métricas de la división de **PRUEBA** son la medida autorizada de generalización. Buenas métricas de entrenamiento con malas métricas de prueba indican sobreajuste.
- Ejecuta **Permutation Feature Importance** antes de finalizar un modelo. A menudo revela que algunas columnas de entrada agregan ruido en lugar de señal y pueden eliminarse para simplificar el modelo.
- Cuando uses **DistilBertTransformer** para clasificación de texto, asegúrate de que tus columnas de texto sin procesar se pasen directamente. No apliques convertidores TF-IDF o BagOfWords antes, ya que el transformador maneja su propia tokenización.
