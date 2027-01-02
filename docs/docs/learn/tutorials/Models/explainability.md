---
title: Explain a Model
sidebar_label: Explain a model
description: Find out which columns a dashAI model relies on, and why it gave one specific answer.
---

# Explain a Model

A model gives answers, but not reasons. **Explainers** help you find them. They are useful to
detect mistakes, to learn from your data, and to justify a decision to other people.

There are two kinds:

| Explainer  | Question it answers                                 |
| ---------- | --------------------------------------------------- |
| **Global** | What does the model look at in general?             |
| **Local**  | Why did it give this answer for this specific case? |

The example uses the Random Forest of [Train models](/learn/tutorials/Models/train).

## See what matters to the model

1. In **Models**, open your session and select the model.
2. Open the **Explainability** tab.
3. On the right, select **Permutation Feature Importance**.
4. In **Scoring metric**, choose **balanced_accuracy** and select **Save**.

![Importance of each column, with support_calls in first place](/img/app/models/en/explain-global.webp)

This explainer shuffles the values of one column and checks how much worse the model gets. If
it gets much worse, the column was important.

In the example, `support_calls` is the one that matters most: the model pays attention to how
many times each customer called. The text under the chart sums up the result.

The thin line on each bar shows how much the result changed between repetitions. If it touches
zero, that column may not matter at all.

:::tip A column that matters too much
If one column has almost all the importance, check that it does not give away the answer. For
example, a cancellation date only exists for the customers who already left.
:::

## Understand one answer

Now you will find out why the model thinks that one customer will leave.

1. On the right, in **Local explainers**, select **Kernel SHAP**.
2. Open **Enter manually** and write the values of the customer. In the example, 4 months, a Basic
   plan and 4 support calls.
3. Select **Next**, leave the options as they are and select **Save**.

![Explanation of one customer, with one bar for each column](/img/app/models/en/explain-local.webp)

The chart starts from the average answer of the model and adds the effect of each column:

- The **red** bars push towards **Yes**, that is, that the customer leaves.
- The **blue** bars push towards **No**.
- The longer the bar, the greater its effect.

For this customer the model answers **Yes** with a probability of 0.76. The main reasons are the
4 support calls and the few months as a customer.

To explain several rows at once, use **From dataset** in step 2. It can take a while if there are
many.

:::warning An explanation is not a cause
Explainers say what the model looks at, not what happens in the real world. That support calls
matter does not mean that answering fewer calls will keep the customers.
:::

## Which explainer to use

| To know                                                | Use                                  | Works with             |
| ------------------------------------------------------ | ------------------------------------ | ---------------------- |
| Which columns matter most                              | **Permutation Feature Importance**   | Tables                 |
| How the answer changes when one column goes up or down | **Partial Dependence**               | Tables                 |
| How much each column added to one answer               | **Kernel SHAP**                      | Tables                 |
| Why it chose one category and not another              | **Contrastive SHAP**                 | Tables, classification |
| What similar case got a different answer               | **Nearest Counterfactual**           | Tables, classification |
| What would have to change to get a different answer    | **DiCE Counterfactuals**             | Tables, classification |
| Which words mattered                                   | **LIME (text)**, **Token Ablation**  | Texts                  |
| Which parts of the image mattered                      | **Occlusion Saliency**, **Grad-CAM** | Images                 |

The panel only shows the ones that work with your model. The options of each one are in
[Global explainers](/components/globalexplainers) and
[Local explainers](/components/localexplainers).

## What to do next

- [Use the model from Python](/learn/tutorials/Models/export).
- [Share the session](/learn/tutorials/Models/share-session) with another person.
