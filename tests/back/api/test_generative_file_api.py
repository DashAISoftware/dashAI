"""Generated media is served only from the images folder, to who may see it.

The file route takes a name and joins it to ``IMAGES_PATH``. On Windows a
name can carry "..\\" or a whole absolute path, which would let any
signed-in user read any file the server can reach: the database, the
session secret or another project's datasets.

Files are inputs and outputs of the processes of a generative session, so
they also need ``generative.read`` in that session's project.
"""

import itertools
import uuid
from pathlib import Path
from urllib.parse import quote

import pytest

from DashAI.back.dependencies.database.models import (
    GenerativeProcess,
    GenerativeSession,
    ProcessData,
    Project,
)
from tests.back.api.member_project import member_project_id

_counter = itertools.count()


@pytest.fixture
def images_path(client):
    path = Path(client.app.container["config"]["IMAGES_PATH"])
    path.mkdir(parents=True, exist_ok=True)
    return path


@pytest.fixture
def outside_file(images_path):
    """A file next to the images folder, outside of it."""
    path = images_path.parent / f"outside_images_{uuid.uuid4().hex}.txt"
    path.write_text("secret")
    yield path
    path.unlink(missing_ok=True)


@pytest.fixture
def image(images_path):
    path = images_path / f"{uuid.uuid4().hex}.png"
    path.write_bytes(b"\x89PNG")
    yield path
    path.unlink(missing_ok=True)


def _hold(client, project_id, data):
    """Record ``data`` as the output of a process in a session of the project."""
    with client.app.container["session_factory"]() as db:
        session = GenerativeSession(
            project_id=project_id,
            task_name="TextToImageGenerationTask",
            model_name="StableDiffusion2",
            parameters={},
            name=f"file_session{next(_counter)}",
        )
        db.add(session)
        db.flush()
        process = GenerativeProcess(session_id=session.id)
        db.add(process)
        db.flush()
        db.add(
            ProcessData(
                data=data, data_type="Image", process_id=process.id, is_input=False
            )
        )
        db.commit()


def _get(client, name):
    return client.get(f"/api/v1/generative-process/file/{quote(name, safe='')}")


@pytest.mark.parametrize("stored_as", ["name", "path"])
def test_generated_files_are_served(client, image, stored_as):
    # Some tasks store the file name, others its full path
    _hold(
        client,
        member_project_id(client),
        image.name if stored_as == "name" else str(image),
    )

    response = _get(client, image.name)

    assert response.status_code == 200, response.text
    assert response.content == b"\x89PNG"
    assert response.headers["content-type"] == "image/png"


def test_files_no_process_holds_are_not_served(client, image):
    assert _get(client, image.name).status_code == 404


def test_files_of_other_projects_look_missing(client, image):
    with client.app.container["session_factory"]() as db:
        foreign = Project(name=f"Foreign files {next(_counter)}")
        db.add(foreign)
        db.commit()
        foreign_id = foreign.id
    _hold(client, foreign_id, image.name)

    response = _get(client, image.name)

    assert response.status_code == 404, response.text
    assert b"PNG" not in response.content


@pytest.mark.parametrize("relative", [True, False])
def test_files_outside_the_images_folder_are_not_served(client, outside_file, relative):
    name = f"..\\{outside_file.name}" if relative else str(outside_file.resolve())
    _hold(client, member_project_id(client), str(outside_file))

    response = _get(client, name)

    assert response.status_code == 404, response.text
    assert b"secret" not in response.content
