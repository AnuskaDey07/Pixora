"""Sketch guided: turn a drawing into a finished picture with FLUX.2 klein.

Params: prompt (str, required), seed (int, default -1 = random).
Output: RGB image, same aspect ratio as the sketch, longest side about 1536 px (1024 if the GPU
runs out of memory).
Shares the klein pipeline with Restyle, so no extra model is downloaded.
"""
from __future__ import annotations

import logging
import secrets
import time

from PIL import Image, ImageOps

from app.ml.base import MLResult

log = logging.getLogger(__name__)

_SIDES, _MIN_SIDE, _STEPS = (1536, 1024), 256, 4


def _load():
    from app.ml.img2img import _load as load_klein  # lazy: torch exists only in ML images

    return load_klein()


def _prepare(image: Image.Image, side: int) -> Image.Image:
    """White background, longest side `side` (small sketches are enlarged), multiples of 16."""
    image = ImageOps.exif_transpose(image).convert("RGBA")
    white = Image.new("RGBA", image.size, "white")
    image = Image.alpha_composite(white, image).convert("RGB")
    scale = side / max(image.size)
    size = tuple(max(_MIN_SIDE, round(v * scale / 16) * 16) for v in image.size)
    return image.resize(size, Image.LANCZOS)


def sketch_to_image(image: Image.Image, params: dict) -> MLResult:
    start = time.time()
    try:
        prompt = str(params.get("prompt", "")).strip()
        if not prompt:
            return MLResult(ok=False, error="prompt cannot be empty")
        try:
            seed = int(params.get("seed", -1))
        except (ValueError, TypeError) as exc:
            return MLResult(ok=False, error=f"Invalid parameter type: {exc}")
        if seed < 0:
            seed = secrets.randbelow(2**31 - 1)

        import torch

        pipe = _load()
        for side in _SIDES:
            sketch = _prepare(image, side)
            try:
                with torch.inference_mode():
                    out = pipe(
                        image=sketch,
                        prompt=(
                            f"Turn this sketch into a finished picture: {prompt.rstrip('.')}. "
                            "Keep the same pose and composition. No pencil lines or paper texture."
                        ),
                        width=sketch.width,
                        height=sketch.height,
                        num_inference_steps=_STEPS,
                        guidance_scale=1.0,
                        generator=torch.Generator(device="cpu").manual_seed(seed),
                    ).images[0]
                break
            except RuntimeError as exc:
                if "out of memory" not in str(exc).lower() or side == _SIDES[-1]:
                    raise
                log.warning("out of GPU memory at %s px, retrying smaller", side)
                torch.cuda.empty_cache()
        return MLResult(
            ok=True,
            output=out,
            meta={"model": "FLUX.2-klein-4B", "seed": seed, "elapsed_ms": int((time.time() - start) * 1000)},
        )
    except Exception as exc:
        log.exception("sketch guided failed")
        return MLResult(ok=False, error=str(exc))
