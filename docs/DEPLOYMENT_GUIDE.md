# SocietyConnect Deployment Guide

This guide covers running **SocietyConnect** locally, deploying to Vercel serverless, and deploying to a traditional server with Gunicorn + Nginx.

> For a step-by-step **free hosting** walkthrough (Vercel Hobby + TiDB Cloud Starter + Supabase Storage), see [FREE_DEPLOYMENT.md](FREE_DEPLOYMENT.md).

---

## 1. Local development

### Prerequisites

- Python 3.8 or newer (CI tests 3.10–3.12)
- MySQL 8.x (or MariaDB) running locally
- Git (optional, for cloning)

### Quickstart

```bash
# 1. Clone
git clone https://github.com/naitik7844/SocietyConnect.git
cd SocietyConnect

# 2. Virtual environment
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

# 3. Dependencies
pip install -r requirements.txt

# 4. Environment
cp .env.example .env            # edit DB_* and SECRET_KEY
```

5. **Verify setup:**

   ```bash
   python scripts/verify_setup.py
   ```

6. **Initialize the database** (fresh local database — drops and recreates it):

   ```bash
   python scripts/init_db.py
   ```

7. **(Optional) load demo data:**

   ```bash
   python scripts/seed_demo_data.py
   ```

8. **Run the development server:**

   ```bash
   python run.py
   ```

The app is available at **<http://localhost:5000>**. `python app.py` and `flask run` also work through the root shim.

**Troubleshooting**

- *App refuses to start with "SECRET_KEY"* — set a real `SECRET_KEY` in `.env` or set `FLASK_ENV=development` for local development only.
- *MySQL connection errors* — check `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`; `DATABASE_URL` (if set) overrides the individual variables.
- *Port already in use* — set `PORT=5001` before running.

---

## 2. Vercel serverless deployment

`vercel.json` builds `run.py` with the `@vercel/python` runtime, pins the function region to `sin1` (Singapore, close to TiDB's `ap-southeast-1`) and forwards every request to the Flask app:

```json
{
  "version": 2,
  "regions": ["sin1"],
  "builds": [
    {
      "src": "run.py",
      "use": "@vercel/python"
    }
  ],
  "routes": [
    {
      "src": "/(.*)",
      "dest": "run.py"
    }
  ]
}
```

Static files are served by Flask through `/static/...`, so no separate Vercel static route is needed.

### Environment variables (Vercel → Project → Settings → Environment Variables)

| Variable | Required | Notes |
| :--- | :---: | :--- |
| `SECRET_KEY` | Yes | Long random string; the app refuses to start in production without it |
| `DATABASE_URL` | Yes* | e.g. `mysql+pymysql://user:password@host:4000/societyconnect?ssl-mode=REQUIRED` |
| `DB_SSL` | Recommended | `true` (TLS is auto-enabled for non-local hosts, set this to be explicit) |
| `SUPABASE_URL` | Recommended | `https://<project-ref>.supabase.co` |
| `SUPABASE_SERVICE_ROLE_KEY` | Recommended | Server-side `service_role` key — never expose to the browser |
| `SUPABASE_STORAGE_BUCKET` | Optional | Defaults to `societyconnect` |
| `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` | Optional | Omit to run in manual payment verification mode |
| `RESEND_API_KEY` / `BREVO_API_KEY`, `EMAIL_FROM` | Optional | Password-reset emails |
| `SENTRY_DSN` | Optional | Error monitoring |
| `DEMO_MODE`, `DEMO_ADMIN_PASSWORD` | Optional | `DEMO_MODE` defaults to `true` on serverless; set `DEMO_MODE=false` on a real deployment |
| `COMPLAINT_OVERDUE_HOURS`, `ASSET_VERSION` | Optional | Business rule / cache-busting token |

\* Or set the individual `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` variables instead.

**Schema on a managed database:** paste `database/schema.sql` into the provider's SQL console (or run it via a MySQL client) when creating the database. To upgrade an existing database in place, run:

```bash
python scripts/apply_schema_updates.py
```

with the target `DATABASE_URL` (or `DB_*` variables) exported.

**Razorpay webhook (optional):** add `https://<your-project>.vercel.app/billing/webhook/razorpay` in the Razorpay dashboard with your `RAZORPAY_WEBHOOK_SECRET`. The webhook route is CSRF-exempt and validates Razorpay's HMAC signature.

**First-deploy check:** open `/healthz` (expect `200`), then sign in at `/auth/login`. If the app returns a 500 immediately, check Vercel → Deployments → Functions logs — the most common causes are a missing `SECRET_KEY` or an unreachable database/TLS setting.

---

## 3. Traditional server deployment (Gunicorn + Nginx + systemd)

Gunicorn is not pinned in `requirements.txt`; install it on the server:

```bash
pip install gunicorn
```

### Gunicorn command

```bash
gunicorn -w 4 -b 127.0.0.1:8000 run:app
```

### Sample systemd service (`/etc/systemd/system/societyconnect.service`)

```ini
[Unit]
Description=SocietyConnect Housing Society Management Portal
After=network.target mysql.service

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/SocietyConnect
EnvironmentFile=/var/www/SocietyConnect/.env
ExecStart=/var/www/SocietyConnect/.venv/bin/gunicorn -w 4 -b 127.0.0.1:8000 run:app
Restart=always

[Install]
WantedBy=multi-user.target
```

### Sample Nginx site (`/etc/nginx/sites-available/societyconnect`)

```nginx
server {
    listen 80;
    server_name society.yourdomain.com;

    client_max_body_size 16M;

    location /static/ {
        alias /var/www/SocietyConnect/app/static/;
        expires 30d;
        add_header Cache-Control "public, no-transform";
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

> On a traditional server, uploads are stored in `app/static/uploads/` (or `UPLOAD_FOLDER`). Keep that directory on persistent disk and include it in backups, or configure Supabase Storage as described in [FREE_DEPLOYMENT.md](FREE_DEPLOYMENT.md).

---

## 4. Database maintenance & backups

- Back up the database:

  ```bash
  python scripts/backup_db.py
  ```

  Backups are written to `backups/` and excluded from git (`backups/*.sql`).

- Take an in-app backup as an Admin from **Dashboard → Exports & Backup** (`/dashboard/exports`): CSV exports plus a ZIP archive containing all CSV files and the society settings JSON.
- Apply schema updates to an existing database with `python scripts/apply_schema_updates.py` (idempotent).
- Late fees are applied by an Admin action (`POST /billing/late-fee/apply`); on Vercel, schedule it with an external cron service or a GitHub Actions workflow if you want it automated.
