"""Search endpoints — semantic and similarity. Uses pgvector."""
from __future__ import annotations

import io
import uuid

from flask import Blueprint, jsonify, request
from sqlalchemy import select

from app.api._decorators import require_auth
from app.extensions import db
from app.models.embedding import Embedding
from app.models.image import Image as ImageModel
from app.models.user import User
from app.services import storage
from app.tasks.celery_app import celery_app


MIN_TEXT_SCORE = 0.255  # absolute floor for text-to-image matches
TEXT_SCORE_MARGIN = 0.04  # max drop from the best match


search_bp = Blueprint("search", __name__, url_prefix="/api/search")


def _parse_limit(value, default: int = 20, maximum: int = 50) -> int:
    """Clamp a client-supplied limit to 1..maximum; fall back to default."""
    try:
        limit = int(value)
    except (TypeError, ValueError, OverflowError):
        return default
    return max(1, min(limit, maximum))


def _safe_score(distance) -> float | None:
    """1 - distance, or None if the value is NaN (zero-vector embeddings)."""
    s = 1.0 - float(distance)
    if s != s:  # NaN check
        return None
    return s


@search_bp.post("/semantic")
@require_auth
def semantic(user: User):
    """Semantic search over the user's images using a text query."""
    data = request.get_json(silent=True) or {}
    query = (data.get("query") or "").strip()
    limit = _parse_limit(data.get("limit"))

    if not query:
        return jsonify(error="empty_query"), 400

    task = celery_app.send_task(
        "app.tasks.search.embed_text_task", args=[query], queue="ml", expires=55
    )
    try:
        qvec = task.get(timeout=55)
    except Exception:
        return jsonify(error="embedding_failed"), 503

    stmt = (
        select(
            ImageModel.id,
            ImageModel.filename,
            ImageModel.thumb_key,
            Embedding.vector.cosine_distance(qvec).label("distance"),
        )
        .join(Embedding, Embedding.image_id == ImageModel.id)
        .where(ImageModel.user_id == user.id)
        .order_by("distance")
        .limit(limit)
    )

    rows = db.session.execute(stmt).all()

    if rows:
        best = _safe_score(rows[0].distance) or 0.0
        cutoff = max(MIN_TEXT_SCORE, best - TEXT_SCORE_MARGIN)
        rows = [r for r in rows if (_safe_score(r.distance) or 0.0) >= cutoff]

    return jsonify(
        query=query,
        results=[
            {
                "image_id": str(row.id),
                "filename": row.filename,
                "score": _safe_score(row.distance),
                "thumb_url": storage.presigned_url("thumbs", row.thumb_key, 3600)
                if row.thumb_key
                else None,
            }
            for row in rows
        ],
        count=len(rows),
    )


@search_bp.post("/similar")
@require_auth
def similar(user: User):
    """Find images similar to a given image by CLIP embedding."""
    data = request.get_json(silent=True) or {}
    image_id = data.get("image_id")
    limit = _parse_limit(data.get("limit"))

    if not image_id:
        return jsonify(error="missing_image_id"), 400

    try:
        iid = uuid.UUID(image_id)
    except ValueError:
        return jsonify(error="invalid_id"), 400

    ref = ImageModel.query.filter_by(id=iid, user_id=user.id).first()
    if ref is None:
        return jsonify(error="not_found"), 404

    ref_emb = Embedding.query.filter_by(image_id=ref.id).first()
    if ref_emb is None:
        return jsonify(error="no_embedding", hint="run embed job first"), 400

    stmt = (
        select(
            ImageModel.id,
            ImageModel.filename,
            ImageModel.thumb_key,
            Embedding.vector.cosine_distance(ref_emb.vector).label("distance"),
        )
        .join(Embedding, Embedding.image_id == ImageModel.id)
        .where(ImageModel.user_id == user.id)
        .where(ImageModel.id != ref.id)
        .order_by("distance")
        .limit(limit)
    )

    rows = db.session.execute(stmt).all()

    return jsonify(
        reference_id=str(ref.id),
        results=[
            {
                "image_id": str(row.id),
                "filename": row.filename,
                "score": _safe_score(row.distance),
                "thumb_url": storage.presigned_url("thumbs", row.thumb_key, 3600)
                if row.thumb_key
                else None,
            }
            for row in rows
        ],
        count=len(rows),
    )
