"""Who may use what is made from a run: predictions, explanations, reports.

They belong to a run, and saved statistical tests to a model session, so
they follow the project of that session. Reading them needs
``models.read``, making them ``models.execute`` (they run the model),
editing a plot ``models.write`` and deleting them ``models.delete``. A
dataset predicted or explained on must be of the run's project or
universal.
"""

import itertools
import json
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from DashAI.back.core.enums.status import RunStatus
from DashAI.back.dependencies.database.models import (
    Dataset,
    GlobalExplainer,
    LocalExplainer,
    ModelSession,
    Prediction,
    Project,
    Report,
    Role,
    Run,
    StatisticalTest,
    UserRoleProject,
)
from tests.back.api.member_project import member_project_id

PASSWORD = "secret-pass-123"
_counter = itertools.count()

STATISTICAL_TEST = {
    "test_name": "Wilcoxon",
    "metric_name": "Accuracy",
    "metric_split": "validation",
    "alpha": 0.05,
    "significant": False,
}
OVERRIDE = {"index": 0, "figure": {}}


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


def _login(client, username, password=PASSWORD):
    client.cookies.clear()
    response = client.post(
        "/api/v1/auth/login", json={"identifier": username, "password": password}
    )
    assert response.status_code == 200, response.text


def _login_as_admin(client):
    config = client.app.container["config"]
    password = config["ADMIN_PASSWORD_PATH"].read_text(encoding="utf-8").strip()
    _login(client, config["ADMIN_USERNAME"], password)


def _results(db, dataset_id, project_id):
    """A finished run with one of each result, in a session of the project."""
    session = ModelSession(
        dataset_id=dataset_id,
        project_id=project_id,
        name=f"results_session{next(_counter)}",
        task_name="TabularClassificationTask",
        input_columns=[],
        output_columns=[],
        evaluation_strategy="holdout",
        splits={},
    )
    db.add(session)
    db.flush()
    run = Run(
        model_session_id=session.id,
        model_name="KNeighborsClassifier",
        parameters={},
        optimizer_name="",
        optimizer_parameters={},
        goal_metric="",
        name=f"results_run{next(_counter)}",
        status=RunStatus.FINISHED,
    )
    db.add(run)
    db.flush()
    prediction = Prediction(run_id=run.id)
    global_explainer = GlobalExplainer(
        run_id=run.id, explainer_name="KernelShap", parameters={}
    )
    local_explainer = LocalExplainer(
        run_id=run.id,
        explainer_name="LimeTabular",
        dataset_id=dataset_id,
        parameters={},
        fit_parameters={},
        scope={},
    )
    report = Report(run_id=run.id, report_name="ConfusionMatrix")
    saved_test = StatisticalTest(model_session_id=session.id, **STATISTICAL_TEST)
    db.add_all([prediction, global_explainer, local_explainer, report, saved_test])
    db.flush()
    return SimpleNamespace(
        session=session.id,
        run=run.id,
        prediction=prediction.id,
        global_explainer=global_explainer.id,
        local_explainer=local_explainer.id,
        report=report.id,
        saved_test=saved_test.id,
    )


@pytest.fixture(scope="module")
def results(client, dataset_1):
    """Results in the default member's project, in another and in none.

    ``reader`` and ``collaborator`` are members of the default member's
    project with those roles; ``outsider`` belongs to no project. The other
    project has a dataset with the same columns as the universal one.
    """
    project_id = member_project_id(client)
    people = SimpleNamespace(
        reader=_register(client, "resreader"),
        collaborator=_register(client, "rescollaborator"),
        outsider=_register(client, "resoutsider"),
    )
    with client.app.container["session_factory"]() as db:
        roles = {r.uid: r.id for r in db.execute(select(Role)).scalars()}
        for name in ("reader", "collaborator"):
            db.add(
                UserRoleProject(
                    user_id=getattr(people, name)["id"],
                    project_id=project_id,
                    role_id=roles[name],
                )
            )
        foreign = Project(name=f"Foreign results {next(_counter)}")
        db.add(foreign)
        db.flush()
        foreign_dataset = Dataset(
            name=f"foreign_results_dataset{next(_counter)}",
            file_path=dataset_1.file_path,
            project_id=foreign.id,
        )
        db.add(foreign_dataset)
        db.flush()

        r = SimpleNamespace(
            people=people,
            universal_dataset=dataset_1.id,
            foreign_dataset=foreign_dataset.id,
            mine=_results(db, dataset_1.id, project_id),
            legacy=_results(db, dataset_1.id, None),
        )
        db.commit()

    def new():
        with client.app.container["session_factory"]() as db:
            created = _results(db, dataset_1.id, project_id)
            db.commit()
        return created

    r.new = new
    yield r
    _login(client, "testmember")


