"""Who may enqueue each job type, following its kwargs up to a project.

The objects jobs work on are inserted straight into the database, and the
queue is replaced so the jobs are only enqueued, never run.
"""

import itertools
import json
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from DashAI.back.dependencies.database.models import (
    Converter,
    Dataset,
    Explorer,
    GenerativeProcess,
    GenerativeSession,
    GlobalExplainer,
    LocalExplainer,
    ModelSession,
    Notebook,
    Prediction,
    Project,
    Report,
    Role,
    Run,
    UserRoleProject,
)

PASSWORD = "secret-pass-123"
_counter = itertools.count()


def _register(client, prefix):
    username = f"{prefix}{next(_counter)}"
    client.cookies.clear()
    response = client.post(
        "/api/v1/auth/register",
        json={
            "username": username,
            "email": f"{username}@example.com",
            "password": PASSWORD,
            "social_name": username,
        },
    )
    assert response.status_code == 201, response.text
    return {"id": response.json()["id"], "username": username}


def _login(client, user):
    client.cookies.clear()
    response = client.post(
        "/api/v1/auth/login",
        json={"identifier": user["username"], "password": PASSWORD},
    )
    assert response.status_code == 200, response.text


def _login_as_admin(client):
    config = client.app.container["config"]
    password = config["ADMIN_PASSWORD_PATH"].read_text(encoding="utf-8").strip()
    client.cookies.clear()
    response = client.post(
        "/api/v1/auth/login",
        json={"identifier": config["ADMIN_USERNAME"], "password": password},
    )
    assert response.status_code == 200, response.text


def _add(db, obj):
    db.add(obj)
    db.flush()
    return obj.id


def _run(db, dataset_id, project_id):
    session_id = _add(
        db,
        ModelSession(
            dataset_id=dataset_id,
            project_id=project_id,
            name=f"session{next(_counter)}",
            task_name="TabularClassificationTask",
            input_columns=[0],
            output_columns=[1],
            evaluation_strategy="holdout",
            splits={},
        ),
    )
    return _add(
        db,
        Run(
            model_session_id=session_id,
            model_name="DummyModel",
            parameters={},
            optimizer_name="",
            optimizer_parameters={},
            goal_metric="",
            name=f"run{next(_counter)}",
        ),
    )


def _notebook_tools(db, dataset_id, project_id):
    notebook_id = _add(
        db,
        Notebook(
            dataset_id=dataset_id,
            project_id=project_id,
            file_path="",
            name="notebook",
        ),
    )
    explorer_id = _add(
        db,
        Explorer(
            notebook_id=notebook_id,
            columns=[],
            exploration_type="DummyExplorer",
            parameters={},
        ),
    )
    converter_id = _add(
        db,
        Converter(notebook_id=notebook_id, converter="DummyConverter", parameters={}),
    )
    return notebook_id, explorer_id, converter_id


