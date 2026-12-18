"""Image chat: conversations, messages and the jobs behind each reply.

A reply that needs work is stored with its steps. The browser calls `advance` until it is
finished, so progress survives a reload and every result is saved to the library.
"""
from __future__ import annotations

import uuid
from collections import Counter

from flask import Blueprint, jsonify, request

from app.api._decorators import require_auth
from app.extensions import db, limiter
from app.models.chat import ChatMessage, ChatSession
from app.models.image import Image
from app.models.job import Job
from app.models.user import User
from app.services import chat_router, jobs as jobs_service, library, presence, storage, tool_registry as reg

chat_bp = Blueprint("chat", __name__, url_prefix="/api/chat")

MAX_PROMPT = 2000
MAX_ATTACHMENTS = 3  # one to edit and two references
MAX_VARIATIONS = 4
_VARIABLE = ("generate", "img2img")


# ---------- helpers ----------
def _uuid(value):
    try:
        return uuid.UUID(str(value))
    except ValueError:
        return None


def _session(user, session_id):
    if _uuid(session_id) is None:
        return None
    return ChatSession.query.filter_by(id=session_id, user_id=user.id).first()


def _image(user, image_id):
    iid = _uuid(image_id)
    return Image.query.filter_by(id=iid, user_id=user.id).first() if iid else None


def _image_payload(image: Image) -> dict:
    return {
        "id": str(image.id),
        "width": image.width,
        "height": image.height,
        "url": storage.presigned_url("uploads", image.original_key, 3600),
        "thumb_url": storage.presigned_url("thumbs", image.thumb_key, 3600) if image.thumb_key else None,
    }


def _session_payload(s: ChatSession) -> dict:
    return {"id": s.id, "title": s.title, "pinned": bool(s.pinned), "created_at": s.created_at.isoformat()}


def _reply_payload(user, reply: dict | None) -> dict | None:
    """The message or picture a user message answers, for the quote shown above it."""
    if not reply:
        return None
    image = _image(user, reply["image_id"]) if reply.get("image_id") else None
    return {"message_id": reply.get("message_id"), "text": reply.get("text") or "",
            "image": _image_payload(image) if image else None}


def _message_payload(user, m: ChatMessage) -> dict:
    meta = m.meta or {}
    ids = meta.get("images") or ([m.image_id] if m.image_id else [])
    images = [_image_payload(i) for i in (_image(user, x) for x in ids) if i is not None]
    steps = meta.get("steps") or []
    index = meta.get("index", 0)
    return {
        "id": m.id,
        "role": m.role,
        "content": m.content or "",
        "tool_used": m.tool_used,
        "images": images,
        "status": meta.get("status", "done"),
        "step": steps[index]["tool"] if index < len(steps) else None,
        "progress": [min(index + 1, len(steps)), len(steps)],
        "analysis": meta.get("analysis"),
        "error": meta.get("error"),
        "can_retry": bool(steps),
        "options": meta.get("options") or {},
        "reply": _reply_payload(user, meta.get("reply")),
    }


def _add(session, role, content="", images=(), tool=None, meta=None) -> ChatMessage:
    ids = [str(i) for i in images]
    msg = ChatMessage(session_id=session.id, role=role, content=content,
                      image_id=ids[-1] if ids else None, tool_used=tool,
                      meta={**(meta or {}), "images": ids})
    db.session.add(msg)
    db.session.commit()
    return msg


def _last_image(user, session):
    for m in reversed(session.messages):
        if m.image_id and (image := _image(user, m.image_id)):
            return image
    return None


def _owned_message(user, session_id, message_id, lock=False):
    session = _session(user, session_id)
    if session is None or _uuid(message_id) is None:
        return None
    query = ChatMessage.query.filter_by(id=message_id, session_id=session.id)
    if lock:
        query = query.with_for_update().populate_existing()
    return query.first()


