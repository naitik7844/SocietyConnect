# SocietyConnect — Master Project Directory & Architecture Reference

> **Document Version**: 2.0  
> **Target Audience**: Developers, Maintainers, DevOps Engineers, and System Architects.  
> **Last Updated**: November 2026

---

## A. Project Overview

- **Project Name**: SocietyConnect
- **Application Type**: Multi-role Housing Society Management & Resident Portal
- **Architecture**: Model-View-Template (MVT) with dedicated Service Layer and Application Factory Pattern
- **Primary Technology Stack**:
  - **Backend**: Python 3.8+ / Flask 3.0.3
  - **ORM**: Flask-SQLAlchemy 3.1.1 (SQLAlchemy 2.x declarative mapping)
  - **Database Driver**: PyMySQL 1.1.1 (with native TLS/SSL support for Aiven & AWS RDS)
  - **Authentication**: Flask-Login 0.6.3 (session-based) + Werkzeug Security (PBKDF2 SHA-256)
  - **Forms & Validation**: Flask-WTF 1.2.1 / WTForms 3.1.2 / email-validator 2.1.1
  - **Frontend**: Semantic HTML5, Jinja2 Templates, Vanilla ES6 JavaScript, Glassmorphic CSS3
  - **Database**: MySQL 8.x / MariaDB
  - **Deployment Targets**: Local (WSGI / Werkzeug), Production (Gunicorn / Nginx / Docker), Serverless (Vercel)
- **Main Application Entry Points**:
  - `run.py`: Primary development & production runner (`python run.py`)
  - `app.py`: Root WSGI shim for Vercel, Gunicorn, and Flask CLI
  - `app/__init__.py`: Application factory function `create_app()`

---

## B. Complete Directory Tree

