# SocietyConnect Route & API Reference

Complete reference for all **98 routes** registered by the application (12 blueprints + app-level routes), verified against `app/routes/` and the Flask URL map.

**Access legend**

- **Public** — no login required
- **Authenticated** — any logged-in user; additional ownership rules are noted in the description
- **Admin / Security / Owner / Resident** — enforced with `@role_required(...)`
- **Role-based** — the handler renders or redirects by the current user's role

> All state-changing `POST` routes require a valid Flask-WTF CSRF token, except `POST /billing/webhook/razorpay`, which is verified with Razorpay's HMAC signature instead.

---

## 1. App-level routes (`app/__init__.py`)

| Method | Route | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Public | Landing page (`home_bp`) |
| `GET` | `/healthz` | Public | JSON health check (`{"status": "ok", ...}`) |
| `GET` | `/favicon.ico` | Public | Serves the SVG favicon |
| `GET` | `/manifest.webmanifest` | Public | PWA web app manifest |
| `GET` | `/sw.js` | Public | Service worker (served with `no-cache`) |
| `GET` | `/static/<path:filename>` | Public | Static assets (CSS, JS, icons) |
| `GET` | `/uploads/<path:filename>` | Authenticated | Streams uploaded files from local storage or Supabase (login required, `X-Content-Type-Options: nosniff`) |
| `GET` | `/app.py` | Public | Compatibility redirect to `/` |

---

## 2. Authentication (`app/routes/auth.py` — prefix: `/auth`)

| Method | Route | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET`, `POST` | `/auth/login` | Public | Login form / authenticate (rate-limited after repeated failures). Shows demo quick-fill tiles when `DEMO_MODE` is on. |
| `GET`, `POST` | `/auth/register` | Public | Self-registration form / create a `Pending` resident account |
| `GET` | `/auth/logout` | Authenticated | End the session |
| `GET`, `POST` | `/auth/profile` | Authenticated | View / update profile details (name, email, phone) |
| `GET`, `POST` | `/auth/change-password` | Authenticated | Change own password |
| `GET`, `POST` | `/auth/forgot-password` | Public | Request a reset link (email via Resend/Brevo; inline reset link fallback in demo mode when email is not configured) |
| `GET`, `POST` | `/auth/reset-password/<token>` | Public | Complete a password reset with a single-use, expiring token |
| `POST` | `/auth/admin/reset-password/<int:user_id>` | Admin | Reset another user's password |

---

## 3. Dashboard (`app/routes/dashboard.py` — prefix: `/dashboard`)

| Method | Route | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/dashboard/` | Authenticated (role-based) | Admin, Owner/Resident and Security dashboards; Staff are redirected to `/complaint/my-jobs` |
| `GET` | `/dashboard/exports` | Admin | Exports & backup page (`/dashboard/exports`) |
| `GET` | `/dashboard/export/<kind>` | Admin | CSV export — `kind` is `residents`, `visitors`, `complaints`, `payments` or `allocations` |
| `GET` | `/dashboard/backup` | Admin | ZIP backup archive (all CSV exports + society settings JSON) |

---

## 4. Residents (`app/routes/resident.py` — prefix: `/resident`)

| Method | Route | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/resident/` | Admin | Resident directory (supports `?q=` search) |
| `GET`, `POST` | `/resident/add` | Admin | Add-resident form / create user account + flat assignment |
| `GET`, `POST` | `/resident/edit/<int:resident_id>` | Admin | Edit resident and login details |
| `POST` | `/resident/delete/<int:resident_id>` | Admin | Delete a resident profile |

---

## 5. Staff (`app/routes/staff.py` — prefix: `/staff`)

| Method | Route | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/staff/` | Admin | Staff directory |
| `GET`, `POST` | `/staff/add` | Admin | Add staff member (optionally creates a login account) |
| `GET`, `POST` | `/staff/edit/<int:staff_id>` | Admin | Edit staff details |
| `POST` | `/staff/toggle-status/<int:staff_id>` | Admin | Activate / deactivate a staff member |
| `POST` | `/staff/delete/<int:staff_id>` | Admin | Delete a staff member |

---

## 6. Visitors & gate passes (`app/routes/visitor.py` — prefix: `/visitor`)

