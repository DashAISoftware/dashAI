---
title: RAG
sidebar_label: RAG
description: Usa RAG en dashAI para obtener respuestas de tus propios documentos y revisar de qué parte del texto vienen.
---

# RAG

Un modelo de lenguaje no conoce tus documentos. Con **RAG** (generación aumentada por recuperación),
dashAI busca las partes de tus documentos que tienen que ver con tu pregunta y se las entrega al modelo,
para que responda con ellas.

Sirve para consultar reglamentos, manuales, contratos o artículos, y siempre puedes revisar de dónde viene
cada respuesta. Si aún no has usado un modelo de lenguaje en dashAI, empieza por
[Conversar con un modelo](/learn/tutorials/generative).

## 1. Crea la sesión {#1-create-the-session}

1. En **Generativo**, selecciona **Generación Aumentada por Recuperación (RAG)**.
2. Escribe un nombre, como `Preguntas sobre la biblioteca`.
3. Elige un modelo de lenguaje. El ejemplo usa **Qwen2.5 1.5B Instruct**. Si no lo tienes, descárgalo con
   el botón que muestra su tamaño.
4. Selecciona **Crear una sesión**.

![Nueva sesión RAG, con su nombre y el modelo seleccionado](/img/app/generative/es/rag-new.webp)

## 2. Agrega tus documentos {#2-add-your-documents}

El ejemplo usa <Download file="reglamento-biblioteca.pdf" />, el reglamento inventado de una biblioteca.

1. En **Documentos**, a la izquierda, selecciona **Subir nuevo**.
2. Elige el archivo y selecciona **Subir**.
3. Cuando esté listo, cierra la ventana.

DashAI divide el documento en **segmentos**, trozos de más o menos un párrafo, para poder buscar en él. Bajo
su nombre puedes ver cuántos son.

Si el documento ya está en el módulo **Datos**, usa **Agregar desde Datos**. Si está escaneado,
[extrae primero su texto](/learn/tutorials/documents).

## 3. Pregunta y revisa la fuente {#3-ask-and-check-the-source}

1. Escribe una pregunta concreta, como _¿Cuántos días dura un préstamo?_, y presiona Enter.
2. Bajo la respuesta, selecciona **Segmentos** para ver las partes del documento que recibió el modelo.

![Respuesta sobre la duración de un préstamo, con las partes del documento que se usaron](/img/app/generative/es/rag-answer.webp)

El número junto a una frase es su **cita**: indica de qué segmento viene. Selecciónalo para ir a la fuente.

:::warning Revisa la fuente
Tener el documento correcto no garantiza una respuesta correcta. En nuestras pruebas, este modelo pequeño
respondió bien esta pregunta, pero con otras a veces copió el documento completo o dio un precio equivocado.
Para temas importantes, lee el segmento y usa un modelo más grande.
:::

## 4. Mejora las respuestas {#4-improve-the-answers}

Primero abre **Segmentos** y busca ahí la respuesta. Lo que conviene cambiar depende de lo que encuentres:

| Qué ves                                                  | Qué hacer                                                                     |
| -------------------------------------------------------- | ----------------------------------------------------------------------------- |
| La respuesta está en los segmentos, pero el modelo falla | Usa un modelo más grande, pregunta algo más concreto o baja **Top K**         |
| La respuesta no está en los segmentos                    | Sube **Top K**, usa las palabras del documento o prueba otro tipo de búsqueda |
| Los segmentos cortan las ideas por la mitad              | Elige un tamaño mayor en **Segmentación**                                     |

Los ajustes están a la derecha. Cuando cambies algo, selecciona **Guardar**:

| Ajuste                          | Qué hace                                                                                 |
| ------------------------------- | ---------------------------------------------------------------------------------------- |
| **Segmentación**                | El tamaño de los trozos en que se dividen los documentos                                 |
| **Transformación de consultas** | Usa un modelo de lenguaje para reescribir tu pregunta antes de buscar. Viene desactivada |
| **Recuperación**                | Cómo se buscan los segmentos. **Top K** es cuántos se entregan al modelo                 |
| **Modelo**                      | El modelo de lenguaje que responde                                                       |
| **Prompt**                      | Las instrucciones que recibe el modelo, como citar sus fuentes                           |

En **Recuperación** hay tres tipos de búsqueda:

- **Palabras clave** busca las mismas palabras de tu pregunta. Es rápida y no hay que descargar nada.
- **Semántico** busca textos con un significado parecido, aunque usen otras palabras. Necesita un modelo
  adicional.
- **Híbrido** combina las dos.

El botón **?** de cada sección explica cómo funciona. El **presupuesto de contexto**, abajo, muestra cuánto
de lo que el modelo puede leer ya está ocupado.

## Qué hacer después {#what-to-do-next}

- Revisa todas las opciones en [Recuperadores](/components/retrievers),
  [Modelos de segmentación](/components/chunkingmodels) y
  [Transformaciones de consultas](/components/querytransformations).
- [Comparte la sesión](/learn/tutorials/generative#4-share-the-conversation). El archivo incluye sus
  documentos, así que no la envíes si son privados.
