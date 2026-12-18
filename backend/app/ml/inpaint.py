"""Erase or replace: FLUX.2 klein edits the painted area, the rest of the photo is left alone.

klein has no mask input, so the area is painted magenta on a crop around it, klein edits
the crop, and only the masked pixels (with a soft edge) are pasted back.

Params:
  mask (str, required): base64 PNG, data URI allowed. White = change.
  prompt (str, optional): what to put there. Empty = erase.
  seed (int, default -1 = random).
Output: RGB image (RGBA if the input had transparency), same size as the input.

INPAINT_MODEL picks the model:
  "4b" (default): FLUX.2 klein 4B (Apache 2.0), shared with Restyle.
  "9b": FLUX.2 klein 9B. Non-commercial licence: local testing only, not for end users.
        Needs HF_TOKEN for an account that accepted the licence.
"""
from __future__ import annotations

import base64
import gc
import io
import logging
import os
import secrets
import time

import numpy as np
from PIL import Image, ImageFilter, ImageOps

from app.ml.base import MLResult

log = logging.getLogger(__name__)

_REPO_9B = "black-forest-labs/FLUX.2-klein-9B"
_MAGENTA = (255, 0, 255)
_KEEP = " Keep everything else exactly the same."
_ERASE = ("Take the solid magenta shape: remove it and fill the area with the background "
          "that belongs there." + _KEEP)
_REPLACE = ("Image 2 is image 1 with one area painted magenta. In image 1, "
            "change only that area to {}." + _KEEP)
_MAX_MASK_CHARS = 2_000_000
_MAX_CACHED_PROMPTS = 32

_pipe = None  # 9B transformer + VAE; `_gpu.free_others` clears it
_embeds: dict = {}  # prompt -> text embedding on the CPU (9B only)


def _model() -> str:
    return "9b" if os.environ.get("INPAINT_MODEL", "").strip().lower() == "9b" else "4b"


def _read_mask(value, size: tuple[int, int]) -> Image.Image:
    if not isinstance(value, str) or not value:
        raise ValueError("paint the area to change first")
    if len(value) > _MAX_MASK_CHARS:
        raise ValueError("the mask is too large")
    try:
        raw = base64.b64decode(value.split(",", 1)[-1], validate=True)
        mask = Image.open(io.BytesIO(raw)).convert("L")
    except Exception as exc:
        raise ValueError("the mask is not a valid PNG") from exc
    mask = mask.resize(size, Image.NEAREST).point(lambda v: 255 if v > 127 else 0)
    if not mask.getbbox():
        raise ValueError("paint the area to change first")
    return mask


