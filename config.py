import os


def _env_bool(name, default=False):
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "change-this-secret-before-deployment")
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", "sqlite:///destiny_global.db"
    ).replace("postgres://", "postgresql://", 1)
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "ChangeMe123!")
    ADMIN_SYNC_PASSWORD = _env_bool("ADMIN_SYNC_PASSWORD", False)

    VAPID_PUBLIC_KEY = os.getenv("VAPID_PUBLIC_KEY", "")
    VAPID_PRIVATE_KEY = os.getenv("VAPID_PRIVATE_KEY", "")
    VAPID_CLAIMS_EMAIL = os.getenv("VAPID_CLAIMS_EMAIL", "mailto:admin@example.com")

    CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "hello@destinyglobalevents.com")
    CONTACT_PHONE = os.getenv("CONTACT_PHONE", "0906 904 7933")
    WHATSAPP_URL = os.getenv("WHATSAPP_URL", "https://wa.me/2348106928991")
    WHATSAPP_DISPLAY = os.getenv("WHATSAPP_DISPLAY", "0810 692 8991")
    SITE_URL = os.getenv("SITE_URL", "").rstrip("/")
    SERVICE_AREAS = os.getenv("SERVICE_AREAS", "")

    SOCIAL_INSTAGRAM = os.getenv("SOCIAL_INSTAGRAM", "")
    SOCIAL_FACEBOOK = os.getenv("SOCIAL_FACEBOOK", "")
    SOCIAL_YOUTUBE = os.getenv("SOCIAL_YOUTUBE", "")

    DISPLAY_TIMEZONE = os.getenv("DISPLAY_TIMEZONE", "Africa/Lagos")

    # Optional SMTP email notifications (leave MAIL_SERVER empty to disable)
    MAIL_SERVER = os.getenv("MAIL_SERVER", "")
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_USE_TLS = _env_bool("MAIL_USE_TLS", True)
    MAIL_SENDER = os.getenv("MAIL_SENDER", CONTACT_EMAIL)
    ADMIN_NOTIFY_EMAIL = os.getenv("ADMIN_NOTIFY_EMAIL", "")

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", False)
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE
    TRUST_PROXY = _env_bool("TRUST_PROXY", False)
