---
title: Instalar plugins
sidebar_label: Instalar plugins
description: Agrega a dashAI modelos y herramientas hechos por otras personas, actualízalos y quítalos.
---

# Instalar plugins

Un **plugin** agrega algo nuevo a dashAI, como un modelo o una forma de cargar datos. Lo instalas desde la
aplicación, sin escribir código, y aparece junto a lo que dashAI ya tiene.

El ejemplo instala **tabicl**, que agrega dos modelos para tablas.

## 1. Elige un plugin {#1-choose-a-plugin}

1. Abre **Plugins**. Si la lista está vacía, selecciona **Refrescar**.
2. Busca el plugin en la lista o con el buscador.
3. Selecciónalo para ver a la derecha su autor, su licencia y su versión.
4. Selecciona **Abrir plugin** para leer su descripción completa, con sus requisitos.

![Lista de plugins, con los detalles de tabicl a la derecha](/img/app/plugins/es/list.webp)

La lista viene de [PyPI](https://pypi.org/), el sitio público donde se publican los paquetes de Python.
Cualquier persona puede publicar un plugin ahí.

:::warning Instala solo lo que te dé confianza
Un plugin ejecuta código en tu computador. La marca azul significa que está **verificado**: lo publicó el
equipo de dashAI o alguien que el equipo reconoce.
:::

## 2. Instálalo {#2-install-it}

1. Selecciona **Instalar** junto al plugin, y otra vez en la ventana que se abre.
2. Espera a que termine. Puede tardar unos minutos, y puedes cerrar la ventana y seguir trabajando.

![Ventana que confirma la instalación, con los dos modelos agregados](/img/app/plugins/es/installed.webp)

Al final ves qué se agregó. Puedes usarlo de inmediato, sin reiniciar dashAI.

## 3. Usa lo que agregó {#3-use-what-it-added}

Lo que agrega un plugin aparece en el lugar de siempre:

| Si agrega                   | Lo encuentras en                                                               |
| --------------------------- | ------------------------------------------------------------------------------ |
| Un modelo                   | **Modelos**, al agregar un modelo a una sesión con una tarea compatible        |
| Un modelo generativo        | **Generativo**, en la lista de modelos                                         |
| Un convertidor              | **Datos**, en un cuaderno                                                      |
| Una forma de cargar datos   | **Datos**, al subir un archivo                                                 |
| Una métrica o un explicador | **Modelos**, en los resultados o en la pestaña **Explicabilidad** de un modelo |

En el ejemplo, **Clasificador TabICLv2** aparece cuando
[agregas un modelo a la sesión](/learn/tutorials/Models/train). Algunos modelos además hay que descargarlos
la primera vez.

## Actualiza o quita un plugin {#update-or-remove-a-plugin}

Selecciona un plugin instalado en el panel de la izquierda para abrir su página:

- Si hay una versión nueva, selecciona **Actualizar**.
- Para quitarlo, selecciona **Desinstalar**. Lo que agregó desaparece de dashAI, y puedes volver a
  instalarlo cuando quieras.

## Si algo no funciona {#if-something-goes-wrong}

| Problema                              | Qué hacer                                                                          |
| ------------------------------------- | ---------------------------------------------------------------------------------- |
| La lista está vacía o falta un plugin | Revisa tu conexión a internet y selecciona **Refrescar**                           |
| No se pudo instalar                   | Lee el mensaje y los requisitos del plugin: puede necesitar otra versión de dashAI |
| No encuentras lo que agregó           | Revisa que tu sesión tenga una tarea compatible                                    |

## Qué hacer después {#what-to-do-next}

- [Crea tu propio plugin](/build/plugin-development/overview), si sabes Python.
