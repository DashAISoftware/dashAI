---
title: Entrenar modelos
sidebar_label: Entrenar modelos
description: Crea una sesión en dashAI, decide cómo evaluar los modelos, prepara las columnas y entrena varios modelos a la vez.
---

# Entrenar modelos

En esta guía entrenas tres modelos que intentan predecir qué clientes van a abandonar una
empresa. Si nunca has entrenado un modelo en dashAI, haz antes los
[primeros pasos](/discover/first-steps): son más cortos.

El ejemplo usa `clientes-limpio`, el dataset que guardaste en
[Explorar y transformar datos](/learn/tutorials/notebook). Tiene 1200 clientes inventados, y la
columna `abandono` dice quién se fue. Solo el 15% lo hizo.

## 1. Elige la tarea {#1-choose-the-task}

1. En la barra izquierda, abre **Modelos**.
2. Selecciona la tarjeta de lo que quieres hacer. Para el ejemplo, **Clasificación Tabular**.

| Para                                                        | Selecciona                    |
| ----------------------------------------------------------- | ----------------------------- |
| Predecir una categoría a partir de una tabla                | **Clasificación Tabular**     |
| Predecir un número a partir de una tabla                    | **Regresión**                 |
| Asignar una categoría a un texto                            | **Clasificación de Texto**    |
| Asignar una categoría a una imagen                          | **Clasificación de Imágenes** |
| Traducir texto                                              | **Traducción**                |
| Encontrar grupos de filas parecidas                         | **Agrupamiento**              |
| Predecir los próximos valores de una serie, como las ventas | **Pronóstico**                |

## 2. Elige cómo evaluar {#2-choose-how-to-evaluate}

Un modelo se tiene que probar con filas que no vio mientras aprendía. Aquí decides cuáles.

1. Escribe un **Nombre de la sesión** y elige el **Dataset**.
2. A la derecha, en **Estrategia de evaluación**, selecciona **Validación Cruzada**.
3. En **Tipo de Validación Cruzada**, elige **K-Fold Estratificado**.
4. Activa **Aplicar preprocesamiento (avanzado)**. Lo usarás en el paso 3.
5. Selecciona **Siguiente**.

![Primer paso de la sesión, con validación cruzada seleccionada y un dibujo de los cinco pliegues](/img/app/models/es/train-split.webp)

- **Holdout** divide las filas una vez: unas para entrenar, otras para validar y otras para la
  prueba final. Es rápido, y una buena opción cuando tienes muchas filas.
- **Validación Cruzada** divide las filas en varios grupos, llamados **pliegues** (_folds_).
  Cada modelo se entrena varias veces, y cada vez se usa un pliegue distinto para revisarlo.
  Demora más, pero el resultado depende menos de la suerte.

**Estratificado** significa que cada pliegue mantiene la misma proporción de clientes que se
fueron. Es útil cuando una categoría tiene pocas filas, como en este caso.

En las dos estrategias se aparta un grupo de filas, el **conjunto de prueba**, que solo se usa
al final. Las tareas de agrupar y de pronosticar tienen sus propias estrategias, que dashAI
ofrece al elegirlas. Todas las formas de dividir las filas están en
[Splitters](/components/splitters).

## 3. Prepara las columnas {#3-prepare-the-columns}

El dataset tiene celdas vacías en `edad` y `gasto_mensual`, y muchos modelos no pueden trabajar
con ellas. Las vas a rellenar con el promedio de cada columna.

1. En **Objetivo**, revisa que esté `abandono`. Es la columna que se va a predecir.
2. En **Características candidatas**, deja las otras seis y selecciona **Siguiente**.
3. A la derecha, selecciona **Imputador Simple**.
4. Selecciona las columnas `edad` y `gasto_mensual`, y luego **Siguiente**.
5. Deja **Media de la columna** y selecciona **Crear convertidor**.
6. Selecciona **Siguiente**, revisa las columnas y selecciona **Crear sesión**.

![Paso de preprocesamiento, con el Imputador Simple aplicado a edad y gasto_mensual](/img/app/models/es/train-preprocessing.webp)

