# SocietyConnect Software Architecture & Technical Design

## 1. Architectural Overview

SocietyConnect is engineered following the **Model-View-Template (MVT)** / **Model-View-Controller (MVC)** architectural pattern with an explicit **Service Layer** separating HTTP/routing logic from database persistence and core business rules.

The system is organized into modular Flask **Blueprints** and a centralized **Application Factory** (`create_app`), adhering to production Flask best practices.

```
+-------------------------------------------------------------+
|                       HTTP Request                          |
+-------------------------------------------------------------+
                              |
                              v
+-------------------------------------------------------------+
|                   WSGI Entrypoint (run.py)                  |
|                 Flask App Factory (app/__init__)            |
+-------------------------------------------------------------+
                              |
                              v
+-------------------------------------------------------------+
|              Routes Layer (app/routes/*.py)                 |
|  - Request parsing & form validation                        |
|  - Access control via @role_required decorator             |
|  - View dispatching & redirection                           |
+-------------------------------------------------------------+
                              |
                              v
+-------------------------------------------------------------+
|             Services Layer (app/services/*.py)              |
|  - Business rules & workflow state machines                 |
|  - Transactional logic (billing, payments, check-in/out)    |
|  - Cross-model coordination & security checks               |
+-------------------------------------------------------------+
                              |
                              v
+-------------------------------------------------------------+
|              Models Layer (app/models/*.py)                 |
|  - SQLAlchemy ORM Declarative Models                        |
|  - Entity relationships & table schema mappings             |
|  - Password hashing & model-level utility methods           |
+-------------------------------------------------------------+
                              |
                              v
+-------------------------------------------------------------+
|           Database Layer (MySQL 8.x / MariaDB)              |
+-------------------------------------------------------------+
```

---

## 2. Layer Responsibilities

### Presentation Layer (`app/templates/` & `app/static/`)
- **Templates**: Jinja2 templates extending `layouts/base.html` or `layouts/dashboard_base.html`.
- **CSS**: Glassmorphic, modern CSS divided into modular stylesheets (`variables.css`, `forms.css`, `cards.css`, `tables.css`, `buttons.css`, `alerts.css`, `modal.css`, `sidebar.css`, `navbar.css`, `landing.css`, `auth.css`).
- **JavaScript**: Modular vanilla ES6 (`app.js`, `sidebar.js`) without heavy external front-end dependencies.
- **Static Uploads**: Safely isolated in `app/static/uploads/`, falling back to system temp directories in serverless read-only contexts.

### Routes Layer (`app/routes/`)
10 domain-specific Blueprints:
1. `home_bp`: Landing page (`/`)
2. `auth_bp`: Authentication & registration (`/auth`)
3. `dashboard_bp`: Role-specific dashboards (`/dashboard`)
4. `resident_bp`: Resident management (`/resident`)
5. `visitor_bp`: Visitor logging & check-in/check-out (`/visitor`)
6. `complaint_bp`: Complaint lifecycle & triage (`/complaint`)
7. `maintenance_bp`: Maintenance ledger & billing (`/maintenance`)
8. `notice_bp`: Society bulletin board (`/notice`)
9. `vehicle_bp`: Resident vehicle registry (`/vehicle`)
10. `staff_bp`: Staff directory & maintenance assignments (`/staff`)

### Services Layer (`app/services/`)
Encapsulates business operations to keep route handlers lean and testable:
- `AuthService`: User registration, authentication, password verification, profile updates.
- `ResidentService`: Resident assignment, flat mapping, occupancy tracking.
- `VisitorService`: Check-in logging, destination flat validation, departure timestamping.
- `ComplaintService`: Full complaint workflow (creation, priority triage, assignment to staff, progress tracking, resolution audit logs).
- `MaintenanceService`: Individual and bulk bill generation per building/wing.
- `PaymentService`: Simulated payment transaction processing, receipt generation, status reconciliation.
- `StaffService`: Staff profile management, role designation, department filtering.
- `VehicleService`: Vehicle registration, plate uniqueness validation, parking assignment.

### Models Layer (`app/models/`)
13 SQLAlchemy ORM models cleanly mapping database tables:
- `Role`, `User`, `Building`, `Flat`, `Resident`, `Visitor`, `Staff`, `Complaint`, `ComplaintHistory`, `Maintenance`, `Payment`, `Notice`, `Event`, `Vehicle`.

### Utilities & Middleware (`app/utils/`)
- `role_required(*allowed_roles)`: Enforces role-based permissions before executing protected views.
- `validate_phone(phone)`: International dial code and phone number syntax verification.
- `split_phone(raw_phone)`: Separates country prefix from local phone numbers.

---

## 3. Security Architecture

1. **Authentication**: `Flask-Login` session management using secure, signed HTTP cookies.
2. **Password Security**: Passwords hashed using `werkzeug.security.generate_password_hash` (PBKDF2 with SHA-256).
3. **Role-Based Access Control (RBAC)**: Enforced via the `@role_required` decorator across Admin, Security, Resident, and Owner roles.
4. **Database Security**: Remote connections (e.g. Aiven Cloud) automatically enforce TLS/SSL with optional CA certificate verification. Credentials are exclusively loaded via `.env` and never logged or exposed in client responses.
5. **Serverless Filesystem Isolation**: Safely handles read-only serverless filesystems by dynamically rerouting user file uploads to `/tmp` when running on Vercel or AWS Lambda.

