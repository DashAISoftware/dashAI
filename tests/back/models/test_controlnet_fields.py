"""Tests for the negative prompt, seed and guidance fields of the ControlNets."""

import pytest

from DashAI.back.models.hugging_face.controlnet_fields import seeded_generator
from DashAI.back.models.hugging_face.sd15_depth_controlnet_model import (
    SD15DepthControlNetModel,
)
from DashAI.back.models.hugging_face.sd15_hed_controlnet_model import (
    SD15HEDControlNetModel,
)
from DashAI.back.models.hugging_face.sd15_openpose_controlnet_model import (
    SD15OpenPoseControlNetModel,
)
from DashAI.back.models.hugging_face.sdxl_canny_controlnet_model import (
    SDXLCannyControlNetModel,
)
from DashAI.back.models.hugging_face.stable_diffusion_v1_depth_controlnet import (
    StableDiffusionXLV1ControlNet,
)

ALL_CONTROLNETS = [
    SD15DepthControlNetModel,
    SD15HEDControlNetModel,
    SD15OpenPoseControlNetModel,
    SDXLCannyControlNetModel,
    StableDiffusionXLV1ControlNet,
]
SDXL_CONTROLNETS = [SDXLCannyControlNetModel, StableDiffusionXLV1ControlNet]


def _placeholders(cls):
    properties = cls.SCHEMA.model_json_schema()["properties"]
    return {key: prop.get("placeholder") for key, prop in properties.items()}


def _stored_params(cls):
    """Parameters saved before the new fields existed."""
    new_fields = {"negative_prompt", "seed"}
    if cls in SDXL_CONTROLNETS:
        new_fields.add("guidance_scale")
    return {
        key: value for key, value in _placeholders(cls).items() if key not in new_fields
    }


@pytest.mark.parametrize("cls", ALL_CONTROLNETS)
def test_every_controlnet_exposes_a_negative_prompt_and_a_seed(cls):
    fields = cls.SCHEMA.model_fields
    assert "negative_prompt" in fields
    assert _placeholders(cls)["seed"] == -1


@pytest.mark.parametrize("cls", SDXL_CONTROLNETS)
def test_sdxl_controlnets_expose_the_pipeline_guidance(cls):
    """The SDXL pipelines ran at a hidden 5.0; it is now a field with that value."""
    assert _placeholders(cls)["guidance_scale"] == 5.0


@pytest.mark.parametrize("cls", ALL_CONTROLNETS)
def test_stored_params_without_the_new_fields_still_validate(cls):
    validated = cls.SCHEMA.model_validate(_stored_params(cls))

    assert validated.negative_prompt is None
    assert validated.seed == -1
    if cls in SDXL_CONTROLNETS:
        assert validated.guidance_scale == 5.0


def test_sdxl_depth_starts_from_the_model_card_recipe():
    placeholders = _placeholders(StableDiffusionXLV1ControlNet)

    assert placeholders["num_inference_steps"] == 30
    assert placeholders["controlnet_conditioning_scale"] == 0.5


def test_canny_negative_prompt_starts_from_the_model_card_text():
    schema = SDXLCannyControlNetModel.SCHEMA.model_json_schema()
    assert "low quality, bad quality, sketches" in str(
        schema["properties"]["negative_prompt"]
    )


@pytest.mark.parametrize("seed", [None, -1])
def test_a_negative_seed_leaves_the_noise_random(seed):
    assert seeded_generator(seed, "cpu") is None


def test_a_fixed_seed_repeats_the_noise():
    torch = pytest.importorskip("torch")
    first = seeded_generator(0, "cpu")
    second = seeded_generator(0, "cpu")

    assert torch.equal(
        torch.randn(4, generator=first), torch.randn(4, generator=second)
    )