```text
SocietyConnect/
│
├── app/                                    # Core Application Package
│   ├── __init__.py                         # Application factory create_app() & blueprint registration
│   │
│   ├── models/                             # SQLAlchemy ORM Domain Models
│   │   ├── __init__.py                     # Exports all 13 domain models + db instance
│   │   ├── db.py                           # Central SQLAlchemy db instance
│   │   ├── role.py                         # Role model (RBAC: Admin, Owner, Resident, Security)
│   │   ├── user.py                         # User model (auth, password hashing, UserMixin)
│   │   ├── building.py                     # Building / Tower model (Towers A through J)
│   │   ├── flat.py                         # Flat unit model (wings, floor numbers, occupancy status)
│   │   ├── resident.py                     # Resident profile model (user-to-flat association)
│   │   ├── visitor.py                      # Visitor check-in/out log model
│   │   ├── staff.py                        # Staff profile model (departments, designations, salaries)
│   │   ├── complaint.py                    # Complaint ticket model (priority, status, staff assignment)
│   │   ├── complaint_history.py            # Audit log model for complaint status changes & actions
│   │   ├── maintenance.py                  # Maintenance bill model (amounts, due dates, billing status)
│   │   ├── payment.py                      # Payment transaction model (simulated gateway records)
│   │   ├── notice.py                       # Notice board announcement model
│   │   ├── event.py                        # Society community event model
│   │   ├── vehicle.py                      # Resident vehicle registry model
│   │   └── billing.py                      # Owner & Tenant billing, allocations, late fees, payments & receipts
│   │
│   ├── routes/                             # Flask Blueprints (HTTP Controllers)
│   │   ├── __init__.py                     # Blueprint exports & package initialization
│   │   ├── home.py                         # Public landing page route (GET /)
│   │   ├── auth.py                         # Authentication routes (login, register, logout)
│   │   ├── dashboard.py                    # Role-tailored dashboard views (Admin, Resident, Security)
│   │   ├── resident.py                     # Resident directory CRUD routes (Admin)
│   │   ├── visitor.py                      # Visitor check-in, check-out, and log views
│   │   ├── complaint.py                    # Complaint filing, tracking, assignment, resolution routes
│   │   ├── maintenance.py                  # Billing ledger, bill generation, and payment routes
│   │   ├── billing.py                      # Owner & Tenant bills, payments, verification, receipts & exports
│   │   ├── notice.py                       # Notice creation, viewing, and deletion routes
│   │   ├── staff.py                        # Staff directory, assignment, and profile routes
│   │   └── vehicle.py                      # Vehicle registration and slot management routes
│   │
│   ├── services/                           # Business Logic & Service Layer
│   │   ├── __init__.py                     # Exports core business service classes
│   │   ├── auth_service.py                 # Registration, authentication, user state transitions
│   │   ├── resident_service.py             # Resident CRUD, flat occupancy mapping, search queries
│   │   ├── visitor_service.py              # Visitor logging, active count tracking, checkout timestamps
│   │   ├── complaint_service.py            # Ticket state machine, priority rules, staff dispatching
│   │   ├── maintenance_service.py          # Bill generation (individual & bulk per tower), overdue logic
│   │   ├── billing_service.py              # Owner/tenant bill lifecycle, splits, late fees, payment verification
│   │   ├── razorpay_service.py             # Official Razorpay orders, HMAC-SHA256 signature & webhook verification
│   │   ├── payment_service.py              # Payment processing, ledger reconciliation, transaction IDs
│   │   ├── staff_service.py                # Staff department mappings, designations, salary records
│   │   └── vehicle_service.py              # Vehicle verification, parking slot allocation
│   │
│   ├── utils/                              # Shared Utilities & Middleware
│   │   ├── __init__.py                     # Utility function & decorator exports
│   │   ├── decorators.py                   # @role_required() RBAC access control decorator
│   │   └── validators.py                   # International phone validation & country dial-code splitting
│   │
│   ├── templates/                          # Jinja2 HTML Templates
│   │   ├── layouts/                        # Base layout templates
│   │   │   ├── base.html                   # Global HTML5 boilerplate, meta tags, and script includes
│   │   │   ├── dashboard_base.html         # Authenticated portal layout with sidebar and header
│   │   │   ├── navbar.html                 # Top navigation bar component
│   │   │   ├── sidebar.html                # Collapsible side navigation component
│   │   │   └── flash_messages.html         # Flash alert banners component
│   │   ├── errors/                         # HTTP Exception Templates
│   │   │   ├── 401.html                    # Unauthorized access error view
│   │   │   ├── 403.html                    # Forbidden access error view
│   │   │   ├── 404.html                    # Not found error view
│   │   │   └── 500.html                    # Internal server error view
│   │   ├── landing/                        # Public Landing Page
│   │   │   └── landing.html                # Hero section, feature highlights, and portal links
│   │   ├── auth/                           # Authentication Views
│   │   │   ├── login.html                  # Glassmorphic user login interface
│   │   │   └── register.html               # Registration form with 195-country searchable code selector
│   │   ├── dashboard/                      # Role-Specific Dashboards
│   │   │   ├── admin_dashboard.html        # Admin metrics, quick actions, recent activity feeds
│   │   │   ├── resident_dashboard.html     # Resident flat details, pending bills, recent complaints
│   │   │   └── security_dashboard.html     # Gate desk metrics, active visitor count, quick check-in
│   │   ├── resident/                       # Resident Views
│   │   │   ├── residents.html              # Filterable resident directory table
│   │   │   ├── add_resident.html           # Modal / page form to register resident & assign flat
│   │   │   └── update_resident.html        # Form to update resident contact details & type
│   │   ├── visitor/                        # Visitor Views
│   │   │   ├── visitors.html               # Active visitor table with checkout buttons
│   │   │   └── add_visitor.html            # Gate check-in form with destination flat selector
│   │   ├── complaint/                      # Complaint Management Views
│   │   │   ├── complaints.html             # Complaint ticket list with status filters
│   │   │   ├── add_complaint.html          # Form to file a complaint with category & priority
│   │   │   └── complaint_detail.html       # Detailed ticket timeline, staff assignment, resolution notes
│   │   ├── maintenance/                    # Maintenance & Billing Views
│   │   │   ├── maintenance.html            # Billing ledger with payment action triggers
│   │   │   └── add_bill.html               # Bill creation form (single flat or bulk tower billing)
│   │   ├── billing/                        # Owner & Tenant Billing System Views
│   │   │   ├── admin_bills.html            # Admin billing management ledger, KPIs & filters
│   │   │   ├── create_bill.html            # Bill creation form with dynamic occupant & split calculations
│   │   │   ├── edit_bill.html              # Form to edit unpaid bill parameters and descriptions
│   │   │   ├── bill_detail.html            # Admin drill-down view with allocation breakdown & actions
│   │   │   ├── my_bills.html               # Resident / Owner portal for viewing dues & payment history
│   │   │   ├── allocation_detail.html      # Resident view of specific bill allocation with payment action
│   │   │   ├── checkout.html               # Dedicated online payment checkout page (Razorpay modal & summary)
│   │   │   ├── payment_success.html        # Post-payment confirmation with official receipt download
│   │   │   ├── printable_bill.html         # Clean, printable/downloadable PDF bill invoice
│   │   │   └── printable_receipt.html      # Clean, printable/downloadable PDF payment receipt
│   │   ├── notice/                         # Notice Board Views
│   │   │   ├── notices.html                # Notice list with publication & expiration cards
│   │   │   └── add_notice.html             # Form to broadcast announcements
│   │   ├── staff/                          # Staff Views
│   │   │   ├── staff_list.html             # Staff directory grouped by department
│   │   │   ├── add_staff.html              # Form to onboard staff members
│   │   │   └── edit_staff.html             # Form to update staff designations & salaries
│   │   └── vehicle/                        # Vehicle Views
│   │       ├── vehicles.html               # Vehicle registry table with parking slot mapping
│   │       ├── add_vehicle.html            # Form to register vehicles
│   │       └── update_vehicle.html         # Form to modify vehicle slot or registration number
│   │
│   └── static/                             # Client-side Static Assets
│       ├── css/                            # Modular Glassmorphic Stylesheets
│       │   ├── variables.css               # Design tokens: palette, glass blur, radii, typography
│       │   ├── global.css                  # CSS resets, root layout container, typography rules
│       │   ├── navbar.css                  # Top navigation styling & glass effects
│       │   ├── sidebar.css                 # Sidebar navigation, accordion menus, active indicators
│       │   ├── cards.css                   # Glassmorphic card containers & stat widgets
│       │   ├── forms.css                   # Form controls, inputs, and searchable country dropdown CSS
│       │   ├── buttons.css                 # Button variants, hover states, ripples, badges
│       │   ├── tables.css                  # Responsive glass tables with hover row highlights
│       │   ├── alerts.css                  # Toast & inline flash message styling
│       │   ├── modal.css                   # Centered glass overlay modals
│       │   ├── landing.css                 # Public landing page animations & hero section
│       │   └── auth.css                    # Login & registration split card layouts
│       ├── js/                             # Client-side Scripts
│       │   ├── app.js                      # Global client behaviors: alert timeouts, form enhancements
│       │   └── sidebar.js                  # Mobile sidebar toggle & menu collapse behaviors
│       ├── images/                         # Static branding, logos, and UI graphics
│       └── uploads/                        # User-uploaded files (.gitkeep tracked, files ignored)
│
├── config/                                 # Centralized Configuration Package
│   ├── __init__.py                         # Exposes Config, TestConfig, get_database_config
│   └── settings.py                         # Environment resolution, TLS/SSL handler, upload path resolver
│
├── database/                               # Database Schemas & Migrations
│   ├── schema.sql                          # Production baseline SQL schema (13 tables)
│   ├── seed.sql                            # Role seed statements (Admin, Owner, Resident, Security)
│   ├── init_db.py                          # Compatibility runner delegating to scripts/init_db.py
│   ├── migrations/                         # Schema versioning
│   │   ├── 001_initial_schema.sql          # Versioned baseline schema copy
│   │   ├── 002_owner_tenant_billing.sql    # Billing categories, allocations, late fees, payments & receipts
│   │   ├── 003_razorpay_gateway.sql        # Razorpay orders, signatures, webhook tracking & refunds
│   │   └── README.md                       # Migration guidelines & version history
│   └── documentation/                      # Database Documentation
│       └── DATABASE_SCHEMA.md              # Detailed schema specification, keys, and ERD diagram
│
├── scripts/                                # Maintenance & Operational Utilities
│   ├── init_db.py                          # Database initial setup & 640-flat seeding script
│   ├── backup_db.py                        # Automated database backup utility with mysqldump fallback
│   └── verify_setup.py                     # Pre-flight environment, dependency, and DB verifier
│
├── docs/                                   # Project Documentation
│   ├── ARCHITECTURE.md                     # Deep architectural breakdown & layer responsibilities
│   ├── DEPLOYMENT_GUIDE.md                 # Deployment guides: Local, Gunicorn, Nginx, and Vercel
│   ├── API_DOCUMENTATION.md                # Complete endpoint specifications for all 10 blueprints
│   └── screenshots/                        # Application UI screenshots
│
├── backups/                                # Local storage for database SQL dumps (git-ignored)
│   ├── .gitkeep                            # Keeps directory tracked in version control
│   └── README.md                           # Backup procedures and recovery instructions
│
├── tests/                                  # Automated Test Suite (Unittest / Pytest)
│   ├── test_complaint_workflow.py          # 26 comprehensive tests verifying complaint state machine
│   ├── test_db_config.py                   # 7 tests verifying TLS/SSL, Aiven URIs, and fallback configs
│   ├── test_vercel_storage.py              # 8 tests verifying serverless read-only fallback & routing
│   ├── test_owner_tenant_billing.py        # 15 tests verifying billing categories, allocations & late fees
│   └── test_razorpay_checkout.py           # 16 tests verifying Razorpay checkout, signatures, webhooks & refunds
│
├── .env.example                            # Safe template of environment variables
├── .gitignore                              # Production-grade git exclusion rules
├── requirements.txt                        # Pinned Python package dependencies
├── run.py                                  # Primary local development & execution entrypoint
├── app.py                                  # WSGI application shim for Vercel, Flask CLI, and gunicorn
├── vercel.json                             # Vercel serverless deployment routing & build config
├── README.md                               # Project presentation, overview, and quickstart
└── PROJECT_STRUCTURE.md                    # Master Project Directory Guide (this document)
```

