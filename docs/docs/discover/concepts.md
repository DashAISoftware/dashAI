---
title: Key Concepts
sidebar_label: Key concepts
description: Short definitions of the words that dashAI uses, such as dataset, notebook, session, run and metric.
---

# Key Concepts

Short definitions of the words you will see in dashAI, in the order in which they usually
appear. You do not need to learn them first: come back when you find one you do not know.

## Data

### Dataset {#dataset}

The data you work with. It is usually a table, where each row is a case (a student, a sale)
and each column is something you know about it (age, price). It can also hold text or images.

Every dataset stays in the **Data** module until you delete it, and you can use it in as many
notebooks and sessions as you want.

### Column type {#column-type}

What kind of values a column holds: **Integer**, **Float** (numbers with decimals),
**Categorical** (a fixed set of options, such as `Yes` and `No`) or **Text**, among others.
DashAI detects it when you upload the data, and you can correct it. The type decides which
tools and models can use the column.

### Notebook {#notebook}

A space to explore and transform a **copy** of a dataset or a document. The original never
changes. If you like the result, you save it as a new dataset.

It is not a programming notebook such as Jupyter: here you add steps with a click.

### Explorer {#explorer}

A tool that shows something about the data, such as a histogram or a correlation matrix. It
does not change the data. See [all the explorers](/components/explorers).

### Converter {#converter}

A tool that changes the data: it fills in missing values, turns categories into numbers,
removes columns, and so on. Converters are applied in order, each one on the result of the
previous one. See [all the converters](/components/converters).

## Models

### Task {#task}

The type of problem you want to solve, such as classifying or predicting a number. It decides
which columns you need, which models you can use and how the results are measured. See the
[seven tasks with an example of each](/discover/overview#what-you-can-do).

### Session {#session}

A group of models trained for the same task, with the same dataset, the same columns and the
same split. Since everything else is equal, you can compare the models fairly.

### Target and features {#target-and-features}

The **target** is the column you want to predict. The **features** are the columns the model
uses to do it. To predict the price of a house, the target is the price, and the features can
be its size, its location and its age.

### Train, validation and test {#train-validation-and-test}

The three parts a dataset is divided into:

- **Train**: the rows the model learns from.
- **Validation**: rows used to compare options and adjust the model.
- **Test**: rows that are kept aside until the end, to check how the model does with data it
  has never seen.

A model that does very well on train and poorly on test memorized the examples instead of
learning from them. This is called **overfitting**.

### Evaluation strategy {#evaluation-strategy}

How the rows are divided to measure the models. **Holdout** divides them once, into the three
parts above. **Cross-validation** divides them several times and combines the results, so they
depend less on luck, but it takes longer.

### Model {#model}

A method that learns patterns from the data to make predictions, such as Logistic Regression
or Random Forest. See [all the models](/components/models).

### Run {#run}

A model that you added to a session, with its own name and settings. You can add the same
model several times with different settings and compare them.

### Hyperparameter {#hyperparameter}

A setting of a model that you choose before training, such as the number of trees in a Random
Forest. DashAI can also search for good values for you: that is **hyperparameter
optimization**, which the app shortens to HPO.

### Metric {#metric}

A number that sums up how good the predictions are. Each task has its own: for example,
accuracy in classification, or the average error in regression. In some metrics higher is
better and in others lower is better; an arrow next to the name shows which. See
[all the metrics](/components/metrics).

### Prediction {#prediction}

The answer of a trained model for new data. You can predict for a whole dataset or for values
that you type in by hand.

### Explainer {#explainer}

A tool that helps you understand what a model bases its answers on. A **global** explainer
looks at the model as a whole ("which columns matter most?"). A **local** one looks at a single
prediction ("why did it give this answer for this student?").

### Report {#report}

A chart or table that shows the results of a run in more detail than a metric. For example, a
**confusion matrix** shows which categories the model mixes up. See
[all the reports](/components/reports).

## Generative AI

### Generative model {#generative-model}

A model that creates content, such as text or images, from an instruction. They come already
trained: you download them and use them. Many are large and work better with a GPU.

### Generative task {#generative-task}

What a generative model does, such as answering with text or creating an image. You do not choose
it separately: when you create a session, the models are grouped by task, and choosing the model is
enough. See the [three generative tasks with an example of each](/discover/overview#what-you-can-do).

### Generative session {#generative-session}

A conversation with a generative model. It keeps the messages and the settings you used.

### RAG {#rag}

Retrieval Augmented Generation. Before answering, the model looks for the relevant parts of
the documents you gave it and bases its answer on them. It is used to ask questions about your
own documents.

## General

### Component {#component}

Any piece that can be added to dashAI: a model, an explorer, a converter, a metric, and so on.
The [Components](/components) section describes each one with its parameters.

### Plugin {#plugin}

A package that adds components to dashAI. You install it from the **Plugins** module.

### Job {#job}

A task that takes time, such as training a model, and runs in the background while you keep
working. You can follow it in the **Job queue**.
