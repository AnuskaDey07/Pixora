"""Stripe payment endpoints."""
from __future__ import annotations

import stripe
from flask import Blueprint, current_app, jsonify, request

from app.api._decorators import require_auth
from app.extensions import db, limiter
from app.models.payment import Payment
from app.models.user import User
from app.tasks.emails import send_email
from datetime import datetime, timezone

payments_bp = Blueprint("payments", __name__, url_prefix="/api/payments")

@payments_bp.post("/create-order")
@require_auth
@limiter.limit("20 per hour")
def create_order(user: User):
    stripe.api_key = current_app.config["STRIPE_SECRET_KEY"]
    data = request.get_json(silent=True) or {}
    credits = data.get("credits")
    if not isinstance(credits, int) or isinstance(credits, bool) or credits <= 0 or credits > 10000:
        return jsonify(error="invalid_credits"), 400

    rate = current_app.config["STRIPE_CREDITS_PER_DOLLAR"]
    amount_cents = int((credits / rate) * 100)
    if amount_cents < 50:
        return jsonify(error="amount_too_small", min_credits=int(rate * 0.5)), 400

    try:
        session = stripe.checkout.Session.create(
            line_items=[{
                "price_data": {
                    "currency": "usd",
                    "product_data": {"name": f"{credits} Pixora Credits"},
                    "unit_amount": amount_cents,
                },
                "quantity": 1,
            }],
            mode="payment",
            success_url="http://localhost:80/profile?success=true",
            cancel_url="http://localhost:80/profile?canceled=true",
            client_reference_id=str(user.id),
            metadata={"user_id": str(user.id), "credits": str(credits)}
        )
    except stripe.error.StripeError as e:
        current_app.logger.error(f"Stripe error: {str(e)}")
        return jsonify(error=e.user_message or str(e)), 400
    except Exception as e:
        current_app.logger.error(f"Unexpected error: {str(e)}")
        return jsonify(error="internal_error"), 500

    payment = Payment(
        user_id=user.id,
        razorpay_order_id=session.id,
        amount_paise=amount_cents,
        credits_purchased=credits,
        status="created",
    )
    db.session.add(payment)
    db.session.commit()

    return jsonify(session_url=session.url), 201


@payments_bp.post("/webhook")
def webhook():
    payload = request.get_data(as_text=True)
    sig_header = request.headers.get("Stripe-Signature")
    secret = current_app.config["STRIPE_WEBHOOK_SECRET"]

    try:
        event = stripe.Webhook.construct_event(payload, sig_header, secret)
    except ValueError:
        return jsonify(error="invalid_payload"), 400
    except stripe.error.SignatureVerificationError:
        return jsonify(error="invalid_signature"), 400

    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        
        payment = Payment.query.filter_by(razorpay_order_id=session.id, status="created").with_for_update().first()
        if not payment:
            return jsonify(status="already_processed"), 200

        payment.status = "paid"
        payment.razorpay_payment_id = getattr(session, "payment_intent", "unknown")
        
        user = db.session.get(User, payment.user_id)
        if user:
            user.credits = (user.credits or 0) + payment.credits_purchased
            db.session.commit()
            
            # Trigger the email with ALL required fields
            send_email.delay(
                to=user.email,
                subject="Payment Receipt: Credits Successfully Added",
                template_name="job_done.html",
                context={
                    "email": user.email,
                    "job_type": "Credit Purchase",
                    "credits": payment.credits_purchased,
                    "amount": f"${(payment.amount_paise / 100):.2f}",
                    "timestamp": datetime.now(timezone.utc).strftime("%B %d, %Y at %H:%M UTC"),
                    "reference_id": payment.razorpay_order_id, # <--- This was missing
                    "action_url": "http://localhost/profile"
                }
            )

    return jsonify(status="ok"), 200