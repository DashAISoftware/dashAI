"""Security test for the job upload endpoint.

The ``POST /api/v1/job/`` endpoint takes the uploaded file's name from a
``filename`` request header. A malicious client used to be able to send an
absolute path (or ``..`` segments) there and have the file written outside the
server-created temp dir, overwriting arbitrary files the user can write. The
endpoint must keep only the basename so the upload never escapes temp_dir.
"""

import os

from fastapi.testclient import TestClient


def test_upload_filename_header_cannot_escape_temp_dir(client: TestClient, tmp_path):
    """An absolute ``filename`` header must not write outside the temp dir."""
    target = tmp_path / "PWNED.txt"
    assert not target.exists()

    response = client.post(
        "/api/v1/job/",
        files={"file": ("ignored", b"malicious payload")},
        headers={"filename": str(target)},
    )

    # The request is rejected for other reasons (no job_type/kwargs), but the
    # point is that the attacker-controlled absolute path was never written.
    assert not target.exists(), "upload escaped temp_dir via the filename header"
    assert response.status_code != 500


def test_upload_filename_header_cannot_traverse_with_dotdot(
    client: TestClient, tmp_path
):
    """A ``..`` traversal in the ``filename`` header must be neutralized."""
    sentinel = tmp_path / "traversed.txt"
    assert not sentinel.exists()

    client.post(
        "/api/v1/job/",
        files={"file": ("ignored", b"payload")},
        headers={"filename": f"../../../../../../../..{os.fspath(sentinel)}"},
    )

    assert not sentinel.exists(), "upload escaped temp_dir via .. traversal"