---

## C. File-by-File Documentation

### 1. Root Directory Files

| File Path | Purpose | Contains | Dependencies | Essential / Optional |
| :--- | :--- | :--- | :--- | :--- |
| `run.py` | Primary local development runner | Initializes app context, creates tables if needed, runs server on `0.0.0.0:5000` | `app:create_app`, `config:Config` | **Essential** |
| `app.py` | Root WSGI shim for Vercel & CLI | Exposes `app` instance at project root for zero-config WSGI runners | `app:create_app`, `app:app` | **Essential** |
| `config.py` | Root configuration backward-compatibility shim | Re-exports `Config`, `TestConfig`, `get_database_config` from `config/` | `config.settings` | **Essential** |
| `vercel.json` | Vercel deployment specification | Serverless build definitions (`@vercel/python`) and static asset routing | Vercel Platform | **Essential for Vercel** |
| `requirements.txt` | Python dependency manifest | Pinned library versions: Flask, SQLAlchemy, PyMySQL, Flask-Login, WTForms | `pip` | **Essential** |
| `.env.example` | Environment variable template | Example keys without secrets (`DB_HOST`, `DB_NAME`, `SECRET_KEY`) | `python-dotenv` | **Essential** |
| `.gitignore` | Git exclusion rules | Ignores `.env`, virtualenvs, `__pycache__`, backups, and static uploads | Git | **Essential** |
| `README.md` | Primary project documentation | Features, tech stack, screenshots, setup, and usage commands | Markdown renderers | **Essential** |
| `PROJECT_STRUCTURE.md` | Master project directory guide | Complete directory tree, file-by-file tables, architecture, and maintenance guide | None | **Essential** |

