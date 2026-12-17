"""Prompt -> plan. LLM (any OpenAI-compatible endpoint) with regex fallback."""
from __future__ import annotations

import json
import logging
import os
import re

import requests

from app.services import tool_registry as reg

log = logging.getLogger(__name__)
MAX_STEPS = 5
HELP = ("I can remove backgrounds, dehaze, resize, convert formats and run detection "
        "(objects / NSFW / AI-generated). Try: 'remove the background then resize to 512'.")

SYSTEM = """You plan image-editing steps. Reply with JSON only:
{{"reply": "<one short sentence>", "steps": [{{"tool": "<name>", "params": {{}}}}]}}
Rules: use only the tools below, in the order to apply them. Fill only params the user implied or that are obvious. If the request is unclear or unsupported, return "steps": [] and ask one short question in "reply".
Image is {w}x{h}. Previous tools in this chat: {hist}.
Tools:
{tools}"""


# ---------- LLM planner ----------
def _llm_plan(text, image, history):
    base, key, model = (os.getenv(k, "") for k in
                        ("PLANNER_BASE_URL", "PLANNER_API_KEY", "PLANNER_MODEL"))
    if not (base and key and model):
        return None
    system = SYSTEM.format(
        w=image.width if image else "?", h=image.height if image else "?",
        hist=", ".join(history[-3:]) or "none", tools=reg.describe_for_llm(),
    )
    r = requests.post(
        f"{base.rstrip('/')}/chat/completions",
        headers={"Authorization": f"Bearer {key}"},
        json={"model": model, "temperature": 0, "max_tokens": 400,
              "response_format": {"type": "json_object"},
              "messages": [{"role": "system", "content": system},
                           {"role": "user", "content": text[:500]}]},
        timeout=10,
    )
    r.raise_for_status()
    raw = r.json()["choices"][0]["message"]["content"].strip()
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.M).strip()
    return json.loads(raw)


# ---------- regex planner (fallback) ----------
def _scale_from_text(text: str) -> float | None:
    """'by 50%', '2x', 'twice', 'half' -> scale factor."""
    t = text.lower()
    down = re.search(r"reduce|shrink|smaller|decrease", t)
    pct = re.search(r"(\d+(?:\.\d+)?)\s*(%|percent)", t)
    if pct:
        v = float(pct[1]) / 100
        if re.search(r"(reduce|shrink|decrease)\D{0,20}by|smaller", t):
            return 1 - v if v < 1 else None
        if re.search(r"(increase|enlarge)\D{0,20}by|bigger|larger", t):
            return 1 + v
        return v or None
    times = re.search(r"(\d+(?:\.\d+)?)\s*(x|times)\b", t)
    if times and float(times[1]) > 0:
        return 1 / float(times[1]) if down else float(times[1])
    if re.search(r"\b(twice|double)\b", t):
        return 0.5 if down else 2.0
    if re.search(r"\bhalf\b|\bhalve\b", t):
        return 0.5
    return None


