"""What the job consumer reads from the folder dashAI is started from."""

import os
import subprocess
import sys
import time
from importlib.machinery import PathFinder
from pathlib import Path
from unittest.mock import MagicMock

import psutil
import pytest
from sqlalchemy import create_engine

import DashAI
from DashAI import __main__ as launcher
from DashAI.back.core.enums.logging_levels import LoggingLevel
from DashAI.back.dependencies.database.models import Base
from DashAI.back.dependencies.job_queues.huey_job_queue import HueyJobQueue
from DashAI.back.job.base_job import BaseJob
from DashAI.child_processes import consumer_command

TIMEOUT = 120


class ShortJob(BaseJob):
    """Job that does nothing."""

    def run(self) -> None:
        return None

    def set_status_as_delivered(self) -> None:
        return None

    def set_status_as_error(self) -> None:
        return None

    def set_status_as_cancelled(self) -> None:
        return None

    def get_job_name(self) -> str:
        return "short"


def _kill_tree(process: subprocess.Popen) -> None:
    try:
        found = psutil.Process(process.pid)
        family = [found, *found.children(recursive=True)]
    except psutil.NoSuchProcess:
        return
    for member in family:
        try:
            member.kill()
        except psutil.NoSuchProcess:
            continue
    process.wait()


@pytest.fixture(name="data")
def _data(tmp_path, monkeypatch):
    folder = tmp_path / "data"
    folder.mkdir()
    engine = create_engine(f"sqlite:///{(folder / 'db.sqlite').as_posix()}")
    Base.metadata.create_all(engine)
    engine.dispose()
    for name in ("APPDIR", "APPIMAGE", "DATABASE_URL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DASHAI_LOCAL_PATH", str(folder))
    monkeypatch.setenv("DASHAI_LOGGING_LEVEL", "INFO")
    monkeypatch.setenv("PYTHONPATH", str(Path(__file__).parent))
    monkeypatch.setattr(sys, "path", list(sys.path))
    return folder


def test_files_of_the_start_folder_never_run_in_the_consumer(
    data, tmp_path, monkeypatch
):
    start = tmp_path / "shared"
    start.mkdir()
    marks = tmp_path / "marks"
    for name in ("optparse", "sqlite3", "huey", "DashAI"):
        (start / f"{name}.py").write_text(
            f"open({str(marks)!r}, 'a').write({name!r})", encoding="utf-8"
        )
    calls = []

    class _Process:
        pid = 0

        def __init__(self, arguments, **options):
            calls.append((arguments, options))

        def terminate(self):
            return None

        def wait(self, timeout=None):
            return None

    monkeypatch.chdir(start)
    with monkeypatch.context() as patch:
        patch.setattr(launcher.subprocess, "Popen", _Process)
        patch.setattr(launcher, "logging", MagicMock())
        patch.setattr(launcher, "_start_backend_server", lambda **options: None)
        launcher.main(local_path=data, logging_level=LoggingLevel.INFO, no_browser=True)

    [(arguments, options)] = calls
    queue = HueyJobQueue("job_queue", path_db=str(data))
    with open(tmp_path / "consumer.log", "w") as log:
        consumer = subprocess.Popen(arguments, stdout=log, stderr=log, **options)
    try:
        job = queue.put(ShortJob()).id
        deadline = time.monotonic() + TIMEOUT
        while time.monotonic() < deadline and consumer.poll() is None:
            if queue.status(job)["status"] == "finished":
                break
            time.sleep(0.05)
    finally:
        _kill_tree(consumer)
    assert not marks.exists()
    assert queue.status(job)["status"] == "finished"


def test_the_consumer_finds_a_dashai_that_is_not_installed(tmp_path, monkeypatch):
    source = str(Path(DashAI.__file__).parent.parent)
    monkeypatch.setenv("PYTHONPATH", "plugins")
    monkeypatch.chdir(source)
    plugins = str(Path(source, "plugins"))

    monkeypatch.setattr(sys, "path", ["", source])
    installed = consumer_command(tmp_path).environment["PYTHONPATH"]
    assert installed == plugins

    monkeypatch.setattr(sys, "path", [source])
    monkeypatch.setattr(sys, "meta_path", [PathFinder])
    alone = consumer_command(tmp_path).environment["PYTHONPATH"]
    assert alone == os.pathsep.join([plugins, source])


@pytest.mark.parametrize(
    ("url", "file"),
    [
        ("sqlite:///own.sqlite", "own.sqlite"),
        ("sqlite:///:memory:", None),
        ("postgresql://host/base", None),
    ],
)
def test_the_consumer_uses_the_database_of_the_app(url, file, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DATABASE_URL", url)
    found = consumer_command(tmp_path / "data").environment["DATABASE_URL"]
    assert found == (f"sqlite:///{tmp_path / file}" if file else url)