---

### 2. Application Core (`app/`)

| File Path | Purpose | Contains | Dependencies | Essential / Optional |
| :--- | :--- | :--- | :--- | :--- |
| `app/__init__.py` | Application factory function | `create_app()`, extension initialization (`db`, `login_manager`), blueprint registration, error handlers | Flask, Flask-Login, routes, models | **Essential** |

---

### 3. Database Models (`app/models/`)

| File Path | Purpose | Contains | Dependencies | Essential / Optional |
| :--- | :--- | :--- | :--- | :--- |
| `app/models/db.py` | Central database instance | `db = SQLAlchemy()` shared instance | `flask_sqlalchemy` | **Essential** |
| `app/models/__init__.py` | Models module exporter | Imports and exports all 13 model classes and `db` | All model files | **Essential** |
| `app/models/role.py` | RBAC role definitions | `Role` class mapping the `roles` table (Admin, Owner, Resident, Security) | `models.db` | **Essential** |
| `app/models/user.py` | User account & auth credentials | `User` class (UserMixin, `set_password()`, `check_password()`) | `models.db`, `werkzeug.security` | **Essential** |
| `app/models/building.py` | Residential tower model | `Building` class mapping residential towers A through J | `models.db` | **Essential** |
| `app/models/flat.py` | Flat unit model | `Flat` class mapping units with wing labels (e.g. A1-101), floors, occupancy status | `models.db`, `models.building` | **Essential** |
| `app/models/resident.py` | Resident profile association | `Resident` class linking `User` to `Flat` with resident type and dates | `models.db`, `models.user`, `models.flat` | **Essential** |
| `app/models/visitor.py` | Visitor entry/exit records | `Visitor` class tracking check-in time, destination flat, checkout timestamp | `models.db`, `models.flat` | **Essential** |
| `app/models/staff.py` | Society staff members | `Staff` class tracking department, designation, salary, and user linkage | `models.db`, `models.user` | **Essential** |
| `app/models/complaint.py` | Resident complaint tickets | `Complaint` class tracking title, category, priority, status, staff assignment | `models.db`, `models.resident`, `models.staff` | **Essential** |
| `app/models/complaint_history.py` | Complaint audit trail | `ComplaintHistory` class recording actions, timestamps, and notes | `models.db`, `models.complaint`, `models.user` | **Essential** |
| `app/models/maintenance.py` | Maintenance billing invoices | `Maintenance` class tracking invoice amounts, due dates, and paid/unpaid status | `models.db`, `models.flat` | **Essential** |
| `app/models/payment.py` | Financial transactions | `Payment` class tracking payment date, simulated transaction ID, and method | `models.db`, `models.maintenance` | **Essential** |
| `app/models/notice.py` | Broadcast notices | `Notice` class storing title, content, expiration date, and poster ID | `models.db`, `models.user` | **Essential** |
| `app/models/event.py` | Community events | `Event` class for society social and administrative calendar events | `models.db` | **Optional / Future** |
| `app/models/vehicle.py` | Resident vehicle registration | `Vehicle` class linking license numbers and parking slots to flats | `models.db`, `models.flat` | **Essential** |