def _clause(c: str) -> list[dict]:
    c = c.lower().strip()
    if re.search(r"(remove|erase|delete|cut ?out).{0,20}(background|bg)|remove[- ]?bg|transparent", c):
        return [{"tool": "remove_bg", "params": {}}]
    if re.search(r"de-?haze|\bhaz(e|y)\b|\bfog(gy)?\b|\bmist(y)?\b", c):
        p = {}
        if re.search(r"indoor|inside|room", c):
            p["dataset"] = "ITS"
        elif re.search(r"dense|heavy|thick", c):
            p["dataset"] = "densehaze"
        elif re.search(r"real|natural", c):
            p["dataset"] = "ohaze"
        return [{"tool": "dehaze", "params": p}]
    if _scale_from_text(c) and re.search(r"scale|size|shrink|enlarge|big|small|large|halve", c):
        return [{"tool": "resize", "params": {}}]
    m = re.search(r"\b(png|jpe?g|webp)\b", c)
    if m and re.search(r"convert|export|save as|format|change .{0,10}to", c):
        return [{"tool": "convert", "params": {"format": m[1].upper().replace("JPG", "JPEG")}}]
    if re.search(r"resize|scale|shrink|enlarge|\d+\s*(px|pixels)|\d+\s*[x×]\s*\d+", c):
        pair = re.search(r"(\d+)\s*[x×]\s*(\d+)", c)
        if pair:
            return [{"tool": "resize", "params": {"width": int(pair[1]), "height": int(pair[2])}}]
        w, h = re.search(r"width\D{0,8}(\d+)", c), re.search(r"height\D{0,8}(\d+)", c)
        n = re.search(r"(\d+)", c)
        p = {}
        if w: p["width"] = int(w[1])
        if h: p["height"] = int(h[1])
        if not p and n: p["width"] = int(n[1])
        return [{"tool": "resize", "params": p}]
    if re.search(r"nsfw|explicit|adult", c):
        return [{"tool": "detect_nsfw", "params": {}}]
    if re.search(r"ai[- ]generated|made by ai|is (this|it) (ai|fake)", c):
        return [{"tool": "detect_ai", "params": {}}]
    if re.search(r"detect|what('s| is).{0,10}(in|on)|objects?", c):
        return [{"tool": "detect_objects", "params": {}}]
    return []


def _regex_plan(text: str) -> dict:
    steps = []
    for part in re.split(r"\bthen\b|,|;|\band\b", text):
        if part.strip():
            steps += _clause(part)
    if not steps:
        return {"reply": HELP, "steps": []}
    return {"reply": "On it: " + " → ".join(s["tool"] for s in steps), "steps": steps}

def _grounded(params, text):
    """Keep numeric params only if the number appears in the user's text."""
    nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", text)]
    out = {}
    for k, v in (params or {}).items():
        if isinstance(v, str) and re.fullmatch(r"\d+(\.\d+)?", v.strip()):
            v = float(v)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            out[k] = v
        elif any(abs(v - n) < 1e-9 for n in nums):
            out[k] = v
    return out

# ---------- validation + entry point ----------
def _finalize(data: dict, image, text: str) -> dict:
    reply = str(data.get("reply") or "")[:300]
    out = []
    for s in (data.get("steps") or [])[:MAX_STEPS]:
        tool = s.get("tool") if isinstance(s, dict) else None
        if tool not in reg.TOOLS:
            return {"reply": f"I can't do '{tool}' yet. {HELP}", "steps": []}
        if reg.is_gpu(tool) and os.getenv("GPU_ENABLED", "false").lower() != "true":
            return {"reply": f"'{tool}' needs the GPU worker, which isn't enabled here.", "steps": []}
        if reg.needs_image(tool) and image is None:
            return {"reply": "Upload an image first.", "steps": []}
        raw = _grounded(s.get("params"), text)
        scale = _scale_from_text(text) if tool == "resize" else None
        if scale:
            raw = {k: v for k, v in raw.items() if k == "format"}
            raw["scale"] = scale
        params, err = reg.validate_params(tool, raw, image)
        if err:
            return {"reply": f"For {tool} I still need: {err.removeprefix('missing: ')}. "
                             "For example: 'resize to 512' or '800x600'.", "steps": []}
        out.append({"tool": tool, "params": params})
    if not out and not reply:
        reply = HELP
    return {"reply": reply, "steps": out}


def plan(text: str, image=None, history=()) -> dict:
    """-> {"reply": str, "steps": [{"tool": str, "params": dict}]}"""
    text = (text or "").strip()
    if not text:
        return {"reply": "Tell me what to do with the image.", "steps": []}
    data = None
    try:
        data = _llm_plan(text, image, list(history))
    except Exception as exc:  # timeout, 429, bad JSON, ...
        log.warning("LLM planner failed, using regex: %s", exc)
    if not isinstance(data, dict):
        data = _regex_plan(text)
    return _finalize(data, image, text)