def _reply(session, plan: dict, input_id, references, count: int) -> ChatMessage:
    steps = plan["steps"]
    if not steps:
        return _add(session, "assistant", plan["reply"])
    variations = count > 1 and len(steps) == 1 and steps[0]["tool"] in _VARIABLE
    if variations:
        steps = steps * count
    return _add(session, "assistant", plan["reply"], meta={
        "steps": steps, "index": 0, "status": "running", "job_id": None,
        "input_id": input_id, "references": references, "variations": variations,
        "outputs": [],
    })


# ---------- conversations ----------
@chat_bp.get("/sessions")
@require_auth
def get_sessions(user: User):
    query = ChatSession.query.filter_by(user_id=user.id)
    term = (request.args.get("q") or "").strip()[:100]
    if term:
        query = query.filter(db.or_(
            ChatSession.title.icontains(term, autoescape=True),
            ChatSession.messages.any(ChatMessage.content.icontains(term, autoescape=True)),
        ))
    sessions = query.order_by(ChatSession.pinned.desc(), ChatSession.created_at.desc()).all()
    return jsonify([_session_payload(s) for s in sessions])


@chat_bp.post("/sessions")
@require_auth
def create_session(user: User):
    session = ChatSession(user_id=user.id, title="New chat")
    db.session.add(session)
    db.session.commit()
    return jsonify(_session_payload(session)), 201


@chat_bp.patch("/sessions/<session_id>")
@require_auth
def update_session(user: User, session_id: str):
    session = _session(user, session_id)
    if session is None:
        return jsonify(error="session_not_found"), 404
    data = request.get_json(silent=True) or {}
    if "title" in data:
        title = str(data["title"]).strip()[:255]
        if not title:
            return jsonify(error="empty_title"), 400
        session.title = title
    if "pinned" in data:
        session.pinned = bool(data["pinned"])
    db.session.commit()
    return jsonify(_session_payload(session))


@chat_bp.delete("/sessions/<session_id>")
@require_auth
def delete_session(user: User, session_id: str):
    """Removes the conversation. Its pictures stay in the library."""
    session = _session(user, session_id)
    if session is None:
        return jsonify(error="session_not_found"), 404
    db.session.delete(session)
    db.session.commit()
    return "", 204


@chat_bp.get("/sessions/<session_id>")
@require_auth
def get_session_messages(user: User, session_id: str):
    session = _session(user, session_id)
    if session is None:
        return jsonify(error="session_not_found"), 404
    return jsonify([_message_payload(user, m) for m in session.messages])


@chat_bp.get("/images")
@require_auth
def chat_images(user: User):
    """Every picture from every conversation, newest first."""
    rows = (ChatMessage.query.join(ChatSession)
            .filter(ChatSession.user_id == user.id, ChatMessage.image_id.isnot(None))
            .order_by(ChatMessage.created_at.desc()).limit(200).all())
    seen, out = set(), []
    for m in rows:
        for image_id in reversed((m.meta or {}).get("images") or [m.image_id]):
            if image_id in seen or len(out) >= 60:
                continue
            seen.add(image_id)
            if image := _image(user, image_id):
                out.append({**_image_payload(image), "session_id": m.session_id})
    return jsonify(out)


