---
title: Compartir una sesión
sidebar_label: Compartir una sesión
description: Guarda una sesión completa de dashAI en un archivo, con sus datos y modelos, para que otra persona la abra.
---

# Compartir una sesión

Puedes guardar una sesión completa en un archivo `.dashai` y abrirla en otro computador con dashAI. Sirve para
enviarle tu trabajo a un colega, repartir un ejercicio en un curso o cambiarte de computador.

## Exportar la sesión {#export-the-session}

1. En **Modelos**, busca la sesión en el panel de la izquierda.
2. Abre su menú **⋯** y selecciona **Exportar**.
3. Elige los modelos que quieres incluir.
4. Deja activado **Incluir modelos entrenados**, o desactívalo para enviar solo la configuración. El
   archivo pesará menos, pero la otra persona tendrá que entrenar los modelos.
5. Selecciona **Exportar**.

![Ventana para exportar una sesión, con sus tres modelos seleccionados](/img/app/models/es/share-export.webp)

| El archivo incluye                                | No incluye       |
| ------------------------------------------------- | ---------------- |
| El dataset y cómo se dividieron sus filas         | Las predicciones |
| Las columnas, el preprocesamiento y la evaluación | Los explicadores |
| Los modelos que elegiste, con sus resultados      | Los reportes     |

:::warning Datos privados
El archivo siempre incluye el dataset. No compartas una sesión con datos privados.
:::

## Importar una sesión {#import-a-session}

1. En **Modelos**, junto al título **Sesiones** de la izquierda, selecciona **Importar sesión**.
2. Lee el aviso y selecciona **Confío, elegir archivo**.
3. Elige el archivo `.dashai`.

DashAI crea una sesión nueva, con su propia copia del dataset, y la abre. Puedes predecir, entrenar y
agregar modelos como en cualquier otra. Nada de lo que ya tenías cambia: si un nombre se repite, el
nuevo recibe un número.

Al usar los modelos de una sesión se ejecuta código, así que importa solo archivos de personas en las
que confíes.

## Si algo no funciona {#if-something-goes-wrong}

| Problema                                     | Qué hacer                                                                      |
| -------------------------------------------- | ------------------------------------------------------------------------------ |
| El archivo viene de una versión más nueva    | Actualiza dashAI                                                               |
| Usa un plugin que no tienes                  | Instala el plugin que indica el mensaje e importa de nuevo                     |
| Un modelo falla después de importar          | Selecciona **Reentrenar**. Puede pasar si tus librerías tienen otras versiones |
| DashAI avisa que hay que descargar un modelo | Selecciona **Descargar**. Lo necesitas para volver a entrenar ese modelo       |
