"""Turns a chat message into image steps.

Explicit requests (resize, background, detection...) go through the planner. Everything
else about a picture is an AI edit, and without a picture it is a new image.
"""
from __future__ import annotations

import os
import re

from app.services import planner, tool_registry as reg

# width, height for new images
ASPECTS = {"1:1": (1024, 1024), "3:4": (896, 1152), "4:3": (1152, 896),
           "16:9": (1344, 768), "9:16": (768, 1344)}

CAPABILITIES = (
    "I work with images. Describe a picture and I'll create it, or attach a photo and tell me "
    "what to change: restyle it, add or remove things, remove the background, dehaze, resize, "
    "convert the format, find objects or check whether it is AI-made. Open any picture to erase, "
    "crop, mark up or adjust it."
)

_GREETING = re.compile(r"^(hi+|hello|hey|yo|good (morning|afternoon|evening)|namaste)\b[\s!.,]*(there|pixora)?[\s!.]*$", re.I)
_THANKS = re.compile(r"^(thanks?( you)?|thank u|great|nice|awesome|cool|ok(ay)?)[\s!.]*$", re.I)
_CREATE = re.compile(r"^(please |can you |could you )?(generate|create|draw|imagine|paint|design|illustrate)\b", re.I)
_REFERS = re.compile(r"\b(this|it|the (image|photo|picture)|my (image|photo|picture))\b", re.I)
_ADDS = re.compile(r"^(please |can you |could you )?(add|put|give)\b", re.I)
_TOOL_WORDS = re.compile(
    r"background|\bbg\b|transparent|de-?haze|haz[ey]|fog|mist|resize|\bscale\b|shrink|enlarge|"
    r"\d+\s*(px|pixels)|\d+\s*[x×]\s*\d+|twice|double|\bhalf\b|bigger|smaller|"
    r"\b(png|jpe?g|webp)\b|nsfw|explicit|ai[- ]?(generated|made)|made by ai|is (this|it) (ai|fake|real)|"
    r"\bdetect|what('s| is| are).{0,12}\b(in|on)\b|find .{0,12}objects?", re.I)
_QUESTION = re.compile(r"^(what|how|why|who|when|where|are you|do you|can you help|help)\b", re.I)


def _reply(text: str) -> dict:
    return {"reply": text, "steps": []}


def _scale(text: str) -> float | None:
    t = text.lower()
    if not re.search(r"size|scale|big|small|large|resize|shrink|enlarge", t):
        return None
    if re.search(r"\b(twice|double|2x)\b", t):
        return 0.5 if "small" in t else 2.0
    if re.search(r"\bhalf\b", t):
        return 0.5
    pct = re.search(r"(\d+)\s*%", t)
    return int(pct[1]) / 100 if pct and int(pct[1]) else None


def _gpu_ready() -> bool:
    return os.getenv("GPU_ENABLED", "false").lower() == "true"


def _checked(steps: list[dict]) -> dict:
    if any(reg.is_gpu(s["tool"]) for s in steps) and not _gpu_ready():
        return _reply("That needs the GPU worker, which isn't enabled on this server.")
    return {"reply": "", "steps": steps}


def _generate(prompt: str, aspect: str | None) -> dict:
    width, height = ASPECTS.get(aspect or "", ASPECTS["1:1"])
    return _checked([{"tool": "generate", "params": {"prompt": prompt, "width": width, "height": height}}])


def _edit(prompt: str) -> dict:
    return _checked([{"tool": "img2img", "params": {"prompt": prompt}}])


def route(text: str, image=None, history=(), options: dict | None = None, references: int = 0) -> dict:
    """-> {"reply": str, "steps": [{"tool": str, "params": dict}]}"""
    options = options or {}
    text = text.strip()
    style = str(options.get("style") or "").strip()[:60]
    aspect = options.get("aspect")
    styled = f"{text}, in {style} style" if style else text
    styled = styled[:500]

    if _GREETING.match(text):
        return _reply("Hello! What shall we make? " + CAPABILITIES)
    if _THANKS.match(text):
        return _reply("You're welcome. Tell me what to change next.")
    if references and image is not None:
        return _edit(styled)

    wants_new = bool(_CREATE.match(text)) and not _REFERS.search(text)
    if wants_new or (aspect in ASPECTS and image is None):
        return _generate(styled, aspect)

    is_tool = bool(_TOOL_WORDS.search(text)) and not _ADDS.match(text)
    if not is_tool:
        if _QUESTION.match(text):
            return _reply(CAPABILITIES)
        return _edit(styled) if image is not None else _generate(styled, aspect)

    factor = _scale(text)
    if factor and image is not None:
        size = {k: max(16, min(4096, round(v * factor)))
                for k, v in (("width", image.width), ("height", image.height))}
        return {"reply": "", "steps": [{"tool": "resize", "params": size}]}

    result = planner.plan(text, image=image, history=history)
    if result["steps"]:
        return _checked(result["steps"])
    if result["reply"] == planner.HELP or result["reply"].startswith("I can't do"):
        return _edit(styled) if image is not None else _generate(styled, aspect)
    return result
