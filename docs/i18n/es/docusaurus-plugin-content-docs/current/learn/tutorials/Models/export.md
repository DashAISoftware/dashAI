---
title: Usar un modelo desde Python
sidebar_label: Usar un modelo desde Python
description: Exporta un modelo entrenado de dashAI a un archivo y úsalo en tu propio código Python, sin abrir la aplicación.
---

# Usar un modelo desde Python

Puedes guardar un modelo entrenado en un archivo `.dashai-model` y usarlo en tus propios programas,
sin abrir dashAI. Para esta guía necesitas saber algo de Python.

Si quieres que otra persona abra tu trabajo en dashAI, lo que necesitas es
[un archivo de sesión](/learn/tutorials/Models/share-session):

|                            | Archivo de modelo   | Archivo de sesión                   |
| -------------------------- | ------------------- | ----------------------------------- |
| Extensión                  | `.dashai-model`     | `.dashai`                           |
| Contiene                   | Un modelo entrenado | El dataset, la sesión y los modelos |
| Se abre con                | Python              | La aplicación dashAI                |
| Puede predecir             | Sí                  | Sí                                  |
| Se puede volver a entrenar | No                  | Sí                                  |

## 1. Exporta el modelo {#1-export-the-model}

1. En **Modelos**, abre tu sesión y selecciona un modelo entrenado.
2. Selecciona **Exportar modelo**, el botón con una flecha hacia arriba, junto a **Reentrenar**.

El archivo contiene el modelo, su preprocesamiento y los tipos de sus columnas.

:::warning Datos privados
El dataset no va incluido, pero algunos modelos guardan filas de él para poder predecir. Por ejemplo,
K Vecinos más Cercanos (KNN) las guarda todas. No compartas el archivo si tus datos son privados.
:::

## 2. Cárgalo en Python {#2-load-it-in-python}

Instala dashAI en el entorno donde vas a usar el modelo:

```bash
pip install dashai
```

Luego carga el archivo y pídele predicciones:

```python
from DashAI import load_model
import pandas as pd

model = load_model("Bosque_Aleatorio_1.dashai-model")

clientes = pd.read_csv("clientes-nuevos.csv")
print(model.predict(clientes))  # ['Sí', 'No', 'No', ...]
```

Los datos necesitan las columnas **originales** del dataset, antes del preprocesamiento: dashAI lo
aplica por ti. También puedes pasar las filas como una lista:

```python
model.predict([
    {
        "edad": 35,
        "ciudad": "Santiago",
        "plan": "Básico",
        "meses": 4,
        "gasto_mensual": 12,
        "llamadas_soporte": 4,
    }
])
```

`model.info` tiene los detalles del modelo: su tarea, columnas, versiones y resultados de prueba.

## 3. Ofrécelo a otros programas (opcional) {#3-offer-it-to-other-programs-optional}

Si otros programas necesitan las predicciones, puedes crear un pequeño servicio web con
[FastAPI](https://fastapi.tiangolo.com/):

```python
from fastapi import FastAPI
from DashAI import load_model

app = FastAPI()
model = load_model("Bosque_Aleatorio_1.dashai-model")


@app.post("/predict")
def predict(rows: list[dict]):
    return {"predictions": model.predict(rows)}
```

Este ejemplo no tiene contraseñas ni límites. Agrégalos antes de publicarlo en internet.

## Conviene saber {#good-to-know}

- Al cargar un archivo de modelo se ejecuta código. Abre solo archivos de personas en las que confíes.
- Si tus librerías tienen versiones distintas de las que se usaron para entrenar, dashAI muestra un
  aviso e intenta cargar el modelo de todos modos.
- Si el modelo viene de un plugin que no tienes, el error dice cuál instalar.
