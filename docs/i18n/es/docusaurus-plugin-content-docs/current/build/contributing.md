---
title: Contribuir
sidebar_label: Contribuir
sidebar_position: 5
---

# Contribuir a dashAI

Hay varias formas de contribuir a dashAI, independientemente de tu experiencia o
nivel de conocimiento.

## Subir un Plugin

La forma más sencilla de extender dashAI es construir y publicar un plugin: un
paquete autocontenido que agrega nuevos modelos, tareas, métricas, exploradores u
otros componentes a la plataforma sin modificar el código central.

Consulta la guía de [Desarrollo de Plugins](/build/plugin-development/overview) para comenzar.

## Hacer un Fork y Enviar un Pull Request

Para contribuir código directamente al proyecto central:

1. Haz un fork del [repositorio dashAI en GitHub](https://github.com/DashAISoftware/DashAI).
2. Crea una rama para tu cambio.
3. Sigue las guías de [Configuración de Desarrollo](/build/dev-setup) y [Testing](/build/testing) para
   ejecutar el proyecto localmente y verificar tus cambios.
4. Antes de abrir el pull request, verifica que `uv run pytest tests/` y
   `uv run ruff check` pasen, y agrega una nota sobre tu cambio en `CHANGELOG.rst`.
5. Abre un pull request contra la rama `develop` con una descripción clara de qué
   cambiaste y por qué.

Por favor, verifica si existe un issue relacionado o abre uno antes de comenzar
trabajo significativo, para evitar esfuerzo duplicado.

## Reportar un Problema

¿Encontraste un bug o tienes una solicitud de funcionalidad? Abre un issue en el
[rastreador de issues de GitHub](https://github.com/DashAISoftware/DashAI/issues). Incluye la mayor
cantidad de detalle posible: pasos para reproducir, comportamiento esperado vs. real, y tu
entorno.

## Contáctanos

Para preguntas, propuestas o cualquier otra consulta, puedes contactar al equipo a través
del formulario de contacto en [dash-ai.com](https://www.dash-ai.com/).
