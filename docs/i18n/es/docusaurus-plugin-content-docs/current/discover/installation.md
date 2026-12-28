---
title: Instalación
sidebar_label: Instalación
description: Instala dashAI con el instalador de escritorio, pip o Docker, usa una GPU y actualízalo.
---

# Instalación

Todo en dashAI se ejecuta en tu propio equipo. Hay tres formas de instalarlo:

| Opción                       | Recomendada para                                                               | GPU          |
| ---------------------------- | ------------------------------------------------------------------------------ | ------------ |
| **Instalador de escritorio** | La mayoría de los usuarios. Incluye Python y todas las dependencias.           | No, solo CPU |
| **pip**                      | Quienes trabajan con Python o quieren usar una GPU.                            | NVIDIA y AMD |
| **Docker**                   | Servidores y laboratorios de docencia, o quienes ya trabajan con contenedores. | NVIDIA       |

## Requisitos

| Requisito             | Instalador de escritorio                                                                                     | pip                                              |
| --------------------- | ------------------------------------------------------------------------------------------------------------ | ------------------------------------------------ |
| **Sistema operativo** | Windows 10 u 11 (x64), macOS 14 o superior con Apple Silicon, o Linux x64 con glibc 2.35 o superior y FUSE 2 | Windows x64, macOS con Apple Silicon o Linux x64 |
| **Procesador**        | x64 con AVX2 (Intel desde 2013, AMD Excavator o Zen+) o Apple Silicon                                        | x64 o Apple Silicon; no requiere AVX2            |
| **Python**            | Incluido                                                                                                     | 3.11 o superior; se recomienda 3.12              |
| **GPU**               | No se utiliza                                                                                                | Opcional: NVIDIA (CUDA) o AMD (ROCm)             |
| **Memoria**           | 8 GB; se recomiendan 16 GB para modelos de lenguaje locales y generación de imágenes                         | Igual                                            |

:::note Equipos Mac con procesador Intel
Las versiones actuales de dashAI no se pueden instalar en equipos Mac con
procesador Intel, ni con el instalador ni con pip, porque PyTorch ya no publica
paquetes para ellos.
:::

## Instalador de escritorio {#desktop-installer}

