r"""Idempotently apply additive schema updates to an existing MySQL / TiDB database.

`db.create_all()` only creates missing tables, never new columns on existing
tables. This script adds the UX-roadmap tables/columns safely (skipping anything
already present). Safe to run repeatedly.

Usage (PowerShell):
  $env:DB_HOST = "..."; $env:DB_PORT = "4000"; $env:DB_USER = "..."
  $env:DB_PASSWORD = "..."; $env:DB_NAME = "societyconnect"; $env:DB_SSL = "true"
  .\.venv\Scripts\python.exe scripts\apply_schema_updates.py
"""
import os
import sys

import pymysql
from dotenv import load_dotenv

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
load_dotenv(os.path.join(PROJECT_ROOT, '.env'))

TABLES = {
    'society_settings': """
        CREATE TABLE IF NOT EXISTS society_settings (
            id INT AUTO_INCREMENT PRIMARY KEY,
            `key` VARCHAR(100) NOT NULL UNIQUE,
            `value` TEXT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    'password_reset_tokens': """
        CREATE TABLE IF NOT EXISTS password_reset_tokens (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            token_hash VARCHAR(64) NOT NULL UNIQUE,
            expires_at DATETIME NOT NULL,
            used_at DATETIME NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_prt_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    'notice_reads': """
        CREATE TABLE IF NOT EXISTS notice_reads (
            id INT AUTO_INCREMENT PRIMARY KEY,
            notice_id INT NOT NULL,
            user_id INT NOT NULL,
            read_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY uq_notice_read_user (notice_id, user_id),
            CONSTRAINT fk_nr_notice FOREIGN KEY (notice_id) REFERENCES notices(id) ON DELETE CASCADE,
            CONSTRAINT fk_nr_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    'complaint_comments': """
        CREATE TABLE IF NOT EXISTS complaint_comments (
            id INT AUTO_INCREMENT PRIMARY KEY,
            complaint_id INT NOT NULL,
            user_id INT NULL,
            message TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_cc_complaint FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE CASCADE,
            CONSTRAINT fk_cc_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    'complaint_attachments': """
        CREATE TABLE IF NOT EXISTS complaint_attachments (
            id INT AUTO_INCREMENT PRIMARY KEY,
            complaint_id INT NOT NULL,
            file_path VARCHAR(255) NOT NULL,
            file_name VARCHAR(255) NOT NULL,
            mime_type VARCHAR(100) NULL,
            is_resolution_proof TINYINT(1) NOT NULL DEFAULT 0,
            uploaded_by_user_id INT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_ca_complaint FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE CASCADE,
            CONSTRAINT fk_ca_user FOREIGN KEY (uploaded_by_user_id) REFERENCES users(id) ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
}

COLUMNS = [
    ('billing_notifications', 'link', 'ALTER TABLE billing_notifications ADD COLUMN link VARCHAR(255) NULL'),
    ('notices', 'is_pinned', 'ALTER TABLE notices ADD COLUMN is_pinned TINYINT(1) NOT NULL DEFAULT 0'),
    ('visitors', 'is_preapproved', 'ALTER TABLE visitors ADD COLUMN is_preapproved TINYINT(1) NOT NULL DEFAULT 0'),
    ('visitors', 'gate_pass_code', 'ALTER TABLE visitors ADD COLUMN gate_pass_code VARCHAR(20) NULL'),
    ('visitors', 'expected_at', 'ALTER TABLE visitors ADD COLUMN expected_at DATETIME NULL'),
    ('visitors', 'created_by_user_id', 'ALTER TABLE visitors ADD COLUMN created_by_user_id INT NULL'),
    ('complaints', 'satisfaction_rating', 'ALTER TABLE complaints ADD COLUMN satisfaction_rating INT NULL'),
    ('complaints', 'satisfaction_feedback', 'ALTER TABLE complaints ADD COLUMN satisfaction_feedback TEXT NULL'),
]

INDEXES = [
    ('visitors', 'idx_visitors_gate_pass_code', 'CREATE INDEX idx_visitors_gate_pass_code ON visitors (gate_pass_code)'),
]


def _connect():
    kwargs = dict(
        host=os.environ.get('DB_HOST', 'localhost'),
        port=int(os.environ.get('DB_PORT', '3306')),
        user=os.environ.get('DB_USER', 'root'),
        password=os.environ.get('DB_PASSWORD', ''),
        database=os.environ.get('DB_NAME', 'society_management'),
        charset='utf8mb4',
        autocommit=True,
    )
    if (os.environ.get('DB_SSL') or '').lower() in ('true', '1', 'yes', 'required'):
        kwargs['ssl'] = {'ca': None}
        kwargs['ssl_verify_cert'] = False
        kwargs['ssl_verify_identity'] = False
    return pymysql.connect(**kwargs)


def main():
    conn = _connect()
    cur = conn.cursor()

    def scalar(sql, params):
        cur.execute(sql, params)
        return cur.fetchone()[0]

    for table, ddl in TABLES.items():
        existed = scalar(
            "SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s",
            (table,),
        )
        cur.execute(ddl)
        print(f"table {table}: {'exists' if existed else 'created'}")

    for table, column, ddl in COLUMNS:
        exists = scalar(
            "SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() "
            "AND TABLE_NAME = %s AND COLUMN_NAME = %s",
            (table, column),
        )
        if exists:
            print(f"column {table}.{column}: exists")
        else:
            cur.execute(ddl)
            print(f"column {table}.{column}: added")

    for table, index, ddl in INDEXES:
        exists = scalar(
            "SELECT COUNT(*) FROM information_schema.STATISTICS WHERE TABLE_SCHEMA = DATABASE() "
            "AND TABLE_NAME = %s AND INDEX_NAME = %s",
            (table, index),
        )
        if exists:
            print(f"index {index}: exists")
        else:
            cur.execute(ddl)
            print(f"index {index}: created")

    cur.close()
    conn.close()
    print("Schema updates applied.")


if __name__ == '__main__':
    sys.exit(main())
