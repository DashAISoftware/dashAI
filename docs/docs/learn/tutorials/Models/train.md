---
title: Train Models
sidebar_label: Train models
description: Create a session in dashAI, decide how to evaluate the models, prepare the columns, and train several models at once.
---

# Train Models

In this guide you train three models that try to predict which customers will leave a
company. If you have never trained a model in dashAI, do the
[first steps](/discover/first-steps) before: they are shorter.

The example uses `customers-clean`, the dataset you saved in
[Explore and transform data](/learn/tutorials/notebook). It has 1,200 made up customers, and
the column `left` says who left. Only 15% of them did.

## 1. Choose the task

1. In the left bar, open **Models**.
2. Select the card of what you want to do. For the example, **Tabular Classification**.

| To                                                 | Select                     |
| -------------------------------------------------- | -------------------------- |
| Predict a category from a table                    | **Tabular Classification** |
| Predict a number from a table                      | **Regression**             |
| Assign a category to a text                        | **Text Classification**    |
| Assign a category to an image                      | **Image Classification**   |
| Translate text                                     | **Translation**            |
| Find groups of similar rows                        | **Clustering**             |
| Predict the next values of a series, such as sales | **Forecasting**            |

## 2. Choose how to evaluate

A model has to be tested with rows it did not see while learning. Here you decide which ones.

1. Write a **Session name** and choose the **Dataset**.
2. On the right, in **Evaluation strategy**, select **Cross-Validation**.
3. In **Cross-validation type**, choose **Stratified K-Fold**.
4. Turn on **Apply preprocessing (advanced)**. You will use it in step 3.
5. Select **Next**.

![First step of the session, with cross-validation selected and a drawing of the five folds](/img/app/models/en/train-split.webp)

- **Holdout** divides the rows once: some to train, some for validation and some for the
  final test. It is fast, and a good choice when you have many rows.
- **Cross-Validation** divides the rows into several groups, called **folds**. Each model is
  trained several times, and each time a different fold is used to check it. It takes longer,
  but the result depends less on luck.

**Stratified** means that every fold keeps the same share of customers who left. It is
useful when one category has few rows, as in this case.

In both strategies some rows are set aside as a **test set**, which is only used at the end.
Clustering and forecasting have their own strategies, which dashAI offers when you choose
those tasks. All the ways to divide the rows are in [Splitters](/components/splitters).

## 3. Prepare the columns

The dataset has empty cells in `age` and `monthly_spend`, and many models cannot work with
them. You are going to fill them with the average of each column.

1. In **Target**, check that `left` is selected. It is the column to predict.
2. In **Candidate Features**, leave the other six and select **Next**.
3. On the right, select **Simple Imputer**.
4. Select the columns `age` and `monthly_spend`, and then **Next**.
5. Leave **Column mean** and select **Create converter**.
6. Select **Next**, check the columns and select **Create session**.

![Preprocessing step, with Simple Imputer applied to age and monthly_spend](/img/app/models/en/train-preprocessing.webp)

:::info Why here and not in a notebook?
Here the average is calculated only with the training rows. In a notebook it would also use
the rows that test the model, and the results would look better than they are.
:::

If your dataset does not need changes, leave **Apply preprocessing** off. The session then
has only two steps.

## 4. Add the models

The panel on the right lists the models that work with your session.

1. Select **Dummy Classifier** and then **Add model**. It always gives the most common
   answer, so any useful model has to do better.
2. Do the same with **Logistic Regression**, a simple and fast model.
3. Select **Random Forest**, which combines many decision trees. Do not add it yet.

### Adjust the options of a model

The options of a model are called **hyperparameters**. The default values are a good start,
but in this case two changes help:

1. In **Class weight**, choose **Weighted by inverse class frequency**. Mistakes with the
   customers who left will count more, because there are few of them.
2. In **Max depth**, turn on **Optimize**. Instead of using one value, dashAI will try
   several between 2 and 10.
3. Select **Next**.

![Options of Random Forest, with Optimize turned on in Max depth and a class weight selected](/img/app/models/en/train-model.webp)

### Choose how to optimize

1. In **Goal metric**, choose **Balanced Accuracy**, which gives the same importance to the
   customers who left and to those who stayed.
2. In **Optimizer**, choose **Optuna Optimizer**.
3. Leave **Number of trials** at 10 and select **Add model**.

![Optimizer options, with Balanced Accuracy as the goal and 10 trials](/img/app/models/en/train-optimizer.webp)

DashAI will train the model with 10 different values and keep the best one. More trials can
find a better value, but take longer.

:::note Nested cross-validation
With **Nested cross-validation** off, the same folds choose the value and measure the model,
so its validation result can be a little optimistic. Turning it on separates both things, at
the cost of many more trainings.
:::

## 5. Train

Select **Run all**. To train only one, use the **▶** button on its card.

The mark next to each model turns green when it finishes. You can keep using dashAI in the
meantime: the progress is in the **Job queue**, in the left bar.

To change a trained model, select the pencil on its card. When you train it again, the new
results replace the old ones, and its predictions, explainers and reports are deleted. To
keep both versions, add the model again with other options.

## If something goes wrong

| Problem                           | What to do                                                                                   |
| --------------------------------- | -------------------------------------------------------------------------------------------- |
| **Next** cannot be selected       | Check that the session has a name, a dataset and a target column                             |
| The columns do not match the task | Change the [type of the column](/learn/tutorials/upload-dataset), for example to Categorical |
| The model ends with an error      | Open the **Job queue** to read the reason. Empty cells are a common one                      |
| A model has a download icon       | It has to be downloaded once before using it. Select it to start                             |

## What to do next

- [Evaluate and compare the models](/learn/tutorials/Models/comparison) you just trained.
- See all the options of each model in [Components](/components/models).