@pytest.fixture(scope="module")
def world(client):
    """Projects A and B, a universal dataset and the objects built on them.

    In project A, ``owner`` has every permission and ``reader`` only reads;
    ``outsider`` belongs to no project. Project B is nobody's. The ``_u``
    objects are built on the universal dataset inside project A; the
    ``_legacy`` ones on it too, but without a project, as before projects.
    """
    owner = _register(client, "jobowner")
    reader = _register(client, "jobreader")
    outsider = _register(client, "joboutsider")
    w = SimpleNamespace(owner=owner, reader=reader, outsider=outsider)

    with client.app.container["session_factory"]() as db:
        roles = {r.uid: r.id for r in db.execute(select(Role)).scalars()}
        project_a = _add(db, Project(name="Jobs A"))
        project_b = _add(db, Project(name="Jobs B"))
        for user, role in ((owner, "owner"), (reader, "reader")):
            db.add(
                UserRoleProject(
                    user_id=user["id"], project_id=project_a, role_id=roles[role]
                )
            )

        def dataset(project_id):
            return _add(
                db,
                Dataset(
                    name=f"jobs_dataset{next(_counter)}",
                    file_path="",
                    project_id=project_id,
                ),
            )

        w.dataset_a = dataset(project_a)
        w.dataset_a2 = dataset(project_a)
        w.dataset_b = dataset(project_b)
        w.dataset_u = dataset(None)

        w.run_a = _run(db, w.dataset_a, project_a)
        w.run_u = _run(db, w.dataset_u, project_a)
        w.run_legacy = _run(db, w.dataset_u, None)

        w.prediction_on = {
            name: _add(db, Prediction(run_id=w.run_a, dataset_id=dataset_id))
            for name, dataset_id in (
                ("same", w.dataset_a2),
                ("other", w.dataset_b),
                ("universal", w.dataset_u),
            )
        }
        w.report_a = _add(
            db, Report(run_id=w.run_a, report_name="DummyReport", parameters={})
        )
        w.global_explainer_a = _add(
            db,
            GlobalExplainer(run_id=w.run_a, explainer_name="Dummy", parameters={}),
        )
        w.local_explainer_on = {
            name: _add(
                db,
                LocalExplainer(
                    run_id=w.run_a,
                    explainer_name="Dummy",
                    dataset_id=dataset_id,
                    parameters={},
                    fit_parameters={},
                    scope={},
                ),
            )
            for name, dataset_id in (("same", w.dataset_a2), ("other", w.dataset_b))
        }

        w.notebook_a, w.explorer_a, w.converter_a = _notebook_tools(
            db, w.dataset_a, project_a
        )
        w.notebook_b, _, _ = _notebook_tools(db, w.dataset_b, project_b)
        w.notebook_u, w.explorer_u, _ = _notebook_tools(db, w.dataset_u, project_a)
        w.notebook_legacy, w.explorer_legacy, _ = _notebook_tools(db, w.dataset_u, None)

        generative_session_a = _add(
            db,
            GenerativeSession(
                project_id=project_a,
                task_name="TextToTextGenerationTask",
                model_name="Dummy",
                parameters={},
                name=f"jobs_generative{next(_counter)}",
            ),
        )
        w.generative_process_a = _add(
            db, GenerativeProcess(session_id=generative_session_a)
        )
        db.commit()

    yield w
    client.cookies.clear()


@pytest.fixture(autouse=True)
def enqueued(client, monkeypatch):
    """Capture the jobs put in the queue instead of running them."""
    jobs = []
    queue = client.app.container["job_queue"]

    def put(job):
        jobs.append(job)
        return SimpleNamespace(id="captured")

    monkeypatch.setattr(queue, "put", put)
    return jobs


def _enqueue(client, job_type, kwargs):
    return client.post(
        "/api/v1/job/", data={"job_type": job_type, "kwargs": json.dumps(kwargs)}
    )


def _cases(w):
    """Each job type with kwargs naming an object of project A."""
    return {
        "ModelJob": {"run_id": w.run_a},
        "ReportJob": {"report_id": w.report_a},
        "PredictJob": {"prediction_id": w.prediction_on["same"]},
        "ExplainerJob": {
            "explainer_id": w.global_explainer_a,
            "explainer_scope": "global",
        },
        "ExplorerJob": {"explorer_id": w.explorer_a},
        "ConverterJob": {"converter_id": w.converter_a},
        "DatasetJob": {"dataset_id": w.dataset_a, "url": "", "params": {}},
        "GenerativeJob": {"generative_process_id": w.generative_process_a},
    }


JOB_TYPES = [
    "ModelJob",
    "ReportJob",
    "PredictJob",
    "ExplainerJob",
    "ExplorerJob",
    "ConverterJob",
    "DatasetJob",
    "GenerativeJob",
]


# By role


@pytest.mark.parametrize("job_type", JOB_TYPES)
def test_members_with_the_permission_enqueue(client, world, enqueued, job_type):
    _login(client, world.owner)

    response = _enqueue(client, job_type, _cases(world)[job_type])

    assert response.status_code == 201, response.text
    assert len(enqueued) == 1


@pytest.mark.parametrize("job_type", JOB_TYPES)
def test_readers_cannot_enqueue(client, world, enqueued, job_type):
    _login(client, world.reader)

    response = _enqueue(client, job_type, _cases(world)[job_type])

    assert response.status_code == 403
    assert enqueued == []


@pytest.mark.parametrize("job_type", JOB_TYPES)
def test_another_projects_objects_look_missing(client, world, enqueued, job_type):
    _login(client, world.outsider)

    response = _enqueue(client, job_type, _cases(world)[job_type])

    assert response.status_code == 404
    assert enqueued == []


