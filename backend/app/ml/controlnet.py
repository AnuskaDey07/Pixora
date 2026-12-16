"""Sketch-guided generation: Stable Diffusion 1.5 + ControlNet scribble.

The input image is a line drawing (dark lines on a light background, or the reverse);
the output follows its lines and the prompt.

Params:
  prompt (str, required)
  control_strength (float, default 1.0, 0..2): how strictly to follow the sketch
  steps (int, default 25, 1..50)
  guidance (float, default 7.5, 1..20)
  seed (int, default -1 = random)
  negative_prompt (str, optional)
  invert (bool, optional): force-invert the sketch; by default it is detected from brightness
Output: RGB image, same aspect ratio as the sketch, longest side at most 768 px.
Needs a GPU. The safety checker is disabled (same as inpaint).
"""
from __future__ import annotations

import logging
import secrets
import time

import numpy as np
from PIL import Image

from app.ml.base import MLResult

log = logging.getLogger(__name__)

_pipe = None
_MAX_SIDE, _MIN_SIDE = 768, 256
_DEFAULT_NEGATIVE = "lowres, bad anatomy, bad hands, worst quality, blurry, watermark"


def _load():
    global _pipe
    if _pipe is None:
        import torch
        from diffusers import ControlNetModel, StableDiffusionControlNetPipeline, UniPCMultistepScheduler

        from app.ml._gpu import free_others

        if not torch.cuda.is_available():
            raise RuntimeError("Sketch guided needs a GPU (CUDA). No GPU found.")
        free_others(__name__)  # only one big model in VRAM at a time
        log.info("Loading SD1.5 + ControlNet scribble...")
        cn = ControlNetModel.from_pretrained("lllyasviel/control_v11p_sd15_scribble", torch_dtype=torch.float16)
        pipe = StableDiffusionControlNetPipeline.from_pretrained(
            "stable-diffusion-v1-5/stable-diffusion-v1-5",
            controlnet=cn,
            torch_dtype=torch.float16,
            safety_checker=None,
            requires_safety_checker=False,
        )
        pipe.scheduler = UniPCMultistepScheduler.from_config(pipe.scheduler.config)
        pipe.to("cuda")
        pipe.set_progress_bar_config(disable=True)
        _pipe = pipe
        log.info("ControlNet loaded.")
    return _pipe


def _fit_size(w: int, h: int) -> tuple[int, int]:
    """Keep the aspect ratio, longest side <= 768, both sides multiples of 8."""
    s = min(1.0, _MAX_SIDE / max(w, h))
    nw, nh = max(_MIN_SIDE, round(w * s / 8) * 8), max(_MIN_SIDE, round(h * s / 8) * 8)
    return nw, nh


def _prepare_sketch(image: Image.Image, size: tuple[int, int], invert: bool | None) -> Image.Image:
    """White lines on black, which is what the scribble ControlNet expects."""
    if image.mode in ("RGBA", "LA", "P"):
        rgba = image.convert("RGBA")
        bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        image = Image.alpha_composite(bg, rgba)
    gray = np.asarray(image.convert("L").resize(size, Image.LANCZOS), dtype=np.float32)
    if invert is None:
        invert = gray.mean() > 127  # light background -> dark lines -> flip
    if invert:
        gray = 255 - gray
    peak = gray.max()
    if peak <= 0:
        raise ValueError("the sketch is blank")
    lines = (gray > peak * 0.35).astype(np.uint8) * 255
    return Image.fromarray(lines).convert("RGB")


def controlnet_scribble(image: Image.Image, params: dict) -> MLResult:
    start = time.time()
    try:
        prompt = str(params.get("prompt", "")).strip()
        if not prompt:
            return MLResult(ok=False, error="prompt cannot be empty")
        try:
            raw = params.get("control_strength")
            strength = 1.0 if raw in (None, "") else float(raw)  # a cleared form field sends ""
            steps = int(params.get("steps", 25))
            guidance = float(params.get("guidance", 7.5))
            seed = int(params.get("seed", -1))
        except (ValueError, TypeError) as exc:
            return MLResult(ok=False, error=f"Invalid parameter type: {exc}")
        if not 0 <= strength <= 2:
            return MLResult(ok=False, error="control_strength must be 0..2")
        if not 1 <= steps <= 50:
            return MLResult(ok=False, error="steps must be 1..50")
        if not 1 <= guidance <= 20:
            return MLResult(ok=False, error="guidance must be 1..20")
        invert = params.get("invert")
        invert = None if invert is None else bool(invert)
        negative = str(params.get("negative_prompt") or _DEFAULT_NEGATIVE)
        if seed < 0:
            seed = secrets.randbelow(2**31 - 1)

        size = _fit_size(*image.size)
        try:
            control = _prepare_sketch(image, size, invert)
        except ValueError as exc:
            return MLResult(ok=False, error=str(exc))

        import torch

        pipe = _load()
        with torch.inference_mode():
            out = pipe(
                prompt=prompt + ", best quality, detailed",
                negative_prompt=negative,
                image=control,
                width=size[0],
                height=size[1],
                controlnet_conditioning_scale=strength,
                num_inference_steps=steps,
                guidance_scale=guidance,
                generator=torch.Generator("cuda").manual_seed(seed),
            ).images[0]
        return MLResult(
            ok=True,
            output=out,
            meta={
                "model": "SD-1.5-ControlNet-scribble",
                "version": "1.0",
                "seed": seed,
                "steps": steps,
                "output_size": [size[0], size[1]],
                "elapsed_ms": int((time.time() - start) * 1000),
            },
        )
    except Exception as exc:
        log.exception("controlnet failed")
        return MLResult(ok=False, error=str(exc))
