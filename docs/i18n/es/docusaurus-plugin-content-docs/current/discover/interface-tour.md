---
title: Recorrido por la interfaz
sidebar_label: Recorrido por la interfaz
description: Las partes de la ventana de dashAI y para qué sirve cada una.
---

# Recorrido por la interfaz

Al abrir dashAI ves **Inicio**, con una tarjeta para entrar a cada módulo. La barra de la izquierda
está siempre, así que puedes cambiar de módulo cuando quieras.

![La pantalla de inicio de dashAI, con la barra a la izquierda y una tarjeta por módulo](/img/app/overview/es/home.webp)

## La barra izquierda {#the-bar-on-the-left}

La parte de arriba lleva a **Inicio** y a los módulos: **Datos**, **Modelos**, **Generativo** y
**Plugins**. Los íconos de abajo están disponibles en cualquier pantalla:

| Ícono                              | Nombre                  | Para qué sirve                                                                               |
| ---------------------------------- | ----------------------- | -------------------------------------------------------------------------------------------- |
| <AppIcon name="jobQueue" />        | **Cola de trabajos**    | Ver qué se está ejecutando, como un entrenamiento, y qué falló.                              |
| <AppIcon name="hardwareMonitor" /> | **Monitor de hardware** | Ver cuánto procesador y memoria se está usando, y qué modelos están cargados.                |
| <AppIcon name="updates" />         | **Actualizaciones**     | Ver tu versión y si hay una nueva.                                                           |
| <AppIcon name="credentials" />     | **Credenciales**        | Conectar tus cuentas, como la de Hugging Face, que algunos modelos piden para descargarlos.  |
| <AppIcon name="tour" />            | **Iniciar tutorial**    | Abrir un recorrido guiado de la pantalla en que estás. Aparece desactivado donde no hay uno. |
| <AppIcon name="language" />        | **Idioma**              | Elegir español, inglés, portugués, alemán o chino.                                           |
| <AppIcon name="theme" />           | **Tema**                | Cambiar entre modo claro y oscuro.                                                           |

## Los tres paneles {#the-three-panels}

Datos, Modelos y Generativo están organizados igual: tu trabajo a la izquierda, el contenido al centro
y las herramientas a la derecha. Lo puedes ver en las imágenes que siguen.

- Para tener más espacio, oculta un panel lateral con la flecha azul de su borde.
- Para agregar una herramienta o un modelo, haz clic o arrástralo al centro.
- Una herramienta en gris y con rayas no se puede usar con los datos que tienes abiertos.

## Datos {#data}

A la izquierda están tus datasets, documentos y cuadernos. Al centro eliges qué hacer: subir datos o
crear un cuaderno.

![La pantalla inicial del módulo Datos](/img/app/interface-tour/es/data-menu.webp)

### Datasets {#datasets}

Al abrir un dataset, el centro muestra sus filas y un resumen de su calidad. A la derecha hay
observaciones sobre sus columnas, como valores poco comunes.

![El dataset students abierto en el módulo Datos](/img/app/interface-tour/es/dataset.webp)

### Cuadernos {#notebooks}

Al abrir un cuaderno, a la derecha aparecen los exploradores y convertidores. Cada uno que usas se
agrega al centro como un paso, con su resultado.

![Un cuaderno con dos pasos: una transformación y un diagrama de caja](/img/app/interface-tour/es/notebook.webp)

## Modelos {#models}

A la izquierda están tus datasets y sesiones. Para crear una sesión, elige al centro la tarea que
quieres resolver. A la derecha hay una guía corta con los pasos.

![La pantalla inicial del módulo Modelos, con las siete tareas](/img/app/interface-tour/es/models-menu.webp)

### Sesiones {#sessions}

Al abrir una sesión, el centro muestra sus ejecuciones y compara sus resultados, y a la derecha están
los modelos que puedes agregar.

![Una sesión con dos ejecuciones, la comparación entre ellas y los modelos disponibles](/img/app/interface-tour/es/session.webp)

### Dentro de una ejecución {#inside-a-run}

Selecciona una ejecución para ver su detalle. Está organizado en pestañas, y a la derecha aparecen
los ajustes con que se entrenó.

![Una ejecución con sus pestañas, que muestra el resultado de la búsqueda de hiperparámetros](/img/app/interface-tour/es/run.webp)

| Pestaña                  | Qué muestra                                                                       |
| ------------------------ | --------------------------------------------------------------------------------- |
| **Métricas en vivo**     | Las métricas en entrenamiento, validación y prueba                                |
| **Hiperparámetros**      | El resultado de la búsqueda de hiperparámetros. Está desactivada si no usaste una |
| **Gráficos de pliegues** | Los resultados de cada pliegue. Solo aparece en sesiones con validación cruzada   |
| **Explicabilidad**       | Los explicadores que creaste                                                      |
| **Predicciones**         | Las predicciones que hiciste con el modelo                                        |
| **Reportes**             | Gráficos y tablas con más detalle, como la matriz de confusión                    |

## Generativo {#generative}

Para empezar, elige si quieres usar un modelo directamente o hacerles preguntas a tus documentos
(RAG).

![Las dos opciones del módulo Generativo: Inferencia de modelo y RAG](/img/app/interface-tour/es/generative.webp)

Al crear una sesión, el centro pasa a ser la conversación, y a la derecha aparecen los ajustes del
modelo. Tus sesiones anteriores quedan a la izquierda.

![Una conversación con un modelo de lenguaje, con sus ajustes a la derecha](/img/app/interface-tour/es/chat.webp)

Si no conoces alguna de estas palabras, búscala en [Conceptos clave](/discover/concepts).
