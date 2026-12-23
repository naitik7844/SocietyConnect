"""
SocietyConnect Database Backup Script.
Generates timestamped logical SQL dumps of the society_management schema and data.
Backups are placed in the `backups/` directory (ignored by version control).
"""
import os
import sys
import subprocess
from datetime import datetime
from dotenv import load_dotenv

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
load_dotenv(os.path.join(PROJECT_ROOT, '.env'))

DB_HOST = os.environ.get('DB_HOST', 'localhost')
DB_PORT = os.environ.get('DB_PORT', '3306')
DB_USER = os.environ.get('DB_USER', 'root')
DB_PASSWORD = os.environ.get('DB_PASSWORD', '')
DB_NAME = os.environ.get('DB_NAME', 'society_management')

BACKUP_DIR = os.path.join(PROJECT_ROOT, 'backups')


def create_backup():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_file = os.path.join(BACKUP_DIR, f"{DB_NAME}_backup_{timestamp}.sql")

    print(f"Starting database backup for '{DB_NAME}'...")
    print(f"Target file: {backup_file}")

    # Use mysqldump if available
    dump_cmd = [
        'mysqldump',
        f'--host={DB_HOST}',
        f'--port={DB_PORT}',
        f'--user={DB_USER}',
    ]
    if DB_PASSWORD:
        dump_cmd.append(f'--password={DB_PASSWORD}')
    dump_cmd.extend([
        '--routines',
        '--triggers',
        '--single-transaction',
        DB_NAME
    ])

    try:
        with open(backup_file, 'w', encoding='utf-8') as out_f:
            result = subprocess.run(dump_cmd, stdout=out_f, stderr=subprocess.PIPE, text=True)

        if result.returncode == 0 and os.path.getsize(backup_file) > 0:
            print(f"Backup completed successfully: {backup_file} ({os.path.getsize(backup_file)} bytes)")
            return True
        else:
            print(f"mysqldump warning or error: {result.stderr.strip()}")
            # If mysqldump is not in PATH, use Python fallback exporter
            print("Attempting Python-based table export fallback...")
            return python_fallback_dump(backup_file)
    except FileNotFoundError:
        print("mysqldump utility not found in system PATH. Using Python PyMySQL exporter fallback...")
        return python_fallback_dump(backup_file)


def python_fallback_dump(target_path):
    import pymysql
    try:
        conn = pymysql.connect(
            host=DB_HOST,
            port=int(DB_PORT),
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            charset='utf8mb4'
        )
        with conn.cursor() as cursor, open(target_path, 'w', encoding='utf-8') as f:
            f.write(f"-- SocietyConnect Backup\n-- Date: {datetime.now()}\n-- Database: {DB_NAME}\n\n")
            f.write("SET FOREIGN_KEY_CHECKS=0;\n\n")

            cursor.execute("SHOW TABLES;")
            tables = [row[0] for row in cursor.fetchall()]

            for table in tables:
                cursor.execute(f"SHOW CREATE TABLE `{table}`;")
                create_sql = cursor.fetchone()[1]
                f.write(f"DROP TABLE IF EXISTS `{table}`;\n")
                f.write(f"{create_sql};\n\n")

                cursor.execute(f"SELECT * FROM `{table}`;")
                rows = cursor.fetchall()
                if rows:
                    columns = [desc[0] for desc in cursor.description]
                    col_str = ", ".join([f"`{c}`" for c in columns])
                    for row in rows:
                        val_str = ", ".join([f"'{conn.escape_string(str(v))}'" if v is not None else "NULL" for v in row])
                        f.write(f"INSERT INTO `{table}` ({col_str}) VALUES ({val_str});\n")
                    f.write("\n")

            f.write("SET FOREIGN_KEY_CHECKS=1;\n")
        conn.close()
        print(f"Python fallback backup created successfully: {target_path} ({os.path.getsize(target_path)} bytes)")
        return True
    except Exception as e:
        print(f"Fallback export failed: {e}")
        if os.path.exists(target_path):
            os.remove(target_path)
        return False


if __name__ == '__main__':
    create_backup()

