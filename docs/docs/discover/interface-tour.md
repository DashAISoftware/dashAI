---
title: Interface Tour
sidebar_label: Interface tour
description: The parts of the dashAI window and what each one is for.
---

# Interface Tour

When you open dashAI you see **Home**, with a card to enter each module. The bar on the left is
always there, so you can change module at any time.

![The home screen of dashAI, with the bar on the left and a card for each module](/img/app/overview/en/home.webp)

## The bar on the left

The top part takes you to **Home** and to the modules: **Data**, **Models**, **Generative** and
**Plugins**. The icons at the bottom are available from anywhere:

| Icon                               | Name                 | What it is for                                                                        |
| ---------------------------------- | -------------------- | ------------------------------------------------------------------------------------- |
| <AppIcon name="jobQueue" />        | **Job queue**        | See what is running, such as a training, and what failed.                             |
| <AppIcon name="hardwareMonitor" /> | **Hardware monitor** | See how much processor and memory is in use, and which models are loaded.             |
| <AppIcon name="updates" />         | **Updates**          | See your version and whether there is a new one.                                      |
| <AppIcon name="credentials" />     | **Credentials**      | Connect your accounts, such as Hugging Face, which some models need to be downloaded. |
| <AppIcon name="tour" />            | **Start tour**       | Open a guided tour of the screen you are on. It is disabled where there is no tour.   |
| <AppIcon name="language" />        | **Language**         | Choose English, Spanish, Portuguese, German or Chinese.                               |
| <AppIcon name="theme" />           | **Theme**            | Switch between light and dark mode.                                                   |

## The three panels

Data, Models and Generative share the same layout: your work on the left, the content in the center
and the tools on the right. You can see it in the images below.

- To make more room, hide a side panel with the blue arrow on its edge.
- To add a tool or a model, click it or drag it to the center.
- A tool shown in gray with stripes cannot be used with the data you have open.

## Data

On the left are your datasets, documents and notebooks. In the center you choose what to do: upload
data or create a notebook.

![The start screen of the Data module](/img/app/interface-tour/en/data-menu.webp)

### Datasets

When you open a dataset, the center shows its rows and a summary of its quality. On the right are
observations about its columns, such as unusual values.

![The students dataset open in the Data module](/img/app/interface-tour/en/dataset.webp)

### Notebooks

When you open a notebook, the explorers and converters appear on the right. Each one you use is added
to the center as a step, with its result.

![A notebook with two steps: a transformation and a box plot](/img/app/interface-tour/en/notebook.webp)

## Models

On the left are your datasets and sessions. To create a session, choose in the center the task you want
to solve. On the right there is a short guide with the steps.

![The start screen of the Models module, with the seven tasks](/img/app/interface-tour/en/models-menu.webp)

### Sessions

When you open a session, the center shows its runs and compares their results, and on the right are
the models you can add.

![A session with two runs, the comparison between them and the available models](/img/app/interface-tour/en/session.webp)

### Inside a run

Select a run to see its details. They are organized in tabs, and the settings it was trained with
appear on the right.

![A run with its tabs, showing the result of the hyperparameter search](/img/app/interface-tour/en/run.webp)

| Tab                 | What it shows                                                                  |
| ------------------- | ------------------------------------------------------------------------------ |
| **Live metrics**    | The metrics on train, validation and test                                      |
| **Hyperparameters** | The result of the hyperparameter search. It is disabled if you did not use one |
| **Fold graphs**     | The results of each fold. It only appears in sessions with cross-validation    |
| **Explainability**  | The explainers you created                                                     |
| **Predictions**     | The predictions you made with the model                                        |
| **Reports**         | Detailed charts and tables, such as the confusion matrix                       |

## Generative

To start, choose whether you want to use a model directly or ask questions about your documents
(RAG).

![The two options of the Generative module: Model inference and RAG](/img/app/interface-tour/en/generative.webp)

When you create a session, the center becomes the conversation, and the settings of the model appear
on the right. Your previous sessions are on the left.

![A conversation with a language model, with its settings on the right](/img/app/interface-tour/en/chat.webp)

If you do not know one of these words, look for it in [Key Concepts](/discover/concepts).
