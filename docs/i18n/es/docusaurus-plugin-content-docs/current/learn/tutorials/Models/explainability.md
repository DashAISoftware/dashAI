---
title: Explicar un modelo
sidebar_label: Explicar un modelo
description: Averigua en qué columnas se fija un modelo de dashAI y por qué dio una respuesta en particular.
---

# Explicar un modelo

Un modelo da respuestas, pero no razones. Los **explicadores** te ayudan a encontrarlas. Sirven para
detectar errores, para aprender de tus datos y para justificar una decisión ante otras personas.

Hay dos tipos:

| Explicador | Pregunta que responde                                     |
| ---------- | --------------------------------------------------------- |
| **Global** | ¿En qué se fija el modelo en general?                     |
| **Local**  | ¿Por qué dio esta respuesta para este caso en particular? |

El ejemplo usa el Bosque Aleatorio de [Entrenar modelos](/learn/tutorials/Models/train).

## Mira qué le importa al modelo {#see-what-matters-to-the-model}

1. En **Modelos**, abre tu sesión y selecciona el modelo.
2. Abre la pestaña **Explicabilidad**.
3. A la derecha, selecciona **Importancia por Permutación**.
4. En **Métrica de evaluación**, elige **balanced_accuracy** (exactitud balanceada) y selecciona
   **Guardar**.

![Importancia de cada columna, con llamadas_soporte en primer lugar](/img/app/models/es/explain-global.webp)

Este explicador desordena los valores de una columna y revisa cuánto empeora el modelo. Si empeora
mucho, la columna era importante.

En el ejemplo, `llamadas_soporte` es la que más importa: el modelo se fija en cuántas veces llamó
cada cliente. El texto bajo el gráfico resume el resultado.

La línea delgada de cada barra muestra cuánto cambió el resultado entre repeticiones. Si toca el
cero, puede que esa columna no importe.

:::tip Una columna que importa demasiado
Si una sola columna tiene casi toda la importancia, revisa que no esté revelando la respuesta. Por
ejemplo, una fecha de cancelación solo existe para los clientes que ya se fueron.
:::

## Entiende una respuesta {#understand-one-answer}

Ahora vas a averiguar por qué el modelo cree que un cliente se va a ir.

1. A la derecha, en **Explicadores locales**, selecciona **Kernel SHAP**.
2. Abre **Ingresar manualmente** y escribe los valores del cliente. En el ejemplo, 4 meses, plan
   Básico y 4 llamadas a soporte.
3. Selecciona **Siguiente**, deja las opciones como están y selecciona **Guardar**.

![Explicación de un cliente, con una barra por cada columna](/img/app/models/es/explain-local.webp)

El gráfico parte de la respuesta promedio del modelo y le suma el efecto de cada columna:

- Las barras **rojas** empujan hacia **Sí**, es decir, que el cliente se va.
- Las barras **azules** empujan hacia **No**.
- Mientras más larga la barra, mayor es su efecto.

Para este cliente el modelo responde **Sí** con una probabilidad de 0,74. Las razones principales son
las 4 llamadas a soporte y los pocos meses que lleva como cliente.

Para explicar varias filas a la vez, usa **Desde un dataset** en el paso 2. Puede demorar si son
muchas.

:::warning Una explicación no es una causa
Los explicadores dicen en qué se fija el modelo, no qué pasa en el mundo real. Que importen las
llamadas a soporte no significa que contestar menos llamadas vaya a retener a los clientes.
:::

## Qué explicador usar {#which-explainer-to-use}

| Para saber                                              | Usa                                      | Funciona con          |
| ------------------------------------------------------- | ---------------------------------------- | --------------------- |
| Qué columnas importan más                               | **Importancia por Permutación**          | Tablas                |
| Cómo cambia la respuesta cuando una columna sube o baja | **Dependencia Parcial**                  | Tablas                |
| Cuánto aportó cada columna a una respuesta              | **Kernel SHAP**                          | Tablas                |
| Por qué eligió una categoría y no otra                  | **SHAP contrastivo**                     | Tablas, clasificación |
| Qué caso parecido tuvo otra respuesta                   | **Contrafactual más cercano**            | Tablas, clasificación |
| Qué tendría que cambiar para obtener otra respuesta     | **Contrafactuales DiCE**                 | Tablas, clasificación |
| Qué palabras importaron                                 | **LIME (texto)**, **Ablación de tokens** | Textos                |
| Qué partes de la imagen importaron                      | **Saliencia por oclusión**, **Grad-CAM** | Imágenes              |

El panel solo muestra los que funcionan con tu modelo. Las opciones de cada uno están en
[Explicadores globales](/components/globalexplainers) y
[Explicadores locales](/components/localexplainers).

## Qué hacer después {#what-to-do-next}

- [Usa el modelo desde Python](/learn/tutorials/Models/export).
- [Comparte la sesión](/learn/tutorials/Models/share-session) con otra persona.
