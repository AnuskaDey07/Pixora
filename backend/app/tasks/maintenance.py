"""Periodic maintenance tasks."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from celery import shared_task
from sqlalchemy import and_, func, select

from app.extensions import db
from app.models.embedding import Embedding
from app.models.image import Image
from app.models.job import Job
from app.services import jobs


# A job that has been running longer than this is considered stuck.
STUCK_THRESHOLD = timedelta(minutes=8)

# A job that has waited in the queue longer than this was never picked up
# (worker down, queue stuck). Longer than the client's 10 minute limit.
PENDING_THRESHOLD = timedelta(minutes=20)

# Search indexing retries. A new image gets this long for its own embed job first.
EMBED_GRACE = timedelta(minutes=2)
# At most this many failed tries per image in the window, so a broken file cannot
# loop forever but an image still recovers after a long worker outage.
EMBED_MAX_FAILURES = 3
EMBED_FAILURE_WINDOW = timedelta(hours=24)
EMBED_BATCH = 50


@shared_task(name="app.tasks.maintenance.reconcile_stuck_jobs")
def reconcile_stuck_jobs() -> dict:
    """Flip stale 'running' and 'pending' jobs to 'timeout'."""
    now = datetime.now(timezone.utc)
    running_cutoff = now - STUCK_THRESHOLD
    pending_cutoff = now - PENDING_THRESHOLD

    stuck_running = (
        Job.query
        .filter(
            and_(
                Job.status == "running",
                Job.started_at.isnot(None),
                Job.started_at < running_cutoff,
            )
        )
        .all()
    )

    stale_pending = (
        Job.query
        .filter(
            and_(
                Job.status == "pending",
                Job.created_at < pending_cutoff,
            )
        )
        .all()
    )

    for job in stuck_running + stale_pending:
        jobs.mark_timeout(job)

    return {
        "reconciled_running": len(stuck_running),
        "reconciled_pending": len(stale_pending),
        "running_cutoff": running_cutoff.isoformat(),
        "pending_cutoff": pending_cutoff.isoformat(),
    }


@shared_task(name="app.tasks.maintenance.retry_missing_embeddings")
def retry_missing_embeddings() -> dict:
    """Queue an embed job for images that should be searchable but are not."""
    now = datetime.now(timezone.utc)

    in_progress = select(Job.image_id).where(
        Job.type == "embed",
        Job.status.in_(["pending", "running"]),
        Job.image_id.isnot(None),
    )
    gave_up = (
        select(Job.image_id)
        .where(
            Job.type == "embed",
            Job.status.in_(["failed", "timeout"]),
            Job.image_id.isnot(None),
            Job.created_at > now - EMBED_FAILURE_WINDOW,
        )
        .group_by(Job.image_id)
        .having(func.count() >= EMBED_MAX_FAILURES)
    )

    images = (
        Image.query
        .outerjoin(Embedding, Embedding.image_id == Image.id)
        .filter(
            Embedding.id.is_(None),
            Image.created_at < now - EMBED_GRACE,
            Image.id.not_in(in_progress),
            Image.id.not_in(gave_up),
        )
        .order_by(Image.created_at.desc())
        .limit(EMBED_BATCH)
        .all()
    )

    queued = 0
    for image in images:
        job = jobs.create_job(user_id=image.user_id, job_type="embed", image_id=image.id, params={})
        try:
            jobs.enqueue_job(job)
            queued += 1
        except Exception:
            # Count it as a failed try instead of leaving it pending forever.
            db.session.rollback()
            jobs.mark_failed(job, error="enqueue_failed")

    return {"queued": queued}
