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
        threshold = float(params.get("threshold", 0.25))
        src = image.convert("RGB")
        frame = cv2.cvtColor(np.array(src), cv2.COLOR_RGB2BGR)
        height, width = frame.shape[:2]

        # The detector works on a fixed size internally, so a high-resolution picture is fine.
        found = [d for d in _load().detect(frame) if d["class"] in _AREAS and d["score"] >= threshold]
        if not found:
            return MLResult(ok=False, error="No exposed areas were found to blur. In full screen, use Blur to cover an area by hand.")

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
