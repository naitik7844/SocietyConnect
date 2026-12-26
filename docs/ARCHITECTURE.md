# SocietyConnect Software Architecture & Technical Design

This document describes how SocietyConnect is structured: the layers, the domain flows, the data model and the security model.

---

## 1. Architectural overview

SocietyConnect follows a **Model–View–Template** pattern with an explicit **service layer** between HTTP handlers and persistence, packaged as a Flask **application factory** (`create_app` in `app/__init__.py`) and modular **blueprints**.

```text
                         HTTP request
                              │
                              ▼
        WSGI entrypoint ──► run.py / app.py  (Vercel, Gunicorn, Flask CLI)
                              │
                              ▼
        App factory ──► create_app()  — config, extensions, blueprints,
                              │           Jinja filters, context processors,
                              │           PWA routes, error pages
                              ▼
        Routes layer ──► app/routes/*.py
                              │  request parsing, form validation,
                              │  @login_required / @role_required, flash + redirect
                              ▼
        Services layer ──► app/services/*.py
                              │  business rules, state machines, transactions,
                              │  ownership checks, gateway calls
                              ▼
        Models layer ──► app/models/*.py  (Flask-SQLAlchemy ORM)
                              │
                              ▼
        Database ──► MySQL 8.x (local) / TiDB Cloud Starter (production)
                     SQLite in-memory (tests)

        Cross-cutting utilities (app/utils/):
        RBAC decorators · validators · formatting · payment methods · QR codes
        CSV/ZIP exports · file storage (local / Supabase) · email · society settings
```

**Entry points**

| File | Purpose |
| :--- | :--- |
| `run.py` | Primary runner — exports `app = create_app(Config)` for Vercel and `python run.py` |
| `app.py` | Compatibility shim for WSGI runners and `flask run` |
| `config.py` | Compatibility shim re-exporting `Config`, `TestConfig`, `get_database_config` |
| `config/settings.py` | Environment configuration, database URI/TLS resolver, optional integrations, `TestConfig` |

---

## 2. Layer responsibilities

### Presentation (`app/templates/`, `app/static/`)

- **57 Jinja2 templates** organised by domain (`auth/`, `billing/`, `complaint/`, `dashboard/`, `errors/`, `landing/`, `layouts/`, `maintenance/`, `notice/`, `notifications/`, `resident/`, `staff/`, `vehicle/`, `visitor/`).
- Two base layouts: `layouts/base.html` (public pages) and `layouts/dashboard_base.html` (authenticated portal with sidebar, top bar, notification bell and mobile bottom navigation).
- **14 vanilla CSS stylesheets** (`variables`, `global`, `navbar`, `sidebar`, `cards`, `forms`, `buttons`, `tables`, `alerts`, `modal`, `landing`, `auth`, `payment-wall`, `enhancements`) — glassmorphism theme, responsive down to mobile widths.
- **Vanilla ES6 JavaScript**: `app.js`, `sidebar.js`, `enhancements.js` (client-side validation, confirm dialogs, progressive UI) and `sw.js` (service worker caching the shell + `offline.html`).
- **PWA assets**: `manifest.webmanifest`, `favicon.svg`, icons in `app/static/icons/`.
- **Jinja filters & globals** registered in `app/__init__.py`: `inr`, `inr_plain`, `date_in`, `wa_share`, `asset_url`, plus context values `nav_badges`, `unread_notifications_count`, `now_date`, `society_settings`, `demo_mode`.

### Routes (`app/routes/`) — 12 blueprints

