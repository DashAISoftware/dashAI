---
title: Use a Model from Python
sidebar_label: Use a model from Python
description: Export a trained dashAI model to a file and use it in your own Python code, without opening the application.
---

# Use a Model from Python

You can save a trained model in a `.dashai-model` file and use it in your own programs, without
opening dashAI. This guide needs some knowledge of Python.

If you want another person to open your work in dashAI, you need
[a session file](/learn/tutorials/Models/share-session) instead:

|                      | Model file        | Session file                         |
| -------------------- | ----------------- | ------------------------------------ |
| Extension            | `.dashai-model`   | `.dashai`                            |
| Contains             | One trained model | The dataset, the session, the models |
| Is opened with       | Python            | The dashAI application               |
| Can predict          | Yes               | Yes                                  |
| Can be trained again | No                | Yes                                  |

## 1. Export the model

1. In **Models**, open your session and select a trained model.
2. Select **Export model**, the button with an arrow pointing up, next to **Retrain**.

The file contains the model, its preprocessing and the types of its columns.

:::warning Private data
The dataset is not included, but some models keep rows of it inside to be able to predict. For
example, K-Nearest Neighbors (KNN) keeps all of them. Do not share the file if your data is
private.
:::

## 2. Load it in Python

Install dashAI in the environment where you are going to use the model:

```bash
pip install dashai
```

Then load the file and ask it for predictions:

```python
from DashAI import load_model
import pandas as pd

model = load_model("Random_Forest_1.dashai-model")

customers = pd.read_csv("new-customers.csv")
print(model.predict(customers))  # ['Yes', 'No', 'No', ...]
```

The data needs the **original** columns of the dataset, before the preprocessing: dashAI applies it
for you. You can also pass the rows as a list:

```python
model.predict([
    {
        "age": 35,
        "city": "Santiago",
        "plan": "Basic",
        "months": 4,
        "monthly_spend": 12,
        "support_calls": 4,
    }
])
```

`model.info` has the details of the model: its task, columns, versions and test results.

## 3. Offer it to other programs (optional)

If other programs need the predictions, you can create a small web service with
[FastAPI](https://fastapi.tiangolo.com/):

```python
from fastapi import FastAPI
from DashAI import load_model

app = FastAPI()
model = load_model("Random_Forest_1.dashai-model")


@app.post("/predict")
def predict(rows: list[dict]):
    return {"predictions": model.predict(rows)}
```

This example has no passwords or limits. Add them before publishing it on the internet.

## Good to know

- Loading a model file runs code. Only open files from people you trust.
- If your libraries have other versions than the ones used to train, dashAI shows a warning and
  tries to load the model anyway.
- If the model comes from a plugin you do not have, the error says which one to install.