---

### 4. Route Controllers (`app/routes/`)

| File Path | Purpose | Contains | Dependencies | Essential / Optional |
| :--- | :--- | :--- | :--- | :--- |
| `app/routes/__init__.py` | Blueprint registry | Exports all 10 Blueprint objects | All route modules | **Essential** |
| `app/routes/home.py` | Public landing page controller | `GET /` rendering `landing/landing.html` | Flask Blueprint | **Essential** |
| `app/routes/auth.py` | Authentication controller | `/auth/login`, `/auth/register`, `/auth/logout` endpoints | `AuthService`, `Flask-Login` | **Essential** |
| `app/routes/dashboard.py` | Role-based dashboard controller | `/dashboard/` routing to Admin, Security, or Resident dashboard views | `models`, `decorators` | **Essential** |
| `app/routes/resident.py` | Resident management controller | `/resident/` CRUD routes with query search, add, edit, delete | `ResidentService`, `decorators` | **Essential** |
| `app/routes/visitor.py` | Visitor checkpoint controller | `/visitor/` check-in, check-out, and log views | `VisitorService`, `decorators` | **Essential** |
| `app/routes/complaint.py` | Complaint triage controller | `/complaint/` ticket submission, assignment, and resolution routes | `ComplaintService`, `decorators` | **Essential** |
| `app/routes/maintenance.py` | Billing & payment controller | `/maintenance/` bill issuance (single/bulk) and simulated payments | `MaintenanceService`, `PaymentService` | **Essential** |
| `app/routes/notice.py` | Notice board controller | `/notice/` announcement publishing and deletion | `models.Notice`, `decorators` | **Essential** |
| `app/routes/staff.py` | Staff directory controller | `/staff/` onboarding, designation updates, and department listing | `StaffService`, `decorators` | **Essential** |
| `app/routes/vehicle.py` | Vehicle registry controller | `/vehicle/` vehicle registration and parking slot assignment | `VehicleService`, `decorators` | **Essential** |

