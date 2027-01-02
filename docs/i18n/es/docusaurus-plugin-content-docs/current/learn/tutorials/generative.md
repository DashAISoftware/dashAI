---
title: Conversar con un modelo
sidebar_label: Conversar con un modelo
description: Descarga un modelo de lenguaje en dashAI, conversa con él en tu propio computador y cambia cómo responde.
---

# Conversar con un modelo

Un **modelo de lenguaje** escribe texto a partir de lo que le pides: puede redactar un mensaje,
resumir o explicar. En dashAI funciona en tu propio computador, así que tu conversación no se envía a
internet.

:::note Si instalaste dashAI con pip
La mayoría de estos modelos necesita un paquete adicional. Revisa
[Modelos de lenguaje en formato GGUF](/discover/installation#language-models-in-gguf-format). Los
instaladores de escritorio ya lo incluyen.
:::

## 1. Elige un modelo {#1-choose-a-model}

1. En **Generativo**, selecciona **Inferencia de modelo**.
2. Busca un modelo en **Texto a Texto**. El ejemplo usa **Qwen2.5 1.5B Instruct**.
3. Si no está en tu computador, selecciona el botón con su tamaño para descargarlo. Esto se hace una
   sola vez.
4. Selecciona el modelo y luego **Siguiente**.

![Lista de modelos generativos, con Qwen2.5 1.5B Instruct seleccionado](/img/app/generative/es/chat-models.webp)

Un modelo más grande suele responder mejor, pero es más lento y necesita más memoria. Como referencia,
necesitas al menos tanta memoria libre como el tamaño del modelo. Empieza con uno pequeño, y prueba uno
más grande si sus respuestas no te bastan.

## 2. Crea la sesión y escribe {#2-create-the-session-and-write}

1. Escribe un nombre para la sesión, como `Mensajes para clientes`, y selecciona **Crear una sesión**.
2. Escribe tu mensaje y presiona Enter. Por ejemplo: _Escribe un mensaje amable de dos frases para un
   cliente que llamó 4 veces a soporte. Ofrécele ayuda._

![Conversación con el modelo, con sus ajustes a la derecha](/img/app/generative/es/chat-answer.webp)

:::warning Revisa lo que escribe
Un modelo de lenguaje puede inventar cosas y sonar muy seguro. Revisa los nombres, fechas y cifras
antes de usarlos.
:::

## 3. Cambia cómo responde {#3-change-how-it-answers}

El panel de la derecha tiene los ajustes del modelo. Cambia un valor y selecciona **Actualizar**: se
usa desde el mensaje siguiente. Estos son los que más vas a usar:

| Ajuste                  | Qué hace                                                                                                   |
| ----------------------- | ---------------------------------------------------------------------------------------------------------- |
| **Temperatura**         | Qué tan variadas son las respuestas. Cerca de 0 son más predecibles; cerca de 1, más creativas             |
| **Tokens máximos**      | El largo máximo de la respuesta. Un **token** es un trozo de palabra: 100 tokens son unas 75 palabras      |
| **Ventana de contexto** | Cuánto de la conversación puede tener en cuenta el modelo                                                  |
| **Semilla**             | Con un número fijo, la misma pregunta y los mismos ajustes dan la misma respuesta. Con -1, cambia cada vez |
| **Dispositivo**         | Dónde funciona el modelo. Una tarjeta gráfica (GPU) suele ser más rápida que el procesador (CPU)           |

Para ver qué has cambiado, selecciona **Historial de cambios** arriba.

![Historial de cambios, donde la temperatura pasó de 0.7 a 0.2](/img/app/generative/es/chat-history.webp)

También puedes cambiar de modelo sin perder la conversación, en el selector de arriba. Sirve para
comparar cómo responden dos modelos.

:::note Modelos que razonan
Algunos modelos, como Qwen3, pueden pensar antes de responder. Ese texto aparece plegado en
**Razonamiento**, y puedes abrirlo para leerlo.
:::

## 4. Comparte la conversación {#4-share-the-conversation}

Selecciona **Exportar sesión** arriba para guardar la sesión en un archivo. Tú eliges si incluir la
conversación. Para abrirla en otro computador con dashAI, usa **Importar sesión**, junto al título **Sesiones**. El
modelo no va incluido: hay que descargarlo en ese computador.

## Si algo no funciona {#if-something-goes-wrong}

| Problema                                  | Qué hacer                                                          |
| ----------------------------------------- | ------------------------------------------------------------------ |
| Dice que falta `llama-cpp-python`         | [Instálalo](/discover/installation#language-models-in-gguf-format) |
| El modelo no carga o se queda sin memoria | Elige un modelo más pequeño o reduce la **Ventana de contexto**    |
| La respuesta queda cortada                | Aumenta **Tokens máximos**                                         |
| Demora demasiado                          | Elige un modelo más pequeño o usa la GPU en **Dispositivo**        |

## Qué hacer después {#what-to-do-next}

- Haz preguntas sobre tus documentos con [RAG](/learn/tutorials/generative-rag).
- [Genera imágenes](/learn/tutorials/generative-images).
- Revisa todos los modelos y sus ajustes en [Modelos generativos](/components/generativemodels).
