---
title: Evaluate and Compare Models
sidebar_label: Evaluate and compare
description: Read the results of your models in dashAI, look at their mistakes, and check whether the difference between two models could be luck.
---

# Evaluate and Compare Models

This guide continues with the three models of [Train models](/learn/tutorials/Models/train),
which try to predict which customers will leave. Now you will find out which one is more
useful, and how much you can trust that answer.

Your numbers can be a little different, because the optimizer does not always try the same
values.

## 1. Compare the results

In the session, look at the **Model comparison** table and select **Validation**.

![Comparison table with the validation results of the three models, and their charts below](/img/app/models/en/compare-table.webp)

These are the most useful columns for the example:

| Model               | Accuracy | Balanced accuracy | Recall |
| ------------------- | -------- | ----------------- | ------ |
| Dummy Classifier    | 85%      | 50%               | 0%     |
| Logistic Regression | 86%      | 57%               | 15%    |
| Random Forest       | 71%      | 66%               | 59%    |

- **Accuracy** is the share of correct answers. The Dummy Classifier reaches 85% by always
  saying that nobody leaves, so here this number says little.
- **Recall** is how many of the customers who left were found. Logistic Regression finds 15
  of every 100, and Random Forest 59.
- **Balanced accuracy** gives the same importance to both groups of customers.

If the goal is to call the customers who may leave, Random Forest is more useful, even with a
lower accuracy.

### How to read the table

- The **star** marks the best value of each column.
- The **arrow** next to a metric says if a higher (↑) or a lower (↓) value is better.
- The small number with **±** says how much the result changed from one fold to another. The
  smaller it is, the more stable the model.
- The rows with a green background used optimization.

**Train**, **Validation** and **Test** change the rows used to calculate the results:

| Rows           | Use them to                                                                 |
| -------------- | --------------------------------------------------------------------------- |
| **Train**      | See if the model learned. They are not useful to choose a model             |
| **Validation** | Compare models and choose one                                               |
| **Test**       | Check the chosen model at the end, with rows that did not affect any choice |

If a model does much better in **Train** than in **Validation**, it memorized the examples
instead of learning from them. This is called **overfitting**.

## 2. Look at the mistakes

A **report** shows in detail where a model is right and where it is wrong.

1. Select the name of **Random Forest 1** to open it.
2. Open the **Reports** tab.
3. On the right, select **Confusion Matrix** and then **Create**.
4. In the report, select **Test**.

![Confusion matrix of Random Forest with the test rows](/img/app/models/en/compare-matrix.webp)

Each row of the matrix is what really happened, and each column what the model said. Of the
120 customers in the test set:

- 17 left. The model found 9 of them and missed 8.
- 103 stayed. The model was right with 82, and raised a false alarm with 21.

With this you can decide if the model is good enough for you. If calling a customer is cheap,
21 unnecessary calls may be worth it.

Each task has its own reports. The full list is in [Reports](/components/reports).

## 3. Check if the difference could be luck

Random Forest had a better balanced accuracy, but with other rows the result could have been
different. A **statistical test** measures how likely that is.

1. Go back to the session and, on the right, open **Statistical tests**.
2. Select **Corrected paired t-test**.
3. In **Metric**, choose **Balanced Accuracy**.
4. Select **Logistic Regression 1** and **Random Forest 1**, and then **Execute**.

![Result of the test between Logistic Regression and Random Forest, which is not significant](/img/app/models/en/compare-test.webp)

The **p-value** is the probability of seeing a difference at least this big if both models
were equally good. The usual limit is 0.05: below it, the difference is called
**significant**.

Here it is 0.09, so the result is **Not significant**. It does not prove that the models are
equal. It means that five folds are not enough to be sure that one is better. To get a clearer
answer, you can create another session with more folds or with more data.

:::warning Decide before you look
Choose the metric and the test before seeing the results. If you try many until one is
significant, you will probably find it by chance.
:::

### Which test to use

| To compare                                | Use                           |
| ----------------------------------------- | ----------------------------- |
| Two models                                | **Corrected paired t-test**   |
| Two models, if the values are very uneven | **Wilcoxon Signed-Rank Test** |
| Three or more models                      | **Friedman Test**             |

The first one is made for cross-validation, where the folds share training rows. **Assumption
tests** help you check if the values are suitable for each test. The details are in
[Statistical tests](/components/statisticaltests).

The tests need the results of several folds, so they work in sessions with
**Cross-Validation**.

## 4. See what the optimizer did

In the page of a model that used optimization, open the **Hyperparameters** tab.

![Optimization history of Random Forest, with one point for each trial](/img/app/models/en/compare-optimization.webp)

Each point is a trial, and the red line is the best result so far. If the line was still going
up at the end, more trials could help. If it has been flat for a while, they probably will not.
The value that was chosen appears on the right, in **Model configuration**.

The **Fold graphs** tab shows the results of each fold, in case you want to see if one was very
different from the rest.

## What to do next

- [Use the model to predict](/learn/tutorials/Models/predictions) with new customers.
- [Find out why it answers what it answers](/learn/tutorials/Models/explainability).
- See what each metric means in [Metrics](/components/metrics).
