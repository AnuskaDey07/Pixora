"""Sketch-to-image generation using ControlNet (Scribble)."""
from __future__ import annotations

import time
from typing import Any

import torch
from PIL import Image
from diffusers import (
    StableDiffusionControlNetPipeline,
    ControlNetModel,
    UniPCMultistepScheduler,
)

from app.ml.base import MLResult

_pipe = None
_MODEL_ID = "runwayml/stable-diffusion-v1-5"
_CONTROLNET_ID = "lllyasviel/sd-controlnet-scribble"


def _load():
    global _pipe
    if _pipe is not None:
        return _pipe

    controlnet = ControlNetModel.from_pretrained(
        _CONTROLNET_ID,
        torch_dtype=torch.float16,
    )

    _pipe = StableDiffusionControlNetPipeline.from_pretrained(
        _MODEL_ID,
        controlnet=controlnet,
        torch_dtype=torch.float16,
        safety_checker=None,
    )
    _pipe.scheduler = UniPCMultistepScheduler.from_config(_pipe.scheduler.config)

    if torch.cuda.is_available():
        _pipe.to("cuda")
        _pipe.enable_model_cpu_offload()
    else:
        _pipe.to("cpu")

    return _pipe


def controlnet_scribble(image: Image.Image, params: dict[str, Any]) -> MLResult:
    """Generate an image from a sketch using ControlNet."""
    start = time.time()
    try:
        prompt = params.get("prompt")
        if not prompt:
            return MLResult(ok=False, error="Missing 'prompt' parameter")

        sketch = image.convert("RGB")
        sketch = sketch.resize((512, 512))

        pipe = _load()

        result = pipe(
            prompt=prompt,
            image=sketch,
            num_inference_steps=int(params.get("num_inference_steps", 20)),
            guidance_scale=float(params.get("guidance_scale", 7.5)),
            controlnet_conditioning_scale=float(
                params.get("controlnet_conditioning_scale", 1.0)
            ),
        )

        output_image = result.images[0]

        return MLResult(
            ok=True,
            output=output_image,
            meta={
                "model": f"{_MODEL_ID} + {_CONTROLNET_ID}",
                "elapsed_ms": int((time.time() - start) * 1000),
                "prompt": prompt,
            },
        )
    except Exception as exc:
        return MLResult(ok=False, error=str(exc))