| Method | Route | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/visitor/` | Admin, Security | Visitor ledger with search (`?q=`) and status tabs (`?status=Expected`, `Checked-In` = "Inside Society", `Checked-Out`) |
| `GET`, `POST` | `/visitor/add` | Admin, Security | Walk-in visitor form / log entry |
| `POST` | `/visitor/check-in/<int:visitor_id>` | Admin, Security | One-tap check-in for an expected visitor |
| `POST` | `/visitor/checkout/<int:visitor_id>` | Admin, Security | Check out a visitor (records timestamp) |
| `GET` | `/visitor/gate-pass/<int:visitor_id>` | Authenticated | Printable gate pass with QR code (creator, Admin or Security) |
| `GET` | `/visitor/my` | Resident, Owner | "My Gate Passes" list |
| `POST` | `/visitor/my/add` | Resident, Owner | Pre-approve an expected visitor and issue a gate pass code |
| `POST` | `/visitor/preapprove/<int:visitor_id>/cancel` | Resident, Owner, Admin | Cancel a pre-approved pass (403 unless Admin or creator) |

---

## 7. Vehicles (`app/routes/vehicle.py` — prefix: `/vehicle`)

| Method | Route | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/vehicle/` | Admin, Security | Vehicle registry with search |
| `GET`, `POST` | `/vehicle/add` | Admin | Register a vehicle (2 Wheeler / 4 Wheeler) |
| `GET`, `POST` | `/vehicle/edit/<int:vehicle_id>` | Admin | Edit a vehicle |
| `POST` | `/vehicle/delete/<int:vehicle_id>` | Admin | Delete a vehicle |

---

## 8. Billing & payments (`app/routes/billing.py` — prefix: `/billing`)

### Bills and allocations

| Method | Route | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/billing/` | Authenticated | Billing landing (role-aware overview) |
| `GET` | `/billing/admin` | Admin | Admin bill ledger |
| `GET`, `POST` | `/billing/create` | Admin | Create a single bill with allocation splits |
| `GET`, `POST` | `/billing/bulk` | Admin | Generate the same bill for many flats at once |
| `GET`, `POST` | `/billing/edit/<int:bill_id>` | Admin | Edit an unpaid bill |
| `POST` | `/billing/cancel/<int:bill_id>` | Admin | Cancel a bill with a reason |
| `GET` | `/billing/details/<int:bill_id>` | Authenticated | Bill details (owner of the allocation or Admin) |
| `GET` | `/billing/my-bills` | Authenticated | "My Bills & Payments" for the logged-in owner/resident |
| `GET` | `/billing/my-bills/<int:allocation_id>` | Authenticated | Allocation detail with payment status timeline and receipts |
| `GET` | `/billing/pay-all` | Authenticated | "Pay All Dues" combined payment page |
| `POST` | `/billing/pay-all` | Authenticated | Submit payments for multiple allocations at once |
| `GET` | `/billing/export` | Admin | Export the bill ledger as CSV |
| `GET` | `/billing/api/flat-parties/<int:flat_id>` | Admin | JSON: owner/tenant parties for a flat (used by the create-bill form) |

### Payments, verification and receipts

| Method | Route | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/billing/submit-payment/<int:allocation_id>` | Authenticated | Record an offline payment (UPI, Net Banking, Card, Cheque, Cash) with reference and optional proof |
| `POST` | `/billing/pay/<int:allocation_id>` | Authenticated | Submit a payment against an allocation |
| `GET` | `/billing/verifications` | Admin | Payment verification queue |
| `POST` | `/billing/payment/verify/<int:payment_id>` | Admin | Verify a manual payment (issues a numbered receipt) |
| `POST` | `/billing/payment/reject/<int:payment_id>` | Admin | Reject a payment with notes |
| `POST` | `/billing/payment/refund/<int:payment_id>` | Admin | Refund a verified/gateway payment (keeps audit history) |
| `GET` | `/billing/payment-success/<int:payment_id>` | Authenticated | Payment success page |
| `GET` | `/billing/receipt/<int:receipt_id>/print` | Authenticated | Printable receipt view |
| `GET` | `/billing/receipt/<int:receipt_id>/print-view` | Authenticated | Printable receipt (alternate route) |
| `GET` | `/billing/bill/<int:bill_id>/print` | Authenticated | Printable bill view |
| `GET` | `/billing/bill/<int:bill_id>/print-view` | Authenticated | Printable bill (alternate route) |

### Online checkout (Razorpay)

