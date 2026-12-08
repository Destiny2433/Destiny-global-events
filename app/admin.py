import re
from urllib.parse import quote
from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import or_
from .extensions import db
from .models import Admin, Message
from .notifications import save_subscription
from .ratelimit import rate_limiter

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/")
def index():
    return redirect(
        url_for("admin.messages" if current_user.is_authenticated else "admin.login")
    )


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("admin.messages"))
    if request.method == "POST":
        client_ip = request.remote_addr or "unknown"
        if not rate_limiter.is_allowed(f"login:{client_ip}", limit=10, window_seconds=300):
            flash(
                "Too many sign-in attempts. Please wait a few minutes and try again.",
                "error",
            )
            return render_template("login.html"), 429
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        a = Admin.query.filter_by(username=username).first()
        if a and a.check_password(password):
            login_user(a)
            return redirect(url_for("admin.messages"))
        flash("Incorrect username or password.", "error")
    return render_template("login.html")


@admin_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    return redirect(url_for("admin.login"))


@admin_bp.route("/messages")
@login_required
def messages():
    view = request.args.get("view", "all")
    search = request.args.get("q", "").strip()
    page = request.args.get("page", 1, type=int) or 1
    if page < 1:
        page = 1

    q = Message.query
    if view == "unread":
        q = q.filter_by(is_read=False)
    elif view == "read":
        q = q.filter_by(is_read=True)

    if search:
        pattern = f"%{search}%"
        q = q.filter(
            or_(
                Message.name.ilike(pattern),
                Message.reference.ilike(pattern),
                Message.email.ilike(pattern),
                Message.location.ilike(pattern),
                Message.event_type.ilike(pattern),
                Message.message.ilike(pattern),
            )
        )

    pagination = q.order_by(Message.created_at.desc()).paginate(
        page=page, per_page=25, error_out=False
    )
    return render_template(
        "messages.html",
        messages=pagination.items,
        pagination=pagination,
        view=view,
        search=search,
        unread=Message.query.filter_by(is_read=False).count(),
    )


@admin_bp.route("/messages/<int:mid>", methods=["GET", "POST"])
@login_required
def detail(mid):
    m = db.get_or_404(Message, mid)
    if request.method == "POST":
        action = request.form.get("action")
        if action == "delete":
            db.session.delete(m)
            db.session.commit()
            flash("Message deleted.", "success")
            return redirect(url_for("admin.messages"))
        m.is_read = action != "unread"
        db.session.commit()
        return redirect(url_for("admin.detail", mid=mid))
    if not m.is_read:
        m.is_read = True
        db.session.commit()

    digits = re.sub(r"\D", "", m.phone or "")
    wa_url = ""
    if len(digits) >= 7:
        text = quote(
            f"Hello {m.name}, thank you for reaching out to Destiny Global Events & Productions regarding your enquiry ({m.reference})."
        )
        wa_url = f"https://wa.me/{digits}?text={text}"

    return render_template("detail.html", m=m, wa_url=wa_url)


@admin_bp.route("/password", methods=["GET", "POST"])
@login_required
def password():
    if request.method == "POST":
        current_pw = request.form.get("current_password", "")
        new_pw = request.form.get("new_password", "")
        confirm_pw = request.form.get("confirm_password", "")
        if not current_user.check_password(current_pw):
            flash("Current password is incorrect.", "error")
            return render_template("password.html"), 400
        if len(new_pw) < 8:
            flash("New password must be at least 8 characters.", "error")
            return render_template("password.html"), 400
        if new_pw != confirm_pw:
            flash("New passwords do not match.", "error")
            return render_template("password.html"), 400
        current_user.set_password(new_pw)
        db.session.commit()
        flash("Admin password updated.", "success")
        return redirect(url_for("admin.messages"))
    return render_template("password.html")


@admin_bp.route("/push-subscription", methods=["POST"])
def push():
    if not current_user.is_authenticated:
        return jsonify(ok=False, error="Authentication required."), 401
    data = request.get_json(silent=True) or {}
    if (
        not isinstance(data.get("endpoint"), str)
        or not data["endpoint"].startswith("https://")
        or not isinstance(data.get("keys"), dict)
    ):
        return jsonify(ok=False, error="Invalid push subscription payload."), 400
    save_subscription(data)
    return jsonify(ok=True)
