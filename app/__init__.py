import os
from datetime import timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import click
from flask import Flask, jsonify, render_template
from dotenv import load_dotenv
from sqlalchemy import inspect, text
from werkzeug.middleware.proxy_fix import ProxyFix
from .extensions import db, login_manager, csrf
from .models import Admin


def _ensure_message_columns():
    """Add new optional Message columns on existing databases without manual migrations."""
    inspector = inspect(db.engine)
    if not inspector.has_table("message"):
        return
    existing = {col["name"] for col in inspector.get_columns("message")}
    additions = {
        "services_needed": "VARCHAR(400)",
        "budget_range": "VARCHAR(80)",
        "preferred_contact": "VARCHAR(40)",
    }
    for col_name, col_type in additions.items():
        if col_name not in existing:
            db.session.execute(
                text(f"ALTER TABLE message ADD COLUMN {col_name} {col_type}")
            )
    db.session.commit()


def create_app(test_config=None):
    load_dotenv()
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object("config.Config")
    if test_config:
        app.config.update(test_config)

    if app.config.get("TRUST_PROXY"):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    os.makedirs(app.instance_path, exist_ok=True)
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    from .public import public_bp
    from .admin import admin_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(admin_bp, url_prefix="/admin")

    @app.template_filter("local_dt")
    def format_local_dt(dt, fmt="%d %B %Y at %H:%M"):
        if dt is None:
            return ""
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        tz_name = app.config.get("DISPLAY_TIMEZONE", "UTC")
        try:
            tz = ZoneInfo(tz_name)
        except ZoneInfoNotFoundError:
            tz = timezone.utc
        return dt.astimezone(tz).strftime(fmt)

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.route("/health")
    def health():
        try:
            db.session.execute(text("SELECT 1"))
            return jsonify(ok=True, database="connected"), 200
        except Exception:
            return jsonify(ok=False, database="error"), 500

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("404.html"), 404

    @app.errorhandler(500)
    def server_error(_err):
        db.session.rollback()
        return render_template("500.html"), 500

    @app.cli.command("sync-admin")
    def sync_admin():
        """Create or update the admin user from ADMIN_USERNAME and ADMIN_PASSWORD."""
        username = app.config["ADMIN_USERNAME"]
        password = app.config["ADMIN_PASSWORD"]
        admin = Admin.query.filter_by(username=username).first()
        if admin:
            admin.set_password(password)
            click.echo(f"Updated password for admin user '{username}'.")
        else:
            admin = Admin(username=username)
            admin.set_password(password)
            db.session.add(admin)
            click.echo(f"Created admin user '{username}'.")
        db.session.commit()

    with app.app_context():
        db.create_all()
        _ensure_message_columns()
        username = app.config["ADMIN_USERNAME"]
        password = app.config["ADMIN_PASSWORD"]
        admin = Admin.query.filter_by(username=username).first()
        if not admin:
            admin = Admin(username=username)
            admin.set_password(password)
            db.session.add(admin)
            db.session.commit()
        elif app.config.get("ADMIN_SYNC_PASSWORD"):
            admin.set_password(password)
            db.session.commit()

    return app