def _crop_box(mask: Image.Image, pad: float = 0.6, min_side: int = 512) -> tuple[int, int, int, int]:
    """Area around the mask, with context, so small edits keep their detail."""
    left, top, right, bottom = mask.getbbox()
    width, height = mask.size
    w = min(width, max(min_side, int((right - left) * (1 + 2 * pad))))
    h = min(height, max(min_side, int((bottom - top) * (1 + 2 * pad))))
    x = min(max(0, (left + right - w) // 2), width - w)
    y = min(max(0, (top + bottom - h) // 2), height - h)
    return x, y, x + w, y + h


def _model_size(w: int, h: int, side: int = 1024) -> tuple[int, int]:
    s = side / max(w, h)
    return tuple(max(256, round(v * s / 16) * 16) for v in (w, h))


def _match_colour(edited: Image.Image, source: Image.Image, mask: Image.Image) -> Image.Image:
    """Undo a slight colour cast, measured on a ring just outside the mask."""
    inner = mask.filter(ImageFilter.MaxFilter(15))
    outer = inner.filter(ImageFilter.MaxFilter(31))
    ring = (np.asarray(outer) > 0) & (np.asarray(inner) == 0)
    if not ring.any():
        return edited
    out = np.asarray(edited, dtype=np.float32)
    shift = np.median(np.asarray(source, dtype=np.float32)[ring] - out[ring], axis=0)
    return Image.fromarray(np.clip(out + np.clip(shift, -15, 15), 0, 255).round().astype(np.uint8))


def _free() -> None:
    import torch

    gc.collect()
    torch.cuda.empty_cache()


def _load_9b(component: str, **skip):
    """Load the 9B pipeline with only the parts that are needed, `component` in 4-bit."""
    import torch
    from diffusers import Flux2KleinPipeline
    from diffusers.quantizers import PipelineQuantizationConfig

    quant = PipelineQuantizationConfig(
        quant_backend="bitsandbytes_4bit",
        quant_kwargs={"load_in_4bit": True, "bnb_4bit_quant_type": "nf4",
                      "bnb_4bit_compute_dtype": torch.bfloat16},
        components_to_quantize=[component],
    )
    start = time.time()
    pipe = Flux2KleinPipeline.from_pretrained(
        _REPO_9B, torch_dtype=torch.bfloat16, device_map="cuda", quantization_config=quant, **skip)
    log.info("klein 9B %s loaded in %.1f s", component, time.time() - start)
    return pipe


def _run_9b(prompt: str, **kwargs) -> Image.Image:
    """The text encoder and the image model do not fit together in 12 GB, so they take turns."""
    global _pipe
    import torch

    from app.ml._gpu import free_others

    free_others(__name__)
    if prompt not in _embeds:
        _pipe = None
        _free()
        encoder = _load_9b("text_encoder", transformer=None, vae=None)
        with torch.inference_mode():
            embeds = encoder.encode_prompt(prompt=prompt, device="cuda")[0].cpu()
        del encoder
        _free()
        if len(_embeds) >= _MAX_CACHED_PROMPTS:
            _embeds.pop(next(iter(_embeds)))
        _embeds[prompt] = embeds
    if _pipe is None:
        _pipe = _load_9b("transformer", text_encoder=None, tokenizer=None)
        _pipe.vae.enable_tiling()
    with torch.inference_mode():
        return _pipe(prompt_embeds=_embeds[prompt].to("cuda"), **kwargs).images[0]


def _run_4b(prompt: str, **kwargs) -> Image.Image:
    import torch

    from app.ml.img2img import _load  # lazy: torch exists only in ML images

    pipe = _load()
    with torch.inference_mode():
        return pipe(prompt=prompt, **kwargs).images[0]


def inpaint(image: Image.Image, params: dict) -> MLResult:
    start = time.time()
    try:
        image = ImageOps.exif_transpose(image)
        alpha = image.convert("RGBA").getchannel("A") if image.has_transparency_data else None
        image = image.convert("RGB")
        try:
            mask = _read_mask(params.get("mask"), image.size)
            seed = int(params.get("seed", -1))
        except (ValueError, TypeError) as exc:
            return MLResult(ok=False, error=str(exc))
        if seed < 0:
            seed = secrets.randbelow(2**31 - 1)
        want = str(params.get("prompt") or "").strip().rstrip(".")[:500]

        box = _crop_box(mask)
        size = _model_size(box[2] - box[0], box[3] - box[1])
        source = image.crop(box)
        crop = source.resize(size, Image.LANCZOS)
        small = mask.crop(box).resize(size, Image.NEAREST)
        marked = Image.composite(Image.new("RGB", size, _MAGENTA), crop, small)

        import torch

        model = _model()
        run = _run_9b if model == "9b" else _run_4b
        edited = run(
            _REPLACE.format(want) if want else _ERASE,
            image=[crop, marked] if want else marked,
            width=size[0],
            height=size[1],
            num_inference_steps=4,
            guidance_scale=1.0,
            generator=torch.Generator(device="cpu").manual_seed(seed),
        ).convert("RGB")

        edited = _match_colour(edited.resize(size, Image.LANCZOS), crop, small)
        soft = small.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(4))
        soft = soft.resize(source.size, Image.BILINEAR)
        out = image.copy()
        out.paste(Image.composite(edited.resize(source.size, Image.LANCZOS), source, soft), box[:2])
        if alpha is not None:
            out.putalpha(alpha)

        return MLResult(
            ok=True,
            output=out,
            meta={
                "model": f"FLUX.2-klein-{model.upper()}",
                "mode": "replace" if want else "erase",
                "seed": seed,
                "elapsed_ms": int((time.time() - start) * 1000),
            },
        )
    except Exception as exc:
        log.exception("inpaint failed")
        return MLResult(ok=False, error=str(exc))
