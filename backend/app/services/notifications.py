"""Tell users by email when their work finished while they were away."""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone

from app.config import get_settings
from app.extensions import db
from app.models.job import Job
from app.models.user import User
from app.services import presence, storage

log = logging.getLogger(__name__)

# Tools the user starts on purpose. Background jobs (embeddings, NSFW checks...) never email.
JOB_LABELS = {
    "resize": "Resize",
    "convert": "Convert",
    "remove_bg": "Remove background",
    "dehaze": "Dehaze",
    "prompt_blur": "Prompt blur",
    "generate": "Text to image",
    "img2img": "Image to image",
    "inpaint": "Inpaint",
    "controlnet": "ControlNet",
}

MAX_LINK_DAYS = 7  # S3 / MinIO signed URLs cannot live longer


def _queue_email(**kwargs) -> None:
    from app.tasks.emails import send_email  # lazy: avoids an import cycle with the task modules

    send_email.delay(**kwargs)


def _download_name(job: Job) -> str:
    ext = job.result_key.rsplit(".", 1)[-1].lower() if "." in job.result_key else "png"
    ext = re.sub(r"[^a-z0-9]", "", ext)[:5] or "png"
    return f"pixora-{job.type.replace('_', '-')}-{str(job.id)[:8]}.{ext}"


def notify_job_done_if_away(job: Job) -> bool:
    """Email a download link when a finished job's owner is not at the keyboard.

    Never raises: a mail or storage problem must not turn a finished job into a failed one.
    """
    if job.status != "done" or not job.result_key or job.type not in JOB_LABELS:
        return False
    try:
        if presence.is_present(job.user_id):
            return False
        user = db.session.get(User, job.user_id)
        if user is None or not user.is_active:
            return False

        days = min(get_settings().result_link_days, MAX_LINK_DAYS)
        label = JOB_LABELS[job.type]
        link = storage.presigned_url(
            "results", job.result_key, days * 86400, download_name=_download_name(job)
        )
        _queue_email(
            to=user.email,
            subject=f"Your {label} result is ready to download",
            template_name="job_done.html",
            context={
                "email": user.email,
                "job_type": label,
                "timestamp": datetime.now(timezone.utc).strftime("%B %d, %Y at %H:%M UTC"),
                "reference_id": str(job.id)[:8],
                "action_url": link,
                "link_days": days,
            },
        )
        return True
    except Exception:
        log.exception("could not send job-done email for job %s", job.id)
        return False
