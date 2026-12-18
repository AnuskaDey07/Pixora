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
_PRIVATE = (r"private|nsfw|nud(e|ity)|naked|explicit|sensitive|intimate|genital|breast|nipple|"
            r"butt|inappropriate|adult|uncovered|exposed|nsfw")
_CENSOR = re.compile(rf"\b(blur|censor|pixelate|pixelise|pixelize|mosaic|cover|hide|mask)\b.{{0,40}}({_PRIVATE})|"
                     rf"({_PRIVATE}).{{0,40}}\b(blur|censor|pixelate|pixelise|pixelize|mosaic|cover|hide|mask)", re.I)
_CENSOR_BARE = re.compile(r"^(please )?(censor|make) (this|it|the (image|photo|picture))( safe| sfw)?[\s.!]*$|^censor\b", re.I)
_BLUR = re.compile(r"^(please |can you |could you )?(blur|pixelate|pixelise|pixelize)\s+(out\s+)?(?:the |a |an |his |her |their |my )?(?P<what>[\w\- ]{2,40}?)[\s.!]*$", re.I)
# Words that make a request about the picture on screen. Without one, a new prompt is a new image.
_EDITS = re.compile(
    r"^(please |can you |could you )?(make|turn|change|add|remove|replace|put|give|apply|convert|brighten|darken|"
    r"colou?r|fix|enhance|rotate|erase|delete|swap|restyle|edit|improve|increase|decrease|keep|move|blur|sharpen|smooth|"
    r"more|less|now|also|and|but)\b|"
    r"\b(it|this|that|these|those|the (image|photo|picture)|him|her|them)\b|\b(style|look like|looks like)\b", re.I)
_REMOVE_BG = re.compile(r"\b(remove|erase|delete|cut ?out|get rid of)\b.{0,25}\b(background|bg)\b", re.I)
_NEW_BG = (
    re.compile(r"\b(?:replace|swap|change|switch|set|make|turn)\b[^.]{0,30}?\b(?:background|bg|backdrop)\b\s*(?:\w+\s+){0,2}?(?:with|to|into|as|by|using)\s+(?P<w>.+)$", re.I),
    re.compile(r"\b(?:make|turn)\s+(?:the|its|his|her)\s+(?:background|bg|backdrop)\s+(?P<w>.+)$", re.I),
    re.compile(r"\b(?:replace|swap|change|switch)\s+(?:it|that|this|them)\s+(?:with|to|into|by)\s+(?P<w>.+)$", re.I),
    re.compile(r"\b(?:put|place|set|move)\s+(?:it|him|her|them|this|the subject)\s+(?:on|in|against|at|into|onto)\s+(?P<w>.+)$", re.I),
    re.compile(r"(?:\band\b|\bthen\b|,)\s*(?:add|use|put|insert)\s+(?:in\s+)?(?P<w>.+)$", re.I),
    re.compile(r"\b(?:give|with)\s+(?:it|him|her|them|this)?\s*(?:a|an|the)?\s*(?P<w>[\w ,'-]{2,60}?)\s+(?:background|backdrop)\b", re.I),
)
_TAIL = re.compile(r"\s*(?:,|;|\band\b|\bthen\b)\s*(?=(?:resize|scale|convert|shrink|enlarge|save|export|dehaze|remove|erase|cut ?out|sharpen|brighten|darken|make (?:it|him|her|them|everything)|turn (?:it|him|her|them))\b).*$", re.I)
_NOT_A_SCENE = {"transparent", "clear", "empty", "none", "nothing", "removed", "gone", "blank"}
_ORDER = {"img2img": 0, "dehaze": 1, "censor": 1, "prompt_blur": 1, "remove_bg": 2, "compose_bg": 3,
          "detect_objects": 4, "detect_nsfw": 4, "detect_ai": 4, "resize": 5, "convert": 6}
_SPLIT = re.compile(r"\s*(?:,|;|\bthen\b|\band then\b|\band\b)\s*", re.I)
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