# ---------- messages ----------
@chat_bp.post("/sessions/<session_id>/messages")
@require_auth
@limiter.limit("120 per hour")
def send_message(user: User, session_id: str):
    session = _session(user, session_id)
    if session is None:
        return jsonify(error="session_not_found"), 404

    data = request.get_json(silent=True) or {}
    prompt = str(data.get("content") or "").strip()[:MAX_PROMPT]
    if not prompt:
        return jsonify(error="empty_message"), 400

    attached = data.get("image_ids") or []
    if not isinstance(attached, list) or len(attached) > MAX_ATTACHMENTS:
        return jsonify(error="too_many_images"), 400
    images = [_image(user, x) for x in attached]
    if any(i is None for i in images):
        return jsonify(error="image_not_found"), 404
    target = None
    if data.get("target_image_id"):
        target = _image(user, data["target_image_id"])
        if target is None:
            return jsonify(error="image_not_found"), 404

    # A reply points at an earlier message, and at one of its pictures.
    reply = None
    if data.get("reply_to"):
        quoted = _owned_message(user, session_id, data["reply_to"])
        if quoted is None:
            return jsonify(error="message_not_found"), 404
        quoted_ids = (quoted.meta or {}).get("images") or ([quoted.image_id] if quoted.image_id else [])
        chosen = data.get("reply_image_id") or (quoted_ids[-1] if quoted_ids else None)
        if chosen and str(chosen) not in [str(i) for i in quoted_ids]:
            return jsonify(error="image_not_found"), 404
        reply = {"message_id": quoted.id, "text": (quoted.content or "")[:200],
                 "image_id": str(chosen) if chosen else None}
        if target is None and reply["image_id"]:
            target = _image(user, reply["image_id"])

    options = data.get("options") if isinstance(data.get("options"), dict) else {}
    options = {k: options[k] for k in ("style", "aspect", "count") if options.get(k)}
    try:
        count = max(1, min(MAX_VARIATIONS, int(options.get("count", 1))))
    except (TypeError, ValueError):
        count = 1

    # Editing an earlier message drops it and everything after it.
    if data.get("replace_from"):
        old = _owned_message(user, session_id, data["replace_from"])
        if old is None or old.role != "user":
            return jsonify(error="message_not_found"), 404
        for m in list(session.messages):
            if m.created_at >= old.created_at:
                session.messages.remove(m)
        db.session.commit()

    first = not session.messages
    pointed = target is not None or bool(images)  # the person chose a picture themselves
    references = images[1:] if target is None else images
    if target is None:
        target = images[0] if images else _last_image(user, session)

    history = [m.tool_used for m in session.messages if m.tool_used]
    plan = chat_router.route(prompt, image=target, history=history,
                             options=options, references=len(references), explicit=pointed)

    user_msg = _add(session, "user", prompt, images=[i.id for i in images],
                    meta={"options": options, "reply": reply})
    reply = _reply(session, plan, str(target.id) if target else None,
                   [str(i.id) for i in references[:2]], count)
    if first:
        session.title = prompt[:60]
        db.session.commit()

    return jsonify(user=_message_payload(user, user_msg), assistant=_message_payload(user, reply),
                   session=_session_payload(session))


def _summary(job: Job) -> tuple[str, dict]:
    meta = job.meta or {}
    if job.type == "detect_objects" and isinstance(meta.get("objects"), list):
        names = Counter(str(o.get("label") or "object") for o in meta["objects"] if isinstance(o, dict))
        text = ", ".join(f"{k} × {v}" for k, v in names.items())
        return (f"I found: {text}." if text else "I couldn't find any objects."), meta
    if job.type == "detect_ai" and meta.get("ai_probability") is not None:
        pct = float(meta["ai_probability"]) * 100
        verdict = "looks AI-generated" if pct > 50 else "looks like a real photo"
        return f"This {verdict} ({pct:.1f}% AI probability).", meta
    skip = {"model", "version", "elapsed_ms", "image_width", "image_height"}
    facts = [f"{k.replace('_', ' ')}: {v}" for k, v in meta.items()
             if k not in skip and isinstance(v, (str, int, float, bool))]
    return ", ".join(facts) or "Done.", meta


def _start(user, message: ChatMessage) -> None:
    """Queue the current step. The job id is committed with the message lock held."""
    meta = dict(message.meta)
    step = meta["steps"][meta["index"]]
    tool, params = step["tool"], dict(step["params"])
    outputs = meta.get("outputs") or []
    input_id = meta.get("input_id") if meta.get("variations") or not outputs else outputs[-1]
    image = None
    if reg.needs_image(tool):
        image = _image(user, input_id)
        if image is None:
            message.meta = {**meta, "status": "failed", "error": "image not found"}
            db.session.commit()
            return
    if tool == "img2img" and meta.get("references"):
        params["reference_image_ids"] = meta["references"]
    job = Job(user_id=user.id, image_id=image.id if image else None, type=tool,
              status="pending", params=params, meta={})
    db.session.add(job)
    db.session.flush()
    message.meta = {**meta, "job_id": str(job.id)}
    message.tool_used = tool
    db.session.commit()
    jobs_service.enqueue_job(job)


