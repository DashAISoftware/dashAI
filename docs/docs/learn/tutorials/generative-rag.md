---
title: RAG
sidebar_label: RAG
description: Use RAG in dashAI to get answers from your own documents, and check which part of the text they come from.
---

# RAG

A language model does not know your documents. With **RAG** (Retrieval-Augmented Generation), dashAI
looks for the parts of your documents that have to do with your question and gives them to the model, so
that it answers with them.

It is useful to consult rules, manuals, contracts or articles, and you can always check where each
answer comes from. If you have not used a language model in dashAI yet, start with
[Chat with a model](/learn/tutorials/generative).

## 1. Create the session

1. In **Generative**, select **Retrieval-Augmented Generation**.
2. Write a name, such as `Questions about the library`.
3. Choose a language model. The example uses **Qwen2.5 1.5B Instruct**. If you do not have it, download
   it with the button that shows its size.
4. Select **Create a session**.

![New RAG session, with its name and the model selected](/img/app/generative/en/rag-new.webp)

## 2. Add your documents

The example uses <Download file="library-rules.pdf" />, the made up rules of a library.

1. In **Documents**, on the left, select **Upload new**.
2. Choose the file and select **Upload**.
3. When it is ready, close the window.

DashAI divides the document into **chunks**, pieces of about one paragraph, to be able to search in it.
Under its name you can see how many there are.

If the document is already in the **Data** module, use **Add from Data**. If it is scanned,
[extract its text first](/learn/tutorials/documents).

## 3. Ask and check the source

1. Write a specific question, such as _How many days does a loan last?_, and press Enter.
2. Under the answer, select **Chunks** to see the parts of the document that the model received.

![Answer about the length of a loan, with the parts of the document that were used](/img/app/generative/en/rag-answer.webp)

The number next to a sentence is its **citation**: it tells you which chunk it comes from. Select it to
go to the source.

:::warning Check the source
Having the right document does not guarantee a right answer. In our tests, this small model answered this
question well, but with others it sometimes copied the whole document or gave the wrong price. For
important matters, read the chunk and use a larger model.
:::

## 4. Improve the answers

First open **Chunks** and look for the answer there. What to change depends on what you find:

| What you see                                     | What to do                                                                   |
| ------------------------------------------------ | ---------------------------------------------------------------------------- |
| The answer is in the chunks, but the model fails | Use a larger model, ask something more specific or lower **Top K**           |
| The answer is not in the chunks                  | Raise **Top K**, use the words of the document or try another type of search |
| The chunks cut the ideas in half                 | Choose a larger size in **Chunking**                                         |

The settings are on the right. When you change something, select **Save**:

| Setting                  | What it does                                                                          |
| ------------------------ | ------------------------------------------------------------------------------------- |
| **Chunking**             | The size of the pieces into which the documents are divided                           |
| **Query Transformation** | Uses a language model to rewrite your question before searching. It is off by default |
| **Retrieval**            | How the chunks are searched for. **Top K** is how many are given to the model         |
| **Model**                | The language model that answers                                                       |
| **Prompt**               | The instructions the model receives, such as citing its sources                       |

In **Retrieval** there are three types of search:

- **Keyword** looks for the same words as your question. It is fast and needs no download.
- **Semantic** looks for texts with a similar meaning, even if they use other words. It needs an
  additional model.
- **Hybrid** combines both.

The **?** button of each section explains how it works. The **context budget**, at the bottom, shows how
much of what the model can read is already in use.

## What to do next

- See all the options in [Retrievers](/components/retrievers),
  [Chunking models](/components/chunkingmodels) and
  [Query transformations](/components/querytransformations).
- [Share the session](/learn/tutorials/generative#4-share-the-conversation). The file includes its
  documents, so do not send it if they are private.
