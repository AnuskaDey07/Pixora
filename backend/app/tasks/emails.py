from __future__ import annotations
from app.tasks.celery_app import celery_app
from flask_mail import Message
from app.extensions import mail
from flask import render_template, current_app

@celery_app.task(name="send_email")
def send_email(to: str, subject: str, template_name: str, context: dict):
    with current_app.app_context():
        html = render_template(f"emails/{template_name}", **{"subject": subject, **context})
        msg = Message(subject, recipients=[to], html=html)
        mail.send(msg)