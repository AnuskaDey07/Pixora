"""Authentication endpoints."""
from __future__ import annotations

import random
import re
from datetime import datetime, timedelta, timezone

from flask import Blueprint, jsonify, request
from flask_mail import Message
from sqlalchemy.exc import IntegrityError

from app.api._decorators import require_auth
from app.extensions import db, limiter, mail
from app.models.otp import OTPVerification
from app.models.user import User
from app.services.security import (
    decode_token,
    hash_password,
    make_access_token,
    make_refresh_token,
    verify_password,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_email(email: str) -> bool:
    return bool(EMAIL_RE.match(email))


@auth_bp.post("/register")
@limiter.limit("10 per hour")
def register():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not _validate_email(email):
        return jsonify(error="invalid_email"), 400
    if len(password) < 8:
        return jsonify(error="password_too_short", min_length=8), 400

    user = User(
        email=email,
        password_hash=hash_password(password),
        role="user",
    )
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="email_taken"), 409

    return jsonify(
        id=str(user.id),
        email=user.email,
        role=user.role,
    ), 201


@auth_bp.post("/login")
@limiter.limit("30 per hour")
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    user = User.query.filter_by(email=email).first()
    if user is None or not verify_password(password, user.password_hash):
        return jsonify(error="invalid_credentials"), 401
    if not user.is_active:
        return jsonify(error="account_disabled"), 403

    return jsonify(
        access_token=make_access_token(str(user.id), user.role),
        refresh_token=make_refresh_token(str(user.id)),
        user={"id": str(user.id), "email": user.email, "role": user.role},
    ), 200


@auth_bp.post("/refresh")
@limiter.limit("60 per hour")
def refresh():
    data = request.get_json(silent=True) or {}
    token = data.get("refresh_token") or ""
    if not token:
        return jsonify(error="missing_refresh_token"), 400
    try:
        payload = decode_token(token)
    except Exception:
        return jsonify(error="invalid_refresh_token"), 401
    if payload.get("type") != "refresh":
        return jsonify(error="wrong_token_type"), 401

    user = User.query.get(payload["sub"])
    if user is None or not user.is_active:
        return jsonify(error="invalid_user"), 401

    return jsonify(access_token=make_access_token(str(user.id), user.role)), 200


@auth_bp.get("/me")
@require_auth
def me(user: User):
    print(f"!!! API ME ENDPOINT: User {user.email} has {user.credits} credits in DB !!!")
    return jsonify(
        id=str(user.id),
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        credits=user.credits,
        created_at=user.created_at.isoformat() if user.created_at else None,
    )


@auth_bp.post("/change-password")
@require_auth
@limiter.limit("10 per hour")
def change_password(user: User):
    """Change the current user's password. Requires the old password."""
    data = request.get_json(silent=True) or {}
    old_password = data.get("old_password") or ""
    new_password = data.get("new_password") or ""

    if not old_password or not new_password:
        return jsonify(error="missing_fields"), 400
    if len(new_password) < 8:
        return jsonify(error="password_too_short", min_length=8), 400
    if not verify_password(old_password, user.password_hash):
        return jsonify(error="wrong_password"), 401
    if old_password == new_password:
        return jsonify(error="same_password"), 400

    user.password_hash = hash_password(new_password)
    db.session.commit()
    return jsonify(ok=True)

@auth_bp.post("/send-otp")
@limiter.limit("10 per hour")  # Prevents spam
def send_otp():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    if not email: return jsonify(error="missing_email"), 400

    otp_code = str(random.randint(100000, 999999))
    expires = datetime.now(timezone.utc) + timedelta(minutes=10)

    # Remove old OTPs for this email
    OTPVerification.query.filter_by(email=email, is_used=False).delete()

    record = OTPVerification(email=email, otp_code=otp_code, expires_at=expires)
    db.session.add(record)
    db.session.commit()

    try:
        msg = Message("Your Pixora Verification Code", recipients=[email])
        msg.body = f"Your 6-digit verification code is: {otp_code}"
        mail.send(msg)
        return jsonify(message="OTP sent successfully"), 200
    except Exception as e:
        return jsonify(error=f"email_failed: {str(e)}"), 500


@auth_bp.post("/resend-otp")
@limiter.limit("5 per hour")
def resend_otp():
    # Just reuse the send_otp logic
    return send_otp()


@auth_bp.post("/register-with-otp")
@limiter.limit("10 per hour")
def register_with_otp():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    user_otp = (data.get("otp") or "").strip()

    if not email or len(password) < 8 or not user_otp:
        return jsonify(error="invalid_input"), 400

    # 1. Verify OTP
    record = (
        OTPVerification.query.filter_by(email=email, otp_code=user_otp)
        .order_by(OTPVerification.id.desc())
        .first()
    )
    if not record or not record.is_valid():
        return jsonify(error="invalid_or_expired_otp"), 400

    # 2. Check if user exists
    if User.query.filter_by(email=email).first():
        return jsonify(error="email_taken"), 409

    # 3. Create User
    user = User(email=email, password_hash=hash_password(password), role="user")
    db.session.add(user)
    record.is_used = True
    db.session.commit()

    # 4. Send Welcome Email
    try:
        msg = Message("Welcome to Pixora!", recipients=[email])
        msg.html = f"""
        <h1>Welcome to Pixora!</h1>
        <p>Your email <strong>{email}</strong> has been successfully verified.</p>
        <p>You can now log in and start using our AI tools.</p>
        """
        mail.send(msg)
    except Exception:
        pass # Don't fail registration if welcome email fails

    return jsonify(message="Registration successful"), 201
