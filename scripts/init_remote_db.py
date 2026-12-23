r"""
Initialize a hosted MySQL-compatible database (e.g. TiDB Cloud Starter).

Unlike scripts/init_db.py (which drops and recreates a local database), this
script is safe for hosted databases:

  1. Creates missing tables from database/schema.sql (CREATE TABLE IF NOT EXISTS)
  2. Seeds roles from database/seed.sql (idempotent upsert)
  3. Optionally creates the Admin user from INIT_ADMIN_PASSWORD

Configuration is read from the same environment variables as the app:
DATABASE_URL (preferred) or DB_HOST / DB_PORT / DB_USER / DB_PASSWORD / DB_NAME.
TLS is enabled automatically for remote hosts, exactly like the app.

Usage (PowerShell):
  $env:DATABASE_URL = "mysql+pymysql://user:pass@host:4000/societyconnect?ssl-mode=REQUIRED"
  $env:INIT_ADMIN_PASSWORD = "YourStrongPassword"
  .\.venv\Scripts\python.exe scripts\init_remote_db.py

Optional env: INIT_ADMIN_USERNAME (default: admin), INIT_ADMIN_EMAIL
(default: admin@example.com), INIT_ADMIN_PHONE (default: 9999999999).
"""
import os
import sys

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from werkzeug.security import generate_password_hash

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

load_dotenv(os.path.join(PROJECT_ROOT, '.env'))

from config.settings import get_database_config  # noqa: E402


def split_statements(sql):
    """Split a SQL script into individual statements, ignoring -- comments."""
    lines = []
    for line in sql.splitlines():
        stripped = line.lstrip()
        if stripped.startswith('--'):
            continue
        lines.append(line)
    cleaned = '\n'.join(lines)
    return [stmt.strip() for stmt in cleaned.split(';') if stmt.strip()]


def _read_sql(relative_path):
    path = os.path.join(PROJECT_ROOT, relative_path)
    with open(path, 'r', encoding='utf-8') as handle:
        return handle.read()


def _mask_uri(uri):
    try:
        scheme, rest = uri.split('://', 1)
        creds, host = rest.split('@', 1)
        user = creds.split(':', 1)[0]
        return f"{scheme}://{user}:***@{host}"
    except ValueError:
        return uri


def init_remote_db(admin_password=None):
    db_uri, engine_options = get_database_config()
    print(f"Connecting to {_mask_uri(db_uri)} ...")
    engine = create_engine(db_uri, **engine_options)

    with engine.begin() as conn:
        schema_statements = split_statements(_read_sql('database/schema.sql'))
        for index, statement in enumerate(schema_statements, 1):
            try:
                conn.execute(text(statement))
            except Exception as exc:
                first_line = statement.splitlines()[0][:120]
                print(f"Schema statement {index}/{len(schema_statements)} failed: {first_line}")
                raise exc
        print(f"Applied schema ({len(schema_statements)} statements).")

        seed_statements = split_statements(_read_sql('database/seed.sql'))
        for statement in seed_statements:
            conn.execute(text(statement))
        print(f"Seeded roles ({len(seed_statements)} statements).")

        tables = [
            row[0] for row in conn.execute(
                text("SHOW TABLES")
            ).fetchall()
        ]
        print(f"Tables present ({len(tables)}): {', '.join(tables)}")

        role_row = conn.execute(text("SELECT id FROM roles WHERE name = 'Admin'")).fetchone()
        if role_row is None:
            raise RuntimeError("Admin role was not seeded; check database/seed.sql")

        if admin_password:
            username = os.environ.get('INIT_ADMIN_USERNAME', 'admin').strip() or 'admin'
            email = os.environ.get('INIT_ADMIN_EMAIL', 'admin@example.com').strip() or 'admin@example.com'
            phone = os.environ.get('INIT_ADMIN_PHONE', '9999999999').strip() or '9999999999'
            password_hash = generate_password_hash(admin_password)
            existing = conn.execute(
                text("SELECT id FROM users WHERE username = :username"),
                {'username': username},
            ).fetchone()
            if existing:
                conn.execute(
                    text("UPDATE users SET password_hash = :password_hash, role_id = :role_id, status = 'Active' WHERE id = :id"),
                    {'password_hash': password_hash, 'role_id': role_row[0], 'id': existing[0]},
                )
                print(f"Admin user '{username}' already existed - password updated.")
            else:
                conn.execute(
                    text(
                        "INSERT INTO users (username, email, password_hash, phone, role_id, status) "
                        "VALUES (:username, :email, :password_hash, :phone, :role_id, 'Active')"
                    ),
                    {
                        'username': username,
                        'email': email,
                        'password_hash': password_hash,
                        'phone': phone,
                        'role_id': role_row[0],
                    },
                )
                print(f"Admin user '{username}' created.")
        else:
            print("INIT_ADMIN_PASSWORD not set - skipped creating Admin user.")

    engine.dispose()
    print("Database initialization complete.")


def main():
    admin_password = (os.environ.get('INIT_ADMIN_PASSWORD') or '').strip() or None
    try:
        init_remote_db(admin_password=admin_password)
    except Exception as exc:
        print(f"ERROR: {exc}")
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
