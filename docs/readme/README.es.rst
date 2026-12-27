**Idiomas:** `English <../../README.rst>`_ | Español | `Português <README.pt.rst>`_

*Esta es una traducción de las secciones de instalación y uso del*
`README en inglés <../../README.rst>`_ *(dashAI 0.11.0). Si hay diferencias,
vale la versión en inglés.*


============
dashAI
============

.. image:: https://img.shields.io/pypi/v/dashai.svg
        :target: https://pypi.python.org/pypi/dashai

.. image:: https://readthedocs.org/projects/dashai/badge/?version=latest
        :target: https://docs.dash-ai.com/
        :alt: Documentation Status


Una caja de herramientas gráfica para entrenar, evaluar y desplegar modelos de
IA de última generación

.. image:: ../../images/dashai-logo.svg
   :alt: dashAI Logo

Requisitos
==========

.. list-table::
   :header-rows: 1
   :widths: 20 40 40

   * -
     - Instaladores de escritorio
     - Instalación desde PyPI / desde el código fuente
   * - **Sistema operativo**
     - Windows 10/11 x64, macOS 14+ en Apple Silicon (sin versión para Mac Intel),
       Linux x64 con glibc 2.35 o superior y FUSE 2
     - Windows, macOS o Linux x64
   * - **CPU**
     - x86_64 **con AVX2** (Intel Haswell 2013+, AMD Excavator / Zen+) o
       Apple Silicon
     - x86_64 o Apple Silicon, AVX2 no es obligatorio
   * - **Python**
     - Nada que instalar: los instaladores incluyen su propio Python 3.12
     - Lo instalas tú: Python 3.11 o superior (3.12 recomendado)

Instaladores de escritorio (Windows / macOS / Linux)
====================================================

La forma más fácil de empezar. Con cada versión se publican instaladores de
escritorio listos para usar. Funcionan **solo con CPU** e incluyen todo lo
necesario, así que no hace falta instalar Python ni configurar nada más.

Descarga el archivo que corresponde a tu sistema desde la
`última versión <https://github.com/DashAISoftware/DashAI/releases/latest>`_:

* **Windows (x64):** ``dashAI-<version>-x64-windows.exe``
* **macOS (Apple Silicon):** ``dashAI-<version>-arm-osx.dmg``
* **Linux (x64):** ``dashAI-<version>-x64-linux.AppImage``

En Windows y macOS, ejecuta el instalador, abre dashAI y la interfaz gráfica se
inicia automáticamente.

En Linux, dale permisos de ejecución al AppImage y ejecútalo:

.. code:: bash

    $ chmod +x dashAI-<version>-x64-linux.AppImage
    $ ./dashAI-<version>-x64-linux.AppImage

El AppImage incluye su propio Python, así que no hay que instalar nada. Necesita
glibc 2.35 o superior (Ubuntu 22.04+, Debian 12+, Fedora 36+ y la mayoría de las
distribuciones desde 2022) y FUSE 2 para montarse. Si no tienes FUSE, ejecútalo
con ``./dashAI-<version>-x64-linux.AppImage --appimage-extract-and-run``.

Al abrirlo con doble clic, el AppImage muestra una ventana de terminal con los
logs del servidor. Para eso necesita un emulador de terminal, que todos los
escritorios estándar (GNOME, KDE, XFCE y otros) ya traen, por lo que no hay que
configurar nada. En un sistema mínimo sin emulador de terminal la ventana de
logs se omite, pero la aplicación igual se inicia y abre el navegador.

**Nota:** los instaladores de escritorio traen PyTorch y ``llama-cpp-python``
solo para CPU. Para aceleración por GPU NVIDIA (CUDA) o AMD (ROCm), usa la
instalación con pip que se describe más abajo.

**Nota:** los instaladores necesitan una CPU con AVX2 (Intel 2013+, AMD
Excavator / Zen+). Las bibliotecas nativas incluidas, PyTorch y la ``libggml``
que viene dentro de ``llama-cpp-python``, están compiladas para esa instrucción,
y en hardware más antiguo la primera que se importe termina el proceso con
``Illegal instruction``. En ese caso, clona el repositorio e instala desde el
código fuente, lo que descarga wheels que funcionan en CPU más antiguas (puede
fallar igual si la CPU es muy antigua, pero vale la pena intentarlo).


