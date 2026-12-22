**Idiomas:** `English <../../README.rst>`_ | `Español <README.es.rst>`_ | Português

*Esta é uma tradução das seções de instalação e uso do*
`README em inglês <../../README.rst>`_ *(dashAI 0.11.0). Em caso de divergência,
vale a versão em inglês.*


============
dashAI
============

.. image:: https://img.shields.io/pypi/v/dashai.svg
        :target: https://pypi.python.org/pypi/dashai

.. image:: https://readthedocs.org/projects/dashai/badge/?version=latest
        :target: https://docs.dash-ai.com/
        :alt: Documentation Status


Uma toolbox gráfica para treinar, avaliar e implantar modelos de IA de ponta

.. image:: ../../images/dashai-logo.svg
   :alt: dashAI Logo

Requisitos
============

.. list-table::
   :header-rows: 1
   :widths: 20 40 40

   * -
     - Instaladores desktop
     - Instalação via PyPI / a partir do código-fonte
   * - **Sistema operacional**
     - Windows 10/11 x64, macOS 14+ em Apple Silicon (sem compilação para Mac Intel),
       Linux x64 com glibc 2.35 ou superior e FUSE 2
     - Windows, macOS ou Linux x64
   * - **CPU**
     - x86_64 **com AVX2** (Intel Haswell 2013+, AMD Excavator / Zen+) ou
       Apple Silicon
     - x86_64 ou Apple Silicon, AVX2 não obrigatório
   * - **Python**
     - Nada para instalar: os instaladores já incluem seu próprio Python 3.12
     - Instalação manual: Python 3.11 ou superior (3.12 recomendado)

Instaladores desktop (Windows / macOS / Linux)
==============================================

A maneira mais fácil de começar. Os instaladores desktop, prontos para uso, são publicados a cada nova versão. Eles funcionam apenas em CPU e já incluem tudo o que você precisa, dispensando a instalação do Python ou qualquer configuração extra.

Baixe o arquivo correspondente ao seu sistema na
`versão mais recente <https://github.com/DashAISoftware/DashAI/releases/latest>`_:

- **Windows (x64):** ``dashAI-<version>-x64-windows.exe``
- **macOS (Apple Silicon):** ``dashAI-<version>-arm-osx.dmg``
- **Linux (x64):** ``dashAI-<version>-x64-linux.AppImage``

No Windows e no macOS, execute o instalador, abra o dashAI e a interface
gráfica será iniciada automaticamente.

No Linux, torne o AppImage executável e rode o arquivo:

.. code:: bash

    $ chmod +x dashAI-<version>-x64-linux.AppImage
    $ ./dashAI-<version>-x64-linux.AppImage

O AppImage já inclui seu próprio Python, então nada precisa ser instalado. Ele
exige glibc 2.35 ou superior (Ubuntu 22.04+, Debian 12+, Fedora 36+ e a maioria
das distribuições a partir de 2022) e FUSE 2 para ser montado. Caso o FUSE não
esteja instalado, execute com ``./dashAI-<version>-x64-linux.AppImage --appimage-extract-and-run``.

Ao receber um clique duplo, o AppImage abre uma janela de terminal para exibir
os logs do servidor. Isso requer um emulador de terminal, que todo desktop padrão (GNOME, KDE, XFCE e outros) já oferece, sem necessidade de
configuração. Em sistemas minimalistas sem emulador de terminal, a janela de
logs é ignorada, mas o aplicativo inicia e abre o navegador normalmente.

**Nota:** os instaladores desktop vêm com PyTorch e ``llama-cpp-python``
compilados apenas para CPU. Para aceleração por GPU NVIDIA (CUDA) ou AMD
(ROCm), utilize a instalação via pip abaixo.