---

### 5. Services Layer (`app/services/`)

| File Path | Purpose | Contains | Dependencies | Essential / Optional |
| :--- | :--- | :--- | :--- | :--- |
| `app/services/__init__.py` | Service module exports | Re-exports core service classes | `AuthService` | **Essential** |
| `app/services/auth_service.py` | User authentication & registration | Verification, password updating, pending-user provisioning | `models.User`, `models.Role` | **Essential** |
| `app/services/resident_service.py` | Resident directory logic | User creation, flat assignment, occupancy updates, search | `models.Resident`, `models.Flat` | **Essential** |
| `app/services/visitor_service.py` | Visitor checkpoint logic | Validation of destination flat, check-in logging, checkout timestamping | `models.Visitor` | **Essential** |
| `app/services/complaint_service.py` | Complaint lifecycle state machine | Assignment, escalation, overdue calculations, resolution audit history | `models.Complaint`, `StaffService` | **Essential** |
| `app/services/maintenance_service.py` | Invoice generation rules | Single flat and bulk tower bill creation, overdue status flags | `models.Maintenance`, `models.Flat` | **Essential** |
| `app/services/payment_service.py` | Simulated payment processing | Payment creation, receipt generation, invoice status update | `models.Payment`, `models.Maintenance` | **Essential** |
| `app/services/staff_service.py` | Staff operations | Department mappings (`DEPARTMENT_DESIGNATIONS`), staff onboarding | `models.Staff`, `models.User` | **Essential** |
| `app/services/vehicle_service.py` | Vehicle management | Parking slot allocation and duplicate plate checking | `models.Vehicle`, `models.Flat` | **Essential** |

---

### 6. Utilities (`app/utils/`)

| File Path | Purpose | Contains | Dependencies | Essential / Optional |
| :--- | :--- | :--- | :--- | :--- |
| `app/utils/__init__.py` | Utility package exports | Exposes `role_required`, `validate_phone`, `split_phone` | Utility modules | **Essential** |
| `app/utils/decorators.py` | Access control middleware | `@role_required(*allowed_roles)` function decorator | `Flask-Login`, `functools.wraps` | **Essential** |
| `app/utils/validators.py` | Validation & string utilities | Phone number syntax validation and country code extraction | Standard library `re` | **Essential** |

---

### 7. Configuration Package (`config/`)

| File Path | Purpose | Contains | Dependencies | Essential / Optional |
| :--- | :--- | :--- | :--- | :--- |
| `config/__init__.py` | Package exporter | Exposes `Config`, `TestConfig`, `get_database_config` | `config.settings` | **Essential** |
| `config/settings.py` | Environment & TLS configuration | `Config`, `TestConfig`, and Aiven/PyMySQL TLS configuration resolver | `dotenv`, `tempfile` | **Essential** |

---

### 8. Database Scripts & Documentation (`database/`)

| File Path | Purpose | Contains | Dependencies | Essential / Optional |
| :--- | :--- | :--- | :--- | :--- |
| `database/schema.sql` | Production DDL schema | 13 `CREATE TABLE` statements with indexes and foreign keys | MySQL 8.x | **Essential** |
| `database/seed.sql` | Role seed statements | `INSERT INTO roles` (Admin, Owner, Resident, Security) | `database/schema.sql` | **Essential** |
| `database/init_db.py` | Compatibility runner | Calls `scripts.init_db:init_db()` | `scripts/init_db.py` | **Essential** |
| `database/migrations/001_initial_schema.sql` | Migration baseline copy | Exact copy of initial schema for historical reference | None | **Essential** |
| `database/migrations/README.md` | Migration guide | Instructions for incremental SQL migration versioning | None | **Essential** |
| `database/documentation/DATABASE_SCHEMA.md` | Database reference document | Table definitions, field types, constraints, and relationships | None | **Essential** |

