"""How dashAI starts other Python processes of its own.

Python looks first in the folder it is started from when it runs a module, so
a file there with the name of a common module would be run in its place. The
folder dashAI is started from may hold files from anyone, so these processes
never read it.
"""

import os
import pathlib
import sys
from importlib.machinery import PathFinder
from typing import Dict, List, NamedTuple


class ConsumerCommand(NamedTuple):
    """What is needed to start the consumer.

    Attributes
    ----------
    arguments : List[str]
        The command and its arguments.
    folder : str
        The working folder of the process.
    environment : Dict[str, str]
        The environment of the process.
    """

    arguments: List[str]
    folder: str
    environment: Dict[str, str]


def consumer_command(data_folder: pathlib.Path) -> ConsumerCommand:
    """Build the command that starts the consumer.

    Parameters
    ----------
    data_folder : pathlib.Path
        The data folder of dashAI, where the process works.

    Returns
    -------
    ConsumerCommand
        The command, its working folder and its environment.
    """
    environment = {**os.environ, "PYTHONPATH": python_path()}
    if os.environ.get("DATABASE_URL"):
        environment["DATABASE_URL"] = _absolute_database(os.environ["DATABASE_URL"])
    return ConsumerCommand(
        arguments=[
            sys.executable,
            "-P",
            "-m",
            "huey.bin.huey_consumer",
            "DashAI.back.dependencies.job_queues.huey_job_queue.huey",
            "--delay",
            "0.1",
            "--backoff",
            "1",
        ],
        folder=str(data_folder),
        environment=environment,
    )


def _absolute_database(url: str) -> str:
    """Keep the address of a database valid in another working folder.

    Parameters
    ----------
    url : str
        The value of ``DATABASE_URL``, where the path of a SQLite file may be
        relative to the folder dashAI was started from.

    Returns
    -------
    str
        The same address, with an absolute path when it is a SQLite file.
    """
    prefix = "sqlite:///"
    path = url.removeprefix(prefix)
    if path == url or path.startswith((":memory:", "file:")):
        return url
    return prefix + str(pathlib.Path(path).absolute())


def python_path() -> str:
    """Tell where a process that ignores its start folder looks for modules.

    Returns
    -------
    str
        The value of ``PYTHONPATH`` for the process. It names the folder of
        this dashAI only when the process would not find it otherwise.
    """
    entries = [
        str(pathlib.Path(entry).absolute())
        for entry in os.environ.get("PYTHONPATH", "").split(os.pathsep)
        if entry
    ]
    source = str(pathlib.Path(__file__).absolute().parent.parent)
    if source not in entries and not _is_installed():
        entries.append(source)
    return os.pathsep.join(entries)


def _is_installed() -> bool:
    """Tell whether another process would find this same dashAI.

    It would not when dashAI runs from its source folder without being
    installed, or when a different copy is the one installed.

    Returns
    -------
    bool
        Whether the installed dashAI is the one that is running.
    """
    path = sys.path[1:] if sys.path[:1] in ([""], [os.getcwd()]) else sys.path
    here = pathlib.Path(__file__).parent / "__init__.py"
    for finder in sys.meta_path:
        find = getattr(finder, "find_spec", None)
        spec = find and find("DashAI", path if finder is PathFinder else None)
        if spec and spec.origin:
            return pathlib.Path(spec.origin).resolve() == here.resolve()
    return False
