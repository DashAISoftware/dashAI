---
title: Generar imágenes
sidebar_label: Generar imágenes
description: Crea imágenes a partir de una descripción en dashAI, o usa una imagen tuya como guía.
---

# Generar imágenes

DashAI puede crear imágenes a partir de una descripción, o usar una imagen tuya como guía. Los pasos son
los mismos que para [conversar con un modelo](/learn/tutorials/generative); esta guía explica lo que
cambia.

:::warning Necesitan un computador potente
Los modelos de imágenes ocupan entre 19 y 70 GB en el disco, y se recomienda una tarjeta gráfica NVIDIA.
Sin ella, cada imagen puede demorar muchísimo.
:::

## Crea una imagen desde una descripción {#create-an-image-from-a-description}

1. En **Generativo**, selecciona **Inferencia de modelo** y abre **Texto a Imagen**.
2. Descarga un modelo y selecciónalo. Revisa que su tamaño quepa en tu disco.
3. Selecciona **Siguiente**, escribe un nombre y selecciona **Crear una sesión**.
4. Describe la imagen y presiona Enter.

![Lista de modelos que crean imágenes, con el tamaño de cada uno](/img/app/generative/es/image-models.webp)

Una buena descripción dice qué hay en la imagen, cómo se ve y en qué estilo. Por ejemplo: _Una
biblioteca pequeña con ventanas grandes, luz de mañana, acuarela_. Algunos modelos solo entienden bien el
inglés.

:::note Modelos con llave
Los que tienen el ícono de una llave, como Stable Diffusion 3, piden una cuenta gratuita de Hugging Face.
Acepta las condiciones en la página del modelo, crea una clave de acceso en tu cuenta y pégala en
**Credenciales**, en la barra de la izquierda.
:::

## Usa una imagen como guía {#use-an-image-as-a-guide}

Los modelos de **Generación de Imágenes con ControlNet** conservan algo de una imagen tuya y crean el
resto a partir de tu descripción. Adjunta la imagen con el botón del clip antes de enviar el mensaje.

| Modelo                               | Qué conserva de tu imagen            |
| ------------------------------------ | ------------------------------------ |
| **SDXL ControlNet Canny**            | Los contornos nítidos                |
| **SD 1.5 ControlNet HED**            | Los contornos suaves, como un boceto |
| **SD 1.5 ControlNet de Profundidad** | Qué está cerca y qué está lejos      |
| **SD 1.5 ControlNet OpenPose**       | La postura de las personas           |

Puedes usar una foto normal: dashAI extrae de ella los contornos, la profundidad o la postura.

## Mejora el resultado {#improve-the-result}

| Ajuste                            | Qué hace                                                                              |
| --------------------------------- | ------------------------------------------------------------------------------------- |
| **Número de pasos de inferencia** | Cuántas veces se refina la imagen. Más pasos pueden agregar detalle, pero demoran más |
| **Escala de guía**                | Qué tanto sigue tu descripción. Si es muy alta, la imagen puede verse artificial      |
| **Prompt negativo**               | Lo que no quieres que aparezca, como _texto, borroso_                                 |
| **Ancho** y **Altura**            | El tamaño en píxeles. Deben ser múltiplos de 8, como 512, 768 o 1024                  |
| **Semilla**                       | Con un número fijo puedes repetir una imagen y cambiar una sola cosa                  |

No todos los modelos tienen todos los ajustes. Empieza con los valores que traen y cambia uno a la vez.

:::tip Se queda sin memoria
Reduce primero el **Ancho** y la **Altura**. Si no basta, prueba otro **Modo de memoria GPU**.
:::

## Qué hacer después {#what-to-do-next}

- Revisa todos los modelos y sus ajustes en [Modelos generativos](/components/generativemodels).
