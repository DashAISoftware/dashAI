---
title: Chat with a Model
sidebar_label: Chat with a model
description: Download a language model in dashAI, talk to it on your own computer and change how it answers.
---

# Chat with a Model

A **language model** writes text from what you ask it: it can draft a message, summarize or
explain. In dashAI it runs on your own computer, so your conversation is not sent to the internet.

:::note If you installed dashAI with pip
Most of these models need an additional package. See
[Language models in GGUF format](/discover/installation#language-models-in-gguf-format). The
desktop installers already include it.
:::

## 1. Choose a model

1. In **Generative**, select **Model inference**.
2. Look for a model in **Text to Text**. The example uses **Qwen2.5 1.5B Instruct**.
3. If it is not on your computer, select the button with its size to download it. This is done only
   once.
4. Select the model and then **Next**.

![List of generative models, with Qwen2.5 1.5B Instruct selected](/img/app/generative/en/chat-models.webp)

A larger model usually answers better, but it is slower and needs more memory. As a guide, you need
at least as much free memory as the size of the model. Start with a small one, and try a larger one if
its answers are not enough.

## 2. Create the session and write

1. Write a name for the session, such as `Messages for customers`, and select **Create a session**.
2. Write your message and press Enter. For example: _Write a friendly message of two sentences for a
   customer who called support 4 times. Offer help._

![Conversation with the model, with its settings on the right](/img/app/generative/en/chat-answer.webp)

:::warning Check what it writes
A language model can make things up and sound very sure. Check the names, dates and figures before
using them.
:::

## 3. Change how it answers

The panel on the right has the settings of the model. Change a value and select **Update**: it is
used from the next message. These are the ones you will use most:

| Setting            | What it does                                                                                            |
| ------------------ | ------------------------------------------------------------------------------------------------------- |
| **Temperature**    | How varied the answers are. Close to 0 they are more predictable; close to 1, more creative             |
| **Max tokens**     | The maximum length of the answer. A **token** is a piece of a word: 100 tokens are about 75 words       |
| **Context window** | How much of the conversation the model can take into account                                            |
| **Seed**           | With a fixed number, the same question and settings give the same answer. With -1, it changes each time |
| **Device**         | Where the model runs. A graphics card (GPU) is usually faster than the processor (CPU)                  |

To see what you have changed, select **Change history** at the top.

![Change history, where the temperature went from 0.7 to 0.2](/img/app/generative/en/chat-history.webp)

You can also change the model without losing the conversation, in the selector at the top. This is
useful to compare how two models answer.

:::note Models that reason
Some models, such as Qwen3, can think before answering. That text appears folded under
**Reasoning**, and you can open it to read it.
:::

## 4. Share the conversation

Select **Export session** at the top to save the session in a file. You choose whether to include the
conversation. To open it on another computer with dashAI, use **Import session**, next to the **Sessions** title.
The model is not included: it has to be downloaded on that computer.

## If something goes wrong

| Problem                                       | What to do                                                          |
| --------------------------------------------- | ------------------------------------------------------------------- |
| It says that `llama-cpp-python` is missing    | [Install it](/discover/installation#language-models-in-gguf-format) |
| The model does not load or runs out of memory | Choose a smaller model or reduce **Context window**                 |
| The answer is cut off                         | Increase **Max tokens**                                             |
| It takes too long                             | Choose a smaller model or use the GPU in **Device**                 |

## What to do next

- Ask questions about your documents with [RAG](/learn/tutorials/generative-rag).
- [Generate images](/learn/tutorials/generative-images).
- See every model and its settings in [Generative models](/components/generativemodels).
