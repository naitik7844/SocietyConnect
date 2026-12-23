"""
SocietyConnect Environment and Configuration Verifier.
Performs pre-flight checks on Python version, installed dependencies,
directory structure, environment variables, and database connectivity.
"""
import os
import sys

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


def verify():
    print("=" * 60)
    print("   SocietyConnect Pre-flight Setup Verification")
    print("=" * 60)

    # 1. Python Version
    py_ver = sys.version_info
    print(f"[x] Python Version: {py_ver.major}.{py_ver.minor}.{py_ver.micro} ", end="")
    if py_ver >= (3, 8):
        print("OK (>= 3.8)")
    else:
        print("FAIL (Requires Python 3.8+)")

    # 2. Key Directories
    required_dirs = [
        'app',
        'app/models',
        'app/routes',
        'app/services',
        'app/utils',
        'app/templates',
        'app/static',
        'config',
        'database',
        'database/migrations',
        'database/documentation',
        'scripts',
        'docs',
        'backups',
        'tests'
    ]
    missing_dirs = [d for d in required_dirs if not os.path.isdir(os.path.join(PROJECT_ROOT, d))]
    if not missing_dirs:
        print(f"[x] Directory Structure: OK ({len(required_dirs)} required directories present)")
    else:
        print(f"[!] Directory Structure: Missing {missing_dirs}")

    # 3. Key Dependencies
    packages = [
        'flask',
        'flask_sqlalchemy',
        'flask_login',
        'pymysql',
        'dotenv',
        'wtforms',
        'werkzeug'
    ]
    print("[x] Package Dependencies: ", end="")
    missing_pkgs = []
    for pkg in packages:
        try:
            __import__(pkg)
        except ImportError:
            missing_pkgs.append(pkg)

    if not missing_pkgs:
        print("OK (All core dependencies installed)")
    else:
        print(f"FAIL (Missing packages: {missing_pkgs})")

    # 4. Environment Variables
    env_path = os.path.join(PROJECT_ROOT, '.env')
    print(f"[x] Environment File (.env): ", end="")
    if os.path.exists(env_path):
        print("OK (Present)")
        from dotenv import dotenv_values
        vals = dotenv_values(env_path)
        expected_keys = ['SECRET_KEY', 'DB_HOST', 'DB_PORT', 'DB_NAME', 'DB_USER']
        missing_keys = [k for k in expected_keys if not vals.get(k)]
        if not missing_keys:
            print(f"    - Configuration Keys: OK ({len(expected_keys)} keys found)")
        else:
            print(f"    - Notice: Keys not set or empty: {missing_keys}")
    else:
        print("WARNING (.env not found; copy from .env.example)")

    # 5. Database Connection Test
    print("[x] Database Connectivity: ", end="")
    try:
        from config import get_database_config
        uri, options = get_database_config()
        # Attempt lightweight pymysql socket connect
        from dotenv import load_dotenv
        load_dotenv(env_path)
        import pymysql
        host = os.environ.get('DB_HOST', 'localhost')
        port = int(os.environ.get('DB_PORT', '3306'))
        user = os.environ.get('DB_USER', 'root')
        password = os.environ.get('DB_PASSWORD', '')
        dbname = os.environ.get('DB_NAME', 'society_management')

        conn = pymysql.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            database=dbname,
            connect_timeout=3
        )
        conn.close()
        print(f"OK (Successfully connected to MySQL database '{dbname}')")
    except Exception as e:
        print(f"OFFLINE / UNREACHABLE ({e})")
        print("    -> Note: Ensure MySQL service is running or run `python scripts/init_db.py`")

    print("=" * 60)
    print("Verification complete.")


if __name__ == '__main__':
    verify()

