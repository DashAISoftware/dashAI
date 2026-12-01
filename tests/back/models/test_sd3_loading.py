"""Tests where Stable Diffusion 3 loads from and which token it sends."""

from unittest.mock import MagicMock

import pytest
from kink import di

from DashAI.back.models.hugging_face import stable_diffusion_v3_model as sd3_module
from DashAI.back.models.hugging_face.stable_diffusion_v3_model import (
    StableDiffusion3Medium,
)

_PARAMS = {
    "model_name": "stabilityai/stable-diffusion-3-medium-diffusers",
    "negative_prompt": "",
    "num_inference_steps": 1,
    "guidance_scale": 7.0,
    "device": "CPU",
    "seed": 42,
    "width": 256,
    "height": 256,
    "num_images_per_prompt": 1,
}


class _UntouchableStore:
    def __getattr__(self, name):
        raise AssertionError(f"The credential store was used: {name}")


@pytest.fixture
def component_root(tmp_path):
    """Point COMPONENT_PATH at a temporary directory."""
    try:
        previous = di["config"]
    except KeyError:
        previous = None
    di["config"] = {"COMPONENT_PATH": str(tmp_path)}
    yield tmp_path
    if previous is None:
        del di["config"]
    else:
        di["config"] = previous


@pytest.fixture
def untouchable_credential_store():
    """Fail the test if anything reads the credential store."""
    try:
        previous = di["credential_store"]
    except KeyError:
        previous = None
    di["credential_store"] = _UntouchableStore()
    yield
    if previous is None:
        del di["credential_store"]
    else:
        di["credential_store"] = previous


@pytest.fixture
def from_pretrained(monkeypatch):
    """Replace the diffusers Hub loader and keep the pipeline on the CPU."""
    from diffusers import DiffusionPipeline

    loader = MagicMock(return_value=MagicMock())
    monkeypatch.setattr(DiffusionPipeline, "from_pretrained", loader)
    monkeypatch.setattr(sd3_module, "place_pipeline", lambda pipeline, *_: pipeline)
    monkeypatch.setattr(
        "huggingface_hub.login",
        MagicMock(side_effect=AssertionError("huggingface_hub.login was called")),
    )
    return loader


def test_downloaded_model_loads_locally_without_credentials(
    component_root, untouchable_credential_store, from_pretrained
):
    leaf = StableDiffusion3Medium.MODEL_NAME.split("/")[-1]
    repo_dir = component_root / "StableDiffusion3Medium" / leaf
    repo_dir.mkdir(parents=True)
    (repo_dir / "model_index.json").write_text("{}")

    StableDiffusion3Medium(**_PARAMS)

    assert from_pretrained.call_args.args == (str(repo_dir),)
    assert from_pretrained.call_args.kwargs["token"] is None


def test_hub_fallback_sends_the_stored_token(
    component_root, credential_store, from_pretrained
):
    credential_store.save("HuggingFaceCredential", "hf_stored")

    StableDiffusion3Medium(**_PARAMS)

    assert from_pretrained.call_args.args == (StableDiffusion3Medium.MODEL_NAME,)
    assert from_pretrained.call_args.kwargs["token"] == "hf_stored"