:::info ¿Por qué aquí y no en un cuaderno?
Aquí el promedio se calcula solo con las filas de entrenamiento. En un cuaderno también usaría
las filas que prueban el modelo, y los resultados se verían mejor de lo que son.
:::

Si tu dataset no necesita cambios, deja desactivado **Aplicar preprocesamiento**. Así la sesión
tiene solo dos pasos.

## 4. Agrega los modelos {#4-add-the-models}

El panel de la derecha muestra los modelos que funcionan con tu sesión.

1. Selecciona **Clasificador Dummy** y luego **Agregar modelo**. Siempre da la respuesta más
   común, así que cualquier modelo útil tiene que superarlo.
2. Haz lo mismo con **Regresión Logística**, un modelo simple y rápido.
3. Selecciona **Bosque Aleatorio** (_Random Forest_), que combina muchos árboles de decisión.
   Todavía no lo agregues.

### Ajusta las opciones de un modelo {#adjust-the-options-of-a-model}

Las opciones de un modelo se llaman **hiperparámetros**. Los valores que vienen puestos son un
buen comienzo, pero en este caso ayudan dos cambios:

1. En **Peso de clase**, elige **Ponderado por la frecuencia inversa de clase**. Así los
   errores con los clientes que se fueron cuentan más, porque son pocos.
2. En **Profundidad máxima**, activa **Optimizar**. En vez de usar un solo valor, dashAI
   probará varios entre 2 y 10.
3. Selecciona **Siguiente**.

![Opciones de Bosque Aleatorio, con Optimizar activado en Profundidad máxima y un peso de clase elegido](/img/app/models/es/train-model.webp)

### Elige cómo optimizar {#choose-how-to-optimize}

1. En **Métrica objetivo**, elige **Exactitud Balanceada**, que da la misma importancia a los
   clientes que se fueron y a los que se quedaron.
2. En **Optimizador**, elige **Optimizador Optuna**.
3. Deja **Número de pruebas** en 10 y selecciona **Agregar modelo**.

![Opciones del optimizador, con Exactitud Balanceada como objetivo y 10 pruebas](/img/app/models/es/train-optimizer.webp)

DashAI entrenará el modelo con 10 valores distintos y se quedará con el mejor. Con más pruebas
puede encontrar un valor mejor, pero demora más.

:::note Validación Cruzada anidada
Si **Validación Cruzada anidada** está desactivada, los mismos pliegues eligen el valor y miden
el modelo, así que su resultado de validación puede ser un poco optimista. Al activarla se
separan las dos cosas, a cambio de muchos más entrenamientos.
:::

## 5. Entrena {#5-train}

Selecciona **Ejecutar todo**. Para entrenar solo uno, usa el botón **▶** de su tarjeta.

La marca junto a cada modelo se pone verde cuando termina. Mientras tanto puedes seguir usando
dashAI: el avance está en la **Cola de trabajos**, en la barra izquierda.

Para cambiar un modelo entrenado, selecciona el lápiz de su tarjeta. Al entrenarlo de nuevo, los
resultados nuevos reemplazan a los anteriores y se borran sus predicciones, explicadores y
reportes. Para conservar las dos versiones, agrega el modelo otra vez con otras opciones.

## Si algo no funciona {#if-something-goes-wrong}

| Problema                              | Qué hacer                                                                                 |
| ------------------------------------- | ----------------------------------------------------------------------------------------- |
| No se puede seleccionar **Siguiente** | Revisa que la sesión tenga nombre, dataset y columna objetivo                             |
| Las columnas no calzan con la tarea   | Cambia el [tipo de la columna](/learn/tutorials/upload-dataset), por ejemplo a Categórica |
| El modelo termina con error           | Abre la **Cola de trabajos** para leer el motivo. Las celdas vacías son uno común         |
| Un modelo tiene un ícono de descarga  | Hay que descargarlo una vez antes de usarlo. Selecciónalo para empezar                    |

## Qué hacer después {#what-to-do-next}

- [Evalúa y compara los modelos](/learn/tutorials/Models/comparison) que acabas de entrenar.
- Mira todas las opciones de cada modelo en [Componentes](/components/models).
