---
title: Work with Documents
sidebar_label: Work with documents
description: Load a PDF, Word or text file into dashAI, check how it was read, and prepare its text.
---

# Work with Documents

A **document** is a file with text, such as a PDF or a Word file. DashAI reads it and
splits it into **items**: headings, paragraphs, lists, tables or images. You can explore
and clean that text, and later use the document in a RAG session, where a model answers
questions about it.

You can use your own file or the one in the example,
<Download file="library-rules.pdf" />: the invented rules of a library, in three
pages.

## 1. Choose who reads the file

1. In the left bar, open **Data** and select the **Data** card.
2. In the **Document Extractor** group, select a loader. For the example, select
   **pdfplumber**.
3. Select **Next**.

There are several loaders because each one reads files in its own way:

| Loader           | Files                                                     | Good for                                       |
| ---------------- | --------------------------------------------------------- | ---------------------------------------------- |
| **pdfplumber**   | `.pdf`                                                    | PDF files with headings or tables              |
| **pdfminer.six** | `.pdf`                                                    | PDF files with several columns                 |
| **pypdf**        | `.pdf`                                                    | Simple PDF files, or to get their images       |
| **python-docx**  | `.docx`                                                   | Word files. It uses the styles of the document |
| **unstructured** | `.docx`, `.pptx`, `.xlsx`, `.html`, `.md`, `.eml`, `.msg` | Presentations, web pages and emails            |
| **Plain text**   | `.txt`, `.md`, `.rst`, `.tex`, `.csv`                     | Text without format                            |

## 2. Load the file

1. Drag the file to the center, or select **Upload a file**.
2. If you want, change the **Document name** or choose a **Folder**.
3. Select **Upload**.

![The library-rules file ready to upload, with the options of the loader on the right](/img/app/data/en/doc-upload.webp)

The options on the right usually work as they are. In **pdfplumber**, turn on **Extract
tables** if your file has tables. In **pypdf** and **python-docx**, turn on **Extract
images** to keep the images too.

## 3. Check how it was read

![The document open, with its text in the center and its outline on the right](/img/app/data/en/doc-view.webp)

- **Document** shows the text page by page, and **Structure** shows it as a list of items.
- On the right, the **outline** has the headings. Select one to go to that part.
- **Open original** shows the file as it was, to compare.

If the headings are missing, the text is out of order or the paragraphs are cut, load the
file again with another loader. The one you chose cannot be changed afterwards.

:::note Scanned files
If the pages are photos, there is no text to read and the document will look empty. Load it
with **pypdf** and **Extract images** turned on. Then, in a notebook, use an **OCR** converter,
which reads the text inside the images.
:::

## 4. Explore the text

Documents also have **notebooks**. They work like [those of a dataset](/learn/tutorials/notebook):
on a copy, step by step, and without changing the original.

1. Select **New notebook** and then **Create notebook**.
2. In **Explore**, select **Top Terms**.
3. Leave all the items selected and select **Next**.
4. Leave the options as they are and select **Create explorer**.

![Notebook of the document, with a chart of its most used words](/img/app/data/en/doc-terms.webp)

The chart shows the words that appear the most, without common ones such as _the_ or _of_.
It gives you a quick idea of what a long document is about.

## 5. Prepare the text

The example has an email address. You are going to hide it, as you would do before sharing a
document with personal data.

1. In **Convert**, select **Regex Replace / Redact**.
2. Leave all the items selected and select **Next**.
3. In **Find**, choose **Email addresses**.
4. In **Replace with**, write `[EMAIL]`.
5. Select **Create converter**.

![Options of the converter, with Email addresses in Find and [EMAIL] in Replace with](/img/app/data/en/doc-redact.webp)

These are other converters for documents:

| To                                                   | Use                                    |
| ---------------------------------------------------- | -------------------------------------- |
| Fix words cut at the end of a line and extra spaces  | **Text Cleaner**                       |
| Remove very short items, or page headers and footers | **Item Filter**                        |
| Split long items into paragraphs or sentences        | **Text Splitter**                      |
| Keep only the text in some languages                 | **Language Filter**                    |
| Read the text inside the images                      | **OCR (Image to Text)**, **Surya OCR** |

Some tools use a model that has to be downloaded once. They have a download icon, and
selecting them starts the download.

## 6. Save the result

1. Select **Save as new document**.
2. Write a name. In the example, `library-rules-no-emails`.
3. Select **Save**.

![The new document, where the email address was replaced with [EMAIL]](/img/app/data/en/doc-result.webp)

The new document appears on the left, next to the original.

## What to do next

- Use the document in **Generative**, in a **Retrieval-Augmented Generation** session, to ask
  questions about it.
- See all the options of each loader in [Components](/components/dataloaders).
