# backend/app/api/chat.py
from flask import Blueprint, jsonify, request
from app.api._decorators import require_auth
from app.extensions import db
from app.models.chat import ChatSession, ChatMessage
from app.models.user import User
from app.models.job import Job
from app.ml.agent import route_request

chat_bp = Blueprint("chat", __name__, url_prefix="/api/chat")

@chat_bp.get("/sessions")
@require_auth
def get_sessions(user: User):
    sessions = ChatSession.query.filter_by(user_id=user.id).order_by(ChatSession.created_at.desc()).all()
    return jsonify([{
        "id": s.id,
        "title": s.title,
        "created_at": s.created_at.isoformat()
    } for s in sessions]), 200

@chat_bp.post("/sessions")
@require_auth
def create_session(user: User):
    data = request.get_json(silent=True) or {}
    title = data.get("title", "New Chat")
    session = ChatSession(user_id=user.id, title=title)
    db.session.add(session)
    db.session.commit()
    return jsonify({"id": session.id, "title": session.title}), 201

@chat_bp.get("/sessions/<session_id>")
@require_auth
def get_session_messages(user: User, session_id: str):
    session = ChatSession.query.filter_by(id=session_id, user_id=user.id).first()
    if not session:
        return jsonify(error="session_not_found"), 404
    
    messages = ChatMessage.query.filter_by(session_id=session_id).order_by(ChatMessage.created_at.asc()).all()
    return jsonify([{
        "id": m.id,
        "role": m.role,
        "content": m.content,
        "image_id": m.image_id,
        "tool_used": m.tool_used
    } for m in messages]), 200

@chat_bp.post("/sessions/<session_id>/messages")
@require_auth
def send_message(user: User, session_id: str):
    session = ChatSession.query.filter_by(id=session_id, user_id=user.id).first()
    if not session:
        return jsonify(error="session_not_found"), 404

    data = request.get_json(silent=True) or {}
    prompt = data.get("content", "").strip()
    if not prompt:
        return jsonify(error="empty_message"), 400

    # 1. Save the User's message to DB
    user_msg = ChatMessage(session_id=session.id, role="user", content=prompt)
    db.session.add(user_msg)
    db.session.commit()

    # 2. Get history for the LLM context
    history = [
        {"role": m.role, "content": m.content} 
        for m in session.messages if m.content
    ]

    # 3. Call the ML Agent (Groq) to route the request
    agent_result = route_request(history, prompt)
    if not agent_result.ok:
        return jsonify(error=agent_result.error), 500
    
    route_data = agent_result.output
    tool = route_data.get("tool")
    params = route_data.get("params", {})

    # 4. Handle the routing
    if tool == "direct_reply":
        reply_text = params.get("reply", "I'm not sure how to help with that.")
        ai_msg = ChatMessage(session_id=session.id, role="assistant", content=reply_text)
        db.session.add(ai_msg)
        db.session.commit()
        return jsonify({
            "role": "assistant",
            "content": reply_text,
            "image_id": None
        }), 200
        
    else:
        # It's an image tool (img2img, generate, remove_bg)
        # We create a background Job. The Chat will poll this Job ID.
        # (Note: In the frontend, we'll tell the user "Generating image...")
        
        # For now, we'll just create a placeholder message
        # The actual Job trigger logic will happen in the frontend or a follow-up step
        # To keep this simple, let's trigger the job right here.
        
        from app.services import jobs, storage
        from app.tasks import generate, detect
        
        # We need an image to work on. If it's img2img, we need an image_id from the chat history.
        # For this step, let's assume the frontend passes an image_id if they uploaded one.
        target_image_id = data.get("image_id") # Optional
        
        # Create the Job row
        # ... (We will implement the actual Celery triggering in Step 4)
        
        reply_text = f"I am using the '{tool}' tool to process your request."
        ai_msg = ChatMessage(session_id=session.id, role="assistant", content=reply_text, tool_used=tool)
        db.session.add(ai_msg)
        db.session.commit()
        
        return jsonify({
            "role": "assistant",
            "content": reply_text,
            "tool_used": tool,
            "params": params
        }), 200