@pytest.mark.parametrize(
    ("job_type", "kwargs"),
    [
        ("ModelJob", {"run_id": 999999}),
        ("ModelJob", {}),
        ("ModelJob", {"run_id": "1"}),
        ("ExplainerJob", {"explainer_id": 1, "explainer_scope": "other"}),
    ],
)
def test_missing_or_malformed_ids(client, world, enqueued, job_type, kwargs):
    _login(client, world.owner)

    response = _enqueue(client, job_type, kwargs)

    assert response.status_code in (404, 422)
    assert enqueued == []


# Universal data and objects without a project


def _on_universal_data(w, which):
    return {
        "ModelJob": {"run_id": getattr(w, f"run_{which}")},
        "ExplorerJob": {"explorer_id": getattr(w, f"explorer_{which}")},
    }


@pytest.mark.parametrize("job_type", ["ModelJob", "ExplorerJob"])
def test_work_on_universal_data_belongs_to_its_project(client, world, job_type):
    kwargs = _on_universal_data(world, "u")[job_type]

    _login(client, world.owner)
    assert _enqueue(client, job_type, kwargs).status_code == 201
    _login(client, world.outsider)
    assert _enqueue(client, job_type, kwargs).status_code == 404


@pytest.mark.parametrize("job_type", ["ModelJob", "ExplorerJob"])
def test_work_without_a_project_is_for_administrators(client, world, job_type):
    kwargs = _on_universal_data(world, "legacy")[job_type]

    _login(client, world.owner)
    assert _enqueue(client, job_type, kwargs).status_code == 403
    _login_as_admin(client)
    assert _enqueue(client, job_type, kwargs).status_code == 201


def test_only_administrators_write_universal_datasets(client, world):
    _login(client, world.owner)

    response = _enqueue(
        client, "DatasetJob", {"dataset_id": world.dataset_u, "url": "", "params": {}}
    )

    assert response.status_code == 403


# Data crossing projects


@pytest.mark.parametrize(
    ("dataset", "expected"), [("same", 201), ("universal", 201), ("other", 404)]
)
def test_predicting_on_another_projects_dataset(client, world, dataset, expected):
    _login(client, world.owner)

    response = _enqueue(
        client, "PredictJob", {"prediction_id": world.prediction_on[dataset]}
    )

    assert response.status_code == expected


@pytest.mark.parametrize(("dataset", "expected"), [("same", 201), ("other", 404)])
def test_explaining_on_another_projects_dataset(client, world, dataset, expected):
    _login(client, world.owner)

    response = _enqueue(
        client,
        "ExplainerJob",
        {
            "explainer_id": world.local_explainer_on[dataset],
            "explainer_scope": "local",
        },
    )

    assert response.status_code == expected


@pytest.mark.parametrize(
    ("notebook", "expected"), [("a", 201), ("u", 201), ("b", 404), ("legacy", 403)]
)
def test_a_dataset_from_a_notebook(client, world, notebook, expected):
    _login(client, world.owner)

    response = _enqueue(
        client,
        "DatasetJob",
        {
            "dataset_id": world.dataset_a,
            "notebook_id": getattr(world, f"notebook_{notebook}"),
            "url": "",
            "params": {},
        },
    )

    assert response.status_code == expected


def _cross_project_cases(w):
    return {
        "notebook to another project's dataset": (
            "DatasetJob",
            {
                "dataset_id": w.dataset_b,
                "notebook_id": w.notebook_a,
                "url": "",
                "params": {},
            },
        ),
        "prediction on another project's dataset": (
            "PredictJob",
            {"prediction_id": w.prediction_on["other"]},
        ),
    }


@pytest.mark.parametrize(
    "case",
    [
        "notebook to another project's dataset",
        "prediction on another project's dataset",
    ],
)
def test_data_does_not_cross_projects(client, world, enqueued, case):
    """Even with access to both projects, as an administrator has."""
    _login_as_admin(client)

    job_type, kwargs = _cross_project_cases(world)[case]
    response = _enqueue(client, job_type, kwargs)

    assert response.status_code == 403
    assert enqueued == []
