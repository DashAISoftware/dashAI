---
title: Evaluar y comparar modelos
sidebar_label: Evaluar y comparar
description: Lee los resultados de tus modelos en dashAI, mira en qué se equivocan y revisa si la diferencia entre dos modelos podría ser suerte.
---

# Evaluar y comparar modelos

Esta guía sigue con los tres modelos de [Entrenar modelos](/learn/tutorials/Models/train), que
intentan predecir qué clientes se van a ir. Ahora vas a averiguar cuál es más útil, y cuánto
puedes confiar en esa respuesta.

Tus números pueden ser un poco distintos, porque el optimizador no siempre prueba los mismos
valores.

## 1. Compara los resultados {#1-compare-the-results}

En la sesión, mira la tabla **Comparación de modelos** y selecciona **Validación**.

![Tabla de comparación con los resultados de validación de los tres modelos, y sus gráficos debajo](/img/app/models/es/compare-table.webp)

Estas son las columnas más útiles para el ejemplo:

| Modelo              | Exactitud | Exactitud balanceada | Exhaustividad |
| ------------------- | --------- | -------------------- | ------------- |
| Clasificador Dummy  | 85%       | 50%                  | 0%            |
| Regresión Logística | 86%       | 57%                  | 16%           |
| Bosque Aleatorio    | 71%       | 66%                  | 59%           |

- La **exactitud** es la proporción de respuestas correctas. El Clasificador Dummy llega al 85%
  diciendo siempre que nadie se va, así que aquí este número dice poco.
- La **exhaustividad** (_recall_) es cuántos de los clientes que se fueron se encontraron.
  Regresión Logística encuentra 16 de cada 100, y Bosque Aleatorio 59.
- La **exactitud balanceada** da la misma importancia a los dos grupos de clientes.

Si el objetivo es llamar a los clientes que podrían irse, Bosque Aleatorio es más útil, aunque
tenga menos exactitud.

### Cómo leer la tabla {#how-to-read-the-table}

- La **estrella** marca el mejor valor de cada columna.
- La **flecha** junto a una métrica dice si es mejor un valor alto (↑) o uno bajo (↓).
- El número pequeño con **±** dice cuánto cambió el resultado de un pliegue a otro. Mientras más
  chico, más estable es el modelo.
- Las filas con fondo verde usaron optimización.

**Entrenamiento**, **Validación** y **Prueba** cambian las filas con que se calculan los
resultados:

| Filas             | Úsalas para                                                                         |
| ----------------- | ----------------------------------------------------------------------------------- |
| **Entrenamiento** | Ver si el modelo aprendió. No sirven para elegir un modelo                          |
| **Validación**    | Comparar modelos y elegir uno                                                       |
| **Prueba**        | Revisar al final el modelo elegido, con filas que no influyeron en ninguna decisión |

Si a un modelo le va mucho mejor en **Entrenamiento** que en **Validación**, memorizó los
ejemplos en vez de aprender de ellos. Esto se llama **sobreajuste** (_overfitting_).

## 2. Mira los errores {#2-look-at-the-mistakes}

Un **reporte** muestra en detalle dónde acierta y dónde se equivoca un modelo.

1. Selecciona el nombre de **Bosque Aleatorio 1** para abrirlo.
2. Abre la pestaña **Reportes**.
3. A la derecha, selecciona **Matriz de Confusión** y luego **Crear**.
4. En el reporte, selecciona **Prueba**.

![Matriz de confusión de Bosque Aleatorio con las filas de prueba](/img/app/models/es/compare-matrix.webp)

Cada fila de la matriz es lo que pasó de verdad, y cada columna lo que dijo el modelo. De los 120
clientes del conjunto de prueba:

- 17 se fueron. El modelo encontró a 9 y no detectó a 8.
- 103 se quedaron. El modelo acertó con 82, y dio una falsa alarma con 21.

Con esto puedes decidir si el modelo te sirve. Si llamar a un cliente es barato, quizá valga la
pena hacer 21 llamadas de más.

Cada tarea tiene sus propios reportes. La lista completa está en [Reportes](/components/reports).

## 3. Revisa si la diferencia podría ser suerte {#3-check-if-the-difference-could-be-luck}

Bosque Aleatorio tuvo mejor exactitud balanceada, pero con otras filas el resultado podría haber
sido distinto. Una **prueba estadística** mide qué tan probable es eso.

1. Vuelve a la sesión y, a la derecha, abre **Pruebas estadísticas**.
2. Selecciona **Prueba t pareada corregida**.
3. En **Métrica**, elige **Exactitud Balanceada**.
4. Selecciona **Regresión Logística 1** y **Bosque Aleatorio 1**, y luego **Ejecutar**.

![Resultado de la prueba entre Regresión Logística y Bosque Aleatorio, que no es significativo](/img/app/models/es/compare-test.webp)

El **valor p** es la probabilidad de ver una diferencia al menos así de grande si los dos modelos
fueran igual de buenos. El límite habitual es 0,05: por debajo, la diferencia se llama
**significativa**.

Aquí es cerca de 0,1, así que el resultado es **No significativo**. Eso no demuestra que los
modelos sean iguales. Significa que cinco pliegues no bastan para asegurar que uno es mejor. Para
tener una respuesta más clara, puedes crear otra sesión con más pliegues o con más datos.

:::warning Decide antes de mirar
Elige la métrica y la prueba antes de ver los resultados. Si pruebas muchas hasta que una sea
significativa, lo más probable es que la encuentres por azar.
:::

### Qué prueba usar {#which-test-to-use}

| Para comparar                                  | Usa                                        |
| ---------------------------------------------- | ------------------------------------------ |
| Dos modelos                                    | **Prueba t pareada corregida**             |
| Dos modelos, si los valores son muy disparejos | **Prueba de Rangos con signo de Wilcoxon** |
| Tres o más modelos                             | **Prueba de Friedman**                     |

La primera está hecha para la validación cruzada, donde los pliegues comparten filas de
entrenamiento. Las **pruebas de supuestos** ayudan a revisar si los valores sirven para cada
prueba. El detalle está en [Pruebas estadísticas](/components/statisticaltests).

Las pruebas necesitan los resultados de varios pliegues, así que funcionan en sesiones con
**Validación Cruzada**.

## 4. Mira qué hizo el optimizador {#4-see-what-the-optimizer-did}

En la página de un modelo que usó optimización, abre la pestaña **Hiperparámetros**.

![Historial de optimización de Bosque Aleatorio, con un punto por cada prueba](/img/app/models/es/compare-optimization.webp)

Cada punto es una prueba, y la línea roja es el mejor resultado hasta ese momento. Si la línea
seguía subiendo al final, más pruebas podrían ayudar. Si lleva un rato plana, probablemente no. El
valor elegido aparece a la derecha, en **Configuración del modelo**.

La pestaña **Gráficos de pliegues** muestra los resultados de cada pliegue, por si quieres ver si
uno fue muy distinto del resto.

## Qué hacer después {#what-to-do-next}

- [Usa el modelo para predecir](/learn/tutorials/Models/predictions) con clientes nuevos.
- [Averigua por qué responde lo que responde](/learn/tutorials/Models/explainability).
- Mira qué significa cada métrica en [Métricas](/components/metrics).