| Blueprint | Prefix | Responsibility |
| :--- | :--- | :--- |
| `home_bp` | `/` | Public landing page |
| `auth_bp` | `/auth` | Login (rate-limited), registration, logout, profile, password change, forgot/reset password, admin password reset |
| `dashboard_bp` | `/dashboard` | Role-based dashboards, exports, ZIP backup |
| `resident_bp` | `/resident` | Resident directory and account provisioning (Admin) |
| `staff_bp` | `/staff` | Staff directory and accounts (Admin) |
| `visitor_bp` | `/visitor` | Visitor ledger, check-in/out, resident gate passes with QR |
| `vehicle_bp` | `/vehicle` | Vehicle registry (view: Admin/Security; manage: Admin) |
| `billing_bp` | `/billing` | Bills, allocations, bulk generation, checkout, Razorpay, verification queue, receipts, late fees, settings, CSV export |
| `complaint_bp` | `/complaint` | Complaint registry, assignment, staff jobs, comments, attachments, resolution, rating, reopening |
| `notice_bp` | `/notice` | Notice board, pinning, expiry, read tracking, attachments |
| `notifications_bp` | `/notifications` | Notification centre, open-and-redirect, unread count |
| `maintenance_bp` | `/maintenance` | Legacy maintenance ledger kept for backward compatibility |

App-level routes in `app/__init__.py`: `/`, `/healthz`, `/favicon.ico`, `/manifest.webmanifest`, `/sw.js`, `/static/<path>`, `/uploads/<path>`, `/app.py`.

### Services (`app/services/`) — 11 modules

| Module | Responsibilities |
| :--- | :--- |
| `auth_service.py` (`AuthService`) | Registration, authentication, password verification/change, password reset tokens, profile updates |
| `billing_service.py` (`BillingService`) | Default categories (25), bill creation and split validation, bulk generation, edits/cancellation, late fees, CSV data, admin queries |
| `payment_service.py` (`PaymentService`) | Manual payment submission, duplicate guards, verification/rejection, receipts, refunds, allocation status reconciliation, notifications |
| `razorpay_service.py` (`RazorpayService`) | Order creation, checkout signature verification (`HMAC-SHA256`), webhook signature verification and idempotent event processing, refunds |
| `complaint_service.py` (`ComplaintService`) | Complaint state machine, assignment rules, comments, attachments, resolution, rating, reopening, overdue calculation, visibility rules |
| `visitor_service.py` (`VisitorService`) | Visitor logging, check-in/check-out, gate pass creation/cancellation, search and listings |
| `notification_service.py` | Notification fan-out helpers (billing, complaints, notices) and unread counts |
| `resident_service.py` (`ResidentService`) | Resident CRUD, flat mapping, occupancy updates |
| `staff_service.py` (`StaffService`) | Staff CRUD, account linking, active-status toggle |
| `vehicle_service.py` (`VehicleService`) | Vehicle CRUD and uniqueness validation |
| `maintenance_service.py` (`MaintenanceService`) | Legacy maintenance bill creation/payment |

### Models (`app/models/`) — 19 ORM modules, 27 tables

- **Core:** `Role`, `User`, `Building`, `Flat`, `Resident`, `Staff`, `Vehicle`, `Event`
- **Visitors:** `Visitor` (includes pre-approval fields: `is_preapproved`, `gate_pass_code`, `expected_at`, `created_by_user_id`)
- **Complaints:** `Complaint`, `ComplaintHistory`, `ComplaintComment`, `ComplaintAttachment`
- **Billing:** `BillCategory`, `Bill`, `BillAllocation`, `LateFee`, `BillPayment`, `PaymentReceipt`, `BillAttachment`, `BillingNotification`
- **Notices:** `Notice`, `NoticeRead`
- **Legacy maintenance:** `Maintenance`, `Payment`
- **Settings & auth:** `SocietySetting`, `PasswordResetToken`

See [database/documentation/DATABASE_SCHEMA.md](../database/documentation/DATABASE_SCHEMA.md) for columns and relationships.

### Utilities (`app/utils/`)

| Module | Purpose |
| :--- | :--- |
| `decorators.py` | `@role_required(*roles)` RBAC guard |
| `validators.py` | Phone/email/input validation helpers |
| `formatting.py` | Currency, date and phone formatting |
| `payment_methods.py` | Canonical payment-method catalogue shared by checkout, verification and tests |
| `qr.py` | `qr_data_uri()` — SVG QR codes as data URIs (`qrcode` library, no PIL needed) |
| `exports.py` | CSV builders (UTF-8 with BOM) and ZIP backup assembly |
| `storage.py` | Upload abstraction: local `UPLOAD_FOLDER` or Supabase Storage REST API; path traversal protection |
| `email.py` | Optional email delivery via Resend or Brevo (safe no-op when unconfigured) |
| `society_settings.py` | Read/write society profile & payment settings with defaults |

