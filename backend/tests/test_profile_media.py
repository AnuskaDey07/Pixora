import io

import pytest
from PIL import Image

from app.services import profile_media


def _png(width, height, mode="RGB"):
    colour = (200, 30, 122, 90) if mode == "RGBA" else "#c81e7a"
    buf = io.BytesIO()
    Image.new(mode, (width, height), colour).save(buf, format="PNG")
    return buf.getvalue()


def _decode(data):
    img = Image.open(io.BytesIO(data))
    img.load()
    return img


def test_avatar_is_cropped_square():
    out = _decode(profile_media.process("avatar", _png(900, 300)))
    assert out.size == (512, 512)
    assert out.format == "WEBP"


def test_banner_is_cropped_wide():
    out = _decode(profile_media.process("banner", _png(800, 800)))
    assert out.size == (1200, 500)


def test_keeps_transparency():
    out = _decode(profile_media.process("avatar", _png(64, 64, "RGBA")))
    assert out.mode == "RGBA"


def test_rejects_non_images():
    with pytest.raises(profile_media.BadImage):
        profile_media.process("avatar", b"not an image")
