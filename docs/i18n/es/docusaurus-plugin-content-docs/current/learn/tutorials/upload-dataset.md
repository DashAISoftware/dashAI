---
title: Cargar un dataset
sidebar_label: Cargar un dataset
description: Carga un archivo de datos en dashAI, revisa el tipo de cada columna y la calidad de los datos.
---

# Cargar un dataset

Un **dataset** es una tabla de datos que cargas en dashAI para explorarla o para entrenar
modelos. En esta guía cargas un archivo, compruebas que dashAI lo leyó bien y revisas su
calidad.

Puedes usar tu propio archivo o el del ejemplo, <Download file="clientes.csv" />: 1200
clientes inventados de una empresa, con su plan, cuánto gastan y si abandonaron la empresa.

## 1. Elige el tipo de archivo {#1-choose-the-type-of-file}

1. En la barra izquierda, abre **Datos** y selecciona la tarjeta **Datos**.
2. Selecciona el **cargador de datos** para tu archivo, el componente que sabe leer ese
   formato. Para el ejemplo, selecciona **CSV**.
3. Selecciona **Siguiente**.

![Lista de cargadores de datos con CSV seleccionado y su descripción a la derecha](/img/app/data/es/load-loader.webp)

| Cargador     | Archivos                                                                   |
| ------------ | -------------------------------------------------------------------------- |
| **CSV**      | `.csv`                                                                     |
| **Excel**    | `.xlsx`, `.xls`                                                            |
| **JSON**     | `.json`                                                                    |
| **ARFF**     | `.arff`, el formato de Weka                                                |
| **Imágenes** | Un `.zip` con una carpeta por categoría, y dentro las imágenes de cada una |

Los cuatro primeros también aceptan el archivo dentro de un `.zip`. El grupo **Extractor de
Documentos** lee archivos PDF, Word y de texto, que dashAI guarda como documentos y no como
tablas. Mira [Trabajar con documentos](/learn/tutorials/documents).

## 2. Carga el archivo {#2-load-the-file}

1. Arrastra el archivo al centro, o selecciona **Subir un archivo**.
2. En **Nombre del dataset**, escribe un nombre. En el ejemplo, `clientes`.
3. Si quieres mantener tus datos ordenados, elige una **Carpeta**.

![Vista previa del archivo de clientes, con el tipo de cada columna y las opciones del cargador a la derecha](/img/app/data/es/load-preview.webp)

La vista previa muestra si el archivo se leyó bien. Si algo se ve mal, cambia las opciones
de la derecha:

| Lo que ves                                       | Qué cambiar                                                                        |
| ------------------------------------------------ | ---------------------------------------------------------------------------------- |
| Todo está en una sola columna                    | **Separador**. Los archivos guardados por Excel en español suelen usar `;`         |
| Las tildes o los símbolos se ven raros           | **Codificación**. Prueba con `latin1`                                              |
| Los nombres de las columnas no son los correctos | **Encabezado**, el número de la fila que tiene los nombres. La primera fila es `0` |
| Hay marcas como `?` en vez de celdas vacías      | **Valores NA**. Escribe la marca, y dashAI la tratará como una celda vacía         |

Las opciones dependen del cargador. Cada una está descrita en
[Componentes](/components/dataloaders).

## 3. Revisa los tipos de las columnas {#3-check-the-column-types}

DashAI mira las primeras filas y le asigna un **tipo** a cada columna. El tipo decide qué
puedes hacer con ella: qué gráficos permite y si un modelo puede usarla.

| Tipo           | Qué guarda                                   | En el ejemplo    |
| -------------- | -------------------------------------------- | ---------------- |
| **Entero**     | Números sin decimales                        | `meses`          |
| **Flotante**   | Números con decimales                        | `gasto_mensual`  |
| **Categórica** | Una entre pocas opciones                     | `plan`, `ciudad` |
| **Texto**      | Texto libre, como un comentario o una reseña | Ninguna          |
| **Fecha**      | Fechas                                       | Ninguna          |

Si un tipo no es correcto, cámbialo en la lista que está bajo el nombre de la columna. El
**ⓘ** de al lado explica por qué dashAI eligió ese tipo. Para cambiar el nombre de una
columna, haz doble clic en él.

:::tip Números que no son cantidades
Un código postal o un código de producto se escribe con números, pero no tiene sentido
sumarlo ni promediarlo. Marca esas columnas como **Categórica**.
:::

Cuando todo se vea bien, selecciona **Subir**. El dataset se abre cuando está listo.

## 4. Revisa tus datos {#4-review-your-data}

![El dataset de clientes, con su resumen, sus pestañas y las observaciones por columna a la derecha](/img/app/data/es/load-dataset.webp)

Arriba hay un resumen del dataset. El **Puntaje de calidad** baja cuando hay celdas vacías
o filas repetidas. A la derecha, **Observaciones por columna** avisa qué puede necesitar tu
atención en cada columna.

Las pestañas muestran los datos desde distintos ángulos:

| Pestaña               | Qué responde                                                                     |
| --------------------- | -------------------------------------------------------------------------------- |
| **Resumen**           | Cómo son las filas. Puedes ordenarlas, filtrarlas, buscar en ellas y exportarlas |
| **Análisis numérico** | Cómo se reparten los números: promedio, mínimo, máximo y valores poco comunes    |
| **Categoría**         | Qué opciones tiene cada columna y cuántas filas hay en cada una                  |
| **Texto**             | Qué largo tienen los textos. Solo está activa si hay columnas de tipo **Texto**  |
| **Calidad de datos**  | Qué problemas tienen los datos                                                   |
| **Correlaciones**     | Qué columnas numéricas suben o bajan juntas                                      |

### Calidad de datos {#data-quality}

Abre **Calidad de datos** antes de entrenar un modelo. En el ejemplo encuentra tres cosas:

![Pestaña de calidad de datos, con una columna constante, una posible columna de ID y las filas con valores faltantes](/img/app/data/es/load-quality.webp)

- **Columnas constantes:** `moneda` tiene el mismo valor en todas las filas, así que no
  ayuda a distinguir un cliente de otro.
- **Posibles columnas de ID:** `id_cliente` es distinto en cada fila. Identifica al
  cliente, pero no dice nada sobre él.
- **Datos faltantes:** 110 filas tienen alguna celda vacía, en `edad` o en `gasto_mensual`.

**Alta cardinalidad** señalaría una columna categórica con demasiadas opciones distintas.

## Qué hacer después {#what-to-do-next}

- [Explora y transforma los datos](/learn/tutorials/notebook) en un cuaderno, donde quitas
  las dos columnas que no ayudan.
- [Entrena un modelo](/learn/tutorials/Models/train).

:::note Archivos grandes
Con **Calcular metadatos extendidos (EDA)** desactivado, el archivo se carga más rápido,
pero ese dataset no tendrá el puntaje de calidad, las observaciones ni las pestañas de
análisis.
:::
