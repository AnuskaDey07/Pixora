"""Put a cut-out subject on a new background.

Input is the transparent picture that background removal produced.
Params:
  prompt (str, required): a plain colour ("white", "#10b981") or a scene ("a beach at sunset")
"""
from __future__ import annotations

import time

from PIL import Image, ImageColor

from app.ml.base import MLResult


def _solid(prompt: str):
    word = prompt.strip().lower().rstrip(".")
    word = word.removeprefix("a ").removeprefix("an ").removeprefix("the ").removesuffix(" background").removesuffix(" color").removesuffix(" colour").strip()
    for candidate in (word, word.replace(" ", "")):
        try:
            return ImageColor.getrgb(candidate)
        except ValueError:
            continue
    return None


def _snap(value: float) -> int:
    return max(256, min(1536, round(value / 16) * 16))


def compose_bg(image: Image.Image, params: dict) -> MLResult:
    start = time.time()
    try:
        prompt = str(params.get("prompt", "")).strip()
        if not prompt:
            return MLResult(ok=False, error="prompt cannot be empty")
        subject = image.convert("RGBA")
        if subject.getchannel("A").getextrema()[0] == 255:
            return MLResult(ok=False, error="The picture has no transparent area. Remove the background first.")

        colour = _solid(prompt)
        if colour is not None:
            background = Image.new("RGBA", subject.size, (*colour[:3], 255))
            model = "solid colour"
        else:
            from app.ml.generate import generate  # lazy: torch exists only in ML images

            scale = 1024 / max(subject.size)
            made = generate(None, {
                "prompt": f"{prompt}. Empty scene, background only, no people, no animals, no main subject.",
                "width": _snap(subject.width * scale), "height": _snap(subject.height * scale), "steps": 8,
            })
            if not made.ok or made.output is None:
                return MLResult(ok=False, error=made.error or "could not create the background")
            background = made.output.convert("RGBA").resize(subject.size, Image.LANCZOS)
            model = "FLUX.2-klein-4B"

        out = Image.alpha_composite(background, subject).convert("RGB")
        return MLResult(ok=True, output=out, meta={"model": model, "elapsed_ms": int((time.time() - start) * 1000)})
    except Exception as exc:
        return MLResult(ok=False, error=str(exc))
