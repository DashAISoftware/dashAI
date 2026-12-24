---
title: ¿Qué es dashAI?
sidebar_label: ¿Qué es dashAI?
description: Una aplicación de código abierto para explorar datos, entrenar y comparar modelos de machine learning y usar IA generativa sin escribir código.
---

# ¿Qué es dashAI?

Es una aplicación que reúne lo que necesitas para trabajar con machine learning (ML) sin
escribir código: exploras tus datos, entrenas modelos, los comparas y usas IA generativa,
todo desde una interfaz gráfica. Es gratis, de código abierto y funciona en tu propio
computador.

![Pantalla de inicio de dashAI, con los módulos Datos, Modelos, Generativo y Plugins](/img/app/overview/es/home.webp)

DashAI no decide por ti. Tú eliges los datos, los modelos y cómo evaluarlos, y siempre
puedes ver qué se hizo para llegar a cada resultado.

## Qué puedes hacer {#what-you-can-do}

| Módulo         | Para qué sirve                                                                                                                          |
| -------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| **Datos**      | Subir tablas, imágenes y documentos. Explorarlos con gráficos, y limpiarlos y transformarlos sin cambiar el original.                   |
| **Modelos**    | Entrenar modelos y comparar sus resultados. Después, usarlos para predecir con datos nuevos y descubrir en qué se basa cada predicción. |
| **Generativo** | Conversar con modelos de lenguaje, generar imágenes y hacerles preguntas a tus propios documentos.                                      |
| **Plugins**    | Agregar modelos y herramientas hechos por otras personas, o los tuyos.                                                                  |

El módulo Modelos puede resolver estos tipos de problemas:

| Tarea                         | Ejemplo                                                                    |
| ----------------------------- | -------------------------------------------------------------------------- |
| **Clasificación Tabular**     | Predecir si un estudiante aprueba un curso, a partir de una tabla de datos |
| **Clasificación de Texto**    | Saber si una reseña es positiva o negativa                                 |
| **Clasificación de Imágenes** | Reconocer qué dígito aparece en una imagen                                 |
| **Regresión**                 | Estimar el precio de una casa                                              |
| **Traducción**                | Traducir frases de un idioma a otro                                        |
| **Agrupamiento**              | Encontrar grupos de clientes parecidos, sin definirlos antes               |
| **Pronóstico**                | Estimar las ventas del próximo mes a partir de las anteriores              |

El módulo Generativo usa modelos que ya vienen entrenados, para estas tareas:

| Tarea                                     | Ejemplo                                                                          |
| ----------------------------------------- | -------------------------------------------------------------------------------- |
| **Texto a Texto**                         | Conversar con un modelo de lenguaje, o pedirle que resuma un texto               |
| **Texto a Imagen**                        | Crear una ilustración a partir de una descripción                                |
| **Generación de Imágenes con ControlNet** | Crear una imagen que mantiene la estructura de otra, como la pose de una persona |

También tiene **Generación Aumentada por Recuperación (RAG)**: le das tus documentos y le haces
preguntas sobre ellos. Por ejemplo, puedes subir el reglamento de tu universidad y preguntar cuántas
inasistencias se permiten. El modelo busca la respuesta en los documentos, en vez de basarse solo en
lo que aprendió.

## Cómo se trabaja

Un proyecto de machine learning rara vez se resuelve al primer intento. Lo habitual es
trabajar en un ciclo:

1. **Cargar** un dataset.
2. **Explorarlo**, para entender qué contiene y encontrar problemas.
3. **Prepararlo**: completar valores faltantes, convertir texto a números, etc.
4. **Entrenar** uno o más modelos.
5. **Evaluar** los resultados y comparar los modelos.
6. **Volver** a cualquiera de los pasos anteriores con lo que aprendiste.

Puedes hacer un primer recorrido con un dataset de ejemplo en
[Primeros pasos](/discover/first-steps).

## Para quién es

- **Docentes** que quieren incluir ML en sus cursos sin exigir programación. La clase puede
  enfocarse en comparar modelos y justificar decisiones. DashAI ya se está usando en cursos
  universitarios en Chile.
- **Estudiantes** que necesitan analizar datos y explicar cómo llegaron a sus resultados.
- **Investigadores** de áreas como salud, gestión o ciencias sociales, que usan el ML como
  herramienta y necesitan resultados que otros puedan revisar y repetir.
- **Quienes aprenden ML por su cuenta** y prefieren entenderlo experimentando.

## Lo que no es

- **No elige el mejor modelo por ti.** Puede buscar buenos ajustes para un modelo, pero las
  decisiones son tuyas.
- **No es un entorno de programación.** Los cuadernos de dashAI sirven para explorar y
  transformar datos, no para escribir código.
- **No es una plataforma para poner modelos en producción.** Puedes
  [exportar un modelo entrenado](/learn/tutorials/Models/export) y usarlo desde Python.

Si estás decidiendo entre varias herramientas, revisa la
[comparación con KNIME, Orange y WEKA](/deep-dive/comparison).

## Un proyecto de código abierto

El código está en [GitHub](https://github.com/DashAISoftware/DashAI) bajo la licencia MIT, y
las contribuciones son bienvenidas. Revisa [cómo contribuir](/build/contributing).

Financiado por ANID a través de Fondef IDEA ID25I10330, Fondef VIU23P 0110 y los fondos que
apoyan a los centros CENIA (FB210017) e IMFD (ICN17_002). Desarrollado por estudiantes del
DCC UChile y la UTFSM.
