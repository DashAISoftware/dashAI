---
title: Primeros pasos
sidebar_label: Primeros pasos
description: Entrena y compara tus dos primeros modelos en dashAI con un dataset de ejemplo.
---

# Primeros pasos

En este tutorial entrenas dos modelos que predicen si un estudiante consigue una
colocación laboral, y descubres cuál es mejor. Toma unos minutos, y no necesitas datos
propios ni escribir código.

Solo necesitas tener dashAI abierto. Si todavía no lo tienes, parte por la
[instalación](/discover/installation).

## 1. Mira los datos

1. En la barra izquierda, abre **Datos**.
2. En la carpeta **Example datasets**, selecciona **students**.

![El dataset students abierto en el módulo de datos, con su resumen y una vista previa de las filas](/img/app/first-steps/es/dataset.webp)

Cada fila es un estudiante. Las columnas tienen sus horas de estudio, asistencia, horas de
sueño y notas, entre otras. La última, `placement_status`, dice si el estudiante consiguió
una colocación (`Placed`) o no (`Not Placed`). Eso es lo que van a predecir los modelos.

## 2. Crea una sesión

Una **sesión** agrupa los modelos que entrenas con los mismos datos, para poder
compararlos.

1. En la barra izquierda, abre **Modelos** y selecciona **Clasificación Tabular**.
   _Tabular_ significa que los datos son una tabla, y _clasificación_, que la respuesta es
   una categoría.
2. En **Dataset**, elige **students**.
3. Deja las demás opciones como están y selecciona **Siguiente**.

![Primer paso de una sesión nueva, con el dataset students seleccionado y la división de las filas a la derecha](/img/app/first-steps/es/session-dataset.webp)

El panel derecho muestra cómo se dividen las filas: 60% para entrenar los modelos, 20% para
validación y 20% para la prueba final. Las filas de prueba se guardan aparte, para revisar
los modelos con estudiantes que nunca han visto.

## 3. Elige las columnas

DashAI ya seleccionó `placement_status` como **Objetivo**, la columna que se predice, y las
demás como **Características**, las columnas de las que aprenden los modelos.

1. En **Características**, quita `exam_score` con la **×** que está junto a su nombre.
2. Selecciona **Crear sesión**.

![Segundo paso de una sesión nueva, con placement_status como objetivo y seis características](/img/app/first-steps/es/session-columns.webp)

:::info ¿Por qué quitar `exam_score`?
En este dataset, todos los estudiantes con 70 puntos o más en el examen están como
`Placed`, y los demás no. Con esa columna, a un modelo le basta con copiar la respuesta.
Sus resultados parecerían perfectos, pero no serviría para estudiantes que todavía no dan
el examen. Este problema se llama **fuga de datos** (_data leakage_).
:::

## 4. Agrega dos modelos

El panel derecho muestra los modelos que funcionan con esta sesión.

1. Selecciona **Clasificador Dummy** y luego **Agregar modelo**.
2. Haz lo mismo con **Regresión Logística**.

![La sesión con los dos modelos agregados, antes de entrenar](/img/app/first-steps/es/models-added.webp)

El Clasificador Dummy no aprende de las características: siempre da la respuesta más común.
Sirve como punto de partida, porque cualquier modelo que valga la pena tiene que hacerlo
mejor.

## 5. Entrena y compara

1. Selecciona **Ejecutar todo**. La marca junto a cada modelo se pone verde cuando termina.
2. En **Comparación de modelos**, selecciona **Prueba** para ver los resultados con las
   filas que se guardaron aparte.

![Comparación de los dos modelos con las filas de prueba](/img/app/first-steps/es/results.webp)

| Modelo              | Exactitud | Exactitud balanceada |
| ------------------- | --------- | -------------------- |
| Clasificador Dummy  | 84%       | 50%                  |
| Regresión Logística | 91%       | 79%                  |

La **exactitud** es la proporción de respuestas correctas. El 84% del Clasificador Dummy
parece bueno, pero solo refleja que la mayoría de los estudiantes de los datos consiguió una
colocación.

La **exactitud balanceada** les da el mismo peso a los dos grupos. El Clasificador Dummy
acierta con todos los `Placed` y falla con todos los `Not Placed`, así que se queda en 50%.
La Regresión Logística llega a 79%: sí aprendió algo de los datos.

## Qué hacer después

- Agrega otros modelos a la misma sesión y mira si alguno supera a la Regresión Logística.
- [Carga tu propio dataset](/learn/tutorials/upload-dataset).
- [Usa un modelo entrenado para hacer predicciones](/learn/tutorials/Models/predictions).
- [Descubre qué columnas le importan más a un modelo](/learn/tutorials/Models/explainability).