---

## 3. Domain flows

### Billing & payments

1. **Bill creation** (Admin): pick a category (25 defaults across Flat-Level, Owner-Specific and Tenant-Specific scopes), amount, due date and assignment rule — **Owner**, **Tenant** or **Both** (equal 50/50, percentage or fixed split with strict sum validation). Bulk generation creates one bill per selected flat in a single action.
2. **Allocations:** each bill produces one `bill_allocations` row per responsible party. Balances = `allocated_amount + active late fees − paid amount`.
3. **Payment paths:**
   - *Manual/offline* — resident submits method (UPI, Net Banking, Card, Cheque, Cash), reference and optional proof → status `Pending Verification` → Admin verifies (receipt issued) or rejects.
   - *Razorpay checkout* — server creates the order from the server-side balance, verifies the checkout signature, records the payment idempotently, and a webhook listener confirms captured payments.
   - *Pay All Dues* — combines multiple allocations into one submission flow, creating a pending payment per allocation.
4. **Late fees:** fixed or percentage fees applied by an Admin action with duplicate prevention, and waivable with an audit trail.
5. **Audit:** payments are never deleted; refunds and cancellations keep the original rows and reasons. Receipts are numbered in `payment_receipts`.

### Complaints

```text
Pending ──assign──► Assigned ──start──► In Progress ──resolve──► Resolved ──reopen──► Reopened
   │                   │                     │                        │                   │
   └───────────────────┴─────────────────────┴──── Admin can resolve ──┘                   │
                                             reassign / reopen ◄───────────────────────────┘
```

- Assignment validates the staff member's department against the complaint category and that the staff member is active.
- `ComplaintHistory` records every transition; `ComplaintComment` threads the conversation; `ComplaintAttachment` stores photos and resolution proof.
- Complaints older than `COMPLAINT_OVERDUE_HOURS` (default 24) while unresolved are flagged overdue (derived, not stored).
- The filer can rate a resolved complaint (1–5 with feedback) and reopen it with a reason.
- Staff see assigned jobs in **My Jobs** (`/complaint/my-jobs`).

### Visitors & gate passes

1. A resident/owner pre-approves a visitor (`/visitor/my/add`) → a row in `visitors` with `is_preapproved=1`, a short `gate_pass_code`, `expected_at` and `created_by_user_id`.
2. The resident gets a printable gate pass with a QR code (`/visitor/gate-pass/<id>`).
3. Security sees expected visits for today on the dashboard and in the ledger (`?status=Expected`) and checks the visitor in with one tap (`check_in_time`, status `Checked-In`, shown as "Inside Society" in the UI).
4. Check-out records `check_out_time` and sets status `Checked-Out`. Passes can be cancelled by the creator or an Admin (`Cancelled`).

### Notices & notifications

- Notices support pinning, expiry dates and attachments; `notice_reads` tracks per-user read state (`mark as read` / `mark all as read`).
- Publishing a notice fans out `billing_notifications` rows to residents; payment and complaint events create notifications too (each with an optional `link`).
- The navbar bell and sidebar badges are fed by `inject_globals` (unread notifications, open complaints, expected visitors, pending verifications).

### Authentication & account recovery

- Session auth with Flask-Login and signed cookies; login throttled after repeated failures per username/IP key.
- Forgot password creates a hashed, single-use, expiring token in `password_reset_tokens`. If Resend/Brevo is configured the link is emailed; in demo mode without email the reset link is shown inline. Admins can trigger a reset for any user.

---

## 4. Data layer

