import re
from datetime import date, timedelta
from unittest.mock import MagicMock, patch
import pytest
from pywebpush import WebPushException

from app import create_app
from app.extensions import db
from app.models import Admin, Message, PushSubscription
from app.ratelimit import rate_limiter


@pytest.fixture()
def app(tmp_path):
    db_file = tmp_path / "test.db"
    application = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
            "SECRET_KEY": "test-secret",
            "ADMIN_USERNAME": "admin",
            "ADMIN_PASSWORD": "TestPassword123!",
            "VAPID_PUBLIC_KEY": "test-pub-key",
            "VAPID_PRIVATE_KEY": "test-priv-key",
            "VAPID_CLAIMS_EMAIL": "mailto:test@example.com",
            "MAIL_SERVER": "smtp.example.com",
            "ADMIN_NOTIFY_EMAIL": "notify@example.com",
            "DISPLAY_TIMEZONE": "Africa/Lagos",
        }
    )
    rate_limiter.clear()
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def _extract_csrf(html: str) -> str:
    m = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    if m:
        return m.group(1)
    m = re.search(r'name="csrf-token"\s+content="([^"]+)"', html)
    assert m, "CSRF token not found in HTML"
    return m.group(1)


def test_public_pages_animations_health_and_seo(client):
    home = client.get("/")
    assert home.status_code == 200
    assert b"data-typewriter" in home.data
    assert b"scroll-progress" in home.data
    assert b"faq-list" in home.data
    assert home.headers.get("X-Content-Type-Options") == "nosniff"
    assert home.headers.get("X-Frame-Options") == "SAMEORIGIN"

    for path in ["/about", "/services", "/portfolio", "/contact", "/manifest.webmanifest", "/service-worker.js"]:
        resp = client.get(path)
        assert resp.status_code == 200, f"Expected 200 for {path}, got {resp.status_code}"

    portfolio = client.get("/portfolio")
    assert b"data-filter=" in portfolio.data

    svc = client.get("/services/concert-stage-production")
    assert svc.status_code == 200
    assert b"breadcrumb" in svc.data

    legacy = client.get("/services/0")
    assert legacy.status_code == 301
    assert "/services/event-planning-management" in legacy.headers["Location"]

    assert client.get("/services/99").status_code == 404
    assert client.get("/services/does-not-exist").status_code == 404
    assert client.get("/no-such-page").status_code == 404

    health = client.get("/health")
    assert health.status_code == 200
    assert health.get_json() == {"ok": True, "database": "connected"}

    robots = client.get("/robots.txt")
    assert robots.status_code == 200
    assert b"Disallow: /admin/" in robots.data

    sitemap = client.get("/sitemap.xml")
    assert sitemap.status_code == 200
    assert b"/services/church-events" in sitemap.data


def test_contact_prefill_intake_emails_and_ratelimit(app, client):
    prefill = client.get("/contact?service=church-events")
    assert prefill.status_code == 200
    assert b'value="Church event" selected' in prefill.data
    assert b"Service enquiry: Church Events" in prefill.data

    csrf = _extract_csrf(prefill.get_data(as_text=True))

    bad_email = client.post(
        "/contact",
        data={
            "csrf_token": csrf,
            "name": "Ada Lovelace",
            "email": "not-an-email",
            "message": "Need full stage setup",
        },
    )
    assert bad_email.status_code == 400
    assert b"Please enter a valid email address." in bad_email.data
    assert b"Ada Lovelace" in bad_email.data

    yesterday = (date.today() - timedelta(days=1)).isoformat()
    bad_date = client.post(
        "/contact",
        data={
            "csrf_token": csrf,
            "name": "Ada Lovelace",
            "email": "ada@example.com",
            "event_date": yesterday,
            "message": "Need full stage setup",
        },
    )
    assert bad_date.status_code == 400
    assert b"future event date" in bad_date.data

    hp = client.post(
        "/contact",
        data={
            "csrf_token": csrf,
            "name": "Bot",
            "email": "bot@example.com",
            "message": "Spam",
            "website": "http://spam.example",
        },
    )
    assert hp.status_code == 302
    with app.app_context():
        assert Message.query.count() == 0

    with app.app_context():
        db.session.add(
            PushSubscription(
                endpoint="https://push.example.com/gone",
                subscription_json='{"endpoint":"https://push.example.com/gone","keys":{"p256dh":"a","auth":"b"}}',
            )
        )
        db.session.commit()

    mock_resp = MagicMock()
    mock_resp.status_code = 410
    with (
        patch("app.notifications.webpush", side_effect=WebPushException("Gone", response=mock_resp)),
        patch("app.notifications._send_smtp") as mock_smtp,
    ):
        ok = client.post(
            "/contact",
            data={
                "csrf_token": csrf,
                "name": "Grace Hopper",
                "email": "grace@example.com",
                "phone": "+234 800 123 4567",
                "preferred_contact": "WhatsApp",
                "event_type": "Corporate event",
                "budget_range": "Standard production",
                "services_needed": ["Full event planning", "Stage, sound & lighting"],
                "message": "Annual summit production",
            },
        )
        assert ok.status_code == 200
        assert b"DG-" in ok.data
        # Both admin alert and client confirmation sent
        assert mock_smtp.call_count == 2

    with app.app_context():
        saved = Message.query.first()
        assert saved is not None
        assert saved.preferred_contact == "WhatsApp"
        assert saved.budget_range == "Standard production"
        assert "Stage, sound & lighting" in saved.services_needed
        assert PushSubscription.query.count() == 0

    for idx in range(2):
        with patch("app.notifications._send_smtp"):
            r = client.post(
                "/contact",
                data={
                    "csrf_token": csrf,
                    "name": f"User {idx}",
                    "email": "user@example.com",
                    "message": "Hello",
                },
            )
            assert r.status_code == 200

    limited = client.post(
        "/contact",
        data={
            "csrf_token": csrf,
            "name": "User 6",
            "email": "user@example.com",
            "message": "Hello",
        },
    )
    assert limited.status_code == 429


