---
title: Install Plugins
sidebar_label: Install plugins
description: Add models and tools made by other people to dashAI, update them and remove them.
---

# Install Plugins

A **plugin** adds something new to dashAI, such as a model or a way to load data. You install it from
the application, without writing code, and it appears next to what dashAI already has.

The example installs **tabicl**, which adds two models for tables.

## 1. Choose a plugin

1. Open **Plugins**. If the list is empty, select **Refresh**.
2. Look for the plugin in the list or with the search box.
3. Select it to see its author, its license and its version on the right.
4. Select **Open plugin** to read its full description, with its requirements.

![List of plugins, with the details of tabicl on the right](/img/app/plugins/en/list.webp)

The list comes from [PyPI](https://pypi.org/), the public site where Python packages are published.
Anyone can publish a plugin there.

:::warning Install only what you trust
A plugin runs code on your computer. The blue check mark means that it is **verified**: it was published
by the dashAI team or by someone they recognize.
:::

## 2. Install it

1. Select **Install** next to the plugin, and again in the window that opens.
2. Wait for it to finish. It can take a few minutes, and you can close the window and keep working.

![Window that confirms the installation, with the two models that were added](/img/app/plugins/en/installed.webp)

At the end you see what was added. You can use it right away, without restarting dashAI.

## 3. Use what it added

What a plugin adds appears in the usual place:

| If it adds               | You will find it in                                                    |
| ------------------------ | ---------------------------------------------------------------------- |
| A model                  | **Models**, when adding a model to a session with a compatible task    |
| A generative model       | **Generative**, in the list of models                                  |
| A converter              | **Data**, in a notebook                                                |
| A way to load data       | **Data**, when uploading a file                                        |
| A metric or an explainer | **Models**, in the results or in the **Explainability** tab of a model |

In the example, **TabICLv2 classifier** appears when you
[add a model to the session](/learn/tutorials/Models/train). Some models also have to be downloaded the
first time.

## Update or remove a plugin

Select an installed plugin in the panel on the left to open its page:

- If there is a new version, select **Update**.
- To remove it, select **Uninstall**. What it added disappears from dashAI, and you can install it again
  whenever you want.

## If something goes wrong

| Problem                                  | What to do                                                                                 |
| ---------------------------------------- | ------------------------------------------------------------------------------------------ |
| The list is empty or a plugin is missing | Check your internet connection and select **Refresh**                                      |
| It could not be installed                | Read the message and the requirements of the plugin: it may need another version of dashAI |
| You do not find what it added            | Check that your session has a task that is compatible with it                              |

## What to do next

- [Create your own plugin](/build/plugin-development/overview), if you know Python.
