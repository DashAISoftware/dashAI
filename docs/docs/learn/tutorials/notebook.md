---
title: Explore and Transform Data
sidebar_label: Explore and transform
description: Use a notebook to draw charts, transform a dataset without changing the original, and save the result.
---

# Explore and Transform Data

A **notebook** is a workspace to look at a dataset and change it. It works on a copy, so
the original is never modified. Each thing you do is added as a step, and when you like the
result you save it as a new dataset.

This guide continues with the `customers` dataset from
[Load a dataset](/learn/tutorials/upload-dataset). You will look at how much customers
spend, and remove two columns that do not help.

## 1. Create a notebook

1. Open the dataset and select **New notebook**.
2. Leave the name or write another one, and select **Create notebook**.

The center shows the data and, below it, the steps. The tools are on the right, in two
tabs:

- **Explore** has the **explorers**, which draw charts and statistics. They do not change
  the data.
- **Convert** has the **converters**, which change the data: they remove columns, fill
  empty cells or turn text into numbers, among other things.

A tool shown in gray with stripes cannot be used with the columns of your dataset. For example, the word
cloud needs a **Text** column. If the tool has a
download icon, it uses a model that has to be downloaded once: select it to start.

## 2. Draw a chart

1. In **Explore**, select **Histogram Plot**, or drag it to the center.
2. Select the `monthly_spend` column and then **Next**.
3. Leave the options as they are and select **Create explorer**.

![Notebook with the histogram of monthly_spend as the first step](/img/app/data/en/nb-histogram.webp)

A **histogram** counts how many rows fall in each range of values. Here, about half
of the customers spend between 8 and 16 a month, and a few spend much more.

In the chart, the icons at the top right show its details, let you edit the plot and delete
the step.

## 3. Transform the data

Now you remove `currency`, which has the same value in every row, and `customer_id`, which
only identifies the customer.

1. In **Convert**, select **Column Remover**.
2. Select `customer_id` and `currency`.
3. Select **Save**.

![Column Remover with the customer_id and currency columns selected](/img/app/data/en/nb-converter.webp)

The table at the top now has seven columns. Most converters have a second page of options,
like the explorers, and there the button is called **Create converter**.

Converters are applied in order, each one on the result of the one before. A step cannot
be edited: to change it, delete it and add it again. If you delete a converter, the steps
that came after it are deleted too.

:::warning Converters that learn from the data
Some converters calculate something from the data before changing it. For example, the
**Simple Imputer** fills the empty cells with the average of the column.

If you apply them here, that average also includes the rows you will later use to test the
model. The model gets a hint about data it should not know, and its results look better
than they are. This is called **data leakage**. DashAI warns you when a converter can cause
it.

If you are going to train a model, it is better to add these converters when you create the
session, in **Apply preprocessing (advanced)**. There they only learn from the training
rows.
:::

## 4. Save the result

1. Select **Save as new dataset**.
2. Write a name. In the example, `customers-clean`.
3. Check the list of applied steps and select **Upload**.

![Window to save the result, with the name customers-clean and the applied step](/img/app/data/en/nb-save.webp)

The new dataset appears on the left, next to the original, and is ready to train a model.
The notebook is also kept, in case you want to go back to it.

## Which tool to use

| To                                        | Use                                      |
| ----------------------------------------- | ---------------------------------------- |
| See how the values of a column are spread | **Histogram Plot**, **Box Plot**         |
| See if two columns are related            | **Scatter Plot**, **Correlation Matrix** |
| See how a value changes over time         | **Time Series Plot**                     |
| Remove the rows with empty cells          | **NaN Remover**                          |
| Fill the empty cells                      | **Simple Imputer**, **KNN Imputer**      |
| Change the type of a column               | **Type Cast**                            |
| Turn categories into numbers              | **One Hot Encoder**, **Ordinal Encoder** |
| Put numbers on the same scale             | **Standard Scaler**, **Min-Max Scaler**  |
| Turn text into numbers                    | **TF-IDF**, **Bag of Words**             |
| Calculate a new column from others        | **Column Arithmetic**                    |

The full list, with the options of each tool, is in [Explorers](/components/explorers) and
[Converters](/components/converters).

## What to do next

- [Train a model](/learn/tutorials/Models/train) with the new dataset.
