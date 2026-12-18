"""Detection tasks: NSFW, AI-generated, objects, background removal. Queue: ml."""
from __future__ import annotations

import io

from celery import shared_task
from PIL import Image

from app.extensions import db
from app.models.image import Image as ImageModel
from app.models.job import Job
from app.services import jobs, storage

# Real models
from app.ml.detect_objects import detect_objects as real_detect_objects
from app.ml.detect_nsfw import detect_nsfw as real_detect_nsfw
from app.ml.remove_bg import remove_background as real_remove_bg
from app.ml.detect_ai import detect_ai as real_detect_ai
from app.ml.dehaze import dehaze as real_dehaze
from app.ml.prompt_blur import prompt_blur as real_prompt_blur
from app.ml.censor import censor as real_censor

# Stubs (only for models not yet delivered)

NSFW_FLAG_THRESHOLD = 0.5


def _load(job_id: str):
    job = Job.query.get(job_id)
    if job is None:
        return None, None
    image = ImageModel.query.get(job.image_id) if job.image_id else None
    return job, image


def _run_dict_detect(fn, job_id: str) -> str:
    job, image = _load(job_id)
    if job is None:
        return f"job {job_id} not found"
    if image is None:
        jobs.mark_failed(job, error="image not found")
        return "no image"

    try:
        jobs.mark_running(job)
        raw = storage.download_bytes("uploads", image.original_key)
        img = Image.open(io.BytesIO(raw))
        img.load()

        result = fn(img, job.params or {})
        if not result.ok:
            jobs.mark_failed(job, error=result.error or "ml_error")
            return f"failed: {result.error}"

        # Merge output (objects) and meta (image_width, image_height, model, etc.)
        combined_meta = {**(result.output or {}), **(result.meta or {})}
        jobs.mark_done(job, result_key=job.result_key or "", meta=combined_meta)
        return "ok"
    except Exception as exc:
        jobs.mark_failed(job, error=str(exc))
        raise


@shared_task(name="app.tasks.detect.detect_nsfw_task", bind=True, max_retries=1)
def detect_nsfw_task(self, job_id: str) -> str:
    job, image = _load(job_id)
    if job is None:
        return f"job {job_id} not found"
    if image is None:
        jobs.mark_failed(job, error="image not found")
        return "no image"

    try:
        jobs.mark_running(job)
        raw = storage.download_bytes("uploads", image.original_key)
        img = Image.open(io.BytesIO(raw))
        img.load()

        result = real_detect_nsfw(img, job.params or {})
        if not result.ok or result.output is None:
            jobs.mark_failed(job, error=result.error or "ml_error")
            return "failed"

        # 1. Save the image to MinIO
        buf = io.BytesIO()
        result.output.save(buf, format="PNG", optimize=True)
        result_key = storage.make_key(f"nsfw/{job.user_id}", "out.png")
        storage.upload_bytes("results", result_key, buf.getvalue(), "image/png")

        # 2. Update the Image row with the score
        score = result.meta.get("nsfw_score", 0.0)
        image.nsfw_score = score
        image.nsfw_flagged = result.meta.get("is_vulgar", False)
        db.session.commit()

        # 3. Mark job done with the MinIO URL
        jobs.mark_done(job, result_key=result_key, meta=result.meta)
        return f"ok: {result_key}"
    except Exception as exc:
        jobs.mark_failed(job, error=str(exc))
        raise


@shared_task(name="app.tasks.detect.detect_objects_task", bind=True, max_retries=1)
def detect_objects_task(self, job_id: str) -> str:
    return _run_dict_detect(real_detect_objects, job_id)


@shared_task(name="app.tasks.detect.detect_ai_task", bind=True, max_retries=1)
def detect_ai_task(self, job_id: str) -> str:
    return _run_dict_detect(real_detect_ai, job_id)


