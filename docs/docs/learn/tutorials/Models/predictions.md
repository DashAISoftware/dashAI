---
title: Make Predictions
sidebar_label: Make predictions
description: Use a trained model in dashAI to get answers for new data, from a file or by writing the values yourself.
---

# Make Predictions

Once a model is trained, you can ask it about data it has never seen. In this guide you use
the Random Forest of [Train models](/learn/tutorials/Models/train) to find out which new
customers may leave.

There are two ways:

- **From a dataset**, when you have many rows in a file.
- **By hand**, when you want to try one or a few cases.

## Predict with a dataset

The example uses <Download file="new-customers.csv" />: 40 made up customers with the same
columns as the training data, but without `left`, which is what you want to know.

1. [Load the file](/learn/tutorials/upload-dataset) in **Data**, like any other dataset.
2. In **Models**, open your session and select the model.
3. Open the **Predictions** tab and select **Add new prediction**.
4. Choose `new-customers` and select **Run prediction**.

![Predictions for the new customers, with the answer of the model in the last column](/img/app/models/en/use-dataset.webp)

The last column, marked as **Prediction**, is the answer of the model. To save the whole table
as a CSV file, use the download button of the prediction.

:::note My dataset is not in the list
The list only shows the datasets that have all the columns the model learned from, with the
same names. If yours is missing, check the names of its columns.
:::

You do not have to prepare the data as you did in the session. If you added preprocessing,
such as filling the empty cells, dashAI applies it for you.

## Predict by hand

1. In the **Predictions** tab, open **Manual predictions**.
2. Select **Add row**. The row comes with example values.
3. Change the values. Try a customer with 4 months, a Basic plan and 4 support calls.
4. Select **Run prediction**.

![One customer written by hand, with the prediction Yes](/img/app/models/en/use-manual.webp)

You can add several rows and change one value in each, to see when the answer changes.

## How much to trust the answer

A prediction is not a certainty. This model finds about 6 of every 10 customers who leave, and
it also raises false alarms, as you saw in
[Evaluate and compare models](/learn/tutorials/Models/comparison).

It also only knows cases like the ones it was trained with. If the new data is very different,
for example customers from another country, its answers may be wrong.

## What to do next

- [Find out why the model gave that answer](/learn/tutorials/Models/explainability).
- [Use the model from Python](/learn/tutorials/Models/export), without opening dashAI.