def _send(client, method, url, body=None):
    return client.request(method, url, json=body)


def _read_requests(r):
    return [
        ("GET", f"/api/v1/predict/?run_id={r.run}"),
        ("GET", f"/api/v1/predict/filter_datasets?run_id={r.run}"),
        ("GET", f"/api/v1/explainer/global?run_id={r.run}"),
        ("GET", f"/api/v1/explainer/local?run_id={r.run}"),
        ("GET", f"/api/v1/report/?run_id={r.run}"),
        ("GET", f"/api/v1/statistical-tests/saved?model_session_id={r.session}"),
    ]


def _execute_requests(r, dataset_id):
    return [
        ("POST", "/api/v1/predict/", {"run_id": r.run}),
        (
            "POST",
            "/api/v1/explainer/global",
            {"run_id": r.run, "explainer_name": "KernelShap", "parameters": {}},
        ),
        (
            "POST",
            "/api/v1/explainer/local",
            {
                "run_id": r.run,
                "explainer_name": "LimeTabular",
                "dataset_id": dataset_id,
                "parameters": {},
                "fit_parameters": {},
                "scope": {},
            },
        ),
        (
            "POST",
            "/api/v1/report/",
            {"run_id": r.run, "report_name": "ConfusionMatrix", "parameters": {}},
        ),
    ]


def _write_requests(r):
    return [
        (
            "PUT",
            f"/api/v1/explainer/global/plot/{r.global_explainer}/override",
            OVERRIDE,
        ),
        ("PUT", f"/api/v1/report/{r.report}/override", OVERRIDE),
        (
            "POST",
            "/api/v1/statistical-tests/save",
            [{**STATISTICAL_TEST, "model_session_id": r.session}],
        ),
    ]


def _delete_requests(r):
    return [
        ("DELETE", f"/api/v1/predict/{r.prediction}"),
        ("DELETE", f"/api/v1/explainer/global/{r.global_explainer}"),
        ("DELETE", f"/api/v1/explainer/local/{r.local_explainer}"),
        ("DELETE", f"/api/v1/report/{r.report}"),
        ("DELETE", f"/api/v1/statistical-tests/saved/{r.saved_test}"),
    ]


# Projects the user cannot enter


def test_results_of_other_projects_look_missing(client, results):
    _login(client, results.people.outsider["username"])
    r = results.mine

    requests = [
        *_read_requests(r),
        *_execute_requests(r, results.universal_dataset),
        *_write_requests(r),
        *_delete_requests(r),
        ("GET", f"/api/v1/predict/splits/{r.run}"),
        ("GET", f"/api/v1/explainer/global/{r.global_explainer}"),
        ("GET", f"/api/v1/explainer/global/plot/{r.global_explainer}"),
        ("GET", f"/api/v1/explainer/local/{r.local_explainer}"),
        ("GET", f"/api/v1/explainer/local/plot/{r.local_explainer}"),
        ("GET", f"/api/v1/explainer/explainable-splits/{r.run}"),
        ("GET", f"/api/v1/report/{r.report}/artifacts"),
        (
            "POST",
            "/api/v1/explainer/local/validate-dataset",
            {"run_id": r.run, "dataset_id": results.universal_dataset},
        ),
        ("POST", "/api/v1/explainer/local/valid-datasets", {"run_id": r.run}),
    ]
    for request in requests:
        response = _send(client, *request)
        assert response.status_code == 404, (request[:2], response.text)

    response = client.post(
        "/api/v1/predict/preview",
        data={"run_id": r.run, "manual_input_data": json.dumps([{"a": 1}])},
    )
    assert response.status_code == 404, response.text

    # Filtered by id, a missing prediction has always been an empty list
    response = client.get("/api/v1/predict/", params={"prediction_id": r.prediction})
    assert response.status_code == 200, response.text
    assert response.json() == []