def _new_background(text: str, image) -> dict | None:
    """'Remove the background and replace it with a beach' is two tools in order."""
    if image is None or not re.search(r"background|\bbg\b|backdrop", text, re.I):
        return None
    for pattern in _NEW_BG:
        m = pattern.search(text)
        if not m:
            continue
        tail = _TAIL.search(m["w"])
        what = (m["w"][:tail.start()] if tail else m["w"]).strip(" .!,")
        what = re.sub(r"\s+(background|backdrop|bg)$", "", what, flags=re.I).strip()
        what = re.sub(r"^(?:a|an|the)\s+(?=(?:new|different)\b)", "", what, flags=re.I)
        if len(what) < 2 or what.lower() in _NOT_A_SCENE or what.lower() in ("it", "background", "new background"):
            continue
        steps = [{"tool": "remove_bg", "params": {}}, {"tool": "compose_bg", "params": {"prompt": what[:300]}}]
        if tail:
            tools, edits = [], []
            for part in _SPLIT.split(m["w"][tail.start():]):
                if planner._clause(part):
                    tools.append(part)
                elif part.strip():
                    edits.append(part.strip())
            if tools:
                steps += planner.plan(" then ".join(tools), image=image)["steps"]
            if edits:
                steps.append({"tool": "img2img", "params": {"prompt": ", ".join(edits)[:500]}})
            seen, unique = set(), []
            for st in steps:  # "remove the background" said twice is still one job
                if st["tool"] in ("remove_bg", "compose_bg") and st["tool"] in seen:
                    continue
                seen.add(st["tool"])
                unique.append(st)
            order = {"remove_bg": 0, "compose_bg": 1, "img2img": 2, "resize": 5, "convert": 6}
            steps = sorted(unique, key=lambda st: order.get(st["tool"], 4))
        return _checked(steps)
    return None


def _compound(text: str, image, explicit: bool, styled: str) -> dict | None:
    """Mixes AI edits with tools: 'make it brighter and remove the background'."""
    if image is None:
        return None
    parts = [p for p in _SPLIT.split(text) if p.strip()]
    if len(parts) < 2:
        return None
    tools, edits = [], []
    for part in parts:
        if planner._clause(part):
            tools.append(part)
        elif _EDITS.search(part) or explicit:
            edits.append(part.strip())
        else:
            return None  # a list inside one sentence ("a dog and a cat"), not separate jobs
    if not tools or not edits:
        return None
    planned = planner.plan(" then ".join(tools), image=image)
    if not planned["steps"]:
        return None
    steps = [{"tool": "img2img", "params": {"prompt": ", ".join(edits)[:500]}}, *planned["steps"]]
    # AI edits come first: they cannot keep transparency, and resizing is always last.
    steps.sort(key=lambda st: _ORDER.get(st["tool"], 3))
    return _checked(steps)


def route(text: str, image=None, history=(), options: dict | None = None, references: int = 0,
          explicit: bool = False) -> dict:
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

    if image is not None and (_CENSOR.search(text) or _CENSOR_BARE.match(text)):
        mode = "pixelate" if re.search(r"pixel|mosaic", text, re.I) else "blur"
        return {"reply": "", "steps": [{"tool": "censor", "params": {"mode": mode}}]}
    blur = _BLUR.match(text)
    if image is not None and blur and not re.search(r"background|bg\b", text, re.I):
        return {"reply": "", "steps": [{"tool": "prompt_blur", "params": {"prompt": blur["what"].strip()}}]}

    wants_new = bool(_CREATE.match(text)) and not _REFERS.search(text)
    if wants_new or (aspect in ASPECTS and image is None):
        return _generate(styled, aspect)

    swapped = _new_background(text, image)
    if swapped is not None:
        return swapped
    mixed = _compound(text, image, explicit, styled)
    if mixed is not None:
        return mixed

    is_tool = bool(_TOOL_WORDS.search(text)) and not _ADDS.match(text)
    if not is_tool:
        if _QUESTION.match(text):
            return _reply(CAPABILITIES)
        # A picture is edited only when the person pointed at it (attached it, replied to it,
        # or chose it) or the words are about it. Otherwise this is a new image.
        if image is not None and (explicit or _EDITS.search(text)):
            return _edit(styled)
        return _generate(styled, aspect)

    factor = _scale(text)
    if factor and image is not None:
        size = {k: max(16, min(4096, round(v * factor)))
                for k, v in (("width", image.width), ("height", image.height))}
        return {"reply": "", "steps": [{"tool": "resize", "params": size}]}

    result = planner.plan(text, image=image, history=history)
    if result["steps"]:
        return _checked(result["steps"])
    if result["reply"] == planner.HELP or result["reply"].startswith("I can't do"):
        return _edit(styled) if image is not None and (explicit or _EDITS.search(text)) else _generate(styled, aspect)
    return result
