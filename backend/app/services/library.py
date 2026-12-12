"""Add an image to a user's library: store it, record it, run the background checks."""
from __future__ import annotations

from app.extensions import db
from app.models.image import Image
from app.models.job import Job
from app.services import imaging, jobs as jobs_service, storage


def add_image(user_id, data: bytes, filename: str, source_job: Job | None = None) -> Image:
    """Save `data` as a new library image and queue the safety check and search indexing.

    With `source_job`, the new image id is noted on that job in the same commit.
    Raises imaging.InvalidImageError if `data` is not a supported image.
    """
    img, mime = imaging.validate_image(data)

    original_key = storage.make_key(f"originals/{user_id}", filename)
    thumb_key = storage.make_key(f"thumbs/{user_id}", f"{filename}.png")

    storage.upload_bytes("uploads", original_key, data, mime)
    storage.upload_bytes("thumbs", thumb_key, imaging.make_thumbnail(img), "image/png")

    record = Image(
        user_id=user_id,
        original_key=original_key,
        thumb_key=thumb_key,
        filename=filename,
        mime=mime,
        size_bytes=len(data),
        width=img.width,
        height=img.height,
    )
    db.session.add(record)
    if source_job is not None:
        db.session.flush()  # assigns record.id
        source_job.meta = {**(source_job.meta or {}), "saved_image_id": str(record.id)}
    db.session.commit()

    # Fire background pipelines: NSFW detection + CLIP embedding
    for job_type in ("detect_nsfw", "embed"):
        try:
            job = jobs_service.create_job(
                user_id=user_id, job_type=job_type, image_id=record.id, params={}
            )
            jobs_service.enqueue_job(job)
        except Exception:
            # Never fail the save because a background pipeline couldn't queue.
            # Missing search indexes are retried by the maintenance task.
            db.session.rollback()

    return record
