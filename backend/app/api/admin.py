"""Admin-only endpoints."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify, request

from app.api._decorators import require_admin
from app.config import get_settings
from app.extensions import db
from app.models.image import Image
from app.models.job import Job
from app.models.user import User
from app.services import storage
from app.tasks.emails import send_email


admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


def _notify_account_status(target: User, enabled: bool) -> None:
    """Email the user that an admin enabled or disabled their account.

    A disabled user is signed out and can't see in-app messages, so email is the
    only channel that reaches them. A mail/broker failure must not break the admin action.
    """
    app_url = get_settings().app_url.rstrip("/")
    try:
        send_email.delay(
            to=target.email,
            subject="Your Pixora account has been enabled" if enabled else "Your Pixora account has been disabled",
            template_name="account_status.html",
            context={
                "email": target.email,
                "enabled": enabled,
                "timestamp": datetime.now(timezone.utc).strftime("%B %d, %Y at %H:%M UTC"),
                "action_url": f"{app_url}/login",
            },
        )
    except Exception:
        current_app.logger.exception("could not queue account status email for %s", target.email)


@admin_bp.get("/users")
@require_admin
def list_users(user: User):
    users = User.query.order_by(User.created_at.desc()).all()
    return jsonify(
        users=[
            {
                "id": str(u.id),
                "email": u.email,
                "role": u.role,
                "is_active": u.is_active,
                "created_at": u.created_at.isoformat() if u.created_at else None,
                "disabled_at": u.disabled_at.isoformat() if u.disabled_at else None,
            }
            for u in users
        ],
        count=len(users),
    )


@admin_bp.patch("/users/<user_id>")
@require_admin
def update_user(user: User, user_id: str):
    target = User.query.get(user_id)
    if target is None:
        return jsonify(error="user_not_found"), 404
    if str(target.id) == str(user.id):
        return jsonify(error="cannot_modify_self"), 400

    data = request.get_json(silent=True) or {}

    status_changed = False
    if "is_active" in data:
        new_active = bool(data["is_active"])
        status_changed = new_active != target.is_active
        target.is_active = new_active
        target.disabled_at = None if new_active else datetime.now(timezone.utc)

    if "role" in data and data["role"] in ("user", "admin"):
        target.role = data["role"]

    db.session.commit()
    if status_changed:
        _notify_account_status(target, target.is_active)
    return jsonify(
        id=str(target.id),
        email=target.email,
        role=target.role,
        is_active=target.is_active,
    )


@admin_bp.get("/jobs")
@require_admin
def list_all_jobs(user: User):
    limit = min(int(request.args.get("limit", 50)), 200)
    jobs = Job.query.order_by(Job.created_at.desc()).limit(limit).all()
    return jsonify(
        jobs=[
            {
                "id": str(j.id),
                "user_id": str(j.user_id),
                "type": j.type,
                "status": j.status,
                "created_at": j.created_at.isoformat() if j.created_at else None,
                "error": j.error,
            }
            for j in jobs
        ],
        count=len(jobs),
    )


@admin_bp.get("/nsfw-queue")
@require_admin
def nsfw_queue(user: User):
    flagged = (
        Image.query.filter(Image.nsfw_flagged.is_(True))
        .order_by(Image.created_at.desc())
        .limit(100)
        .all()
    )
    return jsonify(
        images=[
            {
                "id": str(i.id),
                "user_id": str(i.user_id),
                "filename": i.filename,
                "nsfw_score": i.nsfw_score,
                "thumb_url": storage.presigned_url("thumbs", i.thumb_key, 3600)
                if i.thumb_key
                else None,
                "original_url": storage.presigned_url("uploads", i.original_key, 3600),
                "created_at": i.created_at.isoformat() if i.created_at else None,
            }
            for i in flagged
        ],
        count=len(flagged),
    )


@admin_bp.post("/nsfw-queue/<image_id>/approve")
@require_admin
def nsfw_approve(user: User, image_id: str):
    """Mark an image as safe — clears the flag, keeps the score."""
    try:
        iid = uuid.UUID(image_id)
    except ValueError:
        return jsonify(error="invalid_id"), 400

    image = Image.query.get(iid)
    if image is None:
        return jsonify(error="not_found"), 404

    image.nsfw_flagged = False
    db.session.commit()
    return jsonify(id=str(image.id), nsfw_flagged=False)


@admin_bp.post("/nsfw-queue/<image_id>/reject")
@require_admin
def nsfw_reject(user: User, image_id: str):
    """Reject and remove an image — deletes DB row + both MinIO objects."""
    try:
        iid = uuid.UUID(image_id)
    except ValueError:
        return jsonify(error="invalid_id"), 400

    image = Image.query.get(iid)
    if image is None:
        return jsonify(error="not_found"), 404

    storage.delete_object("uploads", image.original_key)
    if image.thumb_key:
        storage.delete_object("thumbs", image.thumb_key)

    db.session.delete(image)
    db.session.commit()
    return jsonify(deleted=True, id=str(iid))

@admin_bp.get("/stats")
@require_admin
def admin_stats(user: User):
    from sqlalchemy import func

    total_users = db.session.query(func.count(User.id)).scalar() or 0
    total_images = db.session.query(func.count(Image.id)).scalar() or 0
    total_jobs = db.session.query(func.count(Job.id)).scalar() or 0
    flagged_nsfw = (
        db.session.query(func.count(Image.id))
        .filter(Image.nsfw_flagged.is_(True))
        .scalar()
        or 0
    )

    return jsonify(
        total_users=total_users,
        total_images=total_images,
        total_jobs=total_jobs,
        flagged_nsfw=flagged_nsfw,
    ), 200