from types import SimpleNamespace

import pytest

from app.services import chat_router

IMAGE = SimpleNamespace(width=800, height=600)


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    monkeypatch.setenv("GPU_ENABLED", "true")
    for key in ("PLANNER_BASE_URL", "PLANNER_API_KEY", "PLANNER_MODEL"):
        monkeypatch.delenv(key, raising=False)


def tools(text, image=None, **kwargs):
    return [s["tool"] for s in chat_router.route(text, image=image, **kwargs)["steps"]]


@pytest.mark.parametrize("text,image,expected", [
    ("a cat on a red roof", None, ["generate"]),
    ("generate a foggy mountain", IMAGE, ["generate"]),
    ("make it look like a watercolour", IMAGE, ["img2img"]),
    ("add fog to the valley", IMAGE, ["img2img"]),
    ("remove the car", IMAGE, ["img2img"]),
    ("remove the background", IMAGE, ["remove_bg"]),
    ("remove the background then convert to webp", IMAGE, ["remove_bg", "convert"]),
    ("what is in this photo?", IMAGE, ["detect_objects"]),
    ("blur the private regions", IMAGE, ["censor"]),
    ("remove the background and replace it with a beach", IMAGE, ["remove_bg", "compose_bg"]),
    ("change the background to white", IMAGE, ["remove_bg", "compose_bg"]),
    ("put him on a beach and remove the background", IMAGE, ["remove_bg", "compose_bg"]),
    ("replace the background with a red wall and make it brighter", IMAGE, ["remove_bg", "compose_bg", "img2img"]),
    ("make it brighter and remove the background", IMAGE, ["img2img", "remove_bg"]),
    ("remove the background, make it a cartoon, then convert to png", IMAGE, ["img2img", "remove_bg", "convert"]),
    ("make the background transparent", IMAGE, ["remove_bg"]),
    ("censor the nudity", IMAGE, ["censor"]),
    ("pixelate the explicit parts", IMAGE, ["censor"]),
    ("blur the face", IMAGE, ["prompt_blur"]),
    ("blur the background", IMAGE, ["img2img"]),
    # a new subject is a new image, even when a picture is open
    ("a red sports car at sunset", IMAGE, ["generate"]),
    ("a dog by a lake", IMAGE, ["generate"]),
    ("hello", None, []),
    ("what can you do?", None, []),
    ("remove the background", None, []),
])
def test_routing(text, image, expected):
    assert tools(text, image) == expected


def test_a_picked_picture_is_edited_whatever_the_words():
    assert tools("a red sports car", IMAGE, explicit=True) == ["img2img"]


def test_blur_mode_and_target():
    assert chat_router.route("pixelate the nudity", image=IMAGE)["steps"][0]["params"] == {"mode": "pixelate"}
    assert chat_router.route("blur the license plate", image=IMAGE)["steps"][0]["params"] == {"prompt": "license plate"}


def test_scale_keeps_shape():
    step = chat_router.route("make it half the size", image=IMAGE)["steps"][0]
    assert step == {"tool": "resize", "params": {"width": 400, "height": 300}}


def test_aspect_and_style():
    params = chat_router.route("a lake", options={"aspect": "16:9", "style": "anime"})["steps"][0]["params"]
    assert (params["width"], params["height"]) == (1344, 768)
    assert params["prompt"] == "a lake, in anime style"


def test_without_gpu(monkeypatch):
    monkeypatch.setenv("GPU_ENABLED", "false")
    result = chat_router.route("a lake")
    assert result["steps"] == [] and "GPU" in result["reply"]


def test_background_scene_is_passed_on():
    steps = chat_router.route("remove the background and replace it with a beach at sunset", image=IMAGE)["steps"]
    assert steps[1] == {"tool": "compose_bg", "params": {"prompt": "a beach at sunset"}}


def test_background_swap_keeps_a_trailing_resize_last():
    steps = chat_router.route("change the background to a forest, then resize to 512x512", image=IMAGE)["steps"]
    assert [s["tool"] for s in steps] == ["remove_bg", "compose_bg", "resize"]
