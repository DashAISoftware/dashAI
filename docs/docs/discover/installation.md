---
title: Installation
sidebar_label: Installation
description: Install dashAI with the desktop installer, pip or Docker, use a GPU and update it.
---

# Installation

Everything in dashAI runs on your own computer. There are three ways to install it:

| Option                | Recommended for                                                       | GPU            |
| --------------------- | --------------------------------------------------------------------- | -------------- |
| **Desktop installer** | Most users. Python and all dependencies are included.                 | No, CPU only   |
| **pip**               | Users who work with Python or want to use a GPU.                      | NVIDIA and AMD |
| **Docker**            | Servers and teaching labs, or users who already work with containers. | NVIDIA         |

## Requirements

| Requirement          | Desktop installer                                                                                            | pip                                               |
| -------------------- | ------------------------------------------------------------------------------------------------------------ | ------------------------------------------------- |
| **Operating system** | Windows 10 or 11 (x64), macOS 14 or later on Apple Silicon, or Linux x64 with glibc 2.35 or later and FUSE 2 | Windows x64, macOS on Apple Silicon, or Linux x64 |
| **Processor**        | x64 with AVX2 (Intel since 2013, AMD Excavator or Zen+) or Apple Silicon                                     | x64 or Apple Silicon; AVX2 is not required        |
| **Python**           | Included                                                                                                     | 3.11 or later; 3.12 is recommended                |
| **GPU**              | Not used                                                                                                     | Optional: NVIDIA (CUDA) or AMD (ROCm)             |
| **Memory**           | 8 GB; 16 GB is recommended for local language models and image generation                                    | Same                                              |

:::note Macs with an Intel processor
Current versions of dashAI cannot be installed on Intel Macs, either with the
installer or with pip, because PyTorch no longer publishes packages for them.
:::

## Desktop installer

Download the file for your operating system from the
[download page](https://www.dash-ai.com/download) and follow the steps below.

### Windows

1. Run the `.exe` file you downloaded.
2. If Windows shows the message "Windows protected your PC", select **More info**
   and then **Run anyway**. It appears because the Windows installer is not
   digitally signed yet.
3. Follow the installer steps and open dashAI from the Start menu.

### macOS

1. Open the `.dmg` file you downloaded.
2. Drag dashAI to the **Applications** folder.
3. Open dashAI from **Applications**. The first time, macOS asks you to confirm
   that you want to open an application downloaded from the internet.

### Linux

Make the AppImage executable and run it. Replace `VERSION` with the version
you downloaded:

```bash
chmod +x dashAI-VERSION-x64-linux.AppImage
./dashAI-VERSION-x64-linux.AppImage
```

## Installation with pip

Installing dashAI inside a virtual environment is recommended, to avoid conflicts
with other packages.

### 1. Create a virtual environment

On Linux and macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

On Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 2. Install dashAI

```bash
pip install dashai
```

### 3. Start dashAI

```bash
dashai
```

The interface opens in the browser at [http://localhost:8000](http://localhost:8000).
To start dashAI again later, activate the environment and repeat this command.

## GPU and language models

This section applies only to the pip installation, and every command must be run
with the virtual environment active. It is optional: dashAI works on the CPU
without any of these steps.

### GPU acceleration

Install the drivers of your card and then reinstall PyTorch with the build that
matches it.

For NVIDIA cards (CUDA 12.8):

```bash
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128 --force-reinstall --no-cache-dir
```

For AMD cards (ROCm 6.4, Linux only):

```bash
pip install torch torchvision --index-url https://download.pytorch.org/whl/rocm6.4 --force-reinstall --no-cache-dir
```

### Language models in GGUF format

Language models in GGUF format, such as Llama, Mistral or Qwen, also need the
`llama-cpp-python` package, which is not installed with dashAI. The desktop
installers already include it.

To run them on the CPU, on Windows and Linux:

```bash
pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
```

On macOS:

```bash
pip install llama-cpp-python==0.3.29 --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
```

To run them on the GPU, the package has to be compiled for your card. The
requirements and commands are in the
[README of the repository](https://github.com/DashAISoftware/DashAI#build-tools-for-gpu-llama-cpp).

## Docker

The images are built from the repository, so it has to be cloned first:

```bash
git clone https://github.com/DashAISoftware/DashAI.git
cd DashAI
```

CPU image:

```bash
docker build -t dashai .
docker run -p 127.0.0.1:8000:8000 -v dashai-data:/root/.DashAI dashai
```

NVIDIA GPU image:

```bash
docker build -t dashai:cuda -f Dockerfile.cuda .
docker run --gpus all -p 127.0.0.1:8000:8000 -v dashai-data:/root/.DashAI dashai:cuda
```

Then open [http://localhost:8000](http://localhost:8000) in the browser. The
`-v` option keeps your data in a volume when the container is removed. The NVIDIA
image also needs the card drivers and the
[NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html).

To open dashAI from other computers, publish the port on every interface
(`-p 8000:8000`) and add the server's name or IP address to the `ALLOWED_HOSTS`
setting, for example `-e ALLOWED_HOSTS=localhost,192.168.1.50`. The API has no
login, so read the [security notes in the README](https://github.com/DashAISoftware/DashAI#security)
before doing it. If a reverse proxy changes the `Host` header, also add the address
users open to `CORS_ALLOWED_ORIGINS`, or dashAI refuses their changes.

## Updating dashAI

When a new version is available, dashAI lets you know. Your datasets,
sessions and models are kept when updating.

- **Desktop installer:** download and install the new version from the
  **Updates** window inside dashAI, or download it again from the
  [download page](https://www.dash-ai.com/download).
- **pip:** with the environment active, run `pip install --upgrade dashai`.
- **Docker:** update the repository with `git pull` and build the image again.

## Where your data is stored

Datasets, trained models and results are stored in the `.DashAI` folder inside
your user folder (`~/.DashAI`). With the pip installation, you can choose another
location when starting dashAI:

```bash
dashai --local-path /path/to/folder
```

## Common problems

**The application closes with the message "Illegal instruction".** The processor
does not support AVX2, which the desktop installers require. Use the pip
installation instead; it may still fail on very old processors.

**The AppImage does not open because FUSE is missing.** Install FUSE 2 or run the
file without it:

```bash
./dashAI-VERSION-x64-linux.AppImage --appimage-extract-and-run
```

**DashAI does not use the GPU.** The desktop installers work only on the CPU. Use
the pip installation and follow the steps in
[GPU acceleration](#gpu-acceleration).

If the problem continues, see the
[frequently asked questions](https://www.dash-ai.com/faq) or
[open an issue on GitHub](https://github.com/DashAISoftware/DashAI/issues).
