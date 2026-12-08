# Destiny Global Events & Productions
A responsive public business website with a deliberately simple private admin inbox.

## Included
- Home, About, Services, individual service pages, Portfolio and Contact
- Supplied original blue logo plus a separately cropped emblem for compact icon use
- Responsive layout, scroll-reveal animations and blue/white visual identity
- Working contact/event enquiry form saved in a database, unique reference on submission
- Secure admin login and message inbox with all/unread/read filters
- Message details, mark read/unread, delete and reply by email
- Optional browser push notifications for new messages
- Admin PWA manifest and service worker
- SQLite locally; PostgreSQL supported for deployment

The admin dashboard is intentionally ONLY an inbox for messages. It has no event-management workspace, CRM, quotation builder, budgets, tasks, analytics or portfolio controls.

## Run locally
Python 3.10+:
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```
Copy `.env.example` to `.env`. Change `SECRET_KEY`, `ADMIN_USERNAME` and `ADMIN_PASSWORD` before deployment.
```bash
python run.py
```
Open http://127.0.0.1:5000. Admin inbox: http://127.0.0.1:5000/admin

## Push notifications
Add VAPID public/private keys and a VAPID claims email to the environment. Deploy over HTTPS. Sign in on your phone and tap **Enable phone alerts**, then allow notifications. New enquiries trigger a push attempt to registered devices. Delivery depends on browser/OS support, permissions, connectivity and background settings. On iPhone/iPad, add the admin site to the Home Screen and use a supported iOS version.

## Deployment
Use PostgreSQL and set `DATABASE_URL`; set a strong secret and admin password (run `flask --app wsgi:app sync-admin` if updating an existing admin password); install dependencies with `pip install -r requirements.txt`; start with `gunicorn wsgi:app`; enable HTTPS (`SESSION_COOKIE_SECURE=true`, `TRUST_PROXY=true`); configure VAPID keys if push is wanted; back up the database.

## Notes
The portfolio page starts with an honest placeholder rather than invented work. Add genuine approved event photos and case studies when available. Set `CONTACT_EMAIL`, `CONTACT_PHONE`, `WHATSAPP_URL`, and optional `MAIL_*` SMTP variables in `.env` once confirmed.
# Destiny-global-events
