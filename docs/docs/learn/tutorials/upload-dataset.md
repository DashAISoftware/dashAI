---
title: Load a Dataset
sidebar_label: Load a dataset
description: Load a data file into dashAI, check the type of each column and review the quality of the data.
---

# Load a Dataset

A **dataset** is a table of data that you load into dashAI to explore it or to train
models. In this guide you load a file, check that dashAI read it correctly and review
its quality.

You can use your own file or the one in the example,
<Download file="customers.csv" />: 1,200 made up customers of a company, with their
plan, how much they spend and whether they left.

## 1. Choose the type of file

1. In the left bar, open **Data** and select the **Data** card.
2. Select the **data loader** for your file, the component that knows how to read that
   format. For the example, select **CSV**.
3. Select **Next**.

![List of data loaders with CSV selected and its description on the right](/img/app/data/en/load-loader.webp)

| Data loader | Files                                                               |
| ----------- | ------------------------------------------------------------------- |
| **CSV**     | `.csv`                                                              |
| **Excel**   | `.xlsx`, `.xls`                                                     |
| **JSON**    | `.json`                                                             |
| **ARFF**    | `.arff`, the format of Weka                                         |
| **Image**   | A `.zip` with one folder per category, and the images of each in it |

The first four also accept the file inside a `.zip`. The **Document Extractor** group
reads PDF, Word and text files, which dashAI keeps as documents instead of tables.
See [Work with documents](/learn/tutorials/documents).

## 2. Load the file

1. Drag the file to the center, or select **Upload a file**.
2. In **Dataset name**, write a name. In the example, `customers`.
3. If you want to keep your data in order, choose a **Folder**.

![Preview of the customers file, with the type of each column and the options of the data loader on the right](/img/app/data/en/load-preview.webp)

The preview shows whether the file was read correctly. If something looks wrong, change
the options on the right:

| What you see                             | What to change                                                             |
| ---------------------------------------- | -------------------------------------------------------------------------- |
| Everything is in a single column         | **Separator**. Files saved by Excel in Spanish usually use `;`             |
| Accents or symbols look strange          | **Encoding**. Try `latin1`                                                 |
| The column names are not the right ones  | **Header**, the number of the row that has the names. The first row is `0` |
| Marks such as `?` instead of empty cells | **NA values**. Write the mark, and dashAI will treat it as an empty cell   |

The options depend on the data loader. Each one is described in
[Components](/components/dataloaders).

## 3. Check the column types

DashAI looks at the first rows and assigns a **type** to each column. The type decides
what you can do with it: which charts it allows, and whether a model can use it.

| Type            | What it holds                            | In the example  |
| --------------- | ---------------------------------------- | --------------- |
| **Integer**     | Whole numbers                            | `months`        |
| **Float**       | Numbers with decimals                    | `monthly_spend` |
| **Categorical** | One of a few options                     | `plan`, `city`  |
| **Text**        | Free text, such as a comment or a review | None            |
| **Date**        | Dates                                    | None            |

If a type is not right, change it in the list below the column name. The **ⓘ** next to it
explains why dashAI chose that type. To rename a column, double-click its name.

:::tip Numbers that are not quantities
A postal code or a product code is written with numbers, but adding or averaging them
makes no sense. Set those columns as **Categorical**.
:::

When everything looks right, select **Upload**. The dataset opens when it is ready.

## 4. Review your data

![The customers dataset, with its summary, its tabs and the column insights on the right](/img/app/data/en/load-dataset.webp)

At the top is a summary of the dataset. The **Quality score** goes down when there are
empty cells or repeated rows. On the right, **Column insights** warns about what may need
your attention in each column.

The tabs show the data from different angles:

| Tab                    | What it answers                                                          |
| ---------------------- | ------------------------------------------------------------------------ |
| **Overview**           | What the rows look like. You can sort, filter, search and export them    |
| **Numerical analysis** | How the numbers are spread: average, minimum, maximum and unusual values |
| **Categorical**        | Which options each column has, and how many rows are in each             |
| **Text**               | How long the texts are. It is only active if there are **Text** columns  |
| **Data quality**       | What problems the data has                                               |
| **Correlations**       | Which numeric columns go up or down together                             |

### Data quality

Open **Data quality** before you train a model. In the example it finds three things:

![Data quality tab, with one constant column, one possible ID column and the rows with missing values](/img/app/data/en/load-quality.webp)

- **Constant columns:** `currency` has the same value in every row, so it does not help to
  tell one customer from another.
- **Possible ID columns:** `customer_id` is different in every row. It identifies the
  customer, but says nothing about them.
- **Missing data:** 110 rows have some empty cell, in `age` or `monthly_spend`.

**High cardinality** would point out a categorical column with too many different options.

## What to do next

- [Explore and transform the data](/learn/tutorials/notebook) in a notebook, where you
  remove the two columns that do not help.
- [Train a model](/learn/tutorials/Models/train).

:::note Large files
With **Compute extended metadata (EDA)** turned off, the file loads faster, but the
quality score, the insights and the analysis tabs will not be available for that dataset.
:::