**Nota:** os instaladores exigem uma CPU com suporte a AVX2 (Intel 2013+, AMD
Excavator / Zen+). As bibliotecas nativas incluídas, o PyTorch e a ``libggml``
empacotada dentro do ``llama-cpp-python``, são compiladas para essa instrução;
em um hardware mais antigo, a primeira delas que for importada encerra o processo
com o erro ``Illegal instruction``. Nesse caso, clone o repositório e instale a
partir do código-fonte, o que baixa pacotes (*wheels*) compatíveis com CPUs
mais antigas (ainda pode falhar se a CPU for muito antiga, mas vale a
tentativa).


Instalação (PyPI)
=================

O dashAI exige Python 3.11 ou superior. Recomendamos fortemente instalá-lo em
um ambiente isolado para evitar conflitos com outros pacotes. A maneira mais
rápida de fazer isso é com o `uv <https://docs.astral.sh/uv/getting-started/installation/>`_
(recomendado, pois ele até instala o Python para você); os tradicionais
``venv``/``conda`` com ``pip`` funcionam exatamente da mesma forma, se você
preferir.

**Atalho:** se você quer apenas usar o dashAI como um aplicativo com a compilação padrão do PyTorch para a sua plataforma, o uv pode instalá-lo em seu próprio
ambiente isolado e adicionar o comando ``dashai`` ao seu PATH em uma única linha:

.. code:: bash

    $ uv tool install dashai

Para aceleração por GPU, uma instalação leve apenas para CPU (*CPU-slim*) ou
suporte a LLMs (GGUF), siga os passos abaixo.

A instalação do dashAI também instala o PyTorch com a compilação padrão para a
sua plataforma, que funciona imediatamente em CPU. Para habilitar aceleração por
GPU (NVIDIA CUDA ou AMD ROCm) ou forçar uma compilação apenas para CPU,
reinstale o PyTorch a partir do índice correspondente, conforme mostrado no
passo 3. O pacote ``llama-cpp-python`` é necessário para executar modelos LLM
(GGUF / Llama, Mistral, Qwen e similares) dentro do aplicativo, mas nunca é
instalado automaticamente; portanto, instale-o no passo 3 caso precise desses
modelos.


1. Crie um ambiente
-------------------

**Qualquer OS (uv, recomendado)**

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

**Qualquer OS (conda)**

.. code:: bash

    $ conda create -n dashai python=3.12
    $ conda activate dashai


2. Instale o dashAI
-------------------

Com o ambiente ativo:

.. code:: bash

    $ uv pip install dashai

    # ou, com o pip tradicional:
    $ pip install dashai


3. Selecione uma compilação do PyTorch e (opcional) llama-cpp
-------------------------------------------------------------

Este passo é opcional em CPU (o passo 2 já instalou um PyTorch funcional). Execute a seção abaixo correspondente ao seu hardware para escolher
uma compilação específica.

Todos os comandos ``pip install`` abaixo também podem ser executados como
``uv pip install`` com os mesmos parâmetros (*flags*): o resultado é o mesmo,
apenas mais rápido.

Apenas CPU (Linux / macOS / Windows)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

No Linux, o PyTorch padrão instala a compilação completa com CUDA (mais
pesada); reinstale a partir do índice de CPU se quiser uma instalação menor
apenas para CPU:

.. code:: bash

    $ pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu --force-reinstall --no-cache-dir

    # Opcional, para modelos GGUF / Llama (wheel pré-compilada para CPU, sem ferramentas de compilação):
    $ pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu --force-reinstall --no-cache-dir

GPU NVIDIA (CUDA 12.8)
~~~~~~~~~~~~~~~~~~~~~~

.. code:: bash

    # Torch CUDA 12.8 (wheels pré-compiladas)
    $ pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128 --force-reinstall --no-cache-dir

    # Llama compilado com offload CUDA (requer ferramentas de compilação, veja abaixo)
    $ pip install llama-cpp-python -C cmake.args="-DGGML_CUDA=on" --force-reinstall --no-cache-dir --verbose

GPU AMD (ROCm 6.4)
~~~~~~~~~~~~~~~~~~

