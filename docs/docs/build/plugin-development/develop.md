---
title: Developing a Plugin
sidebar_label: Developing a Plugin
---

# Developing a Plugin

## Prerequisites

Before developing a plugin, ensure you understand:

1. **[What is a Plugin?](/build/plugin-development/overview)**: high level overview of plugin concepts and capabilities
2. **[Plugin Structure](/build/plugin-development/structure)**: how plugins are organized and what dashAI requires

---

## Setup Your Development Environment

To create a plugin, you need access to dashAI's Python classes. There are two approaches:

### Option 1: dashAI as an Installed Library

Install dashAI as a package in your Python virtual environment:

```bash
pip install dashai
```

**Note:** This approach is simpler but limits your ability to test the plugin interactively within dashAI.

### Option 2: Clone the Repository (Recommended)

Clone the dashAI repository for full development and testing capabilities:

```bash
git clone https://github.com/DashAISoftware/DashAI.git
cd DashAI
```

Follow the [Development environment](/build/dev-setup) guide to install it with `uv sync`. This approach lets you run dashAI and test your plugin while you develop it.

---

## Step 1: Identify What You Want to Build

Plugins can extend dashAI with:

- **Machine Learning Models** (`TabularClassificationModel`, `RegressionModel`, `TextToTextGenerationTaskModel`, etc.)
- **Data Loaders** (support for additional dataset formats)
- **Data Converters** (preprocessing, feature engineering, transformations)
- **Explorers** (data visualization and analysis tools)
- **Explainers** (model interpretability tools)
- **Custom Tasks** (entirely new ML problem types)
- **Custom Metrics** (evaluation metrics)

To ensure compatibility, your plugin classes **must extend the appropriate dashAI base class**:

Its parameters are declared in Python with a `BaseSchema` class, assigned to `SCHEMA`. A model also implements `train`, `predict`, `save`, and `load`:

```python
from DashAI.back.core.schema_fields import BaseSchema, int_field, schema_field
from DashAI.back.models.tabular_classification_model import TabularClassificationModel


class MyCustomModelSchema(BaseSchema):
    """Parameters of the model. dashAI builds the configuration form from them."""

    max_depth: schema_field(
        int_field(ge=1),
        3,
        description="Maximum depth of the tree.",
    )


class MyCustomModel(TabularClassificationModel):
    SCHEMA = MyCustomModelSchema

    def train(self, x_train, y_train, x_validation=None, y_validation=None):
        # Your training logic
        return self

    def predict(self, x_pred):
        # Return the class probabilities: one row per input row, one column per class
        ...

    def save(self, filename):
        # Store the trained model
        ...

    def load(self, filename):
        # Restore and return a saved model
        ...
```

---

## Step 2: Implement Your Plugin

1. Create a folder for your plugin package, outside the dashAI repository
2. Write your Python classes extending appropriate dashAI base classes, with a `BaseSchema` for their parameters
3. Add the `pyproject.toml` with proper entry points (see [Plugin Structure](/build/plugin-development/structure))
4. Write a README describing your plugin

---

## Recommendations

### Review Existing Plugins

Study working examples to understand best practices:

- **[Real world example](/build/plugin-development/overview):** `dashai-phi-model-package` adds Microsoft Phi models
- **Community plugins:** [pypi.org/search/?q=dashai](https://pypi.org/search/?q=dashai)

### Test Your Plugin During Development

dashAI loads plugins from its plugins folder, `~/.DashAI/plugins/py3.X`, where `3.X` is the Python version that runs dashAI (for example `py3.12`). To try your plugin before publishing it, install it there from your plugin folder:

```bash
uv pip install --target ~/.DashAI/plugins/py3.12 --no-deps ./dashai-my-plugin
```

`--no-deps` keeps dashAI's own libraries out of that folder; if your plugin needs a library that dashAI does not have, install it the same way. Then restart dashAI, which registers the installed plugins on startup. Check that your components appear and work, and install again after each change.

:::warning
Do not install the plugin into dashAI's own `.venv`. Every `uv run` syncs `.venv` with `uv.lock` and removes the packages that are not in it.
:::

### Declare Every Dependency

Every library your plugin imports must be listed in the `dependencies` of its `pyproject.toml`. When a plugin is installed, dashAI installs only the dependencies it does not already have, and its own versions always take precedence over those of a plugin.

### Use Prints While Developing

Including prints in the flow of your component can be very useful to verify that it works properly in dashAI.