Instalación (PyPI)
==================

dashAI necesita Python 3.11 o superior. Recomendamos instalarlo dentro de un
entorno aislado para evitar conflictos con otros paquetes. La forma más rápida
es con `uv <https://docs.astral.sh/uv/getting-started/installation/>`_
(recomendado, incluso instala Python por ti); si prefieres el clásico
``venv``/``conda`` con ``pip``, funciona exactamente igual.

**Atajo:** si solo quieres usar dashAI como aplicación, con la compilación de
PyTorch por defecto para tu plataforma, uv puede instalarlo en su propio entorno
aislado y dejar el comando ``dashai`` en tu PATH con una sola línea:

.. code:: bash

    $ uv tool install dashai

Para aceleración por GPU, una instalación liviana solo para CPU o soporte de
LLM (GGUF), sigue los pasos de más abajo.

Al instalar dashAI también se instala PyTorch con la compilación por defecto
para tu plataforma, que funciona en CPU sin configurar nada. Para habilitar la
aceleración por GPU (NVIDIA CUDA o AMD ROCm), o para forzar una compilación solo
para CPU, reinstala PyTorch desde el índice correspondiente como se muestra en
el paso 3. ``llama-cpp-python`` es necesario para ejecutar modelos LLM (GGUF /
Llama, Mistral, Qwen y similares) dentro de la aplicación, pero nunca se instala
automáticamente, así que instálalo en el paso 3 si necesitas esos modelos.


1. Crea un entorno
------------------

**Cualquier sistema operativo (uv, recomendado)**

.. code:: bash

    $ uv venv --python 3.12
    $ source .venv/bin/activate          # Windows: .venv\Scripts\activate

**Linux / macOS (venv)**

.. code:: bash

    $ python3 -m venv .venv
    $ source .venv/bin/activate

**Windows (venv, PowerShell)**

.. code:: powershell

    > python -m venv .venv
    > .venv\Scripts\Activate.ps1

**Cualquier sistema operativo (conda)**

.. code:: bash

    $ conda create -n dashai python=3.12
    $ conda activate dashai


2. Instala dashAI
-----------------

Con el entorno activo:

.. code:: bash

    $ uv pip install dashai

    # o, con pip:
    $ pip install dashai


3. Elige una compilación de PyTorch y (opcional) llama-cpp
----------------------------------------------------------

Este paso es opcional en CPU (el paso 2 ya instaló un PyTorch que funciona).
Ejecuta la sección que corresponda a tu hardware para elegir una compilación
específica.

Todos los comandos ``pip install`` de más abajo también se pueden ejecutar como
``uv pip install`` con las mismas opciones: el resultado es el mismo, solo que
más rápido.

Solo CPU (Linux / macOS / Windows)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

En Linux, el PyTorch por defecto trae la compilación completa con CUDA, que es
pesada; reinstálalo desde el índice de CPU si quieres una instalación más
liviana solo para CPU:

.. code:: bash

    $ pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu --force-reinstall --no-cache-dir

    # Opcional, para modelos GGUF / Llama (wheel precompilado para CPU, sin herramientas de compilación):
    $ pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu --force-reinstall --no-cache-dir

GPU NVIDIA (CUDA 12.8)
~~~~~~~~~~~~~~~~~~~~~~

.. code:: bash

    # Torch CUDA 12.8 (wheels precompilados)
    $ pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128 --force-reinstall --no-cache-dir

    # Llama compilado con offload a CUDA (requiere herramientas de compilación, ver más abajo)
    $ pip install llama-cpp-python -C cmake.args="-DGGML_CUDA=on" --force-reinstall --no-cache-dir --verbose

GPU AMD (ROCm 6.4)
~~~~~~~~~~~~~~~~~~

