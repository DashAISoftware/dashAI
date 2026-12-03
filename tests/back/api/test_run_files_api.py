"""The files of a run are named by the server, never by the client.

Resetting a run or deleting its session removes the files the run points
to. If a client could choose those paths when creating the run, it could
have the server delete any file it can reach.
"""

import pytest

from DashAI.back.dependencies.database.models import ModelSession, Run
from tests.back.api.member_project import member_project_id

PLOT_FIELDS = (
    "plot_history_path",
    "plot_slice_path",
    "plot_contour_path",
    "plot_importance_path",
)


@pytest.fixture
def model_session_id(client, dataset_1):
    with client.app.container["session_factory"]() as db:
        session = ModelSession(
            dataset_id=dataset_1.id,
            project_id=member_project_id(client),
            name="run_files_session",
            task_name="TabularClassificationTask",
            input_columns=[],
            output_columns=[],
            evaluation_strategy="holdout",
            splits={},
        )
        db.add(session)
        db.commit()
        session_id = session.id

    yield session_id

    with client.app.container["session_factory"]() as db:
        session = db.get(ModelSession, session_id)
        if session is not None:
            db.delete(session)
            db.commit()


def test_plot_paths_sent_by_the_client_are_ignored(client, model_session_id, tmp_path):
    victim = tmp_path / "not_a_plot.txt"
    victim.write_text("keep me")

    response = client.post(
        "/api/v1/run/",
        json={
            "model_session_id": model_session_id,
            "model_name": "KNeighborsClassifier",
            "name": "run_with_paths",
            "parameters": {},
            "optimizer_name": "",
            "optimizer_parameters": {},
            "goal_metric": "",
            **{field: str(victim) for field in PLOT_FIELDS},
        },
    )
    assert response.status_code == 201, response.text
    run_id = response.json()["id"]

    with client.app.container["session_factory"]() as db:
        run = db.get(Run, run_id)
        assert all(getattr(run, field) is None for field in PLOT_FIELDS)

    # Resetting removes the run's files, which must not include the victim
    response = client.patch(f"/api/v1/run/{run_id}/reset")
    assert response.status_code == 200, response.text
    assert victim.read_text() == "keep me"