@shared_task(name="app.tasks.detect.remove_bg_task", bind=True, max_retries=1)
def remove_bg_task(self, job_id: str) -> str:
    job, image = _load(job_id)
    if job is None:
        return f"job {job_id} not found"
    if image is None:
        jobs.mark_failed(job, error="image not found")
        return "no image"

    try:
        jobs.mark_running(job)
        raw = storage.download_bytes("uploads", image.original_key)
        img = Image.open(io.BytesIO(raw))
        img.load()

        result = real_remove_bg(img, job.params or {})
        if not result.ok or result.output is None:
            jobs.mark_failed(job, error=result.error or "ml_error")
            return "failed"

        buf = io.BytesIO()
        result.output.save(buf, format="PNG", optimize=True)

        result_key = storage.make_key(f"nobg/{job.user_id}", "out.png")
        storage.upload_bytes("results", result_key, buf.getvalue(), "image/png")

        jobs.mark_done(job, result_key=result_key, meta=result.meta or {})
        return f"ok: {result_key}"
    except Exception as exc:
        jobs.mark_failed(job, error=str(exc))
        raise

@shared_task(name="app.tasks.detect.dehaze_task", bind=True, max_retries=1)
def dehaze_task(self, job_id: str) -> str:
    job, image = _load(job_id)
    if job is None:
        return f"job {job_id} not found"
    if image is None:
        jobs.mark_failed(job, error="image not found")
        return "no image"
    try:
        jobs.mark_running(job)
        raw = storage.download_bytes("uploads", image.original_key)
        img = Image.open(io.BytesIO(raw))
        img.load()

        result = real_dehaze(img, job.params or {})
        if not result.ok or result.output is None:
            jobs.mark_failed(job, error=result.error or "ml_error")
            return "failed"

        buf = io.BytesIO()
        result.output.save(buf, format="PNG", optimize=True)
        result_key = storage.make_key(f"dehazed/{job.user_id}", "out.png")
        storage.upload_bytes("results", result_key, buf.getvalue(), "image/png")

        jobs.mark_done(job, result_key=result_key, meta=result.meta or {})
        return f"ok: {result_key}"
    except Exception as exc:
        jobs.mark_failed(job, error=str(exc))
        raise
@shared_task(name="app.tasks.detect.prompt_blur_task", bind=True, max_retries=1)
def prompt_blur_task(self, job_id: str) -> str:
    job, image = _load(job_id)
    if job is None:
        return f"job {job_id} not found"
    if image is None:
        jobs.mark_failed(job, error="image not found")
        return "no image"

    try:
        jobs.mark_running(job)
        raw = storage.download_bytes("uploads", image.original_key)
        img = Image.open(io.BytesIO(raw))
        img.load()

        result = real_prompt_blur(img, job.params or {})
        if not result.ok or result.output is None:
            jobs.mark_failed(job, error=result.error or "ml_error")
            return "failed"

        buf = io.BytesIO()
        result.output.save(buf, format="PNG", optimize=True)
        
        # Save under a new folder "blurred"
        result_key = storage.make_key(f"blurred/{job.user_id}", "out.png")
        storage.upload_bytes("results", result_key, buf.getvalue(), "image/png")

        jobs.mark_done(job, result_key=result_key, meta=result.meta or {})
        return f"ok: {result_key}"
    except Exception as exc:
        jobs.mark_failed(job, error=str(exc))
        raise


@shared_task(name="app.tasks.detect.censor_task", bind=True, max_retries=1)
def censor_task(self, job_id: str) -> str:
    job, image = _load(job_id)
    if job is None:
        return f"job {job_id} not found"
    if image is None:
        jobs.mark_failed(job, error="image not found")
        return "no image"

    try:
        jobs.mark_running(job)
        raw = storage.download_bytes("uploads", image.original_key)
        img = Image.open(io.BytesIO(raw))
        img.load()

        result = real_censor(img, job.params or {})
        if not result.ok or result.output is None:
            jobs.mark_failed(job, error=result.error or "ml_error")
            return "failed"

        buf = io.BytesIO()
        result.output.save(buf, format="PNG", optimize=True)
        
        # Save under a new folder "censored"
        result_key = storage.make_key(f"censored/{job.user_id}", "out.png")
        storage.upload_bytes("results", result_key, buf.getvalue(), "image/png")

        jobs.mark_done(job, result_key=result_key, meta=result.meta or {})
        return f"ok: {result_key}"
    except Exception as exc:
        jobs.mark_failed(job, error=str(exc))
        raise
