---
title: Hacer predicciones
sidebar_label: Hacer predicciones
description: Usa un modelo entrenado en dashAI para obtener respuestas sobre datos nuevos, desde un archivo o escribiendo los valores.
---

# Hacer predicciones

Cuando un modelo ya está entrenado, puedes preguntarle por datos que nunca ha visto. En esta guía
usas el Bosque Aleatorio de [Entrenar modelos](/learn/tutorials/Models/train) para saber qué
clientes nuevos podrían irse.

Hay dos formas:

- **Desde un dataset**, cuando tienes muchas filas en un archivo.
- **A mano**, cuando quieres probar uno o pocos casos.

## Predecir con un dataset {#predict-with-a-dataset}

El ejemplo usa <Download file="clientes-nuevos.csv" />: 40 clientes inventados con las mismas
columnas de los datos de entrenamiento, pero sin `abandono`, que es lo que quieres saber.

1. [Carga el archivo](/learn/tutorials/upload-dataset) en **Datos**, como cualquier otro dataset.
2. En **Modelos**, abre tu sesión y selecciona el modelo.
3. Abre la pestaña **Predicciones** y selecciona **Agregar nueva predicción**.
4. Elige `clientes-nuevos` y selecciona **Ejecutar predicción**.

![Predicciones para los clientes nuevos, con la respuesta del modelo en la última columna](/img/app/models/es/use-dataset.webp)

La última columna, marcada como **Predicción**, es la respuesta del modelo. Para guardar la tabla
completa como archivo CSV, usa el botón de descarga de la predicción.

:::note Mi dataset no aparece en la lista
La lista solo muestra los datasets que tienen todas las columnas con que aprendió el modelo, con
los mismos nombres. Si falta el tuyo, revisa los nombres de sus columnas.
:::

No tienes que preparar los datos como hiciste en la sesión. Si agregaste preprocesamiento, como
rellenar las celdas vacías, dashAI lo aplica por ti.

## Predecir a mano {#predict-by-hand}

1. En la pestaña **Predicciones**, abre **Predicciones manuales**.
2. Selecciona **Agregar fila**. La fila viene con valores de ejemplo.
3. Cambia los valores. Prueba con un cliente de 4 meses, plan Básico y 4 llamadas a soporte.
4. Selecciona **Ejecutar predicción**.

![Un cliente escrito a mano, con la predicción Sí](/img/app/models/es/use-manual.webp)

Puedes agregar varias filas y cambiar un valor en cada una, para ver cuándo cambia la respuesta.

## Cuánto confiar en la respuesta {#how-much-to-trust-the-answer}

Una predicción no es una certeza. Este modelo encuentra cerca de 6 de cada 10 clientes que se van,
y también da falsas alarmas, como viste en
[Evaluar y comparar modelos](/learn/tutorials/Models/comparison).

Además, solo conoce casos como los que usó para entrenar. Si los datos nuevos son muy distintos,
por ejemplo clientes de otro país, sus respuestas pueden estar equivocadas.

## Qué hacer después {#what-to-do-next}

- [Averigua por qué el modelo dio esa respuesta](/learn/tutorials/Models/explainability).
- [Usa el modelo desde Python](/learn/tutorials/Models/export), sin abrir dashAI.
