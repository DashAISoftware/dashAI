---
title: What is dashAI?
sidebar_label: What is dashAI?
description: An open source application to explore data, train and compare machine learning models, and use generative AI without writing code.
---

# What is dashAI?

It is an application that brings together what you need to work with machine learning (ML)
without writing code: you explore your data, train models, compare them and use
generative AI, all from a graphical interface. It is free, open source, and runs on your
own computer.

![Home screen of dashAI, with the Data, Models, Generative and Plugins modules](/img/app/overview/en/home.webp)

DashAI does not decide for you. You choose the data, the models and how to evaluate them,
and you can always see what was done to reach each result.

## What you can do

| Module         | What it is for                                                                                                               |
| -------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| **Data**       | Upload tables, images and documents. Explore them with charts, and clean and transform them without changing the original.   |
| **Models**     | Train models and compare their results. Then use them to predict on new data, and find out what each prediction is based on. |
| **Generative** | Chat with language models, generate images, and ask questions about your own documents.                                      |
| **Plugins**    | Add models and tools made by other people, or your own.                                                                      |

The Models module can solve these types of problems:

| Task                       | Example                                                            |
| -------------------------- | ------------------------------------------------------------------ |
| **Tabular Classification** | Predict whether a student passes a course, from a table of data    |
| **Text Classification**    | Tell whether a review is positive or negative                      |
| **Image Classification**   | Recognize which digit appears in an image                          |
| **Regression**             | Estimate the price of a house                                      |
| **Translation**            | Translate sentences from one language to another                   |
| **Clustering**             | Find groups of similar customers, without defining them beforehand |
| **Forecasting**            | Estimate next month's sales from past sales                        |

The Generative module uses models that are already trained, for these tasks:

| Task                            | Example                                                                               |
| ------------------------------- | ------------------------------------------------------------------------------------- |
| **Text to Text**                | Chat with a language model, or ask it to summarize a text                             |
| **Text to Image**               | Create an illustration from a description                                             |
| **ControlNet Image Generation** | Create an image that keeps the structure of another one, such as the pose of a person |

It also has **Retrieval Augmented Generation (RAG)**: you give it your documents and ask questions
about them. For example, you can upload the rules of your university and ask how many absences are
allowed. The model looks for the answer in the documents instead of relying only on what it learned.

## How you work with it

A machine learning project is rarely solved on the first try. The usual way to work is a
cycle:

1. **Load** a dataset.
2. **Explore** it, to understand what it contains and find problems.
3. **Prepare** it: fill in missing values, convert text to numbers, and so on.
4. **Train** one or more models.
5. **Evaluate** the results and compare the models.
6. **Go back** to any of the steps above with what you learned.

You can do a first pass with an example dataset in
[First Steps](/discover/first-steps).

## Who it is for

- **Teachers** who want to include ML in their courses without requiring programming. The
  class can focus on comparing models and justifying decisions. DashAI is already being
  used in university courses in Chile.
- **Students** who need to analyze data and explain how they reached their results.
- **Researchers** in areas such as health, management or social sciences, who use ML as a
  tool and need results that others can review and repeat.
- **Anyone learning ML on their own** who prefers to understand it by experimenting.

## What it is not

- **It does not choose the best model for you.** It can search for good settings for a
  model, but the decisions are yours.
- **It is not a programming environment.** The notebooks of dashAI are for exploring and
  transforming data, not for writing code.
- **It is not a platform to run models in production.** You can
  [export a trained model](/learn/tutorials/Models/export) and use it from Python.

If you are deciding between several tools, see the
[comparison with KNIME, Orange and WEKA](/deep-dive/comparison).

## An open source project

The code is on [GitHub](https://github.com/DashAISoftware/DashAI) under the MIT license,
and contributions are welcome. See [how to contribute](/build/contributing).

Supported by ANID through Fondef IDEA ID25I10330, Fondef VIU23P 0110, and grants supporting
the centers CENIA (FB210017) and IMFD (ICN17_002). Developed by students of DCC UChile and
UTFSM.