Descarga el archivo para tu sistema operativo desde la
[página de descarga](https://www.dash-ai.com/download) y sigue estos pasos.

### Windows

1. Ejecuta el archivo `.exe` que descargaste.
2. Si Windows muestra el mensaje "Windows protegió su PC", selecciona
   **Más información** y luego **Ejecutar de todas formas**. Aparece porque el
   instalador de Windows todavía no está firmado digitalmente.
3. Sigue los pasos del instalador y abre dashAI desde el menú Inicio.

### macOS

1. Abre el archivo `.dmg` que descargaste.
2. Arrastra dashAI a la carpeta **Aplicaciones**.
3. Abre dashAI desde **Aplicaciones**. La primera vez, macOS pide confirmar que
   quieres abrir una aplicación descargada de internet.

### Linux

Da permiso de ejecución al AppImage y ábrelo. Reemplaza `VERSION` por la
versión que descargaste:

```bash
chmod +x dashAI-VERSION-x64-linux.AppImage
./dashAI-VERSION-x64-linux.AppImage
```

## Instalación con pip {#installation-with-pip}

Se recomienda instalar dashAI dentro de un entorno virtual, para evitar conflictos
con otros paquetes.

### 1. Crear un entorno virtual

En Linux y macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

En Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 2. Instalar dashAI

```bash
pip install dashai
```

### 3. Abrir dashAI

```bash
dashai
```

La interfaz se abre en el navegador, en [http://localhost:8000](http://localhost:8000).
Para volver a abrir dashAI más adelante, activa el entorno y repite este comando.

## GPU y modelos de lenguaje {#gpu-and-language-models}

Esta sección aplica solo a la instalación con pip, y todos los comandos se ejecutan
con el entorno virtual activo. Es opcional: dashAI funciona en la CPU sin ninguno
de estos pasos.

### Aceleración por GPU {#gpu-acceleration}

Instala los controladores de tu tarjeta y luego reinstala PyTorch con la versión
que le corresponde.

Para tarjetas NVIDIA (CUDA 12.8):

```bash
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128 --force-reinstall --no-cache-dir
```

Para tarjetas AMD (ROCm 6.4, solo en Linux):

```bash
pip install torch torchvision --index-url https://download.pytorch.org/whl/rocm6.4 --force-reinstall --no-cache-dir
```

### Modelos de lenguaje en formato GGUF {#language-models-in-gguf-format}

Los modelos de lenguaje en formato GGUF, como Llama, Mistral o Qwen, necesitan
además el paquete `llama-cpp-python`, que no se instala junto con dashAI. Los
instaladores de escritorio ya lo incluyen.

Para ejecutarlos en la CPU, en Windows y Linux:

```bash
pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
```

En macOS:

```bash
pip install llama-cpp-python==0.3.29 --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
```

Para ejecutarlos en la GPU, el paquete se debe compilar para tu tarjeta. Los
requisitos y comandos están en el
[README del repositorio](https://github.com/DashAISoftware/DashAI#build-tools-for-gpu-llama-cpp).

## Docker

Las imágenes se construyen a partir del repositorio, por lo que primero hay que
clonarlo:

```bash
git clone https://github.com/DashAISoftware/DashAI.git
cd DashAI
```

Imagen para CPU:

```bash
docker build -t dashai .
docker run -p 127.0.0.1:8000:8000 -v dashai-data:/root/.DashAI dashai
```

Imagen para GPU NVIDIA:

```bash
docker build -t dashai:cuda -f Dockerfile.cuda .
docker run --gpus all -p 127.0.0.1:8000:8000 -v dashai-data:/root/.DashAI dashai:cuda
```

Luego abre [http://localhost:8000](http://localhost:8000) en el navegador. La
opción `-v` conserva tus datos en un volumen aunque se elimine el contenedor. La
imagen para NVIDIA también necesita los controladores de la tarjeta y el
[NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html).

Para abrir dashAI desde otros computadores, publica el puerto en todas las
interfaces (`-p 8000:8000`) y agrega el nombre o la dirección IP del servidor a
la opción `ALLOWED_HOSTS`, por ejemplo `-e ALLOWED_HOSTS=localhost,192.168.1.50`.
La API no tiene inicio de sesión, así que lee antes las
[notas de seguridad del README](https://github.com/DashAISoftware/DashAI#security). Si un
proxy inverso cambia el encabezado `Host`, agrega también a `CORS_ALLOWED_ORIGINS`
la dirección que abren los usuarios, o dashAI rechaza sus cambios.

## Actualizar dashAI {#updating-dashai}

Cuando hay una versión nueva, dashAI avisa. Tus datasets, sesiones y modelos se
conservan al actualizar.

- **Instalador de escritorio:** descarga e instala la versión nueva desde la ventana
  **Actualizaciones** de dashAI, o descárgala otra vez desde la
  [página de descarga](https://www.dash-ai.com/download).
- **pip:** con el entorno activo, ejecuta `pip install --upgrade dashai`.
- **Docker:** actualiza el repositorio con `git pull` y construye la imagen otra vez.

## Dónde se guardan tus datos {#where-your-data-is-stored}

Los datasets, modelos entrenados y resultados se guardan en la carpeta `.DashAI`,
dentro de tu carpeta de usuario (`~/.DashAI`). Con la instalación mediante pip,
puedes elegir otra ubicación al abrir dashAI:

```bash
dashai --local-path /ruta/a/la/carpeta
```

## Problemas frecuentes {#common-problems}

**La aplicación se cierra con el mensaje "Illegal instruction".** El procesador no
es compatible con AVX2, que los instaladores de escritorio requieren. Usa la
instalación con pip; en procesadores muy antiguos también podría fallar.

**El AppImage no se abre porque falta FUSE.** Instala FUSE 2 o ejecuta el archivo
sin él:

```bash
./dashAI-VERSION-x64-linux.AppImage --appimage-extract-and-run
```

**DashAI no usa la GPU.** Los instaladores de escritorio funcionan solo en la CPU.
Usa la instalación con pip y sigue los pasos de
[Aceleración por GPU](#gpu-acceleration).

Si el problema continúa, revisa las
[preguntas frecuentes](https://www.dash-ai.com/faq) o
[abre un issue en GitHub](https://github.com/DashAISoftware/DashAI/issues).