# Reading


def test_readers_read_results_but_do_not_make_or_change_them(client, results):
    _login(client, results.people.reader["username"])
    r = results.mine

    for request in _read_requests(r):
        response = _send(client, *request)
        assert response.status_code == 200, (request[:2], response.text)

    for request in [
        *_execute_requests(r, results.universal_dataset),
        *_write_requests(r),
        *_delete_requests(r),
    ]:
        response = _send(client, *request)
        assert response.status_code == 403, (request[:2], response.text)


# Making, changing and deleting


def test_collaborators_make_results_but_do_not_delete_them(client, results):
    r = results.new()
    _login(client, results.people.collaborator["username"])

    for request in [
        *_execute_requests(r, results.universal_dataset),
        *_write_requests(r),
    ]:
        response = _send(client, *request)
        assert response.status_code in (200, 201), (request[:2], response.text)

    for request in _delete_requests(r):
        response = _send(client, *request)
        assert response.status_code == 403, (request[:2], response.text)


def test_owners_delete_results(client, results):
    r = results.new()
    _login(client, "testmember")

    for request in _delete_requests(r):
        response = _send(client, *request)
        assert response.status_code in (200, 204), (request[:2], response.text)


# The datasets a run predicts and explains on


def test_a_run_uses_only_data_of_its_project_or_universal(client, results):
    r = results.mine
    _login(client, results.people.collaborator["username"])

    response = client.post(
        "/api/v1/predict/",
        json={"run_id": r.run, "dataset_id": results.foreign_dataset},
    )
    assert response.status_code == 404, response.text
    _, url, body = _execute_requests(r, results.foreign_dataset)[2]
    response = client.post(url, json=body)
    assert response.status_code == 404, response.text

    response = client.get("/api/v1/predict/filter_datasets", params={"run_id": r.run})
    assert response.status_code == 200, response.text
    offered = response.json()["valid_dataset_ids"]
    assert results.universal_dataset in offered
    assert results.foreign_dataset not in offered

    response = client.post(
        "/api/v1/explainer/local/valid-datasets", json={"run_id": r.run}
    )
    assert response.status_code == 200, response.text
    assert results.foreign_dataset not in response.json()["valid_dataset_ids"]


# Without a project


def test_results_without_a_project_are_for_administrators(client, results):
    r = results.legacy

    _login(client, "testmember")
    for request in [
        *_read_requests(r),
        ("GET", f"/api/v1/explainer/global/plot/{r.global_explainer}"),
        ("GET", f"/api/v1/report/{r.report}/artifacts"),
    ]:
        response = _send(client, *request)
        assert response.status_code == 403, (request[:2], response.text)

    _login_as_admin(client)
    for request in _read_requests(r):
        response = _send(client, *request)
        assert response.status_code == 200, (request[:2], response.text)


@pytest.mark.parametrize(
    "url",
    [
        "/api/v1/predict/",
        "/api/v1/explainer/global",
        "/api/v1/explainer/local",
        "/api/v1/report/",
        "/api/v1/statistical-tests/saved",
    ],
)
def test_only_administrators_list_every_result(client, results, url):
    _login(client, "testmember")
    assert client.get(url).status_code == 403

    _login_as_admin(client)
    assert client.get(url).status_code == 200
