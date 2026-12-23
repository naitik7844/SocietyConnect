"""
SocietyConnect Database Initialization and Seeding Script.
Creates the database schema, loads roles, generates residential towers A-J (640 flats),
and provisions default administrative and test user accounts.
"""
import os
import sys
import secrets
import pymysql
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# Load environment variables from the project root .env file
load_dotenv(os.path.join(PROJECT_ROOT, '.env'))

DB_HOST = os.environ.get('DB_HOST', 'localhost')
DB_PORT = int(os.environ.get('DB_PORT', '3306'))
DB_USER = os.environ.get('DB_USER', 'root')
DB_PASSWORD = os.environ.get('DB_PASSWORD', 'root')
DB_NAME = os.environ.get('DB_NAME', 'society_management')


def init_db():
    print(f"Connecting to MySQL server at {DB_HOST}:{DB_PORT} as {DB_USER}...")

    # Connect without database first to create it
    try:
        connection = pymysql.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            autocommit=True
        )
    except Exception as e:
        print(f"Error connecting to MySQL: {e}")
        print("Please check your .env file and ensure MySQL is running.")
        return False

    try:
        with connection.cursor() as cursor:
            # Recreate Database for a fresh start
            print(f"Dropping database '{DB_NAME}' if exists for clean seed...")
            cursor.execute(f"DROP DATABASE IF EXISTS {DB_NAME};")
            print(f"Creating database '{DB_NAME}'...")
            cursor.execute(f"CREATE DATABASE {DB_NAME} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")

            # Select Database
            cursor.execute(f"USE {DB_NAME};")

            # Read and execute schema.sql
            schema_path = os.path.join(PROJECT_ROOT, 'database', 'schema.sql')
            print(f"Reading schema from {schema_path}...")
            with open(schema_path, 'r', encoding='utf-8') as f:
                schema_sql = f.read()

            # Strip comments and execute queries
            schema_lines = [line for line in schema_sql.split('\n') if not line.strip().startswith('--')]
            queries = '\n'.join(schema_lines).split(';')
            for query in queries:
                cleaned_query = query.strip()
                if cleaned_query:
                    cursor.execute(cleaned_query)

            print("Schema initialized successfully.")

            # Read and execute seed.sql (Roles seed only)
            seed_path = os.path.join(PROJECT_ROOT, 'database', 'seed.sql')
            print(f"Reading seed data from {seed_path}...")
            with open(seed_path, 'r', encoding='utf-8') as f:
                seed_sql = f.read()

            seed_lines = [line for line in seed_sql.split('\n') if not line.strip().startswith('--')]
            queries = '\n'.join(seed_lines).split(';')
            for query in queries:
                cleaned_query = query.strip()
                if cleaned_query:
                    cursor.execute(cleaned_query)

            print("Role seeds loaded successfully.")

            # Programmatically seed Buildings (Tower A to J)
            towers = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J']
            print("Generating towers A to J and corresponding wing flats (e.g. A1-101 to J4-404)...")

            for b_id, t in enumerate(towers, start=1):
                cursor.execute(
                    "INSERT INTO buildings (id, name, description, floors_count) VALUES (%s, %s, %s, %s);",
                    (b_id, f"Tower {t}", f"Residential Tower {t}", 4)
                )

                # Seed flats dynamically: Wing 1-4, Floor 1-4, Flat 1-4 per floor
                for wing_num in [1, 2, 3, 4]:
                    wing_label = f"{t}{wing_num}"
                    for floor in [1, 2, 3, 4]:
                        for num in [1, 2, 3, 4]:
                            flat_label = f"{wing_label}-{floor}0{num}"
                            cursor.execute(
                                "INSERT INTO flats (building_id, flat_number, floor_number, flat_type, occupancy_status) VALUES (%s, %s, %s, %s, %s);",
                                (b_id, flat_label, floor, '2BHK', 'Vacant')
                            )
            print("All Towers and Flats generated completely.")

            # Create default Admin and Security users if they don't exist
            cursor.execute("SELECT id FROM users WHERE username = 'admin';")
            admin_row = cursor.fetchone()
            if not admin_row:
                admin_plain = os.environ.get('INIT_ADMIN_PASSWORD') or secrets.token_urlsafe(12)
                admin_pass = generate_password_hash(admin_plain)
                cursor.execute(
                    "INSERT INTO users (username, email, password_hash, phone, role_id, status) VALUES (%s, %s, %s, %s, %s, %s);",
                    ('admin', 'admin@societyconnect.com', admin_pass, '1234567890', 1, 'Active')
                )
                admin_id = cursor.lastrowid
                if os.environ.get('INIT_ADMIN_PASSWORD'):
                    print("Admin user created (username: admin, password from INIT_ADMIN_PASSWORD).")
                else:
                    print(f"Admin user created (username: admin). One-time generated password: {admin_plain} -- change it after first login.")
            else:
                admin_id = admin_row[0]

            cursor.execute("SELECT id FROM staff WHERE user_id = %s;", (admin_id,))
            if not cursor.fetchone():
                cursor.execute(
                    "INSERT INTO staff (user_id, staff_type, designation, salary, joining_date) VALUES (%s, %s, %s, %s, CURDATE());",
                    (admin_id, 'Admin', 'Society Administrator', 50000.00)
                )
                print("Staff record for Admin created.")

            cursor.execute("SELECT id FROM users WHERE username = 'security';")
            sec_row = cursor.fetchone()
            if not sec_row:
                security_plain = os.environ.get('INIT_SECURITY_PASSWORD') or secrets.token_urlsafe(12)
                security_pass = generate_password_hash(security_plain)
                cursor.execute(
                    "INSERT INTO users (username, email, password_hash, phone, role_id, status) VALUES (%s, %s, %s, %s, %s, %s);",
                    ('security', 'security@societyconnect.com', security_pass, '0987654321', 4, 'Active')
                )
                sec_id = cursor.lastrowid
                if os.environ.get('INIT_SECURITY_PASSWORD'):
                    print("Security user created (username: security, password from INIT_SECURITY_PASSWORD).")
                else:
                    print(f"Security user created (username: security). One-time generated password: {security_plain} -- change it after first login.")
            else:
                sec_id = sec_row[0]

            cursor.execute("SELECT id FROM staff WHERE user_id = %s;", (sec_id,))
            if not cursor.fetchone():
                cursor.execute(
                    "INSERT INTO staff (user_id, staff_type, designation, salary, joining_date) VALUES (%s, %s, %s, %s, CURDATE());",
                    (sec_id, 'Security', 'Security Supervisor', 28000.00)
                )
                print("Staff record for Security created.")

            cursor.execute("SELECT id FROM users WHERE username = 'resident';")
            if not cursor.fetchone():
                resident_plain = os.environ.get('INIT_RESIDENT_PASSWORD') or secrets.token_urlsafe(12)
                resident_pass = generate_password_hash(resident_plain)
                cursor.execute(
                    "INSERT INTO users (username, email, password_hash, phone, role_id, status) VALUES (%s, %s, %s, %s, %s, %s);",
                    ('resident', 'resident@societyconnect.com', resident_pass, '5555555555', 3, 'Active')
                )
                # Link resident to Flat A1-101 of Tower A (building_id = 1)
                cursor.execute("SELECT id FROM users WHERE username = 'resident';")
                res_user_id = cursor.fetchone()[0]
                cursor.execute("SELECT id FROM flats WHERE building_id = 1 AND flat_number = 'A1-101';")
                flat_row = cursor.fetchone()
                if flat_row:
                    flat_id = flat_row[0]
                    cursor.execute(
                        "INSERT INTO residents (user_id, flat_id, resident_type, emergency_contact, move_in_date) VALUES (%s, %s, %s, %s, CURDATE());",
                        (res_user_id, flat_id, 'Tenant', '9999999999')
                    )
                    # Update flat occupancy status
                    cursor.execute(
                        "UPDATE flats SET occupancy_status = 'Tenant-Occupied' WHERE id = %s;",
                        (flat_id,)
                    )
                if os.environ.get('INIT_RESIDENT_PASSWORD'):
                    print("Resident user created (username: resident, password from INIT_RESIDENT_PASSWORD) linked to Tower A - Flat A1-101.")
                else:
                    print(f"Resident user created (username: resident). One-time generated password: {resident_plain} -- change it after first login. Linked to Tower A - Flat A1-101.")

    except Exception as e:
        print(f"Error during DB initialization: {e}")
        return False
    finally:
        connection.close()

    print("Database initialization complete.")
    return True


if __name__ == '__main__':
    init_db()

