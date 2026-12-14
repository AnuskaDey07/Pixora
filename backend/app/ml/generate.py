"""Text-to-image with FLUX.2 klein 4B (the same pipeline img2img uses).

Params:
  prompt (str, required)
  width, height (int, default 1024; multiples of 16, 256..1536)
  steps (int, default 12, 1..30): more steps = more detail, slower (1024px: 4 steps ~7s, 12 ~20s)
  seed (int, default -1 = random)
Guidance is fixed at 1.0 (distilled model). negative_prompt is not supported.
"""
from __future__ import annotations

import logging
import secrets
import time

import torch

from app.ml.base import MLResult

log = logging.getLogger(__name__)

_MIN_SIDE, _MAX_SIDE = 256, 1536


def generate(image, params: dict) -> MLResult:
    start = time.time()
    try:
        prompt = str(params.get("prompt", "")).strip()
        if not prompt:
            return MLResult(ok=False, error="prompt cannot be empty")
        try:
            width = int(params.get("width", 1024))
            height = int(params.get("height", 1024))
            steps = int(params.get("steps", 12))
            seed = int(params.get("seed", -1))
        except (ValueError, TypeError) as exc:
            return MLResult(ok=False, error=f"Invalid parameter type: {exc}")
        if not (_MIN_SIDE <= width <= _MAX_SIDE and _MIN_SIDE <= height <= _MAX_SIDE):
            return MLResult(ok=False, error=f"width and height must be {_MIN_SIDE}..{_MAX_SIDE}")
        if width % 16 or height % 16:
            return MLResult(ok=False, error="width and height must be multiples of 16")
        if not 1 <= steps <= 30:
            return MLResult(ok=False, error="steps must be 1..30")
        if seed < 0:
            seed = secrets.randbelow(2**31 - 1)

        from app.ml.img2img import _load  # one shared pipeline: only one big model in VRAM

        pipe = _load()
        with torch.inference_mode():
            out = pipe(
                prompt=prompt,
                width=width,
                height=height,
                num_inference_steps=steps,
                guidance_scale=1.0,
                generator=torch.Generator("cpu").manual_seed(seed),
            ).images[0]
        return MLResult(
            ok=True,
            output=out,
            meta={
                "model": "FLUX.2-klein-4B",
                "version": "1.0",
                "seed": seed,
                "steps": steps,
                "elapsed_ms": int((time.time() - start) * 1000),
            },
        )
    except Exception as exc:
        log.exception("generate failed")
        return MLResult(ok=False, error=str(exc))
