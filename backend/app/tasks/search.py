"""Search tasks: CLIP embedding on upload. Queue: ml."""
from __future__ import annotations

import io
import logging
import os
from functools import lru_cache

from celery import shared_task
from celery.signals import worker_ready
from PIL import Image

from app.extensions import db
from app.ml.embed import embed, embed_text
from app.models.embedding import Embedding
from app.models.image import Image as ImageModel
from app.models.job import Job
from app.services import jobs, storage
from app.services.ranking import TAG_WORDS


@shared_task(name="app.tasks.search.embed_task", bind=True, max_retries=2)
def embed_task(self, job_id: str) -> str:
    job = Job.query.get(job_id)
    if job is None:
        return f"job {job_id} not found"
    if job.image_id is None:
        jobs.mark_failed(job, error="image not found")
        return "no image"

    image = ImageModel.query.get(job.image_id)
    if image is None:
        jobs.mark_failed(job, error="image not found")
        return "no image"

    try:
        jobs.mark_running(job)
        raw = storage.download_bytes("uploads", image.original_key)
        img = Image.open(io.BytesIO(raw))
        img.load()

        result = embed(img, job.params or {})
        if not result.ok or not result.output:
            jobs.mark_failed(job, error=result.error or "ml_error")
            return "failed"

        vector = result.output["vector"]

        # Upsert: one embedding per image
        existing = Embedding.query.filter_by(image_id=image.id).first()
        if existing:
            existing.vector = vector
            existing.model_name = result.meta.get("model", "stub")
        else:
            db.session.add(Embedding(
                image_id=image.id,
                vector=vector,
                dim=len(vector),
                model_name=result.meta.get("model", "stub"),
            ))
        db.session.commit()

        jobs.mark_done(job, result_key="", meta={"dim": len(vector)})
        return f"ok: dim={len(vector)}"
    except Exception as exc:
        jobs.mark_failed(job, error=str(exc))
        raise


@shared_task(name="app.tasks.search.embed_text_task")
def embed_text_task(text: str) -> list[float]:
    return embed_text(text)


@lru_cache(maxsize=1)
def tag_word_vectors() -> list[list[float]]:
    """Computed once per worker process (slow on CPU), then served from memory."""
    return [embed_text(word) for word in TAG_WORDS]


@worker_ready.connect
def preload_clip(**_):
    """Load CLIP at startup in the search worker so the first query is fast."""
    if os.environ.get("PRELOAD_CLIP") == "1":
        tag_word_vectors()
        logging.getLogger(__name__).info("tag vectors ready")


@shared_task(name="app.tasks.search.embed_words_task")
def embed_words_task() -> list[list[float]]:
    return tag_word_vectors()
