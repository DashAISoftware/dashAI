---
title: Explorar y transformar datos
sidebar_label: Explorar y transformar
description: Usa un cuaderno para hacer gráficos, transformar un dataset sin cambiar el original y guardar el resultado.
---

# Explorar y transformar datos

Un **cuaderno** es un espacio de trabajo para mirar un dataset y cambiarlo. Trabaja sobre
una copia, así que el original nunca se modifica. Cada cosa que haces se agrega como un
paso, y cuando te gusta el resultado lo guardas como un dataset nuevo.

Esta guía sigue con el dataset `clientes` de
[Cargar un dataset](/learn/tutorials/upload-dataset). Verás cuánto gastan los clientes y
quitarás dos columnas que no ayudan.

## 1. Crea un cuaderno {#1-create-a-notebook}

1. Abre el dataset y selecciona **Nuevo cuaderno**.
2. Deja el nombre o escribe otro, y selecciona **Crear cuaderno**.

En el centro están los datos y, debajo, los pasos. Las herramientas están a la derecha, en
dos pestañas:

- **Explorar** tiene los **exploradores**, que hacen gráficos y estadísticas. No cambian los
  datos.
- **Convertir** tiene los **convertidores**, que cambian los datos: quitan columnas, rellenan
  celdas vacías o convierten texto en números, entre otras cosas.

Una herramienta en gris y con rayas no se puede usar con las columnas de tu dataset. Por ejemplo, la
nube de palabras necesita una columna de tipo **Texto**. Si tiene un ícono de
descarga, usa un modelo que hay que descargar una vez: selecciónala para empezar.

## 2. Haz un gráfico {#2-draw-a-chart}

1. En **Explorar**, selecciona **Histograma**, o arrástralo al centro.
2. Selecciona la columna `gasto_mensual` y luego **Siguiente**.
3. Deja las opciones como están y selecciona **Crear explorador**.

![Cuaderno con el histograma de gasto_mensual como primer paso](/img/app/data/es/nb-histogram.webp)

Un **histograma** cuenta cuántas filas caen en cada rango de valores. Aquí, cerca de la
mitad de los clientes gasta entre 8 y 16 al mes, y unos pocos gastan mucho más.

En el gráfico, los íconos de arriba a la derecha muestran sus detalles, permiten editarlo y
eliminan el paso.

## 3. Transforma los datos {#3-transform-the-data}

Ahora quitas `moneda`, que tiene el mismo valor en todas las filas, e `id_cliente`, que solo
identifica al cliente.

1. En **Convertir**, selecciona **Removedor de Columnas**.
2. Selecciona `id_cliente` y `moneda`.
3. Selecciona **Guardar**.

![Removedor de Columnas con las columnas id_cliente y moneda seleccionadas](/img/app/data/es/nb-converter.webp)

La tabla de arriba ahora tiene siete columnas. La mayoría de los convertidores tiene una
segunda página de opciones, igual que los exploradores, y ahí el botón se llama **Crear
convertidor**.

Los convertidores se aplican en orden, cada uno sobre el resultado del anterior. Un paso no
se puede editar: para cambiarlo, elimínalo y agrégalo de nuevo. Si eliminas un convertidor,
también se eliminan los pasos que vienen después.

:::warning Convertidores que aprenden de los datos
Algunos convertidores calculan algo a partir de los datos antes de cambiarlos. Por ejemplo,
el **Imputador Simple** rellena las celdas vacías con el promedio de la columna.

Si los aplicas aquí, ese promedio también incluye las filas que después usarás para probar
el modelo. El modelo recibe una pista sobre datos que no debería conocer, y sus resultados
parecen mejores de lo que son. Esto se llama **fuga de datos** (_data leakage_). DashAI te
avisa cuando un convertidor puede causarla.

Si vas a entrenar un modelo, es mejor agregar estos convertidores al crear la sesión, en
**Aplicar preprocesamiento (avanzado)**. Ahí solo aprenden de las filas de entrenamiento.
:::

## 4. Guarda el resultado {#4-save-the-result}

1. Selecciona **Guardar como nuevo dataset**.
2. Escribe un nombre. En el ejemplo, `clientes-limpio`.
3. Revisa la lista de pasos aplicados y selecciona **Subir**.

![Ventana para guardar el resultado, con el nombre clientes-limpio y el paso aplicado](/img/app/data/es/nb-save.webp)

El dataset nuevo aparece a la izquierda, junto al original, y está listo para entrenar un
modelo. El cuaderno también se conserva, por si quieres volver a él.

## Qué herramienta usar {#which-tool-to-use}

| Para                                            | Usa                                                  |
| ----------------------------------------------- | ---------------------------------------------------- |
| Ver cómo se reparten los valores de una columna | **Histograma**, **Diagrama de Caja**                 |
| Ver si dos columnas están relacionadas          | **Gráfico de Dispersión**, **Matriz de Correlación** |
| Ver cómo cambia un valor en el tiempo           | **Gráfico de Serie Temporal**                        |
| Quitar las filas con celdas vacías              | **Removedor de NaN**                                 |
| Rellenar las celdas vacías                      | **Imputador Simple**, **Imputador KNN**              |
| Cambiar el tipo de una columna                  | **Cambio de Tipo**                                   |
| Convertir categorías en números                 | **Codificador One-Hot**, **Codificador Ordinal**     |
| Poner los números en la misma escala            | **Estandarizador**, **Escalador Min-Max**            |
| Convertir texto en números                      | **TF-IDF**, **Bolsa de Palabras**                    |
| Calcular una columna nueva a partir de otras    | **Aritmética de Columnas**                           |

La lista completa, con las opciones de cada herramienta, está en
[Exploradores](/components/explorers) y [Convertidores](/components/converters).

## Qué hacer después {#what-to-do-next}

- [Entrena un modelo](/learn/tutorials/Models/train) con el dataset nuevo.