.. code:: bash

    # Torch ROCm (wheels pré-compiladas)
    $ pip install torch torchvision --index-url https://download.pytorch.org/whl/rocm6.4 --force-reinstall --no-cache-dir

    # Llama compilado com offload HIP/ROCm (requer ferramentas de compilação, veja abaixo)
    $ pip install llama-cpp-python -C cmake.args="-DGGML_HIP=on" --force-reinstall --no-cache-dir --verbose


Ferramentas de compilação para GPU llama-cpp
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Os comandos ``-C cmake.args=...`` acima compilam o ``llama-cpp-python`` a
partir do código-fonte. Eles exigem:

- `CMake <https://cmake.org/>`_ (necessário para conduzir a compilação)
- Um compilador C:

  - **Linux:** ``gcc`` ou ``clang``
  - **Windows:** Visual Studio (ferramentas de compilação C++ / MSVC) ou MinGW
  - **macOS:** Xcode

- **NVIDIA (CUDA):** drivers NVIDIA e o NVIDIA CUDA Toolkit. Utilize a versão
  ``>=12.8`` para o funcionamento de GPUs da série RTX 5000.
- **AMD (ROCm):** o SDK ROCm / HIP e drivers AMD.

Se quiser pular a compilação, há *wheels* pré-compiladas do
``llama-cpp-python`` disponíveis para CPU e CUDA:

.. code:: bash

    $ pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu --force-reinstall --no-cache-dir
    $ pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/<cuda-version> --force-reinstall --no-cache-dir

Substitua ``<cuda-version>`` pela tag correspondente ao seu CUDA. As *wheels*
pré-compiladas são publicadas para ``cu118``, ``cu121``, ``cu122``, ``cu123``,
``cu124``, ``cu125``, ``cu130`` e ``cu132`` (por exemplo, ``cu124``). Consulte a
`documentação de instalação do llama-cpp-python <https://llama-cpp-python.readthedocs.io/en/latest/>`_
para ver as *wheels* disponíveis e outras opções de backend.

4. Execute o dashAI
-------------------

Inicie o servidor e a interface gráfica com:

.. code:: bash

    $ dashai

Em seguida, abra `http://localhost:8000/ <http://localhost:8000/>`_ no seu
navegador para acessar a interface gráfica do dashAI.


Docker
======

O dashAI também pode ser executado dentro de um contêiner. Dois Dockerfiles são
fornecidos na raiz do repositório.

Imagem CPU
----------

O ``Dockerfile`` compila uma imagem apenas para CPU (PyTorch CPU). Compile e
execute com:

.. code:: bash

    $ docker build -t dashai .
    $ docker run -p 8000:8000 dashai

Imagem GPU NVIDIA (CUDA)
------------------------

O ``Dockerfile.cuda`` compila uma imagem com suporte a CUDA (PyTorch CUDA 12.8
e ``llama-cpp-python`` compilado com offload CUDA). Compile e execute com:

.. code:: bash

    $ docker build -t dashai:cuda -f Dockerfile.cuda .
    $ docker run --gpus all -p 8000:8000 dashai:cuda

Em seguida, abra `http://localhost:8000/ <http://localhost:8000/>`_ no seu
navegador.

Para repassar a GPU do host ao contêiner com ``--gpus all``, você precisa dos
drivers NVIDIA e do runtime que conecta a GPU ao Docker. A forma de obter esse
runtime depende da sua configuração:

- **Docker nativo no Linux:** instale o
  `NVIDIA Container Toolkit <https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html>`_
  no host.
- **Docker Desktop (Windows / macOS):** o runtime da GPU já vem integrado ao
  backend WSL 2, então basta instalar o driver NVIDIA no Windows e habilitar o
  backend WSL 2. Consulte a
  `documentação de GPU do Docker Desktop <https://docs.docker.com/desktop/features/gpu/>`_.
- **Docker Engine dentro de uma distro WSL 2 (sem Docker Desktop):** instale o
  NVIDIA Container Toolkit dentro da distribuição WSL, seguindo o
  `guia de CUDA no WSL <https://docs.nvidia.com/cuda/wsl-user-guide/index.html>`_.

Segurança
---------

