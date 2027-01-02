---
title: Desarrollar un Plugin
sidebar_label: Desarrollar un Plugin
---

# Desarrollar un Plugin

## Requisitos Previos

Antes de desarrollar un plugin, asegúrate de entender:

1. **[¿Qué es un Plugin?](/build/plugin-development/overview)**: visión general de los conceptos y capacidades de los plugins
2. **[Estructura de un Plugin](/build/plugin-development/structure)**: cómo se organizan los plugins y qué requiere dashAI

---

## Configura tu Entorno de Desarrollo

Para crear un plugin, necesitas acceso a las clases Python de dashAI. Hay dos enfoques:

### Opción 1: dashAI como Biblioteca Instalada

Instala dashAI como paquete en tu entorno virtual de Python:

```bash
pip install dashai
```

**Nota:** Este enfoque es más sencillo pero limita tu capacidad de probar el plugin interactivamente dentro de dashAI.

### Opción 2: Clonar el Repositorio (Recomendado)

Clona el repositorio de dashAI para obtener capacidades completas de desarrollo y prueba:

```bash
git clone https://github.com/DashAISoftware/DashAI.git
cd DashAI
```

Sigue la guía de [Configuración de Desarrollo](/build/dev-setup) para instalarlo con `uv sync`. Este enfoque te permite ejecutar dashAI y probar tu plugin mientras lo desarrollas.

---

## Paso 1: Identifica Qué Quieres Construir

Los plugins pueden extender dashAI con:

- **Modelos de Machine Learning** (`TabularClassificationModel`, `RegressionModel`, `TextToTextGenerationTaskModel`, etc.)
- **Data Loaders** (soporte para formatos de dataset adicionales)
- **Data Converters** (preprocesamiento, ingeniería de características, transformaciones)
- **Explorers** (herramientas de visualización y análisis de datos)
- **Explainers** (herramientas de interpretabilidad de modelos)
- **Tareas Personalizadas** (nuevos tipos de problemas de ML)
- **Métricas Personalizadas** (métricas de evaluación)

Para garantizar la compatibilidad, las clases de tu plugin **deben extender la clase base apropiada de dashAI**:

Sus parámetros se declaran en Python con una clase `BaseSchema`, asignada a `SCHEMA`. Un modelo además implementa `train`, `predict`, `save` y `load`:

```python
from DashAI.back.core.schema_fields import BaseSchema, int_field, schema_field
from DashAI.back.models.tabular_classification_model import TabularClassificationModel


class MyCustomModelSchema(BaseSchema):
    """Parámetros del modelo. dashAI construye el formulario de configuración a partir de ellos."""

    max_depth: schema_field(
        int_field(ge=1),
        3,
        description="Profundidad máxima del árbol.",
    )


class MyCustomModel(TabularClassificationModel):
    SCHEMA = MyCustomModelSchema

    def train(self, x_train, y_train, x_validation=None, y_validation=None):
        # Tu lógica de entrenamiento
        return self

    def predict(self, x_pred):
        # Devuelve las probabilidades de cada clase: una fila por fila de entrada y una columna por clase
        ...

    def save(self, filename):
        # Guarda el modelo entrenado
        ...

    def load(self, filename):
        # Restaura y devuelve un modelo guardado
        ...
```

---

## Paso 2: Implementa tu Plugin

1. Crea una carpeta para el paquete de tu plugin, fuera del repositorio de dashAI
2. Escribe tus clases Python extendiendo las clases base apropiadas de dashAI, con un `BaseSchema` para sus parámetros
3. Agrega el `pyproject.toml` con los entry points correctos (ver [Estructura de un Plugin](/build/plugin-development/structure))
4. Escribe un README describiendo tu plugin

---

## Recomendaciones

### Revisa Plugins Existentes

Estudia ejemplos funcionales para entender las mejores prácticas:

- **[Ejemplo real](/build/plugin-development/overview):** `dashai-phi-model-package` agrega los modelos Microsoft Phi
- **Plugins de la comunidad:** [pypi.org/search/?q=dashai](https://pypi.org/search/?q=dashai)

### Prueba tu Plugin Durante el Desarrollo

dashAI carga los plugins desde su carpeta de plugins, `~/.DashAI/plugins/py3.X`, donde `3.X` es la versión de Python con la que corre dashAI (por ejemplo `py3.12`). Para probar tu plugin antes de publicarlo, instálalo ahí desde la carpeta de tu plugin:

```bash
uv pip install --target ~/.DashAI/plugins/py3.12 --no-deps ./dashai-my-plugin
```

`--no-deps` evita copiar las librerías de dashAI a esa carpeta; si tu plugin necesita una librería que dashAI no tiene, instálala de la misma forma. Luego reinicia dashAI, que registra los plugins instalados al iniciar. Verifica que tus componentes aparezcan y funcionen, y vuelve a instalar después de cada cambio.

:::warning
No instales el plugin en el `.venv` de dashAI. Cada `uv run` sincroniza `.venv` con `uv.lock` y elimina los paquetes que no están en él.
:::

### Declara Todas las Dependencias

Toda librería que importe tu plugin debe estar en las `dependencies` de su `pyproject.toml`. Al instalar un plugin, dashAI instala solo las dependencias que todavía no tiene, y sus propias versiones siempre tienen prioridad sobre las de un plugin.

### Usa Prints Mientras Desarrollas

Incluir prints en el flujo de tu componente puede ser muy útil para verificar que funcione correctamente en dashAI.
