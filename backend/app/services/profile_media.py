"""Profile photo and banner: resize, store and clean up."""
from __future__ import annotations

import io
import uuid
from typing import Literal

from PIL import Image, ImageOps

from app.models.user import User
from app.services import imaging, storage

Kind = Literal["avatar", "banner"]

BUCKET = "uploads"
SIZES: dict[str, tuple[int, int]] = {"avatar": (512, 512), "banner": (1200, 500)}
MAX_BYTES: dict[str, int] = {"avatar": 5 * 1024 * 1024, "banner": 8 * 1024 * 1024}
COLUMNS: dict[str, str] = {"avatar": "avatar_key", "banner": "banner_key"}


class BadImage(Exception):
    """The upload is not a usable image."""


def process(kind: str, data: bytes) -> bytes:
    """Decode, crop to the target shape and return WebP bytes."""
    try:
        img, _mime = imaging.validate_image(data)
        img = ImageOps.exif_transpose(img)
        has_alpha = img.mode in ("RGBA", "LA") or "transparency" in img.info
        img = img.convert("RGBA" if has_alpha else "RGB")
        img = ImageOps.fit(img, SIZES[kind], Image.LANCZOS)
    except (imaging.InvalidImageError, Image.DecompressionBombError, OSError) as exc:
        raise BadImage(str(exc)) from exc

    buf = io.BytesIO()
    img.save(buf, format="WEBP", quality=88)
    return buf.getvalue()


def key_for(user: User, kind: str) -> str | None:
    return getattr(user, COLUMNS[kind])


def url_for(key: str | None) -> str | None:
    if not key:
        return None
    return storage.presigned_url(BUCKET, key, expires_seconds=3600)


def store(user: User, kind: str, data: bytes) -> str | None:
    """Save a new image and point the user at it. Returns the old key to delete."""
    payload = process(kind, data)
    key = f"profile/{user.id}/{kind}-{uuid.uuid4().hex}.webp"
    storage.upload_bytes(BUCKET, key, payload, "image/webp")
    old = key_for(user, kind)
    setattr(user, COLUMNS[kind], key)
    return old


def clear(user: User, kind: str) -> str | None:
    """Remove the image from the user. Returns the old key to delete."""
    old = key_for(user, kind)
    setattr(user, COLUMNS[kind], None)
    return old


def discard(key: str | None) -> None:
    if key:
        storage.delete_object(BUCKET, key)
