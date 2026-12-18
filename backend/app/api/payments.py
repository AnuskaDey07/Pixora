"""Stripe payment endpoints."""
from __future__ import annotations

import stripe
from flask import Blueprint, current_app, jsonify, request

from app.api._decorators import require_auth
from app.config import get_settings
from app.extensions import db, limiter
from app.models.payment import Payment
from app.models.user import User
from app.services import credits as credits_service
from app.services.packs import find_pack, get_packs
from app.tasks.emails import send_email
from datetime import datetime, timezone

payments_bp = Blueprint("payments", __name__, url_prefix="/api/payments")

@payments_bp.get("/packs")
def list_packs():
    """The credit packs and their fixed prices. Public, the home page shows them too."""
    return jsonify(
        currency="inr",
        packs=[{"credits": p.credits, "price_inr": p.price_inr} for p in get_packs()],
    )


@payments_bp.post("/create-order")
@require_auth
@limiter.limit("20 per hour")
def create_order(user: User):
    stripe.api_key = current_app.config["STRIPE_SECRET_KEY"]
    data = request.get_json(silent=True) or {}
    pack = find_pack(data.get("credits"))
    if pack is None:
        return jsonify(error="invalid_credits"), 400

    credits = pack.credits
    amount_paise = pack.price_inr * 100

    app_url = get_settings().app_url.rstrip("/")
    try:
        session = stripe.checkout.Session.create(
            line_items=[{
                "price_data": {
                    "currency": "inr",
                    "product_data": {"name": f"{credits} Pixora Credits"},
                    "unit_amount": amount_paise,
                },
                "quantity": 1,
            }],
            mode="payment",
            success_url=f"{app_url}/profile?success=true",
            cancel_url=f"{app_url}/profile?canceled=true",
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
        amount_paise=amount_paise,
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
        log = current_app.logger

        # Stripe objects are not dicts in recent stripe-python versions, so there is
        # no .get(): use attribute access (getattr with a default) instead.
        payment_status = getattr(session, "payment_status", None)

        # Delayed payment methods fire this event before the money arrives.
        if payment_status != "paid":
            log.warning("Stripe webhook %s: session %s not paid yet (payment_status=%s); nobody was credited",
                        event["id"], session["id"], payment_status)
            return jsonify(status="not_paid_yet"), 200

        payment = (
            Payment.query.filter_by(razorpay_order_id=session["id"])
            .with_for_update()
            .first()
        )
        if payment is None:
            log.error("Stripe webhook %s: no payment row for session %s; nobody was credited",
                      event["id"], session["id"])
            return jsonify(status="payment_not_found"), 200
        if payment.status != "created":
            log.info("Stripe webhook %s: payment %s already %s; ignoring",
                     event["id"], payment.id, payment.status)
            return jsonify(status="already_processed"), 200

        user = db.session.get(User, payment.user_id)
        if user is None:
            log.error("Stripe webhook %s: payment %s has no user (%s); nobody was credited",
                      event["id"], payment.id, payment.user_id)
            return jsonify(status="user_not_found"), 200

        # Mark paid and add the credits in one commit, so they cannot get out of sync.
        payment.status = "paid"
        # None, not a placeholder: this column is unique, so a fixed string would
        # break the second payment that has no payment_intent.
        payment.razorpay_payment_id = getattr(session, "payment_intent", None)
        try:
            new_balance = credits_service.apply(
                user.id,
                payment.credits_purchased,
                "purchase",
                payment_id=payment.id,
                meta={"amount_paise": payment.amount_paise, "stripe_event": event["id"]},
                commit=False,
            )
        except credits_service.DuplicateEntry:
            db.session.rollback()
            log.info("Stripe webhook %s: payment %s already credited; ignoring", event["id"], payment.id)
            return jsonify(status="already_processed"), 200
        db.session.commit()
        log.info("Stripe webhook %s: credited %s credits to user %s (balance now %s)",
                 event["id"], payment.credits_purchased, user.id, new_balance)

        # The credits are already saved; a mail problem must not turn this into a 500.
        try:
            send_email.delay(
                to=user.email,
                subject="Payment Receipt: Credits Successfully Added",
                template_name="job_done.html",
                context={
                    "email": user.email,
                    "job_type": "Credit Purchase",
                    "credits": payment.credits_purchased,
                    "amount": f"₹{(payment.amount_paise / 100):,.2f}",
                    "timestamp": datetime.now(timezone.utc).strftime("%B %d, %Y at %H:%M UTC"),
                    "reference_id": payment.razorpay_order_id,
                    "action_url": f"{get_settings().app_url.rstrip('/')}/profile",
                },
            )
        except Exception:
            log.exception("Stripe webhook %s: receipt email could not be queued", event["id"])

    return jsonify(status="ok"), 200