- `database/schema.sql` — full DDL for all 27 tables (current source of truth for new databases).
- `database/seed.sql` — the five roles (Admin, Owner, Resident, Security, Staff).
- `database/migrations/` — historical migrations `001`–`003`.
- `scripts/init_db.py` — fresh setup: drops/recreates the database, loads schema and seed, generates 10 towers × 64 flats (640 flats) and bootstrap users.
- `scripts/apply_schema_updates.py` — idempotent, in-place upgrade used for existing and live databases (adds the newer tables and columns safely).
- `scripts/seed_demo_data.py` — idempotent demo data (accounts, bills, notices, complaints, gate pass).
- **Tests** run against `sqlite:///:memory:` via `TestConfig`; production uses MySQL/TiDB with TLS auto-enabled for remote hosts.

---

## 5. Integrations (all optional, safe no-ops when unset)

| Integration | Used for | When unset |
| :--- | :--- | :--- |
| **Razorpay** | Online checkout, signature verification, webhooks, refunds | Checkout falls back to manual payment recording (`Pending Verification`) |
| **Supabase Storage** | Durable uploads on serverless (private bucket) | Files stored in `UPLOAD_FOLDER` (temp dir on Vercel) |
| **Resend / Brevo** | Password-reset emails | Demo-mode inline reset link; no email sent |
| **Sentry** | Error monitoring | Disabled |

---

## 6. Security architecture

1. **Authentication** — Flask-Login sessions; `SECRET_KEY` is mandatory outside development (fail-fast at startup).
2. **Passwords** — Werkzeug PBKDF2-SHA256 hashes; reset tokens stored as hashes with expiry and single use.
3. **CSRF** — Flask-WTF tokens on all state-changing forms; only the Razorpay webhook is exempt (verified by HMAC instead).
4. **RBAC + ownership** — `@role_required` on routes plus per-object checks (bill allocations, complaints, gate passes, receipts, attachments) to prevent IDOR.
5. **Payments** — amounts recalculated server-side; Razorpay checkout signatures verified with `HMAC-SHA256`; webhook events processed idempotently using gateway IDs; refunds only by Admin.
6. **Uploads** — extension allowlist and 16 MB limit; random storage names; served only via authenticated `/uploads/<path>` with ownership checks and `X-Content-Type-Options: nosniff`; private Supabase bucket in production.
7. **Serverless filesystem** — uploads redirect to the system temp directory when read-only (Vercel/Lambda) and fall back gracefully on `OSError`.
8. **Database transport** — TLS enabled automatically for non-local hosts; optional CA PEM support; credentials only from environment variables.
9. **Secrets** — `.env*` files and backups are git-ignored; only `.env.example` is tracked.

---

## 7. Deployment topology

```text
Browser (desktop / mobile PWA)
        │ HTTPS
        ▼
Vercel Hobby — region sin1  ──►  run.py (@vercel/python, catch-all route)
        │                              │
        │                              ├──► TiDB Cloud Starter (MySQL protocol, TLS)
        │                              ├──► Supabase Storage (private bucket, uploads)
        │                              └──► Razorpay / Resend / Brevo / Sentry (optional)
```

- `vercel.json` builds `run.py` with `@vercel/python`, sets `regions: ["sin1"]` and routes everything (`/(.*)`) to `run.py`; static files are served by Flask through `/static/...`.
- Local/traditional deployments run `python run.py` or `gunicorn -w 4 -b 127.0.0.1:8000 run:app` behind Nginx (see [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)).

---

## 8. Testing strategy

- **9 `unittest` suites, 105 tests**, run in-process with Flask's test client and an in-memory SQLite database (`TestConfig`).
- Coverage spans complaint workflow rules, owner/tenant billing and IDOR protection, Razorpay checkout and webhook idempotency, payment wall methods, security hardening (CSRF, uploads, redirects, rate limit), storage backends, Vercel/serverless storage behaviour, database config/TLS resolution, and the UX roadmap features (gate passes, notifications, notice reads, exports/backup, password reset, staff jobs).
- CI runs the full suite on Python 3.10, 3.11 and 3.12 for every push and pull request (`.github/workflows/tests.yml`).
