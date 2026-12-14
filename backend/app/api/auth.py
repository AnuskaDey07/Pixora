"""Authentication endpoints."""
from __future__ import annotations

import random
import re
import secrets
from datetime import datetime, timedelta, timezone

from flask import Blueprint, jsonify, request
from flask_mail import Message
from sqlalchemy.exc import IntegrityError

from app.api._decorators import require_auth
from app.config import get_settings
from app.extensions import db, limiter, mail
from app.models.otp import OTPVerification
from app.models.user import User
from app.services import google_auth, profile_media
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

    return _session_response(user)


def _session_response(user: User):
    return jsonify(
        access_token=make_access_token(str(user.id), user.role),
        refresh_token=make_refresh_token(str(user.id)),
        user={"id": str(user.id), "email": user.email, "role": user.role},
    ), 200


@auth_bp.get("/google/config")
def google_config():
    return jsonify(client_id=get_settings().google_client_id)


# Failures here use 400, not 401: the web client treats 401 as an expired session.
@auth_bp.post("/google")
@limiter.limit("30 per hour")
def google_login():
    """Sign in (or sign up) with the ID token from Google's sign-in button."""
    client_id = get_settings().google_client_id
    if not client_id:
        return jsonify(error="google_not_configured"), 404

    data = request.get_json(silent=True) or {}
    credential = data.get("credential")
    if not credential or not isinstance(credential, str):
        return jsonify(error="missing_credential"), 400

    try:
        email = google_auth.verified_email(credential, client_id)
    except google_auth.EmailNotVerified:
        return jsonify(error="email_not_verified"), 400
    except google_auth.InvalidToken:
        return jsonify(error="invalid_google_token"), 400
    except google_auth.Unavailable:
        return jsonify(error="google_unavailable"), 503

    user = User.query.filter_by(email=email).first()
    if user is None:
        # No password was chosen, so store the hash of a random one nobody knows.
        user = User(email=email, password_hash=hash_password(secrets.token_urlsafe(32)), role="user")
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:  # the same account was created a moment ago
            db.session.rollback()
            user = User.query.filter_by(email=email).one()

    if not user.is_active:
        return jsonify(error="account_disabled"), 403
    return _session_response(user)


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


def _profile_json(user: User) -> dict:
    return dict(
        id=str(user.id),
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        credits=user.credits,
        created_at=user.created_at.isoformat() if user.created_at else None,
        avatar_url=profile_media.url_for(user.avatar_key),
        banner_url=profile_media.url_for(user.banner_key),
    )


@auth_bp.get("/me")
@require_auth
def me(user: User):
    return jsonify(_profile_json(user))


@auth_bp.post("/me/<kind>")
@require_auth
@limiter.limit("30 per hour")
def set_profile_image(user: User, kind: str):
    """Upload a new profile photo (kind=avatar) or banner (kind=banner)."""
    if kind not in profile_media.COLUMNS:
        return jsonify(error="not_found"), 404

    file = request.files.get("file")
    if file is None or file.filename == "":
        return jsonify(error="no_file"), 400

    data = file.read()
    if len(data) == 0:
        return jsonify(error="empty_file"), 400
    if len(data) > profile_media.MAX_BYTES[kind]:
        return jsonify(error="file_too_large", max_mb=profile_media.MAX_BYTES[kind] // (1024 * 1024)), 413

    try:
        old_key = profile_media.store(user, kind, data)
    except profile_media.BadImage as exc:
        return jsonify(error="invalid_image", detail=str(exc)), 415

    new_key = profile_media.key_for(user, kind)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        profile_media.discard(new_key)
        raise
    profile_media.discard(old_key)
    return jsonify(_profile_json(user))


@auth_bp.delete("/me/<kind>")
@require_auth
def remove_profile_image(user: User, kind: str):
    """Remove the profile photo or banner and fall back to the default look."""
    if kind not in profile_media.COLUMNS:
        return jsonify(error="not_found"), 404
    old_key = profile_media.clear(user, kind)
    db.session.commit()
    profile_media.discard(old_key)
    return jsonify(_profile_json(user))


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
    if not email:
        return jsonify(error="missing_email"), 400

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
