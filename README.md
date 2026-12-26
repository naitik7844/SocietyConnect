# SocietyConnect 🏢

**A complete, mobile-friendly housing society management portal — visitors, billing, complaints, notices, staff and residents in one place.**

[![Live Demo](https://img.shields.io/badge/Live%20Demo-society--connect--zeta.vercel.app-2f6f4f?style=for-the-badge&logo=vercel&logoColor=white)](https://society-connect-zeta.vercel.app)

[![Python](https://img.shields.io/badge/Python-3.8%2B-blue.svg)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.0.3-orange.svg)](https://flask.palletsprojects.com/)
[![Flask-SQLAlchemy](https://img.shields.io/badge/Flask--SQLAlchemy-3.1.1-red.svg)](https://flask-sqlalchemy.readthedocs.io/)
[![MySQL / TiDB](https://img.shields.io/badge/Database-MySQL%208.x%20%2F%20TiDB-blue.svg)](https://www.mysql.com/)
[![Tests](https://github.com/naitik7844/SocietyConnect/actions/workflows/tests.yml/badge.svg)](https://github.com/naitik7844/SocietyConnect/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Hosting](https://img.shields.io/badge/Hosted%20on-Vercel%20%2B%20TiDB%20%2B%20Supabase-black.svg)](docs/FREE_DEPLOYMENT.md)

SocietyConnect is built with **Flask**, **Flask-SQLAlchemy**, vanilla **HTML/CSS/JavaScript** (a clean glassmorphism theme) and **MySQL**. It covers the daily operations of a residential community: resident and staff directories, pre-approved gate passes with QR codes, a full owner/tenant billing and payments module, a complaint helpdesk with staff job tracking, a notice board and in-app notifications — with role-based dashboards for **Admin**, **Owner**, **Resident (tenant)**, **Security** and **Staff**.

> **Try it live:** <https://society-connect-zeta.vercel.app>
> Sign in at [/auth/login](https://society-connect-zeta.vercel.app/auth/login) — demo mode shows one-click quick-fill tiles for Owner, Resident and Security (see [Demo accounts](#-demo-accounts)).

---

## 📑 Table of Contents

- [Highlights](#-highlights)
- [Screenshots](#-screenshots)
- [Features by role](#-features-by-role)
- [Tech stack](#-tech-stack)
- [Quick start (local)](#-quick-start-local)
- [Demo accounts](#-demo-accounts)
- [Environment variables](#-environment-variables)
- [Database setup & migrations](#-database-setup--migrations)
- [Running tests](#-running-tests)
- [Deployment](#-deployment)
- [Project structure](#-project-structure)
- [Route map](#-route-map)
- [Security notes](#-security-notes)
- [Documentation](#-documentation)
- [Contributing & security](#-contributing--security)
- [License](#-license)

---

## ✨ Highlights

- **5 roles, 5 tailored dashboards** — Admin (society office), Owner, Resident (tenant), Security (gate desk) and Staff (maintenance jobs), enforced by RBAC decorators on every route.
- **Visitor pre-approval & gate passes** — residents create a gate pass ahead of a visit; the pass gets a short code (e.g. `GM-DEMO01`) and a QR image, the guard sees it under *Expected today* and checks the visitor in with one tap.
- **Owner & tenant billing** — 25 default bill categories, per-flat allocations, Owner / Tenant / Both responsibility with equal, percentage or fixed splits, bulk bill generation, partial payments, "Pay All Dues", late fees with waivers, downloadable bills and receipts.
- **Payments that work with or without a gateway** — residents can pay online through Razorpay checkout (HMAC-verified server-side, with an idempotent webhook) or submit an offline payment (UPI, Net Banking, Card, Cheque, Cash) with a reference number and proof screenshot for admin verification.
- **Complaint helpdesk** — tickets with categories, photos, a comment thread, status history, overdue tracking, resolution notes, resident satisfaction ratings and reopening. Assigned staff work from a dedicated **My Jobs** screen.
- **Notice board & notification bell** — pin important notices, attach files, set expiry dates, track per-user read state and fan out in-app notifications; a bell and sidebar badges show unread counts everywhere.
- **Mobile first** — responsive layout with an app-style bottom navigation bar, installable PWA manifest, service worker and custom favicon.
- **Admin tools** — society/payment profile settings, CSV exports (residents, visitors, complaints, payments, bill allocations) and a one-click ZIP backup.
- **Runs free** — Vercel Hobby + TiDB Cloud Starter + Supabase Storage (see [docs/FREE_DEPLOYMENT.md](docs/FREE_DEPLOYMENT.md)).

---

## 📸 Screenshots

All screenshots below were captured from the **live deployment** at <https://society-connect-zeta.vercel.app>.

### Public pages

| Landing page `/` | Login `/auth/login` (demo quick-fill tiles) |
| :---: | :---: |
| ![Landing page](docs/screenshots/landing-page.png) | ![Login](docs/screenshots/login.png) |

### Admin — society office

| Admin dashboard | Verification queue (`/billing/verifications`) |
| :---: | :---: |
| ![Admin dashboard](docs/screenshots/admin-dashboard.png) | ![Payment verification queue](docs/screenshots/verification-queue.png) |

| Bulk bill generation (`/billing/bulk`) | Society & payment settings (`/billing/settings`) |
| :---: | :---: |
| ![Bulk bill generation](docs/screenshots/bulk-bills.png) | ![Society settings](docs/screenshots/society-settings.png) |

| Complaints registry (`/complaint/`) | Complaint thread, photos & rating (`/complaint/<id>`) |
| :---: | :---: |
| ![Complaints registry](docs/screenshots/complaints.png) | ![Complaint detail](docs/screenshots/complaint-detail.png) |

| Notice board, admin view (pin / expire / remove) | Exports & ZIP backup (`/dashboard/exports`) |
| :---: | :---: |
| ![Notice board admin](docs/screenshots/notice-board-admin.png) | ![Exports and backup](docs/screenshots/exports.png) |

| Resident directory (`/resident/`) | Staff directory (`/staff/`) |
| :---: | :---: |
| ![Residents](docs/screenshots/residents.png) | ![Staff directory](docs/screenshots/staff-directory.png) |

### Resident / Owner portal

| Resident dashboard | My Bills & Payments (`/billing/my-bills`) |
| :---: | :---: |
| ![Resident dashboard](docs/screenshots/resident-dashboard.png) | ![My bills](docs/screenshots/my-bills.png) |

| Pay All Dues (`/billing/pay-all`) | Checkout (`/billing/checkout/<id>`) |
| :---: | :---: |
| ![Pay all dues](docs/screenshots/pay-all.png) | ![Checkout](docs/screenshots/checkout.png) |

| Bill detail, payment timeline & receipts | Notice board with pinned notices & read state |
| :---: | :---: |
| ![Bill allocation detail](docs/screenshots/allocation-detail.png) | ![Notice board](docs/screenshots/notice-board.png) |

| My Gate Passes (`/visitor/my`) | Gate pass with QR code (`/visitor/gate-pass/<id>`) |
| :---: | :---: |
| ![My gate passes](docs/screenshots/my-gate-passes.png) | ![Visitor gate pass](docs/screenshots/visitor-gate-pass.png) |

### Security desk & Staff

| Security dashboard ("Expected today" + quick check-in) | Visitor ledger (`/visitor/`) |
| :---: | :---: |
| ![Security dashboard](docs/screenshots/security-dashboard.png) | ![Visitor ledger](docs/screenshots/visitor-log.png) |

| Staff "My Jobs" (`/complaint/my-jobs`) |
| :---: |
| ![Staff my jobs](docs/screenshots/my-jobs.png) |

### Mobile experience

| Home | Bills | Notices |
| :---: | :---: | :---: |
| <img src="docs/screenshots/mobile-dashboard.png" width="240" alt="Mobile dashboard"> | <img src="docs/screenshots/mobile-bills.png" width="240" alt="Mobile bills"> | <img src="docs/screenshots/mobile-notices.png" width="240" alt="Mobile notices"> |

---

## 🧩 Features by role

### 🔑 Administrator (Society Office)

| Area | What you can do |
| :--- | :--- |
| **Dashboard** | Society-wide counters (residents, visitors, open complaints, vehicles), a setup checklist, recent activity feeds and quick actions. |
| **Residents** | Add, edit, search and delete resident profiles, create their login accounts and assign them to flats across 10 towers (A–J, 64 flats each, 640 flats total). |
| **Staff** | Manage maintenance and security staff (department, designation, salary, active status) and their login accounts. |
| **Visitors** | Full visitor ledger with search (name, phone, vehicle, flat, gate-pass code), status tabs (All / Expected / Inside Society / Checked Out), manual check-in and check-out. |
| **Vehicles** | Register resident vehicles (2 Wheeler / 4 Wheeler) with owner name, vehicle number and flat link; edit or remove them. |
| **Bills & Payments** | Create single bills, generate **bulk bills** for many flats at once, edit or cancel unpaid bills with a reason, view bill details, apply or waive late fees, export bills as CSV, and download printable bills. |
| **Payment verification** | Review offline payment submissions (UPI, Net Banking, Card, Cheque, Cash) with their reference numbers and proof uploads; verify (auto-generates a numbered receipt) or reject with notes. Refunds and manual audit details are available without deleting payment history. |
| **Society & payment settings** | Store the society name, address, contact details, UPI ID, bank account, IFSC, office location and office hours in the database; these appear on bills, receipts and the checkout page. |
| **Complaints** | See every ticket, assign or reassign staff, view photos, comments, status history and resolution proof, reopen or resolve, and monitor overdue tickets. |
| **Notice board** | Publish notices with optional attachments and expiry dates, pin/unpin important notices, show or hide expired ones and delete notices. Every publish also notifies residents in-app. |
| **Exports & backup** | Download spreadsheet-ready CSV files (residents, visitors & gate passes, complaints, payments & receipts, bill allocations) or a complete ZIP archive including society settings. |

### 👤 Owner / 🏠 Resident (Tenant)

| Area | What you can do |
| :--- | :--- |
| **Dashboard** | Flat details, occupancy status, unpaid bill total and next due date, open complaints, gate passes, active notices and a "Pay All Dues" shortcut. |
| **My Bills & Payments** | See every allocated bill with due date, late fees and outstanding balance; pay in full or partially; view the **Payment Status Timeline** on each bill; download printable bills and payment receipts. |
| **Pay All Dues** | Pay all outstanding allocations in one flow, choosing how to pay each bill (online or offline). |
| **Checkout** | Pay online via Razorpay (UPI, cards, net banking, wallets) or record an offline transfer; payable amounts are always recalculated on the server. |
| **Gate Passes** | Pre-approve an expected visitor (name, phone, purpose, expected time, vehicle) and share the gate pass with its QR code; cancel passes that are no longer needed. |
| **Complaints** | File complaints under Plumbing, Electrical, Security, Cleaning or Other, attach photos, follow the conversation with staff, rate resolved tickets and reopen if the fix didn't last. |
| **Notices & Notifications** | Read pinned and active notices, mark them as read (single or all), open the notification bell to jump straight to bills, complaints or notices. |
| **Account** | Edit profile details and change password; reset a forgotten password via a one-time reset link. |

### 🛡️ Security (Gate Desk)

| Area | What you can do |
| :--- | :--- |
| **Dashboard** | At-a-glance gate desk showing expected visitors for today, visitors currently inside and one-tap **Check In**. |
| **Visitor ledger** | Search all visits, filter by status, log walk-in entries, check visitors in and check them out (timestamps recorded automatically). |
| **Gate passes** | Look up a visitor by gate-pass code or name and view the pass. |
| **Vehicles** | Search and view the registered vehicle list (add, edit and delete are Admin-only). |

### 🔧 Staff (Maintenance)

| Area | What you can do |
| :--- | :--- |
| **My Jobs** | Dedicated job board listing complaints assigned to the logged-in staff member, with open/in-progress tabs and overdue hints. |
| **Job actions** | Start work, post comments for the resident, attach proof photos and mark the job resolved with resolution notes. |

### 👥 Everyone

- **RBAC everywhere** — every route is protected by role decorators and login is required by default.
- **Notifications** — bell menu with unread counter, "mark all read", per-notification open and delete; sidebar badges for complaints, visitors and payments.
- **PWA-ready** — web app manifest, icons, service worker and `/healthz` health check.
- **Demo mode** — when `DEMO_MODE` is enabled (default on serverless), the login page shows one-click demo tiles and forgot-password falls back to an inline reset link when email is not configured.
- **Custom error pages** — friendly 401, 403, 404 and 500 templates.

---

## 🛠️ Tech stack

| Layer | Technology |
| :--- | :--- |
| **Backend** | Python 3.8+, Flask 3.0.3, Flask-Login 0.6.3 |
| **ORM / Database** | Flask-SQLAlchemy 3.1.1, PyMySQL 1.1.1 — MySQL 8.x (local) or TiDB Cloud Starter (production) |
| **Forms & validation** | Flask-WTF 1.2.1, WTForms 3.1.2, email-validator 2.1.1 |
| **Security & crypto** | Werkzeug password hashing, cryptography 42.0.8, CSRF tokens, security headers |
| **Payments** | Razorpay Python SDK 2.0.1 (checkout + webhook, optional) |
| **Uploads** | Local filesystem (`UPLOAD_FOLDER`) or Supabase Storage private bucket (production) |
| **QR codes** | `qrcode` 8.0 (SVG data URIs, no image library needed) |
| **Email & monitoring** | Resend / Brevo HTTP APIs, Sentry SDK 2.19.2 — all optional no-ops when unset |
| **Frontend** | Jinja2 templates, vanilla CSS (14 stylesheets, glassmorphism), vanilla ES6 JavaScript, service worker |
| **Hosting** | Vercel Hobby (`vercel.json`, `run.py`) in the `sin1` region |
| **Tests & CI** | `unittest` + Flask test client, in-memory SQLite (105 tests); GitHub Actions on Python 3.10–3.12 |

---

## 🚀 Quick start (local)

### Prerequisites

- Python **3.8+**
- MySQL **8.x** (or MariaDB) running locally, or a remote MySQL-compatible database

### Steps

```bash
# 1. Clone
git clone https://github.com/naitik7844/SocietyConnect.git
cd SocietyConnect

# 2. Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
copy .env.example .env          # Windows
# cp .env.example .env          # macOS / Linux
#   -> edit .env with your MySQL credentials and a SECRET_KEY

# 5. (Optional) pre-flight check
python scripts/verify_setup.py

# 6. Create the database, schema, roles and 640 flats
python scripts/init_db.py

# 7. (Optional) load demo users, bills, notices, complaints and a gate pass
python scripts/seed_demo_data.py

# 8. Run the app
python run.py
```

Open **<http://localhost:5000>** and sign in at `/auth/login`.

> `init_db.py` **drops and recreates** the target database — only use it on a fresh/local database. For an existing database, use `scripts/apply_schema_updates.py` instead (see [Database setup & migrations](#-database-setup--migrations)).
>
> `python app.py` and `flask run` also work through the root WSGI shim.

---

## 👥 Demo accounts

`scripts/seed_demo_data.py` creates the accounts below (plus sample bills, notices, complaints, notifications and the gate pass `GM-DEMO01` for `resident1`). The `admin` account is created by `scripts/init_db.py` using `INIT_ADMIN_PASSWORD` (or a randomly generated password printed once).

| Role | Username | Password | Flat / Details |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin` | set by `INIT_ADMIN_PASSWORD` | Society office — full access |
| **Owner** | `owner1` | `Owner@123` | Flat A1-101, Tower A (Owner-Occupied) |
| **Owner** | `owner2` | `Owner@123` | Flat A1-102, Tower A |
| **Owner** | `owner3` | `Owner@123` | Flat B1-101, Tower B |
| **Resident (tenant)** | `resident1` | `Resident@123` | Flat A1-201, Tower A — owns gate pass `GM-DEMO01` |
| **Resident (tenant)** | `resident2` | `Resident@123` | Flat A1-202, Tower A |
| **Resident (tenant)** | `resident3` | `Resident@123` | Flat B1-201, Tower B |
| **Security** | `security` | `Security@123` | Ramesh Yadav — Security Supervisor |
| **Staff** | `staff1` | `Staff@123` | Suresh Kumar — Senior Plumber (Plumbing) |
| **Staff** | `staff2` | `Staff@123` | Anil Sharma — Electrician (Electrical) |
| **Staff** | `staff3` | `Staff@123` | Sunita Devi — Housekeeping Staff (Cleaning) |
| **Staff** | `staff4` | `Staff@123` | Mohan Lal — Maintenance Technician (Other / General) |

**What the demo seed adds**

- **6 demo bills** with allocations: `DEMO-MAINT-2026-12` (owner1, ₹2,500), `DEMO-WATER-2026-12` (owner2, ₹640), `DEMO-PROPERTY-2026-Q4` (owner3, ₹3,200), `DEMO-ELEC-2026-12` (resident1, ₹1,250), `DEMO-PARKING-2026-12` (resident2, ₹500), `DEMO-WATER-2026-12-B` (resident3, ₹480).
- **1 pending payment** `LIVE-UPI-TEST-0001` (₹100 UPI) for `owner1` — appears in the admin **Payment Verification** queue.
- **3 notices**: a pinned water-supply maintenance notice with an expiry date, an AGM notice and a lift helpline update.
- **3 complaints**: an in-progress plumbing ticket with comments, a resolved electrical ticket rated 5★ and a pending cleaning ticket.
- **1 expected gate pass** `GM-DEMO01` for Ramesh (Plumber) visiting `resident1` at 18:00 today.

> **Live demo tiles:** with `DEMO_MODE` on, the login page shows one-click tiles for Owner, Resident and Security. Set `DEMO_ADMIN_PASSWORD` to also show an Admin tile. Set `DEMO_MODE=false` to hide the helper on a real deployment.

---

## ⚙️ Environment variables

Copy `.env.example` to `.env` and adjust as needed. Everything except `SECRET_KEY` and the database settings has a safe default.

### Core

| Variable | Default | Description |
| :--- | :--- | :--- |
| `FLASK_APP` | `run.py` | Flask entrypoint for the CLI |
| `FLASK_ENV` | `development` | `development` enables debug mode |
| `FLASK_DEBUG` | `0` | Set to `1` to run `run.py` with the reloader |
| `SECRET_KEY` | — | **Required outside development.** Long random string; the app refuses to start without it in production. |
| `HOST` / `PORT` | `127.0.0.1` / `5000` | Local server bind address |
| `COMPLAINT_OVERDUE_HOURS` | `24` | Hours after which an open complaint is flagged overdue |
| `ASSET_VERSION` | `20261225a` | Cache-busting token appended to static asset URLs |

### Database

| Variable | Default | Description |
| :--- | :--- | :--- |
| `DATABASE_URL` | — | Optional full URI (e.g. `mysql+pymysql://user:pass@host:4000/db?ssl-mode=REQUIRED`). Overrides `DB_*` when set. |
| `DB_HOST` | `localhost` | Database host |
| `DB_PORT` | `3306` | Database port |
| `DB_NAME` | `society_management` | Database name |
| `DB_USER` | `root` | Database user |
| `DB_PASSWORD` | — | Database password |
| `DB_SSL` | — | `true` to force TLS (auto-enabled for non-local hosts) |
| `DB_SSL_MODE` | — | `REQUIRED`, `VERIFY_CA`, `VERIFY_IDENTITY`, `PREFERRED` or `DISABLED` |
| `DB_SSL_CA` | — | Path to a CA certificate, or the raw PEM contents |

### Uploads & storage

| Variable | Default | Description |
| :--- | :--- | :--- |
| `UPLOAD_FOLDER` | `app/static/uploads` (`/tmp/...` on serverless) | Local upload directory when Supabase is not configured |
| `SUPABASE_URL` | — | Supabase project URL — enables durable cloud uploads |
| `SUPABASE_SERVICE_ROLE_KEY` | — | Supabase `service_role` key (server-side only — never expose to the browser) |
| `SUPABASE_STORAGE_BUCKET` | `societyconnect` | Private bucket name |

### Payments (optional)

| Variable | Description |
| :--- | :--- |
| `RAZORPAY_KEY_ID` | Razorpay key ID (test or live) |
| `RAZORPAY_KEY_SECRET` | Razorpay key secret |
| `RAZORPAY_WEBHOOK_SECRET` | Webhook secret for `POST /billing/webhook/razorpay` |

> Without Razorpay keys the site works normally: online methods simply record a **Pending Verification** payment via the manual flow, and the admin verifies it.

### Email, monitoring & demo helpers (optional)

| Variable | Default | Description |
| :--- | :--- | :--- |
| `RESEND_API_KEY` | — | Resend API key for password-reset emails |
| `BREVO_API_KEY` | — | Brevo API key (used when Resend is not set) |
| `EMAIL_FROM` | `SocietyConnect <onboarding@resend.dev>` | Sender address |
| `SENTRY_DSN` | — | Sentry DSN for error reporting (no-op when unset) |
| `DEMO_MODE` | `true` on serverless, `false` locally | Shows demo login tiles and inline reset-link fallback |
| `DEMO_ADMIN_PASSWORD` | — | When set with `DEMO_MODE`, shows an Admin quick-fill tile with this password |
| `INIT_ADMIN_PASSWORD` / `INIT_SECURITY_PASSWORD` / `INIT_RESIDENT_PASSWORD` | randomly generated | Passwords used by `scripts/init_db.py` for the three bootstrap accounts |

> Never commit a real `.env`. On Vercel, set these in **Project → Settings → Environment Variables**.

---

## 🗄️ Database setup & migrations

| Script | Purpose |
| :--- | :--- |
| `database/schema.sql` | Full DDL for all 27 tables (core, billing, complaints, notices, settings, auth). Safe to paste into TiDB / MySQL consoles. |
| `database/seed.sql` | Seeds the 5 roles (Admin, Owner, Resident, Security, Staff). |
| `database/migrations/` | Versioned SQL migrations (`001_initial_schema`, `002_owner_tenant_billing`, `003_razorpay_gateway`). |
| `scripts/init_db.py` | **Fresh setup:** drops & recreates the database, loads the schema and seed, generates 10 towers × 64 flats (640 flats) and creates `admin`, `security`, `resident`. |
| `scripts/apply_schema_updates.py` | **In-place upgrade:** idempotently adds the newer tables (`society_settings`, `password_reset_tokens`, `notice_reads`, `complaint_comments`, `complaint_attachments`) and columns (`billing_notifications.link`, `notices.is_pinned`, visitor gate-pass fields, complaint rating fields, etc.) to an existing database. Safe to re-run. |
| `scripts/seed_demo_data.py` | Idempotent demo data seeding (demo accounts, bills, notices, complaints, gate pass). |
| `scripts/backup_db.py` | Database backup helper writing SQL dumps to `backups/`. |
| `scripts/verify_setup.py` | Pre-flight environment and dependency checker. |

**Upgrading an existing / live database:** run `python scripts/apply_schema_updates.py` (with the target `DATABASE_URL` or `DB_*` variables exported) instead of `db.create_all()`, which the app does not rely on for schema changes.

**Table groups**

- **Core:** `roles`, `users`, `buildings`, `flats`, `residents`, `staff`, `vehicles`, `events`
- **Visitors:** `visitors` (includes pre-approval fields: `is_preapproved`, `gate_pass_code`, `expected_at`, `created_by_user_id`)
- **Complaints:** `complaints`, `complaint_history`, `complaint_comments`, `complaint_attachments`
- **Billing:** `bill_categories`, `bills`, `bill_allocations`, `late_fees`, `bill_payments`, `payment_receipts`, `bill_attachments`, `billing_notifications`
- **Maintenance & notices:** `maintenance`, `payments`, `notices`, `notice_reads`
- **Settings & auth:** `society_settings`, `password_reset_tokens`

---

## 🧪 Running tests

The test suite uses Flask's test client against an in-memory SQLite database and needs no MySQL server or external services.

```powershell
# Windows (PowerShell) — from the repository root
$env:PYTHONPATH = (Get-Location).Path
.\.venv\Scripts\python.exe -W ignore -m unittest discover -s tests -q
```

```bash
# macOS / Linux
PYTHONPATH=. python -W ignore -m unittest discover -s tests -q
```

**105 tests across 9 suites — all passing:**

| Suite | Tests | Covers |
| :--- | :---: | :--- |
| `test_complaint_workflow.py` | 26 | Complaint lifecycle, assignment rules, reopening, overdue tracking, access control |
| `test_owner_tenant_billing.py` | 15 | Categories, owner/tenant/both splits, payment verification, receipts, late fees, IDOR guards |
| `test_razorpay_checkout.py` | 16 | Checkout, order creation, signature verification, webhook idempotency, refunds |
| `test_ux_roadmap.py` | 16 | Gate passes, notifications, notice pin/expiry/read tracking, society settings, bulk bills, exports/backup, profile & password reset, staff jobs |
| `test_vercel_storage.py` | 9 | Serverless upload paths, read-only fallback and `/uploads` streaming |
| `test_db_config.py` | 7 | Database URI building, SSL/TLS resolver |
| `test_payment_wall.py` | 6 | Payment method catalogue, verification mode without Razorpay keys, allocation ownership checks |
| `test_security_hardening.py` | 5 | CSRF enforcement, upload extension allowlist, safe redirects, login rate limiting |
| `test_storage.py` | 5 | Local and Supabase storage backends, path traversal protection |

---

## ☁️ Deployment

The live site runs on a free stack:

| Piece | Service | Notes |
| :--- | :--- | :--- |
| **Web app** | [Vercel Hobby](https://vercel.com) | `vercel.json` builds `run.py` (`@vercel/python`) with a catch-all route, region `sin1` |
| **Database** | [TiDB Cloud Starter](https://tidbcloud.com) | MySQL-compatible serverless database with TLS |
| **File storage** | [Supabase Storage](https://supabase.com) | Private bucket for payment proofs, complaint photos and notice attachments |

**Deploy your own**

1. Create a TiDB Cloud Starter cluster and paste `database/schema.sql` in the SQL editor (then create your admin user).
2. Import the GitHub repo into Vercel (framework preset: **Other**, no build command needed).
3. Add environment variables in Vercel: `SECRET_KEY`, `DATABASE_URL` (or `DB_*`), `DB_SSL=true`, and optionally `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_STORAGE_BUCKET`, `RAZORPAY_*`, `RESEND_API_KEY`, `SENTRY_DSN`, `DEMO_MODE`, `DEMO_ADMIN_PASSWORD`.
4. Deploy and confirm `https://<your-app>.vercel.app/healthz` returns `200`.
5. (Optional) Point a Razorpay webhook at `https://<your-app>.vercel.app/billing/webhook/razorpay`.

Step-by-step guides:

- [docs/FREE_DEPLOYMENT.md](docs/FREE_DEPLOYMENT.md) — Vercel + TiDB + Supabase on free tiers, including limits and caveats
- [docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md) — local, Gunicorn/Nginx and Vercel deployment

---

## 📁 Project structure

```text
SocietyConnect/
├── app/
│   ├── __init__.py            # create_app() factory, Jinja filters, context globals, PWA routes
│   ├── models/                # 19 ORM model modules + db instance (users, flats, billing, complaints, ...)
│   ├── routes/                # 12 blueprints: auth, dashboard, resident, staff, visitor, vehicle,
│   │                          #   billing, complaint, notice, notifications, maintenance, home
│   ├── services/              # 11 service modules (business logic, state machines, Razorpay, notifications)
│   ├── utils/                 # RBAC decorators, validators, formatting, QR, exports, storage, email, settings
│   ├── templates/             # 57 Jinja2 templates grouped by domain (auth, billing, complaint, ...)
│   └── static/
│       ├── css/               # 14 modular stylesheets (glassmorphism theme)
│       ├── js/                # app.js, sidebar.js, enhancements.js, sw.js (service worker)
│       └── uploads/           # Local uploads when Supabase is not configured (git-ignored)
├── config/
│   ├── __init__.py            # Exposes Config, TestConfig, get_database_config
│   └── settings.py            # Environment settings, TLS resolver, optional integrations
├── database/
│   ├── schema.sql             # Full 27-table DDL
│   ├── seed.sql               # Role seed
│   ├── migrations/            # Versioned SQL migrations
│   └── documentation/         # Database schema & ERD reference
├── docs/
│   ├── ARCHITECTURE.md        # Technical design, layers and security model
│   ├── API_DOCUMENTATION.md   # Route and endpoint reference
│   ├── DEPLOYMENT_GUIDE.md    # Local, Gunicorn/Nginx and Vercel deployment
│   ├── FREE_DEPLOYMENT.md     # Free-tier hosting guide
│   └── screenshots/           # Screenshots used in this README
├── scripts/
│   ├── init_db.py             # Fresh database setup + 640 flats + bootstrap users
│   ├── apply_schema_updates.py# Idempotent in-place schema upgrade
│   ├── seed_demo_data.py      # Demo accounts and sample data
│   ├── backup_db.py           # SQL backup utility
│   ├── init_remote_db.py      # Remote database initializer
│   └── verify_setup.py        # Environment & dependency check
├── tests/                     # 9 unittest suites (105 tests)
├── backups/                   # SQL backup output (git-ignored)
├── .github/workflows/
│   └── tests.yml              # CI: runs the test suite on Python 3.10, 3.11, 3.12
├── .env.example               # Environment template
├── .gitattributes             # Line-ending & binary-file normalization
├── .gitignore
├── LICENSE                    # MIT License
├── CONTRIBUTING.md            # Local setup, tests and PR checklist
├── SECURITY.md                # Vulnerability reporting policy
├── requirements.txt           # Python dependencies
├── run.py                     # Primary runner (exports app for Vercel)
├── app.py                     # WSGI / Flask CLI compatibility shim
├── vercel.json                # Vercel serverless configuration
└── README.md
```

---

## 🧭 Route map

The app exposes **98 routes**. The table below covers the 11 main blueprints; the original `/maintenance/*` ledger (3 routes) remains available for backward compatibility.

| Blueprint | Prefix | Key routes | Access |
| :--- | :--- | :--- | :--- |
| **Home** | `/` | `/`, `/healthz`, `/manifest.webmanifest`, `/sw.js`, `/favicon.ico` | Public |
| **Auth** | `/auth` | `/login`, `/register`, `/logout`, `/forgot-password`, `/reset-password/<token>`, `/profile`, `/change-password`, `/admin/reset-password/<user_id>` | Public / Authenticated / Admin |
| **Dashboard** | `/dashboard` | `/`, `/exports`, `/export/<kind>`, `/backup` | Authenticated (exports: Admin) |
| **Residents** | `/resident` | `/`, `/add`, `/edit/<id>`, `/delete/<id>` | Admin |
| **Staff** | `/staff` | `/`, `/add`, `/edit/<id>`, `/delete/<id>`, `/toggle-status/<id>` | Admin |
| **Visitors** | `/visitor` | `/`, `/add`, `/check-in/<id>`, `/checkout/<id>`, `/my`, `/my/add`, `/gate-pass/<id>`, `/preapprove/<id>/cancel` | Admin/Security (ledger), Resident/Owner/Admin (gate passes) |
| **Vehicles** | `/vehicle` | `/`, `/add`, `/edit/<id>`, `/delete/<id>` | Admin/Security (view), Admin (manage) |
| **Billing** | `/billing` | `/my-bills`, `/my-bills/<allocation_id>`, `/pay-all`, `/checkout/<allocation_id>`, `/create`, `/bulk`, `/details/<bill_id>`, `/edit/<bill_id>`, `/cancel/<bill_id>`, `/verifications`, `/payment/verify/<id>`, `/payment/reject/<id>`, `/payment/refund/<id>`, `/receipt/<id>/print`, `/bill/<id>/print`, `/late-fee/apply`, `/late-fee/waive/<id>`, `/settings`, `/export`, `/webhook/razorpay` | Role-based |
| **Complaints** | `/complaint` | `/`, `/add`, `/<id>`, `/assign/<id>`, `/start/<id>`, `/resolve/<id>`, `/reopen/<id>`, `/comment`, `/attachment`, `/rate`, `/my-jobs` | Role-based |
| **Notices** | `/notice` | `/`, `/add`, `/pin/<id>`, `/delete/<id>`, `/read/<id>`, `/read-all` | Authenticated (manage: Admin) |
| **Notifications** | `/notifications` | `/`, `/<id>/open`, `/<id>/delete`, `/read-all`, `/unread-count` | Authenticated |

Full route and endpoint documentation: [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md).

---

## 🔐 Security notes

- **Passwords** are hashed with Werkzeug; sessions are signed with `SECRET_KEY`, which is mandatory in production (the app fails fast if missing).
- **CSRF protection** on every state-changing form (Flask-WTF); the Razorpay webhook is the only CSRF-exempt endpoint and validates the HMAC signature instead.
- **RBAC** via `@role_required(...)` decorators plus ownership checks on bills, complaints, gate passes, attachments and receipts.
- **Payments** are always calculated server-side; Razorpay signatures are verified with HMAC-SHA256 and webhook events are processed idempotently.
- **Uploads** are validated (type/size), stored under random names, served only through an authenticated `/uploads/<path>` route with `X-Content-Type-Options: nosniff`, and kept in a private Supabase bucket in production.
- **Login throttling** locks an account temporarily after repeated failed attempts.
- **Password reset** uses single-use, expiring tokens; the inline reset-link fallback only appears in demo mode when no email provider is configured.
- **Secrets** live only in environment variables — never commit `.env` or real credentials.

---

## 📚 Documentation

| Document | Description |
| :--- | :--- |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Layered architecture, request flow, RBAC and security model |
| [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md) | Complete route and endpoint specification |
| [docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md) | Local, Gunicorn/Nginx and Vercel deployment |
| [docs/FREE_DEPLOYMENT.md](docs/FREE_DEPLOYMENT.md) | Free hosting with Vercel + TiDB Cloud + Supabase Storage |
| [database/documentation/DATABASE_SCHEMA.md](database/documentation/DATABASE_SCHEMA.md) | All 27 tables, columns and relationships |
| [database/migrations/README.md](database/migrations/README.md) | Migration history and how to add a new migration |

---

## 🤝 Contributing & security

- **Contributing** — see [CONTRIBUTING.md](CONTRIBUTING.md) for local setup, the test command and the pull-request checklist. Bug reports and focused PRs are welcome.
- **Security** — please report vulnerabilities privately as described in [SECURITY.md](SECURITY.md); do not open a public issue for security problems.

---

## 📄 License

Released under the [MIT License](LICENSE) © 2026 Naitik Gupta.
