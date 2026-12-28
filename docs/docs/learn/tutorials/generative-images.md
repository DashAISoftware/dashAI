---
title: Generate Images
sidebar_label: Generate images
description: Create images from a description in dashAI, or use one of your own images as a guide.
---

# Generate Images

DashAI can create images from a description, or use one of your images as a guide. The steps are the
same as to [chat with a model](/learn/tutorials/generative); this guide explains what changes.

:::warning They need a powerful computer
Image models take up between 19 and 70 GB of disk space, and an NVIDIA graphics card is recommended.
Without one, each image can take a very long time.
:::

## Create an image from a description

1. In **Generative**, select **Model inference** and open **Text to Image**.
2. Download a model and select it. Check that its size fits on your disk.
3. Select **Next**, write a name and select **Create a session**.
4. Describe the image and press Enter.

![List of models that create images, with the size of each one](/img/app/generative/en/image-models.webp)

A good description says what is in the image, how it looks and in what style. For example: _A small
library with large windows, morning light, watercolor_. Some models only understand English well.

:::note Models with a key
Those with a key icon, such as Stable Diffusion 3, ask for a free Hugging Face account. Accept the
conditions on the page of the model, create an access key in your account and paste it in
**Credentials**, in the bar on the left.
:::

## Use an image as a guide

The models in **ControlNet Image Generation** keep something from an image of yours, and create the
rest from your description. Attach the image with the clip button before sending the message.

| Model                          | What it keeps from your image    |
| ------------------------------ | -------------------------------- |
| **SDXL Canny ControlNet**      | The sharp outlines               |
| **SD 1.5 HED ControlNet**      | The soft outlines, like a sketch |
| **SD 1.5 Depth ControlNet**    | What is near and what is far     |
| **SD 1.5 OpenPose ControlNet** | The posture of the people        |

You can use a normal photo: dashAI extracts the outlines, depth or posture from it.

## Improve the result

| Setting                       | What it does                                                                               |
| ----------------------------- | ------------------------------------------------------------------------------------------ |
| **Number of inference steps** | How many times the image is refined. More steps can add detail, but take longer            |
| **Guidance scale**            | How closely it follows your description. If it is very high, the image can look artificial |
| **Negative prompt**           | What you do not want to appear, such as _text, blurry_                                     |
| **Width** and **Height**      | The size in pixels. They must be multiples of 8, such as 512, 768 or 1024                  |
| **Seed**                      | With a fixed number you can repeat an image and change only one thing                      |

Not all models have all the settings. Start with the values they come with and change one at a time.

:::tip It runs out of memory
Reduce the **Width** and **Height** first. If that is not enough, try another **GPU memory mode**.
:::

## What to do next

- See every model and its settings in [Generative models](/components/generativemodels).