.. code:: bash

    # Torch ROCm (wheels precompilados)
    $ pip install torch torchvision --index-url https://download.pytorch.org/whl/rocm6.4 --force-reinstall --no-cache-dir

    # Llama compilado con offload a HIP/ROCm (requiere herramientas de compilación, ver más abajo)
    $ pip install llama-cpp-python -C cmake.args="-DGGML_HIP=on" --force-reinstall --no-cache-dir --verbose


Herramientas de compilación para llama-cpp con GPU
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Los comandos ``-C cmake.args=...`` de arriba compilan ``llama-cpp-python`` desde
el código fuente. Necesitan:

* `CMake <https://cmake.org/>`_ (necesario para dirigir la compilación)
* Un compilador de C:

  * **Linux:** ``gcc`` o ``clang``
  * **Windows:** Visual Studio (herramientas de compilación de C++ / MSVC) o MinGW
  * **macOS:** Xcode

* **NVIDIA (CUDA):** los drivers de NVIDIA y el NVIDIA CUDA Toolkit. Usa la
  versión ``>=12.8`` para que funcionen las GPU de la serie RTX 5000.
* **AMD (ROCm):** el SDK de ROCm / HIP y los drivers de AMD.

Si quieres saltarte la compilación, hay wheels precompilados de
``llama-cpp-python`` para CPU y CUDA:

.. code:: bash

    $ pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu --force-reinstall --no-cache-dir
    $ pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/<cuda-version> --force-reinstall --no-cache-dir

Reemplaza ``<cuda-version>`` por la etiqueta de tu versión de CUDA. Se publican
wheels precompilados para ``cu118``, ``cu121``, ``cu122``, ``cu123``, ``cu124``,
``cu125``, ``cu130`` y ``cu132`` (por ejemplo, ``cu124``). Revisa la
`documentación de instalación de llama-cpp-python <https://llama-cpp-python.readthedocs.io/en/latest/>`_
para ver los wheels disponibles y otras opciones de backend.


4. Ejecuta dashAI
-----------------

Inicia el servidor y la interfaz gráfica con:

.. code:: bash

    $ dashai

Luego abre `http://localhost:8000/ <http://localhost:8000/>`_ en tu navegador
para acceder a la interfaz gráfica de dashAI.


Docker
======

dashAI también puede ejecutarse dentro de un contenedor. En la raíz del
repositorio hay dos Dockerfiles.

Imagen para CPU
---------------

``Dockerfile`` construye una imagen solo para CPU (PyTorch para CPU).
Constrúyela y ejecútala con:

.. code:: bash

    $ docker build -t dashai .
    $ docker run -p 8000:8000 dashai

Imagen para GPU NVIDIA (CUDA)
-----------------------------

``Dockerfile.cuda`` construye una imagen con soporte de CUDA (PyTorch para CUDA
12.8 y ``llama-cpp-python`` compilado con offload a CUDA). Constrúyela y
ejecútala con:

.. code:: bash

    $ docker build -t dashai:cuda -f Dockerfile.cuda .
    $ docker run --gpus all -p 8000:8000 dashai:cuda

Luego abre `http://localhost:8000/ <http://localhost:8000/>`_ en tu navegador.

Para pasar la GPU del host al contenedor con ``--gpus all`` necesitas los
drivers de NVIDIA y el runtime que conecta la GPU con Docker. La forma de
obtener ese runtime depende de tu configuración:

* **Docker nativo en Linux:** instala el
  `NVIDIA Container Toolkit <https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html>`_
  en el host.
* **Docker Desktop (Windows / macOS):** el runtime de GPU viene incluido en el
  backend WSL 2, así que solo tienes que instalar el driver de NVIDIA en Windows
  y habilitar el backend WSL 2. Revisa la
  `documentación de GPU de Docker Desktop <https://docs.docker.com/desktop/features/gpu/>`_.
* **Docker Engine dentro de una distribución WSL 2 (sin Docker Desktop):**
  instala el NVIDIA Container Toolkit dentro de la distribución WSL, siguiendo
  la `guía de CUDA en WSL <https://docs.nvidia.com/cuda/wsl-user-guide/index.html>`_.