@chat_bp.post("/sessions/<session_id>/messages/<message_id>/advance")
@require_auth
def advance(user: User, session_id: str, message_id: str):
    message = _owned_message(user, session_id, message_id, lock=True)
    if message is None:
        return jsonify(error="message_not_found"), 404
    meta = message.meta or {}
    if meta.get("status") != "running":
        return jsonify(_message_payload(user, message))

    if not meta.get("job_id"):
        _start(user, message)
        return jsonify(_message_payload(user, message))

    job = Job.query.filter_by(id=uuid.UUID(meta["job_id"]), user_id=user.id).populate_existing().first()
    if job is None:
        message.meta = {**meta, "status": "failed", "error": "job not found"}
    elif job.status in ("failed", "timeout"):
        message.meta = {**meta, "status": "failed", "error": job.error or job.status}
    elif job.status != "done":
        presence.touch(user.id)
    else:
        saved, text, analysis = None, None, None
        if reg.produces_image(job.type) and job.result_key:
            saved = (job.meta or {}).get("saved_image_id")
            if not saved:
                data = storage.download_bytes("results", job.result_key)
                ext = job.result_key.rsplit(".", 1)[-1]
                saved = str(library.add_image(user.id, data, f"chat_{job.type}.{ext}", source_job=job).id)
        else:
            text, analysis = _summary(job)
        # Saving commits and releases the lock: take it again before recording the result.
        message = _owned_message(user, session_id, message_id, lock=True)
        meta = message.meta
        if meta.get("job_id") == str(job.id) and meta.get("status") == "running":
            outputs = list(meta.get("outputs") or [])
            images = list(meta.get("images") or [])
            if saved:
                outputs.append(saved)
                # A chain of edits shows its final picture; variations show all of them.
                images = [*images, saved] if meta.get("variations") else [saved]
                message.image_id = saved
            if text:
                message.content = text
            index = meta["index"] + 1
            message.meta = {**meta, "outputs": outputs, "images": images, "index": index,
                            "job_id": None, "analysis": analysis or meta.get("analysis"),
                            "status": "done" if index >= len(meta["steps"]) else "running"}
    db.session.commit()
    return jsonify(_message_payload(user, message))


@chat_bp.post("/sessions/<session_id>/messages/<message_id>/stop")
@require_auth
def stop(user: User, session_id: str, message_id: str):
    message = _owned_message(user, session_id, message_id, lock=True)
    if message is None:
        return jsonify(error="message_not_found"), 404
    meta = message.meta or {}
    if meta.get("status") == "running":
        if meta.get("job_id"):
            presence.mute_job(meta["job_id"])
        message.meta = {**meta, "status": "stopped"}
    db.session.commit()
    return jsonify(_message_payload(user, message))


@chat_bp.post("/sessions/<session_id>/messages/<message_id>/retry")
@require_auth
@limiter.limit("120 per hour")
def retry(user: User, session_id: str, message_id: str):
    old = _owned_message(user, session_id, message_id)
    meta = (old.meta or {}) if old else {}
    if not meta.get("steps"):
        return jsonify(error="nothing_to_retry"), 400
    steps = meta["steps"]
    count = len(steps) if meta.get("variations") else 1
    plan = {"reply": "", "steps": steps[:1] if meta.get("variations") else steps}
    reply = _reply(_session(user, session_id), plan, meta.get("input_id"), meta.get("references") or [], count)
    return jsonify(_message_payload(user, reply))


@chat_bp.post("/sessions/<session_id>/images")
@require_auth
def add_image(user: User, session_id: str):
    """Put a picture edited in the full screen editor into the conversation."""
    session = _session(user, session_id)
    if session is None:
        return jsonify(error="session_not_found"), 404
    data = request.get_json(silent=True) or {}
    image = _image(user, data.get("image_id"))
    if image is None:
        return jsonify(error="image_not_found"), 404
    label = str(data.get("label") or "Edited image")[:80]
    message = _add(session, "assistant", label, images=[image.id])
    return jsonify(_message_payload(user, message))
