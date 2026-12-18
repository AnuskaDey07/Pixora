"""Keeps colours steady across edits: profile conversion and gentle colour anchoring."""
from __future__ import annotations

import io
import re

import numpy as np
from PIL import Image, ImageCms, ImageOps

# Edits that ask for a different look should be allowed to change colour.
_LOOK = re.compile(
    r"colou?r|recolou?r|\b(red|green|blue|yellow|orange|purple|pink|brown|golden|gold|silver|teal|cyan|magenta|"
    r"black|white|grey|gray)\b|saturat|vibrant|vivid|muted|pastel|bright|dark|dim|night|evening|sunset|sunrise|"
    r"dawn|dusk|golden hour|warm|cool|cold|tint|filter|sepia|vintage|retro|monochrome|b&w|black and white|"
    r"style|cartoon|anime|painting|sketch|neon|cyberpunk|noir|sunny|rain|snow|winter|autumn|fall|summer|glow|"
    r"lighting|light|shadow|hdr|film|grade", re.I)

_SRGB = ImageCms.createProfile("sRGB")


def wants_new_colours(prompt: str) -> bool:
    return bool(_LOOK.search(prompt or ""))


def to_srgb(image: Image.Image) -> Image.Image:
    """Apply the embedded colour profile, then drop it. Without this a wide-gamut photo
    (many phone cameras) loses its saturation as soon as the profile is stripped."""
    image = ImageOps.exif_transpose(image)
    icc = image.info.get("icc_profile")
    if icc:
        try:
            src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            mode = "RGBA" if image.mode in ("RGBA", "LA", "PA") else "RGB"
            image = ImageCms.profileToProfile(image.convert(mode), src, _SRGB, outputMode=mode)
        except (ImageCms.PyCMSError, OSError, ValueError):
            pass
    return image


def match_colour(edited: Image.Image, source: Image.Image, strength: float = 0.85) -> Image.Image:
    """Pull the average colour and contrast of `edited` back towards `source`.

    Done per channel in LAB so brightness, tint and saturation stop drifting from one
    edit to the next, while local changes (the object that was added) are kept.
    """
    import cv2

    src = source.convert("RGB").resize(edited.size, Image.LANCZOS)
    a = cv2.cvtColor(np.asarray(edited.convert("RGB")), cv2.COLOR_RGB2LAB).astype(np.float32)
    b = cv2.cvtColor(np.asarray(src), cv2.COLOR_RGB2LAB).astype(np.float32)
    out = a.copy()
    for c in range(3):
        mean_a, std_a = a[..., c].mean(), a[..., c].std() + 1e-6
        mean_b, std_b = b[..., c].mean(), b[..., c].std() + 1e-6
        scale = np.clip(std_b / std_a, 0.8, 1.25)  # never flatten or blow up the picture
        matched = (a[..., c] - mean_a) * scale + mean_b
        out[..., c] = a[..., c] * (1 - strength) + matched * strength
    rgb = cv2.cvtColor(np.clip(out, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)
    return Image.fromarray(rgb)
