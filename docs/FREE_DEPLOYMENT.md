# Free Deployment Guide — SocietyConnect

Host SocietyConnect online for **$0** using:

| Component | Free service | What you get |
| :--- | :--- | :--- |
| Web app | **Vercel Hobby** | Python serverless functions, 1M invocations / 4 Active CPU hours / 100 GB transfer per month, 300s max request, HTTPS included |
| Database | **TiDB Cloud Starter** (MySQL-compatible) | 5 GiB row storage + 50M request units/month per instance, TLS required, no credit card |
| File uploads | **Supabase Storage** (free tier) | Durable storage for bill attachments, payment proofs, complaint photos and notice attachments, since Vercel's filesystem is ephemeral |

> **Note:** Aiven's free MySQL tier was retired on **December 21, 2026**. The app no longer needs local file persistence on Vercel when Supabase Storage is configured (see step 3).

---

## 1. Create the database (TiDB Cloud Starter)

1. Sign up at <https://tidbcloud.com> and create a **Starter** cluster (MySQL-compatible mode).
2. Open the cluster's **SQL Editor** (or connect with `mysql --ssl-mode=REQUIRED -h <host> -P 4000 -u <user> -p`).
3. Run the schema, in order:
   - Paste and execute `database/schema.sql` (creates all 27 tables: core, billing, complaints, notices, settings, auth).
   - Paste and execute `database/seed.sql` (inserts the 5 roles: Admin, Owner, Resident, Security, Staff).
4. Create your first Admin user. Generate a password hash locally:
   ```bash
   python -c "from werkzeug.security import generate_password_hash; print(generate_password_hash('YourStrongPassword'))"
   ```
   Then in the SQL Editor:
   ```sql
   INSERT INTO users (username, email, password_hash, phone, role_id, status)
   VALUES ('admin', 'you@example.com', '<paste-hash-here>', '9999999999', 1, 'Active');
   ```
   (Do **not** run `scripts/init_db.py` against the hosted DB: it drops/recreates the database and connects without TLS, which is meant for local MySQL only.)
   **Easier / reliable alternative:** run the provided idempotent script locally, which executes `database/schema.sql` (all 27 tables) and the role seed in order over TLS, then creates the Admin user:
   ```powershell
   $env:DATABASE_URL = "mysql+pymysql://<user>:<password>@<host>:4000/societyconnect?ssl-mode=REQUIRED"
   $env:INIT_ADMIN_PASSWORD = "YourStrongPassword"
   .\.venv\Scripts\python.exe scripts\init_remote_db.py
   ```
   Optional: `INIT_ADMIN_USERNAME` (default `admin`), `INIT_ADMIN_EMAIL` (default `admin@example.com`), `INIT_ADMIN_PHONE` (default `9999999999`). Re-running the script is safe: tables use `IF NOT EXISTS`, roles upsert, and an existing admin's password is updated.
5. Copy your connection details. The app accepts a single `DATABASE_URL`:
   ```
   mysql+pymysql://<prefix>.<user>:<password>@<host>:4000/<database>?ssl-mode=REQUIRED
   ```
   The config layer converts `mysql://` to `mysql+pymysql://`, strips `ssl-mode` from the query string, and enables TLS automatically.

---

## 2. Deploy the web app (Vercel Hobby)

1. Sign in at <https://vercel.com> with GitHub, click **Add New → Project**, and import `naitik7844/SocietyConnect`.
2. Framework preset: **Other**. Leave Build Command / Output Directory / Install Command empty — `vercel.json` and `run.py` (which exports the Flask `app`) already handle the Python runtime.
3. Before the first deploy (or in **Settings → Environment Variables** afterwards), add these **Production** variables:

   | Variable | Required | Value |
   | :--- | :--- | :--- |
   | `SECRET_KEY` | ✅ | Long random string, e.g. output of `python -c "import secrets; print(secrets.token_hex(32))"`. The app refuses to start outside development without it. |
   | `DATABASE_URL` | ✅ | TiDB connection URI from step 1 |
   | `DB_SSL` | ✅ | `true` |
   | `FLASK_ENV` | ✅ | `production` |
   | `SUPABASE_URL` | Recommended | `https://<project-ref>.supabase.co` |
   | `SUPABASE_SERVICE_ROLE_KEY` | Recommended | Supabase `service_role` key (server-side only — never expose to the browser) |
   | `SUPABASE_STORAGE_BUCKET` | Optional | Bucket name, defaults to `societyconnect` |
   | `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` | Optional | Razorpay test/live keys; omit to run in manual payment verification mode |
   | `RESEND_API_KEY` / `BREVO_API_KEY`, `EMAIL_FROM` | Optional | Password-reset emails; without them demo mode shows the reset link inline |
   | `SENTRY_DSN` | Optional | Error monitoring |
   | `DEMO_MODE`, `DEMO_ADMIN_PASSWORD` | Optional | `DEMO_MODE` defaults to `true` on serverless; set `DEMO_MODE=false` on a real deployment |
   | `COMPLAINT_OVERDUE_HOURS`, `ASSET_VERSION` | Optional | Defaults: `24` / `20261225a` |

