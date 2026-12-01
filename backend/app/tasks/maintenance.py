"""Periodic maintenance tasks."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from celery import shared_task
from sqlalchemy import and_

from app.extensions import db
from app.models.job import Job
from app.services import jobs


# A job that has been running longer than this is considered stuck.
STUCK_THRESHOLD = timedelta(minutes=8)

# A job that has waited in the queue longer than this was never picked up
# (worker down, queue stuck). Longer than the client's 10 minute limit.
PENDING_THRESHOLD = timedelta(minutes=20)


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