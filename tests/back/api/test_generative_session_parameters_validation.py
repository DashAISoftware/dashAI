"""Inference session parameters pass the model schema on create and on update.

Both endpoints refuse what the schema refuses with the same 400 body: an
English ``detail`` and an ``errors`` list naming each field, a machine
readable reason and its limit, so the client can word the message itself.
"""

from fastapi.testclient import TestClient

SESSIONS = "/api/v1/generative-session/"
SD2_PARAMETERS = {
    "num_inference_steps": 1,
    "model_name": "sd2-community/stable-diffusion-2",
    "guidance_scale": 6.0,
    "device": "CPU",
    "negative_prompt": "",
    "seed": 42,
    "width": 256,
    "height": 256,
    "num_images_per_prompt": 1,
}


def _create_session(client: TestClient, name: str, **parameters) -> dict:
    """Create a Stable Diffusion 2 inference session.

    Parameters
    ----------
    client : TestClient
        The API client.
    name : str
        Session name.
    **parameters
        Parameters replacing the defaults.

    Returns
    -------
    dict
        The created session.
    """
    response = client.post(
        SESSIONS,
        json={
            "model_name": "StableDiffusion2",
            "task_name": "TextToImageGenerationTask",
            "parameters": {**SD2_PARAMETERS, **parameters},
            "name": name,
            "description": None,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _history(client: TestClient, session_id: int) -> list:
    """Return the raw parameter history entries of a session.

    Parameters
    ----------
    client : TestClient
        The API client.
    session_id : int
        The session.

    Returns
    -------
    list
        The history entries.
    """
    response = client.get(f"{SESSIONS}{session_id}/parameters-history")
    assert response.status_code == 200, response.text
    return response.json()


def test_an_update_off_the_multiple_is_refused(client: TestClient):
    """A width that is not a multiple of 8 is refused and nothing is stored."""
    session = _create_session(client, "params_multiple_of")

    response = client.put(
        f"{SESSIONS}{session['id']}/parameters",
        json={**SD2_PARAMETERS, "width": 513},
    )

    assert response.status_code == 400, response.text
    detail = response.json()["detail"]
    assert detail["errors"] == [{"field": "width", "reason": "multiple_of", "limit": 8}]
    assert "StableDiffusion2" in detail["detail"]
    stored = client.get(f"{SESSIONS}{session['id']}").json()
    assert stored["parameters"]["width"] == 256
    assert len(_history(client, session["id"])) == 1


def test_an_update_below_the_minimum_is_refused(client: TestClient):
    """A value under the field's lower bound is refused and nothing is stored."""
    session = _create_session(client, "params_below_minimum")

    response = client.put(
        f"{SESSIONS}{session['id']}/parameters",
        json={"num_inference_steps": 0},
    )

    assert response.status_code == 400, response.text
    assert response.json()["detail"]["errors"] == [
        {"field": "num_inference_steps", "reason": "ge", "limit": 1}
    ]
    stored = client.get(f"{SESSIONS}{session['id']}").json()
    assert stored["parameters"]["num_inference_steps"] == 1
    assert len(_history(client, session["id"])) == 1


def test_a_valid_update_is_stored(client: TestClient):
    """A valid update is merged, stored and recorded as before."""
    session = _create_session(client, "params_valid_update")

    response = client.put(
        f"{SESSIONS}{session['id']}/parameters",
        json={"width": 512, "num_inference_steps": 4},
    )

    assert response.status_code == 200, response.text
    expected = {**SD2_PARAMETERS, "width": 512, "num_inference_steps": 4}
    assert response.json()["parameters"] == expected
    stored = client.get(f"{SESSIONS}{session['id']}").json()
    assert stored["parameters"] == expected
    history = _history(client, session["id"])
    assert len(history) == 2
    assert history[-1]["parameters"] == expected


def test_create_answers_with_the_same_error_body(client: TestClient):
    """Session creation lists the failing fields in the same shape."""
    response = client.post(
        SESSIONS,
        json={
            "model_name": "StableDiffusion2",
            "task_name": "TextToImageGenerationTask",
            "parameters": {**SD2_PARAMETERS, "width": 513, "height": 32},
            "name": "params_create_error",
            "description": None,
        },
    )

    assert response.status_code == 400, response.text
    detail = response.json()["detail"]
    assert detail["errors"] == [
        {"field": "width", "reason": "multiple_of", "limit": 8},
        {"field": "height", "reason": "ge", "limit": 64},
    ]
    assert "StableDiffusion2" in detail["detail"]
    listed = client.get(SESSIONS).json()
    assert "params_create_error" not in {session["name"] for session in listed}
