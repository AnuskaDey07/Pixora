# backend/app/api/chat.py
import io
import uuid
from collections import Counter

from flask import Blueprint, jsonify, request
from PIL import Image as PILImage

from app.api._decorators import require_auth
from app.extensions import db
from app.models.chat import ChatSession, ChatMessage
from app.models.image import Image
from app.models.job import Job
from app.models.user import User
from app.services import imaging, jobs as jobs_service, planner, storage, tool_registry as reg

chat_bp = Blueprint("chat", __name__, url_prefix="/api/chat")


def _session(user, session_id):
    return ChatSession.query.filter_by(id=session_id, user_id=user.id).first()


def _image(user, image_id):
    try:
        iid = uuid.UUID(str(image_id))
    except ValueError:
        return None
    return Image.query.filter_by(id=iid, user_id=user.id).first()


def _info(image):
    return {"id": str(image.id), "width": image.width, "height": image.height} if image else None


def _message(user, m):
    image = _image(user, m.image_id) if m.image_id else None
    return {
        "id": m.id, "role": m.role, "content": m.content,
        "image_id": m.image_id, "tool_used": m.tool_used,
        "download_url": storage.presigned_url("uploads", image.original_key, 3600, download_name="pixora-" + image.original_key.split("/")[-1]) if image else None,
        "image_url": storage.presigned_url("uploads", image.original_key, 3600) if image else None,
    }


def _add(session, role, content, image=None, tool=None):
    msg = ChatMessage(session_id=session.id, role=role, content=content,
                      image_id=str(image.id) if image else None, tool_used=tool)
    db.session.add(msg)
    db.session.commit()
    return msg


@chat_bp.get("/sessions")
@require_auth
def get_sessions(user: User):
    sessions = ChatSession.query.filter_by(user_id=user.id).order_by(ChatSession.created_at.desc()).all()
    return jsonify([{"id": s.id, "title": s.title, "created_at": s.created_at.isoformat()}
                    for s in sessions]), 200


@chat_bp.post("/sessions")
@require_auth
def create_session(user: User):
    data = request.get_json(silent=True) or {}
    session = ChatSession(user_id=user.id, title=data.get("title", "New Chat"))
    db.session.add(session)
    db.session.commit()
    return jsonify({"id": session.id, "title": session.title}), 201


@chat_bp.get("/sessions/<session_id>")
@require_auth
def get_session_messages(user: User, session_id: str):
    session = _session(user, session_id)
    if not session:
        return jsonify(error="session_not_found"), 404
    return jsonify([_message(user, m) for m in session.messages]), 200


@chat_bp.post("/sessions/<session_id>/messages")
@require_auth
def send_message(user: User, session_id: str):
    """Save the user's message and return the plan. The browser runs the steps."""
    session = _session(user, session_id)
    if not session:
        return jsonify(error="session_not_found"), 404

    data = request.get_json(silent=True) or {}
    prompt = (data.get("content") or "").strip()
    if not prompt:
        return jsonify(error="empty_message"), 400

    new_id = data.get("image_id")
    last_id = new_id or next((m.image_id for m in reversed(session.messages) if m.image_id), None)
    image = _image(user, last_id) if last_id else None
    if new_id and image is None:
        return jsonify(error="image_not_found"), 404

    history = [m.tool_used for m in session.messages if m.tool_used]
    user_msg = _add(session, "user", prompt, image=image if new_id else None)

    result = planner.plan(prompt, image=image, history=history)
    reply, steps = result["reply"], result["steps"]
    if any(s["tool"] == "inpaint" for s in steps):
        reply, steps = "Object removal needs a painted mask, so please use the Editor for it.", []
    elif steps:
        reply = "On it: " + " → ".join(s["tool"] for s in steps)

    ai_msg = _add(session, "assistant", reply)
    return jsonify({
        "user": _message(user, user_msg),
        "assistant": _message(user, ai_msg),
        "steps": steps,
        "image": _info(image),
    }), 200


def _save_as_image(user, data):
    """Register a job result as a normal image so the next step can use it."""
    img, mime = imaging.validate_image(data)
    ext = {"image/jpeg": "jpg", "image/webp": "webp"}.get(mime, "png")
    key = storage.make_key(f"originals/{user.id}", f"chat.{ext}")
    thumb_key = storage.make_key(f"thumbs/{user.id}", "chat.png")
    storage.upload_bytes("uploads", key, data, mime)
    storage.upload_bytes("thumbs", thumb_key, imaging.make_thumbnail(img), "image/png")
    record = Image(user_id=user.id, original_key=key, thumb_key=thumb_key,
                   filename=f"chat.{ext}", mime=mime, size_bytes=len(data),
                   width=img.width, height=img.height)
    db.session.add(record)
    db.session.commit()
    for job_type in ("detect_nsfw", "embed"):
        try:
            jobs_service.enqueue_job(jobs_service.create_job(
                user_id=user.id, job_type=job_type, image_id=record.id, params={}))
        except Exception:
            pass
    return record


def _summary(job):
    meta = job.meta or {}
    if job.type == "detect_objects" and isinstance(meta.get("objects"), list):
        names = Counter(
            str(o.get("label") or o.get("class") or o.get("name") or "object")
            for o in meta["objects"] if isinstance(o, dict))
        return "Found: " + (", ".join(f"{k} × {v}" for k, v in names.items()) or "nothing")
    skip = {"model", "version", "elapsed_ms", "image_width", "image_height"}
    facts = [f"{k}: {v}" for k, v in meta.items()
             if k not in skip and isinstance(v, (str, int, float, bool))]
    return f"{job.type} result: " + (", ".join(facts) or "done")


@chat_bp.post("/sessions/<session_id>/results")
@require_auth
def add_result(user: User, session_id: str):
    """Turn a finished job into an assistant message."""
    session = _session(user, session_id)
    if not session:
        return jsonify(error="session_not_found"), 404
    data = request.get_json(silent=True) or {}
    try:
        jid = uuid.UUID(str(data.get("job_id")))
    except ValueError:
        return jsonify(error="invalid_job_id"), 400
    job = Job.query.filter_by(id=jid, user_id=user.id).first()
    if job is None or job.status != "done":
        return jsonify(error="job_not_ready"), 409

    image = None
    if reg.produces_image(job.type) and job.result_key:
        image = _save_as_image(user, storage.download_bytes("results", job.result_key))
        content = f"Done: {job.type} ({image.width}×{image.height})"
    else:
        content = _summary(job)

    msg = _add(session, "assistant", content, image=image, tool=job.type)
    return jsonify({"message": _message(user, msg), "image": _info(image)}), 200