def test_admin_inbox_search_pagination_password_and_push_csrf(app, client):
    no_csrf_unauth = client.post(
        "/admin/push-subscription",
        json={"endpoint": "https://push.example.com/1", "keys": {"p256dh": "x", "auth": "y"}},
    )
    assert no_csrf_unauth.status_code == 400

    login_page = client.get("/admin/login")
    assert login_page.status_code == 200
    assert b'id="enable-push"' not in login_page.data
    csrf = _extract_csrf(login_page.get_data(as_text=True))

    unauth_push = client.post(
        "/admin/push-subscription",
        headers={"X-CSRFToken": csrf},
        json={"endpoint": "https://push.example.com/1", "keys": {"p256dh": "x", "auth": "y"}},
    )
    assert unauth_push.status_code == 401

    resp = client.post(
        "/admin/login",
        data={"csrf_token": csrf, "username": "admin", "password": "TestPassword123!"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert 'id="enable-push"' in html
    inbox_csrf = _extract_csrf(html)

    assert (
        client.post(
            "/admin/push-subscription",
            json={"endpoint": "https://push.example.com/1", "keys": {"p256dh": "x", "auth": "y"}},
        ).status_code
        == 400
    )

    valid_push = client.post(
        "/admin/push-subscription",
        headers={"X-CSRFToken": inbox_csrf},
        json={"endpoint": "https://push.example.com/1", "keys": {"p256dh": "x", "auth": "y"}},
    )
    assert valid_push.status_code == 200
    assert valid_push.get_json() == {"ok": True}

    with app.app_context():
        m1 = Message(
            reference="DG-TEST1234",
            name="Chidi Okafor",
            email="c@example.com",
            phone="+234 801 234 5678",
            location="Lagos",
            message="Stage sound enquiry",
        )
        m2 = Message(
            reference="DG-OTHER999",
            name="Maryam Bello",
            email="m@example.com",
            location="Abuja",
            message="School graduation",
        )
        db.session.add_all([m1, m2])
        db.session.commit()
        mid = m1.id

    # Search filter finds only Chidi
    search_res = client.get("/admin/messages?q=Chidi")
    assert search_res.status_code == 200
    assert b"Chidi Okafor" in search_res.data
    assert b"Maryam Bello" not in search_res.data

    # Detail shows WhatsApp reply link & copy reference
    detail_resp = client.get(f"/admin/messages/{mid}")
    assert detail_resp.status_code == 200
    assert b"https://wa.me/2348012345678" in detail_resp.data
    assert b'data-copy="DG-TEST1234"' in detail_resp.data
    detail_csrf = _extract_csrf(detail_resp.get_data(as_text=True))

    with app.app_context():
        assert db.session.get(Message, mid).is_read is True

    client.post(f"/admin/messages/{mid}", data={"csrf_token": detail_csrf, "action": "unread"})
    with app.app_context():
        assert db.session.get(Message, mid).is_read is False

    client.post(f"/admin/messages/{mid}", data={"csrf_token": detail_csrf, "action": "delete"})
    with app.app_context():
        assert db.session.get(Message, mid) is None

    # Change password in admin UI
    pw_page = client.get("/admin/password")
    assert pw_page.status_code == 200
    pw_csrf = _extract_csrf(pw_page.get_data(as_text=True))
    pw_update = client.post(
        "/admin/password",
        data={
            "csrf_token": pw_csrf,
            "current_password": "TestPassword123!",
            "new_password": "UiChangedPass789!",
            "confirm_password": "UiChangedPass789!",
        },
        follow_redirects=True,
    )
    assert pw_update.status_code == 200
    assert b"Admin password updated." in pw_update.data
    with app.app_context():
        assert Admin.query.filter_by(username="admin").first().check_password("UiChangedPass789!")

    # CLI sync-admin
    app.config["ADMIN_PASSWORD"] = "CliUpdatedPass456!"
    cli_result = app.test_cli_runner().invoke(args=["sync-admin"])
    assert cli_result.exit_code == 0
    with app.app_context():
        assert Admin.query.filter_by(username="admin").first().check_password("CliUpdatedPass456!")
