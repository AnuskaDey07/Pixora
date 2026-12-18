# backend/app/models/chat.py
from app.extensions import db
from datetime import datetime, timezone
import uuid
from sqlalchemy.dialects.postgresql import UUID

def generate_uuid():
    return str(uuid.uuid4())

class ChatSession(db.Model):
    __tablename__ = "chat_sessions"
    
    # Change to UUID to match the users table
    id = db.Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid)
    user_id = db.Column(UUID(as_uuid=False), db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String(255), default="New Chat")
    pinned = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    messages = db.relationship("ChatMessage", backref="session", cascade="all, delete-orphan", order_by="ChatMessage.created_at")


class ChatMessage(db.Model):
    __tablename__ = "chat_messages"
    
    id = db.Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid)
    session_id = db.Column(UUID(as_uuid=False), db.ForeignKey("chat_sessions.id"), nullable=False)
    role = db.Column(db.String(20), nullable=False) # 'user' or 'assistant'
    content = db.Column(db.Text, nullable=True)
    
    image_id = db.Column(UUID(as_uuid=False), nullable=True) 
    tool_used = db.Column(db.String(50), nullable=True)
    # user: attachments and options. assistant: plan, progress and result images.
    meta = db.Column(db.JSON, nullable=True)
    
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))