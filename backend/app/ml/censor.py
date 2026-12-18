"""Blur the exposed private areas of a picture. No classifier gate: the person asked for it."""
from __future__ import annotations

import time
from typing import Any

import numpy as np
import cv2
from PIL import Image

from app.ml.base import MLResult

_detector = None

# NudeNet labels for areas that are uncovered.
_AREAS = {
    "FEMALE_BREAST_EXPOSED", "FEMALE_GENITALIA_EXPOSED", "MALE_GENITALIA_EXPOSED",
    "BUTTOCKS_EXPOSED", "ANUS_EXPOSED",
}


def _load():
    global _detector
    if _detector is None:
        from nudenet import NudeDetector
        _detector = NudeDetector()
    return _detector


def _views(width: int, height: int) -> list[tuple[int, int, int, int]]:
    """The whole picture, plus 2x2 crops that overlap by a third, so small subjects get a closer look."""
    views = [(0, 0, width, height)]
    if min(width, height) >= 640:
        cw, ch = int(width * 0.67), int(height * 0.67)
        for x0 in (0, width - cw):
            for y0 in (0, height - ch):
                views.append((x0, y0, x0 + cw, y0 + ch))
    return views


def _soften(region: np.ndarray, mode: str) -> np.ndarray:
    h, w = region.shape[:2]
    if mode == "pixelate":
        block = max(8, max(h, w) // 8)
        small = cv2.resize(region, (max(1, w // block), max(1, h // block)), interpolation=cv2.INTER_LINEAR)
        return cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)
    k = (max(h, w) // 2) | 1  # odd, strong enough that nothing is recognisable
    return cv2.GaussianBlur(region, (k, k), 0)


def censor(image: Image.Image, params: dict[str, Any]) -> MLResult:
    start = time.time()
    try:
        mode = "pixelate" if params.get("mode") == "pixelate" else "blur"
        threshold = float(params.get("threshold", 0.15))
        src = image.convert("RGB")
        frame = cv2.cvtColor(np.array(src), cv2.COLOR_RGB2BGR)
        height, width = frame.shape[:2]

        # The detector sees a small fixed-size view, so a person who fills only part of a large
        # picture is easy to miss. Look at the whole picture and at overlapping crops.
        found = []
        for x0, y0, x1, y1 in _views(width, height):
            for d in _load().detect(np.ascontiguousarray(frame[y0:y1, x0:x1])):
                if d["class"] in _AREAS and d["score"] >= threshold:
                    bx, by, bw, bh = d["box"]
                    found.append({"box": [bx + x0, by + y0, bw, bh], "score": d["score"]})
        if not found:
            return MLResult(ok=False, error="No exposed areas were found to blur. Open the picture in full screen and use Blur to paint over the area by hand.")

        for d in found:
            x, y, w, h = d["box"]
            pad_x, pad_y = int(w * 0.25), int(h * 0.25)
            x1, y1 = max(0, int(x) - pad_x), max(0, int(y) - pad_y)
            x2, y2 = min(width, int(x + w) + pad_x), min(height, int(y + h) + pad_y)
            if x2 > x1 and y2 > y1:
                frame[y1:y2, x1:x2] = _soften(frame[y1:y2, x1:x2], mode)

        out = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        return MLResult(ok=True, output=out, meta={
            "model": "NudeNet", "regions_blurred": len(found), "elapsed_ms": int((time.time() - start) * 1000),
        })
    except Exception as exc:
        return MLResult(ok=False, error=str(exc))
