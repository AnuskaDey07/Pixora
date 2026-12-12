"""Is this user at the keyboard? One Redis key per user that expires on its own.

The frontend pings while the user is active; logout and closing the tab clear the key.
No key means the user is away, so finished jobs are sent to them by email instead.
"""
from __future__ import annotations

import logging
import uuid

import redis

from app.config import get_settings

log = logging.getLogger(__name__)
_client: redis.Redis | None = None


def _r() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis.from_url(
            get_settings().redis_url,
            decode_responses=True,
            socket_timeout=2,
            socket_connect_timeout=2,
        )
    return _client


def _key(user_id: uuid.UUID | str) -> str:
    return f"presence:{user_id}"


def touch(user_id: uuid.UUID | str) -> None:
    """Mark the user as active for the next PRESENCE_IDLE_SECONDS."""
    try:
        _r().set(_key(user_id), "1", ex=get_settings().presence_idle_seconds)
    except redis.RedisError:
        log.warning("presence.touch failed", exc_info=True)


def clear(user_id: uuid.UUID | str) -> None:
    """Mark the user as away right now (logout, tab closed)."""
    try:
        _r().delete(_key(user_id))
    except redis.RedisError:
        log.warning("presence.clear failed", exc_info=True)


def mute_job(job_id: uuid.UUID | str) -> None:
    """The user cancelled this job: never email them about it. Kept for 2h (> max job life)."""
    try:
        _r().set(f"job-muted:{job_id}", "1", ex=2 * 3600)
    except redis.RedisError:
        log.warning("presence.mute_job failed", exc_info=True)


def is_job_muted(job_id: uuid.UUID | str) -> bool:
    try:
        return bool(_r().exists(f"job-muted:{job_id}"))
    except redis.RedisError:
        log.warning("presence.is_job_muted failed", exc_info=True)
        return False


def is_present(user_id: uuid.UUID | str) -> bool:
    """False when unknown: a duplicate email is better than a lost one."""
    try:
        return bool(_r().exists(_key(user_id)))
    except redis.RedisError:
        log.warning("presence.is_present failed", exc_info=True)
        return False
