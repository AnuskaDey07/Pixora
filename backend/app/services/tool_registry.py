"""Single source of truth for tools: planner prompt, validation, defaults."""
from __future__ import annotations

from typing import Any

FORMATS = ["PNG", "JPEG", "WEBP"]
DEHAZE_SIZE = {"OTS": "B", "ohaze": "B", "densehaze": "B", "ITS": "L"}

TOOLS: dict[str, dict[str, Any]] = {
    "resize": {
        "desc": "Resize to an exact width/height in pixels. If only one is given, aspect ratio is kept.",
        "params": {
            "width": {"type": "int", "min": 16, "max": 4096},
            "height": {"type": "int", "min": 16, "max": 4096},
            "format": {"enum": FORMATS},
        },
        "required": ["width", "height"],
    },
    "convert": {
        "desc": "Convert the image to another file format.",
        "params": {"format": {"enum": FORMATS}},
        "required": ["format"],
    },
    "remove_bg": {"desc": "Remove the background (transparent PNG).", "params": {}},
    "dehaze": {
        "desc": "Remove haze/fog. dataset: OTS=outdoor (default), ITS=indoor, ohaze=outdoor real haze, densehaze=very dense haze.",
        "params": {
            "size": {"enum": ["B", "L"]},
            "dataset": {"enum": ["OTS", "ITS", "ohaze", "densehaze"]},
        },
        "defaults": {"size": "B", "dataset": "OTS"},
    },
    "censor": {
        "desc": "Blur or pixelate the exposed private areas of a person (nudity) so the picture is safe to share.",
        "params": {"mode": {"enum": ["blur", "pixelate"]}},
        "defaults": {"mode": "blur"},
    },
    "prompt_blur": {
        "desc": "Blur one named thing in the picture, such as a face, a license plate or the background.",
        "params": {"prompt": {"type": "str"}},
        "required": ["prompt"],
    },
    "detect_objects": {
        "desc": "Detect objects and return labels/boxes (no new image).",
        "params": {"confidence_threshold": {"type": "float", "min": 0.05, "max": 0.95}},
        "defaults": {"confidence_threshold": 0.15},
        "produces_image": False,
    },
    "detect_nsfw": {"desc": "Check for NSFW content (no new image).", "params": {}, "produces_image": False},
    "detect_ai": {"desc": "Check if the image is AI-generated (no new image).", "params": {}, "produces_image": False},
    # GPU tools: params NOT verified against tasks/generate.py yet
    "generate": {
        "desc": "Generate a new image from a text prompt.",
        "params": {
            "prompt": {"type": "str"},
            "width": {"type": "int", "min": 256, "max": 1024},
            "height": {"type": "int", "min": 256, "max": 1024},
        },
        "required": ["prompt"],
        "defaults": {"width": 512, "height": 512},
        "needs_image": False,
        "gpu": True,
    },
    "img2img": {"desc": "Restyle the image following a prompt.", "params": {"prompt": {"type": "str"}}, "required": ["prompt"], "gpu": True},
    "compose_bg": {
        "desc": "Put the cut-out subject (after remove_bg) on a new background: a colour or a described scene.",
        "params": {"prompt": {"type": "str"}},
        "required": ["prompt"],
        "gpu": True,
    },
    # inpaint is Studio only: it needs a painted mask, which chat cannot provide
    "controlnet": {"desc": "Guided generation from the image structure.", "params": {"prompt": {"type": "str"}}, "required": ["prompt"], "gpu": True},
}


def produces_image(tool: str) -> bool:
    return TOOLS[tool].get("produces_image", True)


def needs_image(tool: str) -> bool:
    return TOOLS[tool].get("needs_image", True)


def is_gpu(tool: str) -> bool:
    return bool(TOOLS[tool].get("gpu"))


def validate_params(tool: str, params: dict | None, image=None) -> tuple[dict, str | None]:
    """Clean LLM/user params. Returns (clean_params, error_or_None).
    `image` is any object with .width/.height (the step's input Image)."""
    spec = TOOLS.get(tool)
    if spec is None:
        return {}, f"unknown tool: {tool}"

    out: dict[str, Any] = dict(spec.get("defaults", {}))
    for key, val in (params or {}).items():
        p = spec["params"].get(key)
        if p is None:
            continue  # drop unknown keys
        try:
            if "enum" in p:
                match = {e.lower(): e for e in p["enum"]}.get(str(val).lower())
                if match is None:
                    continue
                val = match
            elif p["type"] == "int":
                val = max(p["min"], min(p["max"], int(val)))
            elif p["type"] == "float":
                val = max(p["min"], min(p["max"], float(val)))
            else:
                val = str(val).strip()[:500]
        except (TypeError, ValueError):
            continue
        out[key] = val

    if tool == "resize" and image is not None:
        w, h = out.get("width"), out.get("height")
        if w and not h:
            out["height"] = max(16, round(image.height * w / image.width))
        elif h and not w:
            out["width"] = max(16, round(image.width * h / image.height))

    if tool == "dehaze":
        out["size"] = DEHAZE_SIZE.get(out.get("dataset"), "B")

    missing = [k for k in spec.get("required", []) if not out.get(k)]
    if missing:
        return out, "missing: " + ", ".join(missing)
    return out, None


def describe_for_llm() -> str:
    """Compact tool list for the planner prompt."""
    lines = []
    for name, s in TOOLS.items():
        ps = ", ".join(f"{k}({v.get('enum') or v['type']})" for k, v in s["params"].items()) or "none"
        gpu = " GPU-only." if s.get("gpu") else ""
        lines.append(f"- {name}: {s['desc']} Params: {ps}.{gpu}")
    return "\n".join(lines)