# SocietyConnect 🏢

[![Python](https://img.shields.io/badge/Python-3.8%2B-blue.svg)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.0.3-orange.svg)](https://flask.palletsprojects.com/)
[![Flask-SQLAlchemy](https://img.shields.io/badge/Flask--SQLAlchemy-3.1.1-red.svg)](https://flask-sqlalchemy.readthedocs.io/)
[![MySQL](https://img.shields.io/badge/MySQL-8.x-blue.svg)](https://www.mysql.com/)

**SocietyConnect** is a responsive housing society management portal built with Flask, Flask-SQLAlchemy (MySQL), HTML5/CSS3 (Glassmorphism theme), and Vanilla JavaScript. It manages day-to-day administrative operations including resident directories, visitor logging, maintenance billing, complaint tracking, and notice broadcasts for residential communities.

---

## 🌟 Features

The application uses **Role-Based Access Control (RBAC)** with four defined roles (seeded via `database/seed.sql`): **Admin**, **Owner**, **Resident**, and **Security**.

### 🔑 Administrator
- **Resident Management** — Add, edit, and delete resident profiles with flat assignments across 10 towers (A–J) and 4 wings per tower.
- **Maintenance Billing** — Generate individual or bulk (per-building) maintenance invoices with configurable amounts and due dates.
- **Owner & Tenant Billing System & Online Checkout** — Dedicated billing module cleanly segregated from society maintenance:
  - 25 customizable categories across Flat-Level, Owner-Specific, and Tenant-Specific scopes.
  - Flexible responsibility assignments: Owner, Tenant, or Both (supporting Equal 50/50, Percentage, or Fixed splits with strict sum-validation).
  - Late fee automation with Fixed or Percentage rates, duplicate application prevention, and administrative waivers with full audit trail.
  - **Real Payment Gateway Integration (Razorpay)**:
    - Dedicated modern checkout page (`/billing/checkout/<allocation_id>`).
    - Cryptographic server-side verification using HMAC-SHA256 signatures (`verify_payment_signature`).
    - Backend-calculated payable amounts (strict prevention of frontend amount tampering).
    - Support for Full balance or Partial balance payments (min ₹1.00).
    - Authoritative server-to-server Webhook listener (`/billing/webhook/razorpay`) with idempotent event processing.
    - Automated digital payment receipt generation with printable view (`/billing/receipt/<id>/print`).
    - Admin payment audit and refund capabilities without deleting transaction history.
  - Verification queue for manual/resident-submitted offline slips with instant digital receipt generation.
  - CSV export, unpaid bill editing, and cancellation with reason logging.
- **Complaint Oversight** — View all complaints, assign them to maintenance staff, and resolve them with notes.
- **Notice Board** — Publish and delete notices with optional expiry dates.
- **Dashboard Analytics** — View counts of total residents, active visitors, pending complaints, and registered vehicles, plus recent activity feeds.

### 🛡️ Security
- **Visitor Check-in** — Log visitor entries with name, phone, purpose, destination flat, and vehicle number.
- **Visitor Check-out** — Mark active visitors as checked out (automatic timestamp recording).
- **Dashboard Statistics** — View active visitor count and today's total check-ins.

### 🏠 Resident / Owner
- **Personal Dashboard** — View flat number, building name, occupancy status, unpaid bill count, and pending complaint count.
- **Owner & Tenant Portal ("My Bills & Payments")** — View personalized bill allocations, outstanding balances, due dates, submit payments (UPI, Net Banking, Cards, Cheque, Cash) with transaction references & proofs, track verification status, and download printable invoices & payment receipts.
- **Maintenance Billing** — View maintenance bills for their flat and pay outstanding invoices via simulated payment.
- **Complaint Filing** — Submit complaints under categories: Plumbing, Electrical, Security, Cleaning, or Other.
- **Notice Board** — Read published notices.

### General
- **User Registration** — Self-registration with pending admin approval (status set to `Pending`).
- **Error Pages** — Custom templates for 401, 403, 404, and 500 HTTP errors.
- **Search** — Resident search by query parameter on the residents list page.

---

## 🛠️ Tech Stack

| Layer | Technology | Version |
| :--- | :--- | :--- |
| **Backend** | Flask | 3.0.3 |
| **ORM** | Flask-SQLAlchemy | 3.1.1 |
| **Database Connector** | PyMySQL | 1.1.1 |
| **Authentication** | Flask-Login | 0.6.3 |
| **Form Validation** | Flask-WTF + WTForms | 1.2.1 / 3.1.2 |
| **Email Validation** | email-validator | 2.1.1 |
| **Encryption** | cryptography | 42.0.8 |
| **Password Hashing** | Werkzeug Security | (bundled with Flask) |
| **Environment Config** | python-dotenv | 1.0.1 |
| **Frontend** | HTML5, CSS3 (vanilla), JavaScript (ES6) | — |
| **Database** | MySQL | 8.x recommended |

---

## 📁 Project Structure

SocietyConnect is organized into a clean, modular architecture. For an exhaustive file-by-file reference, see [PROJECT_STRUCTURE.md](PROJECT_STRUCTURE.md).

```text
SocietyConnect/
├── app/                      # Application Package (Factory, Blueprints, Models, Services)
│   ├── __init__.py           # Flask create_app() application factory
│   ├── models/               # SQLAlchemy ORM models (13 models + db instance)
│   ├── routes/               # Blueprint route controllers (10 modules)
│   ├── services/             # Business logic & service layer (8 modules)
│   ├── utils/                # Decorators (RBAC) & validators
│   ├── templates/            # Jinja2 HTML templates organized by domain
│   └── static/               # CSS, vanilla JS, images, and upload storage
│       ├── css/              # 12 Glassmorphic CSS stylesheets
│       ├── js/               # Client-side JavaScript
│       ├── images/           # Static branding & assets
│       └── uploads/          # User-uploaded files (git-ignored)
│
├── config/                   # Centralized Configuration Package
│   ├── __init__.py           # Exposes Config, TestConfig, get_database_config
│   └── settings.py           # Environment-aware settings & TLS/SSL resolver
│
├── database/                 # Database Schemas & Migrations
│   ├── schema.sql            # Core 13-table DDL schema
│   ├── seed.sql              # Initial role seeding statements
│   ├── init_db.py            # Compatibility runner delegating to scripts/init_db.py
│   ├── migrations/           # Versioned migration files
│   └── documentation/        # Detailed database schema & ERD reference
│
├── scripts/                  # Maintenance & Operational Utilities
│   ├── init_db.py            # Full database initialization & mock data seeding
│   ├── backup_db.py          # Automated database backup utility
│   └── verify_setup.py       # Pre-flight environment & dependency verifier
│
├── docs/                     # Comprehensive Architecture & API Documentation
│   ├── ARCHITECTURE.md       # Technical design, layers, and security model
│   ├── DEPLOYMENT_GUIDE.md   # Local, Gunicorn/Nginx, and Vercel deployment
│   ├── API_DOCUMENTATION.md  # Complete route and endpoint specification
│   └── screenshots/          # Application UI screenshots
│
├── backups/                  # Dedicated directory for database SQL backups
├── tests/                    # Automated test suites (41 tests, 100% passing)
│   ├── test_complaint_workflow.py
│   ├── test_db_config.py
│   └── test_vercel_storage.py
│
├── .env.example              # Environment variable template
├── .gitignore                # Comprehensive Git exclusion rules
├── requirements.txt          # Python project dependencies
├── run.py                    # Primary application runner (python run.py)
├── app.py                    # WSGI entrypoint shim for Vercel & Flask CLI
├── vercel.json               # Vercel serverless deployment configuration
├── PROJECT_STRUCTURE.md      # Master project directory and file reference
└── README.md                 # Project overview and quickstart guide
```

---

## 📸 Screenshots

All screenshots below were captured from the running application on `http://localhost:5000` 

### Landing Page
![Landing Page](docs/screenshots/landing-page.png)
*Public home page at `/` — presents SocietyConnect branding and feature overview.*

### Login
![Login](docs/screenshots/login.png)
*Login form at `/auth/login` — accepts username and password.*

### Admin Dashboard
![Dashboard](docs/screenshots/dashboard.png)
*Admin dashboard at `/dashboard/` — shows total residents, active visitors, pending complaints, and registered vehicles with recent activity feeds.*

### Residents List
![Residents](docs/screenshots/residents.png)
*Resident directory at `/resident/` (Admin only) — lists all registered residents with flat numbers, contact details, and status.*

### Add Resident
![Add Resident](docs/screenshots/add-resident.png)
*Add resident form at `/resident/add` (Admin only) — creates a new user account and maps them to a building/flat.*

### Maintenance & Billing
![Billing](docs/screenshots/billing.png)
*Billing ledger at `/maintenance/` — displays maintenance invoices with amounts, due dates, and payment status.*

### Notice Board
![Notice Board](docs/screenshots/notice-board.png)
*Notice board at `/notice/` — shows published announcements with creation dates and expiry dates.*

### Visitor Log
![Visitor Log](docs/screenshots/visitor-log.png)
*Visitor log at `/visitor/` (Admin/Security) — lists currently checked-in visitors with check-in times and flat destinations.*

### Complaints
![Complaints](docs/screenshots/complaints.png)
*Complaints registry at `/complaint/` — tracks complaint title, category, status (Pending/In Progress/Resolved), and assigned staff.*

---

## 🚀 Installation

### Prerequisites
- **Python 3.8+** installed
- **MySQL Server** running (locally or remotely)

### Steps

1. **Clone the repository:**
   ```bash
   git clone https://github.com/naitik7844/SocietyConnect.git
   cd SocietyConnect
   ```

2. **Create and activate a virtual environment:**
   ```bash
   python -m venv .venv

   # Windows
   .venv\Scripts\activate

   # macOS / Linux
   source .venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

---

## ⚙️ Environment Variables

Copy `.env.example` to `.env` and fill in your values:

```bash
cp .env.example .env
```

The following variables are defined in `.env.example`:

| Variable | Example Value | Description |
| :--- | :--- | :--- |
| `FLASK_APP` | `app.py` | Flask entrypoint file |
| `FLASK_ENV` | `development` | Set to `development` to enable debug mode |
| `SECRET_KEY` | `your_secret_key_here` | Flask session encryption key |
| `DB_HOST` | `localhost` | MySQL server hostname |
| `DB_PORT` | `3306` | MySQL server port |
| `DB_NAME` | `society_management` | Database name |
| `DB_USER` | `your_database_user` | MySQL username |
| `DB_PASSWORD` | `your_database_password` | MySQL password |

> **Note:** `config.py` constructs the SQLAlchemy URI as `mysql+pymysql://<user>:<password>@<host>:<port>/<dbname>`. The upload folder is set to `static/uploads/` with a 16 MB file size limit.

---

## 🗄️ Database Setup

Run the initialization script to create the database, tables, and seed data:

```bash
python database/init_db.py
```

**What this script does (verified from `database/init_db.py`):**

1. Connects to MySQL and **drops** the `society_management` database if it exists (clean start).
2. Creates the `society_management` database with `utf8mb4` character set.
3. Executes `database/schema.sql` — creates 13 tables: `roles`, `users`, `buildings`, `flats`, `residents`, `visitors`, `staff`, `complaints`, `maintenance`, `payments`, `notices`, `events`, `vehicles`.
4. Executes `database/seed.sql` — inserts 4 roles: Admin (1), Owner (2), Resident (3), Security (4).
5. Generates 10 tower buildings (Tower A through Tower J), each with 4 wings × 4 floors × 4 flats = 64 flats per tower, totaling **640 flats**.
6. Creates 3 bootstrap users with **no hard-coded passwords**:

| Username | Password | Role (role_id) | Notes |
| :--- | :--- | :--- | :--- |
| `admin` | from `INIT_ADMIN_PASSWORD`, or randomly generated and printed once | Admin (1) | Full system access |
| `security` | from `INIT_SECURITY_PASSWORD`, or randomly generated and printed once | Security (4) | Security gate desk |
| `resident` | from `INIT_RESIDENT_PASSWORD`, or randomly generated and printed once | Resident (3) | Linked to flat A1-101 in Tower A |

> Set `INIT_ADMIN_PASSWORD`, `INIT_SECURITY_PASSWORD`, and `INIT_RESIDENT_PASSWORD` in your environment before seeding to choose these passwords; otherwise a one-time random password is printed by the script. Change all seeded passwords after first login.

---

> **Free hosting:** see [`docs/FREE_DEPLOYMENT.md`](docs/FREE_DEPLOYMENT.md) for deploying on Vercel Hobby + TiDB Cloud Starter + Supabase Storage.

## 🏃 Running the Project

Run pre-flight verification:
```bash
python scripts/verify_setup.py
```

Initialize database & seed data:
```bash
python scripts/init_db.py
```

Start the application server:
```bash
python run.py
```

> **Note:** `python app.py` and `flask run` remain fully supported through root WSGI compatibility wrappers.

The server starts on **`http://localhost:5000`** (binds to `0.0.0.0:5000`).

---

## 🌐 API Endpoints

All routes verified from the source files in `routes/`.

### Authentication (`routes/auth.py` — prefix: `/auth`)

| Method | Route | Description | Access |
| :--- | :--- | :--- | :--- |
| GET | `/auth/login` | Render login form | Public |
| POST | `/auth/login` | Authenticate user | Public |
| GET | `/auth/register` | Render registration form | Public |
| POST | `/auth/register` | Register new resident (status: Pending) | Public |
| GET | `/auth/logout` | Log out current user | Authenticated |

### Home (`routes/home.py` — no prefix)

| Method | Route | Description | Access |
| :--- | :--- | :--- | :--- |
| GET | `/` | Render landing page | Public |

### Dashboard (`routes/dashboard.py` — prefix: `/dashboard`)

| Method | Route | Description | Access |
| :--- | :--- | :--- | :--- |
| GET | `/dashboard/` | Role-based dashboard (renders `admin_dashboard.html`, `security_dashboard.html`, or `resident_dashboard.html`) | Authenticated |

### Residents (`routes/resident.py` — prefix: `/resident`)

| Method | Route | Description | Access |
| :--- | :--- | :--- | :--- |
| GET | `/resident/` | List all residents (supports `?q=` search) | Admin |
| GET | `/resident/add` | Render add-resident form | Admin |
| POST | `/resident/add` | Create new resident + user account | Admin |
| GET | `/resident/edit/<resident_id>` | Render edit-resident form | Admin |
| POST | `/resident/edit/<resident_id>` | Update resident details | Admin |
| POST | `/resident/delete/<resident_id>` | Delete resident | Admin |

### Visitors (`routes/visitor.py` — prefix: `/visitor`)

| Method | Route | Description | Access |
| :--- | :--- | :--- | :--- |
| GET | `/visitor/` | List all visitors | Admin, Security |
| GET | `/visitor/add` | Render visitor check-in form | Admin, Security |
| POST | `/visitor/add` | Log a new visitor entry | Admin, Security |
| POST | `/visitor/checkout/<visitor_id>` | Check out a visitor | Admin, Security |

### Complaints (`routes/complaint.py` — prefix: `/complaint`)

| Method | Route | Description | Access |
| :--- | :--- | :--- | :--- |
| GET | `/complaint/` | List complaints (Admin sees all; Resident sees own) | Authenticated |
| GET | `/complaint/add` | Render complaint form | Resident, Owner |
| POST | `/complaint/add` | File a new complaint | Resident, Owner |
| POST | `/complaint/assign/<complaint_id>` | Assign staff to complaint | Admin |
| POST | `/complaint/resolve/<complaint_id>` | Mark complaint as resolved | Admin or assigned Staff |

### Maintenance (`routes/maintenance.py` — prefix: `/maintenance`)

| Method | Route | Description | Access |
| :--- | :--- | :--- | :--- |
| GET | `/maintenance/` | List bills (Admin sees all; Resident sees own flat) | Authenticated |
| GET | `/maintenance/add_bill` | Render add-bill form | Admin |
| POST | `/maintenance/add_bill` | Create individual or bulk bill | Admin |
| POST | `/maintenance/pay/<bill_id>` | Pay a maintenance bill (simulated) | Authenticated (verified against flat ownership) |

### Notices (`routes/notice.py` — prefix: `/notice`)

| Method | Route | Description | Access |
| :--- | :--- | :--- | :--- |
| GET | `/notice/` | List all notices | Authenticated |
| GET | `/notice/add` | Render add-notice form | Admin |
| POST | `/notice/add` | Publish a new notice | Admin |
| POST | `/notice/delete/<notice_id>` | Delete a notice | Admin |

---

## 💡 Usage

1. **Start MySQL** and ensure the server is accessible with the credentials in your `.env` file.
2. **Run `python database/init_db.py`** to create the schema and seed test data.
3. **Run `python app.py`** to start the Flask server.
4. **Open `http://localhost:5000`** in your browser.
5. **Log in** with one of the seeded accounts (`admin`, `security`, or `resident`) using the password from `INIT_*_PASSWORD` or the one-time random password printed by `scripts/init_db.py` to access role-specific dashboards and features.

---

## 🔮 Future Improvements

> These are suggestions — none are currently implemented.

- **SMS/Email Notifications** — Alert residents on visitor arrivals and billing updates via Twilio or SendGrid.
- **File Attachments for Notices** — The `notices` table has an `attachment_path` column in the schema, but the current route (`routes/notice.py`) does not handle file uploads. This could be implemented.
- **Vehicle Management UI** — The `vehicles` table and model exist but there are no dedicated routes or templates for vehicle CRUD.
- **Events Module** — The `events` table and model exist but there are no routes or templates for event management.
- **Facility Booking** — A reservation system for common areas such as clubhouses or sports courts.

---

## 📄 License

No `LICENSE` file is present in this repository. Please add one if you intend to open-source this project.
