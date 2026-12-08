import re
import secrets
from datetime import date
from flask import (
    Blueprint,
    Response,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from .extensions import db
from .models import Message
from .notifications import send_email_notification, send_push
from .ratelimit import rate_limiter

public_bp = Blueprint("public", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

SERVICES = [
    {
        "slug": "event-planning-management",
        "title": "Event Planning & Management",
        "summary": "Complete coordination from the first idea to the final guest departure.",
        "overview": "We guide every stage of your event—concept development, timelines, vendor coordination, budgeting support, and on-site management—so nothing is left to chance.",
        "highlights": [
            "Concept planning, run-of-show schedules, and checklist management",
            "Vendor sourcing, briefing, and timeline coordination",
            "Dedicated on-site supervision from setup through wrap-up",
        ],
        "event_type": "Other",
    },
    {
        "slug": "concert-stage-production",
        "title": "Concert & Stage Production",
        "summary": "Stage planning, sound, lighting, screens and show-day production coordination.",
        "overview": "From worship nights to headline concerts, we coordinate technical production teams, stage layouts, audio-visual setups, and show-calling for smooth live performances.",
        "highlights": [
            "Stage design coordination, rigging, LED screens, and lighting direction",
            "Sound engineering coordination and artist/minister stage cueing",
            "Rehearsal scheduling and live show-day production management",
        ],
        "event_type": "Concert / stage production",
    },
    {
        "slug": "church-events",
        "title": "Church Events",
        "summary": "Conventions, anniversaries, worship concerts, conferences and special programmes.",
        "overview": "We partner with ministries and church leadership to deliver orderly, reverent, and well-produced gatherings for congregations and visiting guests.",
        "highlights": [
            "Conventions, anniversaries, conferences, and worship concerts",
            "Protocol, ushering flow, choir/stage transitions, and technical support",
            "Livestream, broadcast, and multi-session schedule coordination",
        ],
        "event_type": "Church event",
    },
    {
        "slug": "school-events",
        "title": "School Events",
        "summary": "Graduations, inter-house sports, cultural days, prize-giving and school celebrations.",
        "overview": "We help schools organise memorable, safe, and structured celebrations for students, parents, staff, and invited dignitaries.",
        "highlights": [
            "Valedictory services, graduations, and prize-giving ceremonies",
            "Inter-house sports, cultural days, and founder's day events",
            "Parent seating, stage sound, branding, and crowd-flow planning",
        ],
        "event_type": "School event",
    },
    {
        "slug": "corporate-events",
        "title": "Corporate Events",
        "summary": "Conferences, seminars, launches, award ceremonies and business celebrations.",
        "overview": "We deliver polished corporate programmes aligned with your brand standards, executive expectations, and audience engagement goals.",
        "highlights": [
            "Product launches, conferences, AGMs, and award dinners",
            "Guest registration flow, AV presentation support, and stage branding",
            "Hospitality coordination for speakers, partners, and VIPs",
        ],
        "event_type": "Corporate event",
    },
    {
        "slug": "social-private-events",
        "title": "Social & Private Events",
        "summary": "Weddings, birthdays, anniversaries and meaningful private celebrations.",
        "overview": "We take the stress out of personal milestones so you and your family can enjoy every moment with your guests.",
        "highlights": [
            "Weddings, milestone birthdays, thanksgiving services, and anniversaries",
            "Venue styling, entertainment flow, catering coordination, and guest care",
            "Calm, attentive day-of coordination from arrival to departure",
        ],
        "event_type": "Wedding / social event",
    },
    {
        "slug": "media-broadcast-production",
        "title": "Media & Broadcast Production",
        "summary": "Photography, videography, livestreaming and event media coordination.",
        "overview": "Capture every key moment cleanly and share your programme live with remote audiences through coordinated camera, audio, and broadcast teams.",
        "highlights": [
            "Multi-camera event coverage, photography, and highlight reels",
            "Stable livestreaming setup with dedicated broadcast audio feeds",
            "Pre-event media briefs and shot lists for key programme moments",
        ],
        "event_type": "Other",
    },
    {
        "slug": "decoration-venue-styling",
        "title": "Decoration & Venue Styling",
        "summary": "Venue styling, stage decoration, backdrops and seating arrangements.",
        "overview": "We transform halls, auditoriums, and outdoor spaces into cohesive, welcoming environments tailored to your theme and purpose.",
        "highlights": [
            "Stage backdrops, focal installations, and table/seating styling",
            "Colour palette direction, drapery, florals, and ambient lighting",
            "Practical floor plans balancing aesthetics and guest comfort",
        ],
        "event_type": "Other",
    },
    {
        "slug": "logistics-hospitality",
        "title": "Logistics & Hospitality",
        "summary": "Guest movement, transportation coordination, ushering and protocol.",
        "overview": "Seamless events depend on smooth arrivals, clear direction, and warm hospitality for speakers, dignitaries, and everyday attendees.",
        "highlights": [
            "VIP airport/hotel transfers and guest shuttle coordination",
            "Protocol teams, registration desks, and ushering briefings",
            "Backstage green-room care and speaker/artist hospitality",
        ],
        "event_type": "Other",
    },
    {
        "slug": "safety-security-coordination",
        "title": "Safety & Security Coordination",
        "summary": "Safety planning, crowd-flow coordination and liaison with qualified providers.",
        "overview": "We prioritise guest wellbeing by coordinating entry checks, emergency access routes, and licensed security personnel for gatherings of all sizes.",
        "highlights": [
            "Entry/exit crowd-flow planning and accreditation/access control",
            "Liaison with qualified private security and medical support teams",
            "Venue risk walkthroughs and emergency readiness briefings",
        ],
        "event_type": "Other",
    },
    {
        "slug": "equipment-event-rentals",
        "title": "Equipment & Event Rentals",
        "summary": "Coordination of sound, lighting, staging, seating and screens through available resources and partners.",
        "overview": "Instead of juggling multiple equipment suppliers yourself, we source, verify, and schedule reliable production and venue gear matched to your room size.",
        "highlights": [
            "PA sound systems, microphones, stage risers, and trussing",
            "LED screens, projectors, atmospheric lighting, and power backup",
            "Canopies, seating, tables, and delivery/strike scheduling",
        ],
        "event_type": "Concert / stage production",
    },
    {
        "slug": "event-branding-creative",
        "title": "Event Branding & Creative",
        "summary": "Event graphics, banners, signage, invitations, programmes and branded materials.",
        "overview": "Give your event a unified visual identity across digital invitations, directional signage, stage screens, and printed programmes.",
        "highlights": [
            "Event identity graphics, flyers, digital invites, and stage visuals",
            "Banners, pull-ups, directional signage, badges, and lanyards",
            "Printed programmes, brochures, and commemorative keepsakes",
        ],
        "event_type": "Other",
    },
]

SERVICES_BY_SLUG = {s["slug"]: s for s in SERVICES}

EVENT_TYPE_OPTIONS = [
    "Church event",
    "School event",
    "Concert / stage production",
    "Corporate event",
    "Wedding / social event",
    "Other",
]

SERVICE_NEED_OPTIONS = [
    "Full event planning",
    "Stage, sound & lighting",
    "LED screens & media",
    "Decoration & venue styling",
    "Equipment rentals",
    "Logistics, ushering & security",
]

BUDGET_OPTIONS = [
    "Flexible / To be discussed",
    "Essential package",
    "Standard production",
    "Full-scale / Multi-day production",
]

CONTACT_PREF_OPTIONS = ["Email", "Phone call", "WhatsApp"]


@public_bp.app_context_processor
def globals():
    return {"services": SERVICES}


@public_bp.route("/")
def home():
    return render_template("home.html")


@public_bp.route("/about")
def about():
    return render_template("about.html")


@public_bp.route("/services")
def services():
    return render_template("services.html")


@public_bp.route("/services/<int:i>")
def service_legacy(i):
    if i < 0 or i >= len(SERVICES):
        return render_template("404.html"), 404
    return redirect(url_for("public.service", slug=SERVICES[i]["slug"]), code=301)


@public_bp.route("/services/<slug>")
def service(slug):
    svc = SERVICES_BY_SLUG.get(slug)
    if not svc:
        return render_template("404.html"), 404
    return render_template("service.html", service=svc)


@public_bp.route("/portfolio")
def portfolio():
    return render_template("portfolio.html")


@public_bp.route("/contact", methods=["GET", "POST"])
def contact():
    today_iso = date.today().isoformat()
    selected_slug = request.args.get("service", "").strip()
    selected_service = SERVICES_BY_SLUG.get(selected_slug)

    if request.method == "POST":
        if request.form.get("website"):
            return redirect(url_for("public.contact"))

        client_ip = request.remote_addr or "unknown"
        if not rate_limiter.is_allowed(f"contact:{client_ip}", limit=5, window_seconds=600):
            flash(
                "Too many enquiries submitted recently. Please wait a few minutes before trying again.",
                "error",
            )
            return (
                render_template(
                    "contact.html",
                    event_types=EVENT_TYPE_OPTIONS,
                    service_needs=SERVICE_NEED_OPTIONS,
                    budget_options=BUDGET_OPTIONS,
                    contact_prefs=CONTACT_PREF_OPTIONS,
                    selected_needs=request.form.getlist("services_needed"),
                    form_data=request.form,
                    today=today_iso,
                    selected_service=selected_service,
                ),
                429,
            )

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        body = request.form.get("message", "").strip()
        event_date = request.form.get("event_date", "").strip()[:40]
        selected_needs = [
            n.strip() for n in request.form.getlist("services_needed") if n.strip()
        ]

        error_msg = None
        if not name or not email or not body:
            error_msg = "Please complete your name, email and message."
        elif not EMAIL_RE.match(email):
            error_msg = "Please enter a valid email address."
        elif len(name) > 120 or len(email) > 180 or len(body) > 8000:
            error_msg = "Please shorten one or more fields."
        elif event_date and event_date < today_iso:
            error_msg = "Please choose today or a future event date."

        if error_msg:
            flash(error_msg, "error")
            return (
                render_template(
                    "contact.html",
                    event_types=EVENT_TYPE_OPTIONS,
                    service_needs=SERVICE_NEED_OPTIONS,
                    budget_options=BUDGET_OPTIONS,
                    contact_prefs=CONTACT_PREF_OPTIONS,
                    selected_needs=selected_needs,
                    form_data=request.form,
                    today=today_iso,
                    selected_service=selected_service,
                ),
                400,
            )

        msg = Message(
            reference="DG-" + secrets.token_hex(4).upper(),
            name=name,
            email=email,
            phone=request.form.get("phone", "").strip()[:50],
            event_type=request.form.get("event_type", "").strip()[:100],
            event_date=event_date,
            location=request.form.get("location", "").strip()[:180],
            guest_count=request.form.get("guest_count", "").strip()[:40],
            services_needed=", ".join(selected_needs)[:400],
            budget_range=request.form.get("budget_range", "").strip()[:80],
            preferred_contact=request.form.get("preferred_contact", "").strip()[:40],
            message=body,
        )
        db.session.add(msg)
        db.session.commit()

        send_push(
            current_app,
            {
                "title": "New message received",
                "body": f"{name} sent a message to Destiny Global.",
                "url": f"/admin/messages/{msg.id}",
            },
        )
        send_email_notification(current_app, msg)
        return render_template("thanks.html", reference=msg.reference)

    initial_data = {}
    if selected_service:
        initial_data = {
            "event_type": selected_service["event_type"],
            "message": f"Service enquiry: {selected_service['title']}\n\n",
        }
    return render_template(
        "contact.html",
        event_types=EVENT_TYPE_OPTIONS,
        service_needs=SERVICE_NEED_OPTIONS,
        budget_options=BUDGET_OPTIONS,
        contact_prefs=CONTACT_PREF_OPTIONS,
        selected_needs=[],
        form_data=initial_data,
        today=today_iso,
        selected_service=selected_service,
    )


@public_bp.route("/service-worker.js")
def sw():
    return send_from_directory(
        "static", "service-worker.js", mimetype="application/javascript"
    )


@public_bp.route("/manifest.webmanifest")
def manifest():
    return jsonify(
        {
            "name": "Destiny Global Admin Inbox",
            "short_name": "DG Inbox",
            "start_url": "/admin/messages",
            "scope": "/",
            "display": "standalone",
            "background_color": "#f4f7fc",
            "theme_color": "#103b82",
            "icons": [
                {
                    "src": "/static/images/icon-192.png",
                    "sizes": "192x192",
                    "type": "image/png",
                },
                {
                    "src": "/static/images/icon-512.png",
                    "sizes": "512x512",
                    "type": "image/png",
                },
                {
                    "src": "/static/images/destiny-global-emblem.webp",
                    "sizes": "512x512",
                    "type": "image/webp",
                },
            ],
        }
    )


@public_bp.route("/robots.txt")
def robots():
    base = current_app.config.get("SITE_URL") or request.url_root.rstrip("/")
    lines = [
        "User-agent: *",
        "Disallow: /admin/",
        f"Sitemap: {base}/sitemap.xml",
    ]
    return Response("\n".join(lines) + "\n", mimetype="text/plain")


@public_bp.route("/sitemap.xml")
def sitemap():
    base = current_app.config.get("SITE_URL") or request.url_root.rstrip("/")
    paths = [
        url_for("public.home"),
        url_for("public.about"),
        url_for("public.services"),
        url_for("public.portfolio"),
        url_for("public.contact"),
        *[url_for("public.service", slug=s["slug"]) for s in SERVICES],
    ]
    urls = "".join(f"<url><loc>{base}{p}</loc></url>" for p in paths)
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f"{urls}</urlset>"
    )
    return Response(xml, mimetype="application/xml")
