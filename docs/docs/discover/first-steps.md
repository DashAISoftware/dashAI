---
title: First Steps
sidebar_label: First steps
description: Train and compare your first two models in dashAI with an example dataset.
---

# First Steps

In this tutorial you train two models that predict whether a student gets a job
placement, and find out which one is better. It takes a few minutes, and you do not
need your own data or any code.

You only need dashAI open. If you do not have it yet, start with the
[installation](/discover/installation).

## 1. Look at the data

1. In the left bar, open **Data**.
2. In the **Example datasets** folder, select **students**.

![The students dataset open in the Data module, with its summary and a preview of the rows](/img/app/first-steps/en/dataset.webp)

Each row is a student. The columns hold their study hours, attendance, sleep hours and
grades, among others. The last one, `placement_status`, says whether the student got a
placement (`Placed`) or not (`Not Placed`). That is what the models will predict.

## 2. Create a session

A **session** groups the models you train on the same data, so you can compare them.

1. In the left bar, open **Models** and select **Tabular Classification**. _Tabular_
   means that the data is a table, and _classification_ that the answer is a category.
2. In **Dataset**, choose **students**.
3. Leave the other options as they are and select **Next**.

![First step of a new session, with the students dataset selected and the split of the rows on the right](/img/app/first-steps/en/session-dataset.webp)

The panel on the right shows how the rows are divided: 60% to train the models, 20% for
validation and 20% for the final test. The test rows are kept aside, to check the models
with students they have never seen.

## 3. Choose the columns

DashAI already selected `placement_status` as the **Target**, the column to predict, and
the rest as **Features**, the columns the models learn from.

1. In **Features**, remove `exam_score` with the **×** next to its name.
2. Select **Create session**.

![Second step of a new session, with placement_status as the target and six features](/img/app/first-steps/en/session-columns.webp)

:::info Why remove `exam_score`?
In this dataset, every student with an exam score of 70 or more is `Placed`, and everyone
else is not. With that column, a model only has to copy the answer. Its results would look
perfect, but it would be useless for students who have not taken the exam yet. This
problem is called **data leakage**.
:::

## 4. Add two models

The panel on the right lists the models that work with this session.

1. Select **Dummy Classifier** and then **Add model**.
2. Do the same with **Logistic Regression**.

![The session with the two models added, before training](/img/app/first-steps/en/models-added.webp)

The Dummy Classifier does not learn from the features: it always gives the most common
answer. It is useful as a starting point, because any model worth using has to do better
than that.

## 5. Train and compare

1. Select **Run all**. The mark next to each model turns green when it finishes.
2. In **Model comparison**, select **Test** to see the results with the rows that were kept
   aside.

![Comparison of the two models on the test rows](/img/app/first-steps/en/results.webp)

| Model               | Accuracy | Balanced accuracy |
| ------------------- | -------- | ----------------- |
| Dummy Classifier    | 84%      | 50%               |
| Logistic Regression | 91%      | 79%               |

**Accuracy** is the share of correct answers. The 84% of the Dummy Classifier looks good,
but it only reflects that most of the students in the data got a placement.

**Balanced accuracy** gives the same weight to both groups. The Dummy Classifier gets all
the `Placed` students right and all the `Not Placed` ones wrong, so it stays at 50%.
Logistic Regression reaches 79%: it did learn something from the data.

## What to do next

- Add other models to the same session and see if any of them beats Logistic Regression.
- [Upload your own dataset](/learn/tutorials/upload-dataset).
- [Use a trained model to make predictions](/learn/tutorials/Models/predictions).
- [Find out which columns matter most to a model](/learn/tutorials/Models/explainability).