A API do dashAI não tem login próprio. O aplicativo desktop escuta apenas em
``127.0.0.1``, mas dentro de um contêiner o dashAI escuta em todas as interfaces
(``DASHAI_HOST=0.0.0.0``), de modo que qualquer pessoa que alcance a porta
publicada tem controle total dessa instância: seus conjuntos de dados, modelos
e credenciais armazenadas.

* **Uso local:** publique a porta apenas na sua própria máquina, para que nada
  mais na rede consiga alcançá-la:

  .. code:: bash

      $ docker run -p 127.0.0.1:8000:8000 dashai

* **Acesso a partir de outras máquinas:** o dashAI só responde a requisições
  endereçadas a ``localhost`` ou ``127.0.0.1``. Adicione o nome ou o IP que você
  usa para acessar o servidor com ``ALLOWED_HOSTS`` e coloque o contêiner atrás
  de um proxy reverso que exija autenticação:

  .. code:: bash

      $ docker run -p 8000:8000 -e ALLOWED_HOSTS=localhost,dashai.example.org dashai

  O ``docker-compose.demo.yml`` lê a mesma lista da variável
  ``DASHAI_ALLOWED_HOSTS``:

  .. code:: bash

      $ DASHAI_ALLOWED_HOSTS=localhost,dashai.example.org docker compose -f docker-compose.demo.yml up

* **Chamando a API a partir de scripts:** toda requisição à API precisa levar um
  segredo que o dashAI gera a cada inicialização. Os navegadores o recebem
  automaticamente em um cookie ao abrir o aplicativo, então nada muda para quem
  usa a interface. Scripts e outros clientes que não são navegadores precisam
  de um valor fixo: defina ``API_TOKEN`` e envie-o em um cabeçalho
  ``Authorization``:

  .. code:: bash

      $ docker run -p 127.0.0.1:8000:8000 -e API_TOKEN=change-me dashai
      $ curl -H "Authorization: Bearer change-me" http://localhost:8000/api/v1/dataset/

  Trate o ``API_TOKEN`` como uma senha: qualquer pessoa que o tenha pode usar a
  API.


Conjuntos de dados de teste
===========================

Alguns conjuntos de dados (*datasets*) que você pode usar para experimentar o dashAI estão disponíveis `aqui <https://github.com/DashAISoftware/DashAI_Datasets>`_.


Flags Opcionais
===============

**Definindo o caminho de execução local**

Com a opção `--local-path` (atalho `-lp`), você pode determinar onde o dashAI salvará seus
arquivos locais, como conjuntos de dados, experimentos, execuções (*runs*) e outros.
O exemplo a seguir mostra como definir a pasta no diretório local `.DashAI`:

.. code:: bash

    $ python -m DashAI --local-path "~/.DashAI"


**Definindo o nível de log**

Por meio do parâmetro `--logging-level` (atalho `-ll`), você pode definir qual nível de log
o servidor backend do dashAI terá.

.. code:: bash

    $ python -m DashAI --logging-level INFO

Os níveis possíveis disponíveis são: `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`.

Observe que `--logging-level` não afeta apenas os loggers do dashAI, mas também
os conjuntos de dados (definidos com o mesmo nível do dashAI) e o
SQLAlchemy (que só é ativado quando o nível de log é DEBUG).


**Desativando a abertura automática do navegador**

Por padrão, o dashAI abrirá uma janela do navegador apontando para a aplicação
após iniciar. Se preferir desativar esse comportamento, você pode usar a flag
`--no-browser` (atalho `-nb`):

.. code:: bash

    $ python -m DashAI --no-browser


**Verificando as opções disponíveis**

Você pode verificar todas as opções disponíveis por meio do comando:

.. code:: bash

    $ python -m DashAI --help


Desenvolvimento e agradecimentos
================================

As instruções para quem quer contribuir (ambiente de frontend e backend,
migrações de banco de dados e testes) são mantidas apenas em inglês, na seção
`Development <../../README.rst#development>`_ do README principal.

A lista de instituições que colaboram com o projeto está em
`Acknowledgments <../../README.rst#acknowledgments>`_.