---

### 9. Maintenance Scripts (`scripts/`)

| File Path | Purpose | Contains | Dependencies | Essential / Optional |
| :--- | :--- | :--- | :--- | :--- |
| `scripts/init_db.py` | Full DB initial setup & seeding | Drops/creates DB, runs schema, seeds roles, towers A-J (640 flats), 3 test users | `pymysql`, `werkzeug` | **Essential** |
| `scripts/backup_db.py` | Automated database backup | Creates timestamped SQL backups in `backups/` using `mysqldump` or PyMySQL fallback | `pymysql`, `subprocess` | **Essential** |
| `scripts/verify_setup.py` | Setup & dependency sanity check | Checks Python version, directories, dependencies, `.env`, and DB socket | Standard library | **Essential** |

---

### 10. Automated Tests (`tests/`)

| File Path | Purpose | Contains | Dependencies | Essential / Optional |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_complaint_workflow.py` | Complaint system integration tests | 26 unit & integration tests for ticket creation, triage, and audit trail | `unittest`, `app:create_app` | **Essential** |
| `tests/test_db_config.py` | DB configuration & TLS tests | 7 tests verifying URL parsing, remote SSL flags, and CA temp writing | `unittest`, `config` | **Essential** |
| `tests/test_vercel_storage.py` | Serverless environment tests | 8 tests verifying read-only filesystem handling, fallback uploads, and routing | `unittest`, `app:create_app` | **Essential** |

---

## D. Important File Locations

| Requirement | File Location |
| :--- | :--- |
| **Application Entry Point (Local Dev)** | `run.py` |
| **Application Factory & Setup** | `app/__init__.py` |
| **WSGI Shim (Vercel & Gunicorn)** | `app.py` |
| **Configuration Classes** | `config/settings.py` (and root `config.py`) |
| **Route Definitions (Blueprints)** | `app/routes/*.py` |
| **Database ORM Models** | `app/models/*.py` |
| **Business Logic & Services** | `app/services/*.py` |
| **Authentication & RBAC Logic** | `app/routes/auth.py`, `app/services/auth_service.py`, `app/utils/decorators.py` |
| **HTML Templates** | `app/templates/**/*.html` |
| **CSS Stylesheets** | `app/static/css/*.css` |
| **JavaScript Scripts** | `app/static/js/*.js` |
| **Images & Uploads** | `app/static/images/` and `app/static/uploads/` |
| **Automated Tests** | `tests/test_*.py` |
| **Vercel Serverless Config** | `vercel.json` |
| **Database Initialization Script** | `scripts/init_db.py` (or `database/init_db.py`) |
| **Database Backup Storage** | `backups/` |
| **Environment Variable Template** | `.env.example` |

---

## E. Application Execution Flow

### 1. Application Startup Flow

```
1. python run.py (or python app.py / gunicorn run:app)
   ↓
2. run.py imports create_app(Config) from app/__init__.py
   ↓
3. create_app initializes:
   - Config loaded from config/settings.py (.env parsed)
   - Read-only safe UPLOAD_FOLDER configured (with /tmp fallback on Vercel)
   - db.init_app(app) binds SQLAlchemy to the Flask instance
   - LoginManager configured with user_loader callback
   - 10 domain Blueprints registered (home, auth, dashboard, resident, visitor, complaint, maintenance, notice, vehicle, staff)
   - HTTP error handlers registered (401, 403, 404, 500)
   - Upload file serving route registered (/uploads/<filename>)
   - Legacy /app.py fallback redirect registered
   ↓
4. app.run(host='127.0.0.1', port=5000, debug=False) starts the local HTTP listener (set `HOST`/`PORT`/`FLASK_DEBUG=1` in the environment to override)
```

### 2. Request Handling Flow (Example: Filing a Complaint)

```
Resident Browser (POST /complaint/add)
   ↓
[Routes Layer] app/routes/complaint.py
   - Evaluates @login_required and @role_required('Resident', 'Owner')
   - Validates form fields (title, description, category, priority)
   ↓
[Services Layer] app/services/complaint_service.py
   - Formulates new Complaint domain model
   - Links resident ID and flat ID from current_user
   - Dispatches initial ComplaintHistory audit log entry ('Created')
   - Evaluates automatic department routing (e.g. Electrical -> Electrician)
   ↓
[Models Layer] app/models/complaint.py & app/models/complaint_history.py
   - Adds objects to db.session and commits transaction
   ↓
[Database Layer] MySQL Database (society_management)
   - Inserts row in `complaints` table
   - Inserts row in `complaint_history` table
   ↓
[Routes Layer]
   - Sets flash('Complaint submitted successfully!', 'success')
   - Issues HTTP 302 Redirect to url_for('complaint.index')
```

---

## F. Database Information

- **Database Engine**: MySQL 8.x (InnoDB recommended) / MariaDB
- **Database Name**: `society_management` (configured in `.env` as `DB_NAME`)
- **Connection Configuration**: Managed via `config/settings.py` (`get_database_config()` function). Supports both individual `DB_*` variables and complete `DATABASE_URL` / `SQLALCHEMY_DATABASE_URI` connection strings.
- **TLS/SSL Encryption**: Automatically enabled when host is remote (e.g., Aiven Cloud, AWS RDS), with support for custom CA certificates via `DB_SSL_CA`.
- **Model Files Location**: `app/models/`
- **Schema & Initial DDL**: `database/schema.sql`
- **Migration Storage**: `database/migrations/`
- **Backup Location**: `backups/` (generated via `python scripts/backup_db.py`)

> **Security Note**: Never commit actual database passwords, connection URIs with embedded secrets, or `.env` files into source control. Always reference `.env.example`.

---

## G. Deployment Information

### 1. Running Locally
```bash
# Verify environment & prerequisites
python scripts/verify_setup.py

# Initialize database schema & demo seed data
python scripts/init_db.py

# Run application server
python run.py
```

### 2. Environment Variables (.env)
Copy `.env.example` to `.env`:
```ini
FLASK_APP=run.py
FLASK_ENV=development
SECRET_KEY=dev_secret_key_society_connect_2026

DB_HOST=localhost
DB_PORT=3306
DB_NAME=society_management
DB_USER=root
DB_PASSWORD=your_password
```

### 3. Vercel Serverless Deployment
- Entrypoint is governed by `vercel.json` pointing to `run.py`.
- Static files under `/static/` are served directly by Vercel edge routers from `app/static/`.
- File uploads automatically route to `/tmp` in serverless environments, preventing `Read-only file system` OS errors.

---

## H. Maintenance Guide: Where to Go When...

### 1. Adding a New Feature
1. **Model**: Define the entity in `app/models/<feature>.py` and export it in `app/models/__init__.py`.
2. **Schema**: Add the table DDL to `database/schema.sql` and create a migration file in `database/migrations/`.
3. **Service**: Encapsulate business logic in `app/services/<feature>_service.py`.
4. **Route**: Create a Blueprint in `app/routes/<feature>.py` and register it in `app/__init__.py`.
5. **Template**: Create view templates under `app/templates/<feature>/`.
6. **Navigation**: Add menu links to `app/templates/layouts/sidebar.html`.
7. **Test**: Add automated test cases in `tests/test_<feature>.py`.

### 2. Modifying Existing Routes
- Locate the relevant module in `app/routes/`.
- Check whether new parameters or validation rules require updating the corresponding service in `app/services/`.

### 3. Changing the Frontend Styles
- Design tokens & glassmorphic variables: `app/static/css/variables.css`.
- Forms and input dropdowns: `app/static/css/forms.css`.
- Layout components: `app/static/css/sidebar.css`, `app/static/css/navbar.css`.

### 4. Updating Authentication or Roles
- Role model: `app/models/role.py`.
- Access decorator: `app/utils/decorators.py`.
- Authentication logic: `app/services/auth_service.py`.
- Login & Register views: `app/templates/auth/`.

### 5. Running the Test Suite
```bash
# Run all automated tests via unittest
python -m unittest discover tests
```

---

*SocietyConnect Architectural Reference — Document maintained by Senior Project Architect.*

