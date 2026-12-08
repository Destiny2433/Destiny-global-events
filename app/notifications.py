import json
import smtplib
import threading
from email.message import EmailMessage
from pywebpush import WebPushException, webpush
from .extensions import db
from .models import PushSubscription


def save_subscription(data):
    serialized = json.dumps(data)
    row = PushSubscription.query.filter_by(endpoint=data["endpoint"]).first()
    if row:
        row.subscription_json = serialized
    else:
        db.session.add(
            PushSubscription(endpoint=data["endpoint"], subscription_json=serialized)
        )
    db.session.commit()


def _deliver_push(app, payload):
    with app.app_context():
        stale_ids = []
        for row in PushSubscription.query.all():
            try:
                webpush(
                    subscription_info=json.loads(row.subscription_json),
                    data=json.dumps(payload),
                    vapid_private_key=app.config["VAPID_PRIVATE_KEY"],
                    vapid_claims={"sub": app.config["VAPID_CLAIMS_EMAIL"]},
                    timeout=10,
                )
            except WebPushException as exc:
                status = exc.response.status_code if exc.response is not None else None
                if status in (404, 410):
                    stale_ids.append(row.id)
                app.logger.warning("Push failed (status=%s): %s", status, exc)
            except Exception as exc:
                app.logger.warning("Push failed: %s", exc)

        if stale_ids:
            PushSubscription.query.filter(PushSubscription.id.in_(stale_ids)).delete(
                synchronize_session=False
            )
            db.session.commit()


def send_push(app, payload):
    if not app.config.get("VAPID_PUBLIC_KEY") or not app.config.get("VAPID_PRIVATE_KEY"):
        return
    real_app = app._get_current_object() if hasattr(app, "_get_current_object") else app
    if real_app.config.get("TESTING"):
        _deliver_push(real_app, payload)
        return
    threading.Thread(
        target=_deliver_push, args=(real_app, payload), daemon=True
    ).start()


def _send_smtp(app, email_msg):
    host = app.config.get("MAIL_SERVER")
    with smtplib.SMTP(host, app.config.get("MAIL_PORT", 587), timeout=10) as smtp:
        if app.config.get("MAIL_USE_TLS", True):
            smtp.starttls()
        user = app.config.get("MAIL_USERNAME")
        pw = app.config.get("MAIL_PASSWORD")
        if user and pw:
            smtp.login(user, pw)
        smtp.send_message(email_msg)


def _deliver_emails(app, msg_data):
    with app.app_context():
        host = app.config.get("MAIL_SERVER")
        if not host:
            return
        sender = app.config.get("MAIL_SENDER") or app.config.get("CONTACT_EMAIL")

        # 1. Admin notification email
        recipient = app.config.get("ADMIN_NOTIFY_EMAIL")
        if recipient:
            admin_mail = EmailMessage()
            admin_mail["Subject"] = (
                f"New Destiny Global Enquiry ({msg_data['reference']}) - {msg_data['name']}"
            )
            admin_mail["From"] = sender
            admin_mail["To"] = recipient
            admin_mail["Reply-To"] = msg_data["email"]
            admin_mail.set_content(
                "\n".join(
                    [
                        f"Reference: {msg_data['reference']}",
                        f"Name: {msg_data['name']}",
                        f"Email: {msg_data['email']}",
                        f"Phone: {msg_data.get('phone') or 'Not provided'}",
                        f"Preferred contact: {msg_data.get('preferred_contact') or 'Any'}",
                        f"Event type: {msg_data.get('event_type') or 'Not specified'}",
                        f"Services needed: {msg_data.get('services_needed') or 'Not specified'}",
                        f"Event date: {msg_data.get('event_date') or 'Not specified'}",
                        f"Location: {msg_data.get('location') or 'Not specified'}",
                        f"Expected guests: {msg_data.get('guest_count') or 'Not specified'}",
                        f"Budget range: {msg_data.get('budget_range') or 'Not specified'}",
                        "",
                        "Message:",
                        msg_data["message"],
                    ]
                )
            )
            try:
                _send_smtp(app, admin_mail)
            except Exception as exc:
                app.logger.warning("Admin email notification failed: %s", exc)

        # 2. Client auto-confirmation email
        if msg_data.get("email"):
            client_mail = EmailMessage()
            client_mail["Subject"] = (
                f"We received your enquiry ({msg_data['reference']}) | Destiny Global Events & Productions"
            )
            client_mail["From"] = sender
            client_mail["To"] = msg_data["email"]
            client_mail["Reply-To"] = app.config.get("CONTACT_EMAIL") or sender
            client_mail.set_content(
                "\n".join(
                    [
                        f"Hello {msg_data['name']},",
                        "",
                        "Thank you for contacting Destiny Global Events & Productions.",
                        f"Your enquiry reference is {msg_data['reference']}.",
                        "",
                        "Our team has received your details and will review them and reach out to you shortly.",
                        "",
                        "Summary submitted:",
                        f"- Event type: {msg_data.get('event_type') or 'Not specified'}",
                        f"- Event date: {msg_data.get('event_date') or 'Not specified'}",
                        f"- Location: {msg_data.get('location') or 'Not specified'}",
                        "",
                        "One Vision. Every Detail. Complete Events.",
                        "Destiny Global Events & Productions",
                    ]
                )
            )
            try:
                _send_smtp(app, client_mail)
            except Exception as exc:
                app.logger.warning("Client confirmation email failed: %s", exc)


def send_email_notification(app, message_obj):
    if not app.config.get("MAIL_SERVER"):
        return
    real_app = app._get_current_object() if hasattr(app, "_get_current_object") else app
    msg_data = {
        "reference": message_obj.reference,
        "name": message_obj.name,
        "email": message_obj.email,
        "phone": message_obj.phone,
        "preferred_contact": message_obj.preferred_contact,
        "event_type": message_obj.event_type,
        "services_needed": message_obj.services_needed,
        "event_date": message_obj.event_date,
        "location": message_obj.location,
        "guest_count": message_obj.guest_count,
        "budget_range": message_obj.budget_range,
        "message": message_obj.message,
    }
    if real_app.config.get("TESTING"):
        _deliver_emails(real_app, msg_data)
        return
    threading.Thread(
        target=_deliver_emails, args=(real_app, msg_data), daemon=True
    ).start()