Seguridad
---------

La API de dashAI no tiene inicio de sesión propio. La aplicación de escritorio
solo escucha en ``127.0.0.1``, pero dentro de un contenedor dashAI escucha en
todas las interfaces (``DASHAI_HOST=0.0.0.0``), así que cualquiera que pueda
llegar al puerto publicado tiene control total de esa instancia: sus datasets,
modelos y credenciales guardadas.

* **Uso local:** publica el puerto solo en tu propia máquina, para que nada más
  en la red pueda llegar a él:

  .. code:: bash

      $ docker run -p 127.0.0.1:8000:8000 dashai

* **Acceso desde otras máquinas:** dashAI solo responde a solicitudes dirigidas
  a ``localhost`` o ``127.0.0.1``. Agrega el nombre o la IP que usas para llegar
  al servidor con ``ALLOWED_HOSTS``, y pon el contenedor detrás de un proxy
  inverso que exija autenticación:

  .. code:: bash

      $ docker run -p 8000:8000 -e ALLOWED_HOSTS=localhost,dashai.example.org dashai

  ``docker-compose.demo.yml`` lee la misma lista desde la variable
  ``DASHAI_ALLOWED_HOSTS``:

  .. code:: bash

      $ DASHAI_ALLOWED_HOSTS=localhost,dashai.example.org docker compose -f docker-compose.demo.yml up

* **Llamar a la API desde scripts:** cada solicitud a la API debe llevar un
  secreto que dashAI genera en cada inicio. Los navegadores lo reciben
  automáticamente en una cookie al abrir la aplicación, así que nada cambia para
  quienes usan la interfaz. Los scripts y otros clientes que no son navegadores
  necesitan un valor fijo: define ``API_TOKEN`` y envíalo en un encabezado
  ``Authorization``:

  .. code:: bash

      $ docker run -p 127.0.0.1:8000:8000 -e API_TOKEN=change-me dashai
      $ curl -H "Authorization: Bearer change-me" http://localhost:8000/api/v1/dataset/

  Trata ``API_TOKEN`` como una contraseña: cualquiera que lo tenga puede usar la
  API.


Datasets de prueba
==================

Algunos datasets que puedes usar para probar dashAI están disponibles `aquí <https://github.com/DashAISoftware/DashAI_Datasets>`_.


Opciones de línea de comandos
=============================

**Definir la ruta de ejecución local**

Con la opción `--local-path` (alias `-lp`) puedes definir dónde guarda dashAI
sus archivos locales, como datasets, experimentos, ejecuciones y otros.
El siguiente ejemplo muestra cómo usar la carpeta local `.DashAI`:

.. code:: bash

    $ python -m DashAI --local-path "~/.DashAI"


**Definir el nivel de logging**

Con el parámetro `--logging-level` (alias `-ll`) puedes definir el nivel de
logging del servidor backend de dashAI.

.. code:: bash

    $ python -m DashAI --logging-level INFO

Los niveles disponibles son: `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`.

Ten en cuenta que `--logging-level` no solo afecta a los loggers de dashAI,
sino también a los de datasets (que quedan en el mismo nivel que dashAI) y a
los de SQLAlchemy (que solo se activan cuando el nivel es DEBUG).


**Desactivar la apertura automática del navegador**

Por defecto, dashAI abre una ventana del navegador apuntando a la aplicación
después de iniciar. Si prefieres desactivar ese comportamiento, usa la opción
`--no-browser` (alias `-nb`):

.. code:: bash

    $ python -m DashAI --no-browser


**Ver las opciones disponibles**

Puedes ver todas las opciones disponibles con el comando:

.. code:: bash

    $ python -m DashAI --help


Desarrollo y agradecimientos
============================

Las instrucciones para quienes quieran contribuir (entorno de frontend y
backend, migraciones de base de datos y tests) se mantienen solo en inglés, en
la sección `Development <../../README.rst#development>`_ del README principal.

La lista de instituciones que colaboran con el proyecto está en
`Acknowledgments <../../README.rst#acknowledgments>`_.
