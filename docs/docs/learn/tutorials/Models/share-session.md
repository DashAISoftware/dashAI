---
title: Share a Session
sidebar_label: Share a session
description: Save a whole dashAI session in one file, with its data and models, so another person can open it.
---

# Share a Session

You can save a whole session in a `.dashai` file and open it on another computer with dashAI. It is useful to
send your work to a colleague, hand out an exercise to a class or move to another computer.

## Export the session

1. In **Models**, find the session in the panel on the left.
2. Open its **⋯** menu and select **Export**.
3. Choose the models you want to include.
4. Leave **Include trained models** on, or turn it off to send only the configuration. The file
   will be smaller, but the other person will have to train the models.
5. Select **Export**.

![Window to export a session, with its three models selected](/img/app/models/en/share-export.webp)

| The file includes                         | It does not include |
| ----------------------------------------- | ------------------- |
| The dataset and how its rows were divided | The predictions     |
| The columns, preprocessing and evaluation | The explainers      |
| The models you chose, with their results  | The reports         |

:::warning Private data
The file always includes the dataset. Do not share a session with private data.
:::

## Import a session

1. In **Models**, next to the **Sessions** title on the left, select **Import session**.
2. Read the warning and select **I trust it, choose file**.
3. Choose the `.dashai` file.

DashAI creates a new session, with its own copy of the dataset, and opens it. You can predict,
train and add models as in any other. Nothing you already had is changed: if a name is repeated,
the new one gets a number.

Using the models of a session runs code, so only import files from people you trust.

## If something goes wrong

| Problem                                       | What to do                                                              |
| --------------------------------------------- | ----------------------------------------------------------------------- |
| The file comes from a newer version           | Update dashAI                                                           |
| It uses a plugin you do not have              | Install the plugin that the message names, and import again             |
| A model fails after importing                 | Select **Retrain**. It can happen if your libraries have other versions |
| DashAI says that a model has to be downloaded | Select **Download**. You need it to train that model again              |
