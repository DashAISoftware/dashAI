"""Example dataset seeding only adds what an install has not been given yet."""

import json
from pathlib import Path

import pytest
from kink import di
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from DashAI.back import seeds
from DashAI.back.dependencies.database.models import Base, Dataset, Folder


def _manifest_names():
    return list(json.loads(seeds._MANIFEST.read_text()))


@pytest.fixture(name="install")
def fixture_install(tmp_path, monkeypatch):
    """An empty install: its own data dir, database and DI entries."""
    local = tmp_path / "home"
    (local / "datasets").mkdir(parents=True)
    engine = create_engine(f"sqlite:///{tmp_path / 'db.sqlite'}")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)
    saved = {}
    for key, value in (
        (
            "config",
            {"LOCAL_PATH": str(local), "DATASETS_PATH": str(local / "datasets")},
        ),
        ("session_factory", session_factory),
    ):
        try:
            saved[key] = di[key]
        except KeyError:
            saved[key] = None
        di[key] = value
    # A stray rmtree of the working directory must not reach the repo.
    workdir = tmp_path / "cwd"
    workdir.mkdir()
    (workdir / "keep.txt").write_text("keep")
    monkeypatch.chdir(workdir)
    yield local, session_factory, workdir
    for key, value in saved.items():
        if value is None:
            del di[key]
        else:
            di[key] = value
    engine.dispose()


def _names(session_factory):
    with session_factory() as db:
        return sorted(d.name for d in db.query(Dataset).all())


def test_a_fresh_install_gets_every_example(install):
    local, session_factory, _ = install
    seeds.seed_datasets_if_first_run()
    assert _names(session_factory) == sorted(_manifest_names())
    record = json.loads((local / seeds._SEED_RECORD).read_text())
    assert sorted(record) == sorted(_manifest_names())


def test_an_upgraded_install_keeps_its_work_and_gets_only_the_new_examples(install):
    local, session_factory, workdir = install
    (local / seeds._LEGACY_SENTINEL).touch()
    with session_factory() as db:
        folder = Folder(name="Example datasets")
        db.add(folder)
        db.commit()
        db.refresh(folder)
        own_dir = local / "datasets" / "own"
        own_dir.mkdir()
        db.add_all(
            [
                # Seeded long ago and then renamed by the user.
                Dataset(
                    name="alumnos",
                    file_path=str(local / "datasets" / "students"),
                    folder_id=folder.id,
                ),
                # The user's own dataset, moved into the example folder.
                Dataset(name="mine", file_path=str(own_dir), folder_id=folder.id),
                # A failed upload moved there: its path is empty.
                Dataset(name="failed", file_path="", folder_id=folder.id),
            ]
        )
        db.commit()

    seeds.seed_datasets_if_first_run()

    new = sorted(set(_manifest_names()) - set(seeds._LEGACY_SEEDED))
    assert _names(session_factory) == sorted(["alumnos", "mine", "failed", *new])
    assert own_dir.is_dir()
    assert (workdir / "keep.txt").read_text() == "keep"


def test_a_deleted_example_does_not_come_back(install):
    local, session_factory, _ = install
    seeds.seed_datasets_if_first_run()
    gone = _manifest_names()[-1]
    with session_factory() as db:
        db.delete(db.query(Dataset).filter_by(name=gone).one())
        db.commit()

    seeds.seed_datasets_if_first_run()

    assert gone not in _names(session_factory)


def test_an_install_without_any_marker_keeps_its_examples(install):
    """Installs from before the markers: present names are kept, not doubled."""
    local, session_factory, _ = install
    path = local / "datasets" / "languages"
    path.mkdir()
    with session_factory() as db:
        db.add(Dataset(name="languages", file_path=str(path)))
        db.commit()

    seeds.seed_datasets_if_first_run()

    names = _names(session_factory)
    assert names.count("languages") == 1
    assert sorted(set(names)) == sorted(_manifest_names())
    assert Path(path).is_dir()