4. Click **Deploy**. After it finishes, open `https://<your-project>.vercel.app/healthz` (expect `200`), then sign in at `/auth/login` with the admin user you created and verify `/dashboard/`, `/resident/` and `/billing/admin` load.
5. (Optional) Razorpay dashboard → Settings → Webhooks → add `https://<your-project>.vercel.app/billing/webhook/razorpay` with your `RAZORPAY_WEBHOOK_SECRET`. The webhook is exempt from CSRF and validates Razorpay's HMAC signature.

Every push to `main` redeploys automatically.

---

## 3. Durable uploads with Supabase Storage

Vercel functions can only write to `/tmp`, which is wiped when an instance recycles. To keep bill attachments, payment proofs, complaint photos and notice attachments, configure Supabase Storage:

1. Create a free project at <https://supabase.com>.
2. Go to **Storage → New bucket**, name it `societyconnect`, and keep it **private** (public bucket not required).
3. Go to **Project Settings → API** and copy:
   - **Project URL** → `SUPABASE_URL`
   - **`service_role` secret** → `SUPABASE_SERVICE_ROLE_KEY` (this bypasses row-level security for server-side uploads; keep it secret and only set it in Vercel environment variables)
4. Add the variables to Vercel and redeploy.

How it works:
- `app/utils/storage.py` uploads files through Supabase's Storage REST API (`POST /storage/v1/object/<bucket>/<path>`) when `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` are set; otherwise it falls back to writing into `UPLOAD_FOLDER` (local development).
- Files are stored under `billing/`, `payment_proofs/`, `complaints/` and `notices/` prefixes in the bucket.
- Downloads go through Flask's `/uploads/<path>` route, which still enforces login and ownership checks before streaming bytes back from Supabase (`X-Content-Type-Options: nosniff`). Nothing in the bucket needs to be public.
- Allowed attachment types remain `pdf, png, jpg, jpeg, gif, webp`.

---

## 4. Free-tier limits and caveats

- **Vercel Hobby is for personal, non-commercial projects.** Commercial use requires Pro.
- **Request body limit on Vercel is ~4.5 MB** per request even though the app's `MAX_CONTENT_LENGTH` is 16 MB — large uploads will fail at the platform edge.
- **Function duration cap: 300 seconds** per request on Hobby.
- **TiDB scales to zero when idle**, so the first request after a quiet period is slightly slower. The free quota includes up to 400 concurrent connections and 50M request units/month; exceeding the quota blocks new connections until the monthly reset.
- **No built-in scheduler on Vercel.** If you want `apply_late_fees()` to run automatically, trigger it with an external cron service (e.g. cron-job.org) or a GitHub Actions scheduled workflow hitting an admin action.
- **First deploy check**: if the app returns a 500 immediately, view Vercel → Deployments → Functions logs. The most common causes are a missing `SECRET_KEY` (startup error) or a bad `DATABASE_URL`/TLS setting.
- **TLS errors from TiDB**: ensure `DB_SSL=true` or `ssl-mode=REQUIRED` in `DATABASE_URL`. If your client requires an explicit CA, paste the cluster CA PEM into `DB_SSL_CA` (the config layer writes it to a temp file automatically).

---

## 5. Alternatives (if you need always-on or more disk)

| Host | Free offer | Trade-offs |
| :--- | :--- | :--- |
| **Render Free Web Service** | 750 instance hours/month, Python web service | Sleeps after 15 minutes of inactivity (~1 min cold start); ephemeral disk — pair with TiDB + Supabase Storage; free Postgres expires after 30 days |
| **Oracle Cloud Always Free VM** | Always-on ARM/x86 VM with persistent disk | Most manual setup (nginx + gunicorn + MySQL/TiDB); requires a card for identity verification |
| **PythonAnywhere Free** | One web app at `username.pythonanywhere.com` | No MySQL for accounts created after Jan 2026, app expires after 1 month, outbound internet restricted to an allowlist (Razorpay calls may fail), 100 CPU-seconds/day |

For a quick demo or portfolio, **Vercel + TiDB Cloud Starter + Supabase Storage** is the least-effort free setup.
