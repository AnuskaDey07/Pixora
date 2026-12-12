"""Activity pings from the browser, used to decide who gets a 'your work is done' email."""
from __future__ import annotations

from flask import Blueprint

from app.api._decorators import require_auth
from app.extensions import limiter
from app.models.user import User
from app.services import presence

presence_bp = Blueprint("presence", __name__, url_prefix="/api/presence")


@presence_bp.post("/ping")
@limiter.limit("600 per hour")
@require_auth
def ping(user: User):
    presence.touch(user.id)
    return "", 204


@presence_bp.post("/offline")
@limiter.limit("600 per hour")
@require_auth
def offline(user: User):
    presence.clear(user.id)
    return "", 204