| Method | Route | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/billing/checkout/<int:allocation_id>` | Authenticated | Checkout page (online via Razorpay or manual offline payment) |
| `POST` | `/billing/checkout/<int:allocation_id>/create-order` | Authenticated | Create a Razorpay order for full or partial balance (server-calculated amount) |
| `POST` | `/billing/checkout/verify-payment` | Authenticated | Verify the Razorpay signature (`HMAC-SHA256`) and complete the payment (idempotent) |
| `POST` | `/billing/checkout/cancel-payment` | Authenticated | Cancel a pending gateway attempt |
| `POST` | `/billing/webhook/razorpay` | Public (signature-verified, CSRF-exempt) | Razorpay webhook listener with idempotent event processing |

### Late fees, settings

| Method | Route | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/billing/late-fee/apply` | Admin | Apply late fees to overdue bills (duplicate-safe) |
| `POST` | `/billing/late-fee/waive/<int:late_fee_id>` | Admin | Waive a late fee with a reason |
| `GET`, `POST` | `/billing/settings` | Admin | Society profile & payment settings (name, address, UPI ID, bank details, office hours) |

---

## 9. Complaints (`app/routes/complaint.py` — prefix: `/complaint`)

| Method | Route | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/complaint/` | Authenticated | Complaints registry — Admin sees all, residents see their own, staff see assigned jobs; supports status filters |
| `GET` | `/complaint/my-jobs` | Authenticated | Staff "My Jobs" board (assigned complaints) |
| `GET`, `POST` | `/complaint/add` | Resident, Owner | File a complaint (category, description, optional photos) |
| `GET` | `/complaint/<int:complaint_id>` | Authenticated | Complaint detail (conversation, history, proof, rating) |
| `GET` | `/complaint/view/<int:complaint_id>` | Authenticated | Complaint detail (alternate route) |
| `POST` | `/complaint/assign/<int:complaint_id>` | Admin | Assign or reassign staff (department-checked) |
| `POST` | `/complaint/start/<int:complaint_id>` | Authenticated | Assigned staff marks work as In Progress |
| `POST` | `/complaint/resolve/<int:complaint_id>` | Authenticated | Assigned staff (or Admin) resolves with notes |
| `POST` | `/complaint/reopen/<int:complaint_id>` | Authenticated | Creator (or Admin) reopens a resolved complaint with a reason |
| `POST` | `/complaint/<int:complaint_id>/comment` | Authenticated | Add a comment for anyone who can view the ticket |
| `POST` | `/complaint/<int:complaint_id>/attachment` | Authenticated | Attach a photo; assigned staff/Admin may flag it as resolution proof |
| `POST` | `/complaint/<int:complaint_id>/rate` | Authenticated (creator only) | Rate the resolution (1–5) with optional feedback |

---

## 10. Notice board (`app/routes/notice.py` — prefix: `/notice`)

| Method | Route | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/notice/` | Authenticated | Notice board (pinned first, read state, `?show=expired` for Admin) |
| `GET`, `POST` | `/notice/read/<int:notice_id>` | Authenticated | Mark a notice as read |
| `POST` | `/notice/read-all` | Authenticated | Mark all notices as read |
| `GET`, `POST` | `/notice/add` | Admin | Publish a notice (title, content, expiry, attachment, pin) and notify users |
| `POST` | `/notice/pin/<int:notice_id>` | Admin | Pin / unpin a notice |
| `POST` | `/notice/delete/<int:notice_id>` | Admin | Delete a notice |

---

## 11. Notifications (`app/routes/notifications.py` — prefix: `/notifications`)

| Method | Route | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/notifications/` | Authenticated | Notification centre |
| `GET` | `/notifications/<int:notification_id>/open` | Authenticated | Mark as read and redirect to its link (bill, complaint, notice…) |
| `POST` | `/notifications/read-all` | Authenticated | Mark all notifications as read |
| `POST` | `/notifications/<int:notification_id>/delete` | Authenticated | Delete a notification |
| `GET` | `/notifications/unread-count` | Authenticated | JSON unread count (used by the navbar bell) |

---

## 12. Maintenance ledger — legacy (`app/routes/maintenance.py` — prefix: `/maintenance`)

Kept for backward compatibility with the original maintenance module and its tests. New billing features live under `/billing`.

| Method | Route | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/maintenance/` | Authenticated | Legacy maintenance bill ledger |
| `GET`, `POST` | `/maintenance/add_bill` | Admin | Legacy individual/bulk bill creator |
| `POST` | `/maintenance/pay/<int:bill_id>` | Admin | Legacy simulated payment |

---

## Response conventions

- HTML routes redirect after successful `POST` (POST/Redirect/GET) and flash a status message.
- JSON routes: `GET /healthz`, `GET /notifications/unread-count`, `GET /billing/api/flat-parties/<flat_id>`.
- File downloads: `GET /dashboard/export/<kind>` (CSV, UTF-8 with BOM), `GET /dashboard/backup` (ZIP), `GET /billing/export` (CSV).
- Errors render custom `401`, `403`, `404` and `500` templates.
