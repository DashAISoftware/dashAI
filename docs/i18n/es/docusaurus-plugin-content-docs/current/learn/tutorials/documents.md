---
title: Trabajar con documentos
sidebar_label: Trabajar con documentos
description: Carga un archivo PDF, Word o de texto en dashAI, revisa cómo se leyó y prepara su texto.
---

# Trabajar con documentos

Un **documento** es un archivo con texto, como un PDF o un Word. DashAI lo lee y lo separa en
**elementos**: encabezados, párrafos, listas, tablas o imágenes. Puedes explorar y limpiar ese
texto, y después usar el documento en una sesión de RAG, donde un modelo responde preguntas
sobre él.

Puedes usar tu propio archivo o el del ejemplo,
<Download file="reglamento-biblioteca.pdf" />: el reglamento inventado de
una biblioteca, en tres páginas.

## 1. Elige quién lee el archivo {#1-choose-who-reads-the-file}

1. En la barra izquierda, abre **Datos** y selecciona la tarjeta **Datos**.
2. En el grupo **Extractor de Documentos**, selecciona un cargador. Para el ejemplo,
   selecciona **pdfplumber**.
3. Selecciona **Siguiente**.

Hay varios cargadores porque cada uno lee los archivos a su manera:

| Cargador         | Archivos                                                  | Sirve para                                   |
| ---------------- | --------------------------------------------------------- | -------------------------------------------- |
| **pdfplumber**   | `.pdf`                                                    | PDF con títulos o tablas                     |
| **pdfminer.six** | `.pdf`                                                    | PDF con varias columnas                      |
| **pypdf**        | `.pdf`                                                    | PDF simples, o para obtener sus imágenes     |
| **python-docx**  | `.docx`                                                   | Archivos Word. Usa los estilos del documento |
| **unstructured** | `.docx`, `.pptx`, `.xlsx`, `.html`, `.md`, `.eml`, `.msg` | Presentaciones, páginas web y correos        |
| **Texto plano**  | `.txt`, `.md`, `.rst`, `.tex`, `.csv`                     | Texto sin formato                            |

## 2. Carga el archivo {#2-load-the-file}

1. Arrastra el archivo al centro, o selecciona **Subir un archivo**.
2. Si quieres, cambia el **Nombre del documento** o elige una **Carpeta**.
3. Selecciona **Subir**.

![El archivo reglamento-biblioteca listo para subir, con las opciones del cargador a la derecha](/img/app/data/es/doc-upload.webp)

Las opciones de la derecha suelen funcionar como están. En **pdfplumber**, activa **Extraer
tablas** si tu archivo tiene tablas. En **pypdf** y **python-docx**, activa **Extraer
imágenes** para guardar también las imágenes.

## 3. Revisa cómo se leyó {#3-check-how-it-was-read}

![El documento abierto, con su texto al centro y su esquema a la derecha](/img/app/data/es/doc-view.webp)

- **Documento** muestra el texto página por página, y **Estructura** lo muestra como una lista
  de elementos.
- A la derecha, el **esquema** tiene los títulos. Selecciona uno para ir a esa parte.
- **Abrir original** muestra el archivo tal como era, para comparar.

Si faltan los títulos, el texto está desordenado o los párrafos están cortados, carga el
archivo de nuevo con otro cargador. El que elegiste no se puede cambiar después.

:::note Archivos escaneados
Si las páginas son fotos, no hay texto que leer y el documento se verá vacío. Cárgalo con
**pypdf** y **Extraer imágenes** activado. Luego, en un cuaderno, usa un convertidor de
**OCR**, que lee el texto que está dentro de las imágenes.
:::

## 4. Explora el texto {#4-explore-the-text}

Los documentos también tienen **cuadernos**. Funcionan como
[los de un dataset](/learn/tutorials/notebook): sobre una copia, paso a paso y sin cambiar el
original.

1. Selecciona **Nuevo cuaderno** y luego **Crear cuaderno**.
2. En **Explorar**, selecciona **Términos Principales**.
3. Deja todos los elementos seleccionados y selecciona **Siguiente**.
4. Deja las opciones como están y selecciona **Crear explorador**.

![Cuaderno del documento, con un gráfico de sus palabras más usadas](/img/app/data/es/doc-terms.webp)

El gráfico muestra las palabras que más aparecen, sin las más comunes, como _de_ o _la_. Te da
una idea rápida de qué trata un documento largo.

## 5. Prepara el texto {#5-prepare-the-text}

El ejemplo tiene una dirección de correo. La vas a ocultar, como harías antes de compartir un
documento con datos personales.

1. En **Convertir**, selecciona **Reemplazo / Ocultación con Regex**.
2. Deja todos los elementos seleccionados y selecciona **Siguiente**.
3. En **Buscar**, elige **Email addresses** (direcciones de correo).
4. En **Reemplazar por**, escribe `[CORREO]`.
5. Selecciona **Crear convertidor**.

![Opciones del convertidor, con Email addresses en Buscar y [CORREO] en Reemplazar por](/img/app/data/es/doc-redact.webp)

Estos son otros convertidores para documentos:

| Para                                                              | Usa                                         |
| ----------------------------------------------------------------- | ------------------------------------------- |
| Arreglar palabras cortadas al final de una línea y espacios extra | **Limpiador de Texto**                      |
| Quitar elementos muy cortos, o encabezados y pies de página       | **Filtro de Elementos**                     |
| Separar elementos largos en párrafos u oraciones                  | **Divisor de Texto**                        |
| Dejar solo el texto en algunos idiomas                            | **Filtro de Idioma**                        |
| Leer el texto que está dentro de las imágenes                     | **OCR (Imagen a Texto)**, **OCR con Surya** |

Algunas herramientas usan un modelo que hay que descargar una vez. Tienen un ícono de
descarga, y al seleccionarlas empieza la descarga.

## 6. Guarda el resultado {#6-save-the-result}

1. Selecciona **Guardar como nuevo documento**.
2. Escribe un nombre. En el ejemplo, `reglamento-sin-correos`.
3. Selecciona **Guardar**.

![El documento nuevo, donde la dirección de correo se reemplazó por [CORREO]](/img/app/data/es/doc-result.webp)

El documento nuevo aparece a la izquierda, junto al original.

## Qué hacer después {#what-to-do-next}

- Usa el documento en **Generativo**, en una sesión de **Generación Aumentada por Recuperación
  (RAG)**, para hacerle preguntas.
- Mira todas las opciones de cada cargador en [Componentes](/components/dataloaders).
