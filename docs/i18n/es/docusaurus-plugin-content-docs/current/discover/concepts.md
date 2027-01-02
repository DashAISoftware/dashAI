---
title: Conceptos clave
sidebar_label: Conceptos clave
description: Definiciones cortas de las palabras que usa dashAI, como dataset, cuaderno, sesión, ejecución y métrica.
---

# Conceptos clave

Definiciones cortas de las palabras que vas a ver en dashAI, en el orden en que suelen
aparecer. No necesitas aprenderlas antes de empezar: vuelve cuando encuentres una que no
conozcas.

## Datos {#data}

### Dataset {#dataset}

Los datos con los que trabajas. Por lo general es una tabla, donde cada fila es un caso (un
estudiante, una venta) y cada columna es algo que sabes de él (edad, precio). También puede
tener texto o imágenes.

Cada dataset queda en el módulo **Datos** hasta que lo elimines, y puedes usarlo en todos los
cuadernos y sesiones que quieras.

### Tipo de columna {#column-type}

Qué clase de valores tiene una columna: **Entero**, **Flotante** (números con decimales),
**Categórica** (un conjunto fijo de opciones, como `Sí` y `No`) o **Texto**, entre otros.
DashAI lo detecta cuando cargas los datos, y puedes corregirlo. El tipo define qué
herramientas y modelos pueden usar la columna.

### Cuaderno {#notebook}

Un espacio para explorar y transformar una **copia** de un dataset o de un documento. El
original nunca cambia. Si te gusta el resultado, lo guardas como un dataset nuevo.

No es un cuaderno de programación como Jupyter: aquí los pasos se agregan con un clic.

### Explorador {#explorer}

Una herramienta que muestra algo de los datos, como un histograma o una matriz de correlación.
No cambia los datos. Revisa [todos los exploradores](/components/explorers).

### Convertidor {#converter}

Una herramienta que cambia los datos: completa valores faltantes, convierte categorías en
números, elimina columnas, etc. Los convertidores se aplican en orden, cada uno sobre el
resultado del anterior. Revisa [todos los convertidores](/components/converters).

## Modelos {#models}

### Tarea {#task}

El tipo de problema que quieres resolver, como clasificar o predecir un número. Define qué
columnas necesitas, qué modelos puedes usar y cómo se miden los resultados. Revisa las
[siete tareas con un ejemplo de cada una](/discover/overview#what-you-can-do).

### Sesión {#session}

Un grupo de modelos entrenados para la misma tarea, con el mismo dataset, las mismas columnas y
la misma división de filas. Como todo lo demás es igual, la comparación entre ellos es justa.

### Objetivo y características {#target-and-features}

El **objetivo** es la columna que quieres predecir. Las **características** son las columnas que
el modelo usa para hacerlo. Para predecir el precio de una casa, el objetivo es el precio, y las
características pueden ser su tamaño, su ubicación y su antigüedad.

### Entrenamiento, validación y prueba {#train-validation-and-test}

Las tres partes en que se divide un dataset:

- **Entrenamiento**: las filas de las que aprende el modelo.
- **Validación**: filas que se usan para comparar opciones y ajustar el modelo.
- **Prueba**: filas que se guardan hasta el final, para revisar cómo le va al modelo con datos
  que nunca ha visto.

Un modelo al que le va muy bien en entrenamiento y mal en prueba memorizó los ejemplos en vez de
aprender de ellos. Esto se llama **sobreajuste** (_overfitting_).

### Estrategia de evaluación {#evaluation-strategy}

Cómo se dividen las filas para medir los modelos. **Holdout** las divide una sola vez, en las
tres partes de arriba. La **validación cruzada** las divide varias veces y combina los
resultados, así dependen menos de la suerte, pero demora más.

### Modelo {#model}

Un método que aprende patrones de los datos para hacer predicciones, como la Regresión Logística
o el Bosque Aleatorio. Revisa [todos los modelos](/components/models).

### Ejecución {#run}

Un modelo que agregaste a una sesión, con su propio nombre y sus ajustes. Puedes agregar el mismo
modelo varias veces con ajustes distintos y compararlos.

### Hiperparámetro {#hyperparameter}

Un ajuste del modelo que eliges antes de entrenar, como la cantidad de árboles de un Bosque
Aleatorio. DashAI también puede buscar buenos valores por ti: eso es la **optimización de
hiperparámetros**, que la app abrevia como HPO.

### Métrica {#metric}

Un número que resume qué tan buenas son las predicciones. Cada tarea tiene las suyas: por
ejemplo, la exactitud en clasificación o el error promedio en regresión. En algunas métricas es
mejor un valor alto y en otras uno bajo; una flecha junto al nombre lo indica. Revisa
[todas las métricas](/components/metrics).

### Predicción {#prediction}

La respuesta de un modelo entrenado para datos nuevos. Puedes predecir para un dataset completo o
para valores que escribes a mano.

### Explicador {#explainer}

Una herramienta que ayuda a entender en qué se basa un modelo para responder. Un explicador
**global** mira el modelo completo ("¿qué columnas importan más?"). Uno **local** mira una sola
predicción ("¿por qué dio esta respuesta para este estudiante?").

### Reporte {#report}

Un gráfico o una tabla que muestra los resultados de una ejecución con más detalle que una
métrica. Por ejemplo, una **matriz de confusión** muestra qué categorías confunde el modelo.
Revisa [todos los reportes](/components/reports).

## IA generativa {#generative-ai}

### Modelo generativo {#generative-model}

Un modelo que crea contenido, como texto o imágenes, a partir de una instrucción. Ya vienen
entrenados: los descargas y los usas. Muchos son grandes y funcionan mejor con una GPU.

### Tarea generativa {#generative-task}

Lo que hace un modelo generativo, como responder con texto o crear una imagen. No se elige por
separado: al crear una sesión, los modelos están agrupados por tarea, y basta con elegir el modelo.
Revisa las [tres tareas generativas con un ejemplo de cada una](/discover/overview#what-you-can-do).

### Sesión generativa {#generative-session}

Una conversación con un modelo generativo. Guarda los mensajes y los ajustes que usaste.

### RAG {#rag}

Generación Aumentada por Recuperación (_Retrieval Augmented Generation_). Antes de responder, el
modelo busca las partes relevantes de los documentos que le diste y basa su respuesta en ellas.
Se usa para hacerles preguntas a tus propios documentos.

## General {#general}

### Componente {#component}

Cualquier pieza que se puede agregar a dashAI: un modelo, un explorador, un convertidor, una
métrica, etc. La sección [Componentes](/components) describe cada uno con sus parámetros.

### Plugin {#plugin}

Un paquete que agrega componentes a dashAI. Se instala desde el módulo **Plugins**.

### Trabajo {#job}

Una tarea que toma tiempo, como entrenar un modelo, y que corre en segundo plano mientras sigues
usando la app. Puedes seguirla en la **Cola de trabajos**.
