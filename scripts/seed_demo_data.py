r"""
Seed demo towers/flats, residents (owners + tenants), security and staff on a
hosted (or local) database. Safe to re-run: everything is upserted.

Configuration uses the same environment variables as the app:
DATABASE_URL (preferred) or DB_HOST / DB_PORT / DB_USER / DB_PASSWORD / DB_NAME.

Usage (PowerShell):
  $env:DB_HOST = "..."; $env:DB_PORT = "4000"; $env:DB_USER = "..."
  $env:DB_PASSWORD = "..."; $env:DB_NAME = "societyconnect"; $env:DB_SSL = "true"
  .\.venv\Scripts\python.exe scripts\seed_demo_data.py
"""
import os
import sys
from datetime import date

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from werkzeug.security import generate_password_hash

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

load_dotenv(os.path.join(PROJECT_ROOT, '.env'))

from config.settings import get_database_config  # noqa: E402

TOWERS = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J']

# Demo login accounts. Passwords are plain here so they can be printed after seeding.
DEMO_USERS = [
    {
        'username': 'security', 'email': 'security@societyconnect.com',
        'phone': '+919800000001', 'password': 'Security@123', 'role': 'Security',
        'staff': {
            'full_name': 'Ramesh Yadav', 'phone': '+919800000001',
            'department': 'Security', 'staff_type': 'Security',
            'designation': 'Security Supervisor', 'salary': 28000,
        },
    },
    {
        'username': 'owner1', 'email': 'owner1@societyconnect.com',
        'phone': '+919800000101', 'password': 'Owner@123', 'role': 'Owner',
        'resident': {'resident_type': 'Owner', 'building': 'Tower A', 'flat_number': 'A1-101',
                     'emergency_contact': '+919900000101'},
    },
    {
        'username': 'owner2', 'email': 'owner2@societyconnect.com',
        'phone': '+919800000102', 'password': 'Owner@123', 'role': 'Owner',
        'resident': {'resident_type': 'Owner', 'building': 'Tower A', 'flat_number': 'A1-102',
                     'emergency_contact': '+919900000102'},
    },
    {
        'username': 'owner3', 'email': 'owner3@societyconnect.com',
        'phone': '+919800000103', 'password': 'Owner@123', 'role': 'Owner',
        'resident': {'resident_type': 'Owner', 'building': 'Tower B', 'flat_number': 'B1-101',
                     'emergency_contact': '+919900000103'},
    },
    {
        'username': 'resident1', 'email': 'resident1@societyconnect.com',
        'phone': '+919800000201', 'password': 'Resident@123', 'role': 'Resident',
        'resident': {'resident_type': 'Tenant', 'building': 'Tower A', 'flat_number': 'A1-201',
                     'emergency_contact': '+919900000201'},
    },
    {
        'username': 'resident2', 'email': 'resident2@societyconnect.com',
        'phone': '+919800000202', 'password': 'Resident@123', 'role': 'Resident',
        'resident': {'resident_type': 'Tenant', 'building': 'Tower A', 'flat_number': 'A1-202',
                     'emergency_contact': '+919900000202'},
    },
    {
        'username': 'resident3', 'email': 'resident3@societyconnect.com',
        'phone': '+919800000203', 'password': 'Resident@123', 'role': 'Resident',
        'resident': {'resident_type': 'Tenant', 'building': 'Tower B', 'flat_number': 'B1-201',
                     'emergency_contact': '+919900000203'},
    },
    {
        'username': 'staff1', 'email': 'staff1@societyconnect.com',
        'phone': '+919800000011', 'password': 'Staff@123', 'role': 'Staff',
        'staff': {
            'full_name': 'Suresh Kumar', 'phone': '+919800000011',
            'department': 'Plumbing', 'staff_type': 'Maintenance',
            'designation': 'Senior Plumber', 'salary': 24000,
        },
    },
    {
        'username': 'staff2', 'email': 'staff2@societyconnect.com',
        'phone': '+919800000012', 'password': 'Staff@123', 'role': 'Staff',
        'staff': {
            'full_name': 'Anil Sharma', 'phone': '+919800000012',
            'department': 'Electrical', 'staff_type': 'Maintenance',
            'designation': 'Electrician', 'salary': 26000,
        },
    },
    {
        'username': 'staff3', 'email': 'staff3@societyconnect.com',
        'phone': '+919800000013', 'password': 'Staff@123', 'role': 'Staff',
        'staff': {
            'full_name': 'Sunita Devi', 'phone': '+919800000013',
            'department': 'Cleaning', 'staff_type': 'Maintenance',
            'designation': 'Housekeeping Staff', 'salary': 18000,
        },
    },
    {
        'username': 'staff4', 'email': 'staff4@societyconnect.com',
        'phone': '+919800000014', 'password': 'Staff@123', 'role': 'Staff',
        'staff': {
            'full_name': 'Mohan Lal', 'phone': '+919800000014',
            'department': 'Other / General', 'staff_type': 'Maintenance',
            'designation': 'Maintenance Technician', 'salary': 22000,
        },
    },
]


def _mask_uri(uri):
    try:
        scheme, rest = uri.split('://', 1)
        creds, host = rest.split('@', 1)
        user = creds.split(':', 1)[0]
        return f"{scheme}://{user}:***@{host}"
    except ValueError:
        return uri


def seed_demo_data():
    db_uri, engine_options = get_database_config()
    print(f"Connecting to {_mask_uri(db_uri)} ...")
    engine = create_engine(db_uri, **engine_options)

    with engine.begin() as conn:
        role_rows = conn.execute(text("SELECT id, name FROM roles")).fetchall()
        role_ids = {row[1]: row[0] for row in role_rows}
        for needed in ('Admin', 'Owner', 'Resident', 'Security', 'Staff'):
            if needed not in role_ids:
                raise RuntimeError(f"Role '{needed}' missing. Run database/seed.sql / init_remote_db.py first.")

        # 1. Towers + flats (same layout as scripts/init_db.py)
        for b_id, tower in enumerate(TOWERS, start=1):
            conn.execute(
                text(
                    "INSERT INTO buildings (id, name, description, floors_count) "
                    "VALUES (:id, :name, :description, 4) "
                    "ON DUPLICATE KEY UPDATE description = VALUES(description), floors_count = VALUES(floors_count)"
                ),
                {'id': b_id, 'name': f'Tower {tower}', 'description': f'Residential Tower {tower}'},
            )

        flat_rows = []
        existing_flats = set(
            (row[0], row[1]) for row in conn.execute(text("SELECT building_id, flat_number FROM flats")).fetchall()
        )
        for b_id, tower in enumerate(TOWERS, start=1):
            for wing_num in (1, 2, 3, 4):
                wing_label = f"{tower}{wing_num}"
                for floor in (1, 2, 3, 4):
                    for num in (1, 2, 3, 4):
                        flat_number = f"{wing_label}-{floor}0{num}"
                        if (b_id, flat_number) not in existing_flats:
                            flat_rows.append({
                                'building_id': b_id,
                                'flat_number': flat_number,
                                'floor_number': floor,
                            })
        if flat_rows:
            conn.execute(
                text(
                    "INSERT IGNORE INTO flats (building_id, flat_number, floor_number, flat_type, occupancy_status) "
                    "VALUES (:building_id, :flat_number, :floor_number, '2BHK', 'Vacant')"
                ),
                flat_rows,
            )
        flat_count = conn.execute(text("SELECT COUNT(*) FROM flats")).scalar()
        building_count = conn.execute(text("SELECT COUNT(*) FROM buildings")).scalar()
        print(f"Towers: {building_count}, flats: {flat_count} (added {len(flat_rows)} new flats).")

        # 2. Existing admin: ensure linked staff record exists
        admin_row = conn.execute(text("SELECT id FROM users WHERE username = 'admin'")).fetchone()
        if admin_row:
            admin_id = admin_row[0]
            existing_admin_staff = conn.execute(
                text("SELECT id FROM staff WHERE user_id = :uid"), {'uid': admin_id}
            ).fetchone()
            if not existing_admin_staff:
                conn.execute(
                    text(
                        "INSERT INTO staff (user_id, full_name, phone, department, staff_type, designation, salary, joining_date, is_active) "
                        "VALUES (:uid, :full_name, :phone, :department, :staff_type, :designation, :salary, :joining_date, 1)"
                    ),
                    {
                        'uid': admin_id, 'full_name': 'Society Admin', 'phone': '+919999999999',
                        'department': 'Administration', 'staff_type': 'Admin',
                        'designation': 'Society Administrator', 'salary': 50000, 'joining_date': date.today(),
                    },
                )
                print("Admin staff record created.")

        # 3. Demo users + role-specific records
        for account in DEMO_USERS:
            username = account['username']
            role_id = role_ids[account['role']]
            password_hash = generate_password_hash(account['password'])

            row = conn.execute(text("SELECT id FROM users WHERE username = :u"), {'u': username}).fetchone()
            if row:
                user_id = row[0]
                conn.execute(
                    text(
                        "UPDATE users SET email = :email, phone = :phone, password_hash = :password_hash, "
                        "role_id = :role_id, status = 'Active' WHERE id = :id"
                    ),
                    {
                        'email': account['email'], 'phone': account['phone'],
                        'password_hash': password_hash, 'role_id': role_id, 'id': user_id,
                    },
                )
            else:
                result = conn.execute(
                    text(
                        "INSERT INTO users (username, email, password_hash, phone, role_id, status) "
                        "VALUES (:username, :email, :password_hash, :phone, :role_id, 'Active')"
                    ),
                    {
                        'username': username, 'email': account['email'], 'password_hash': password_hash,
                        'phone': account['phone'], 'role_id': role_id,
                    },
                )
                user_id = result.lastrowid

            if 'resident' in account:
                info = account['resident']
                flat_row = conn.execute(
                    text(
                        "SELECT f.id FROM flats f JOIN buildings b ON b.id = f.building_id "
                        "WHERE b.name = :building AND f.flat_number = :flat_number"
                    ),
                    {'building': info['building'], 'flat_number': info['flat_number']},
                ).fetchone()
                if not flat_row:
                    raise RuntimeError(f"Flat {info['building']} / {info['flat_number']} not found")
                flat_id = flat_row[0]
                resident_row = conn.execute(
                    text("SELECT id FROM residents WHERE user_id = :uid"), {'uid': user_id}
                ).fetchone()
                if resident_row:
                    conn.execute(
                        text(
                            "UPDATE residents SET flat_id = :flat_id, resident_type = :resident_type, "
                            "emergency_contact = :emergency_contact WHERE id = :id"
                        ),
                        {
                            'flat_id': flat_id, 'resident_type': info['resident_type'],
                            'emergency_contact': info['emergency_contact'], 'id': resident_row[0],
                        },
                    )
                else:
                    conn.execute(
                        text(
                            "INSERT INTO residents (user_id, flat_id, resident_type, emergency_contact, move_in_date) "
                            "VALUES (:user_id, :flat_id, :resident_type, :emergency_contact, :move_in_date)"
                        ),
                        {
                            'user_id': user_id, 'flat_id': flat_id, 'resident_type': info['resident_type'],
                            'emergency_contact': info['emergency_contact'], 'move_in_date': date.today(),
                        },
                    )
                conn.execute(
                    text("UPDATE flats SET occupancy_status = :status WHERE id = :id"),
                    {'status': f"{info['resident_type']}-Occupied", 'id': flat_id},
                )

            if 'staff' in account:
                info = account['staff']
                staff_row = conn.execute(
                    text("SELECT id FROM staff WHERE user_id = :uid"), {'uid': user_id}
                ).fetchone()
                params = {
                    'uid': user_id, 'full_name': info['full_name'], 'phone': info['phone'],
                    'department': info['department'], 'staff_type': info['staff_type'],
                    'designation': info['designation'], 'salary': info['salary'],
                    'joining_date': date.today(),
                }
                if staff_row:
                    conn.execute(
                        text(
                            "UPDATE staff SET full_name = :full_name, phone = :phone, department = :department, "
                            "staff_type = :staff_type, designation = :designation, salary = :salary, is_active = 1 "
                            "WHERE id = :id"
                        ),
                        {**params, 'id': staff_row[0]},
                    )
                else:
                    conn.execute(
                        text(
                            "INSERT INTO staff (user_id, full_name, phone, department, staff_type, designation, salary, joining_date, is_active) "
                            "VALUES (:uid, :full_name, :phone, :department, :staff_type, :designation, :salary, :joining_date, 1)"
                        ),
                        params,
                    )

        # Summary
        print("\n=== Demo accounts (login at /auth/login) ===")
        print(f"{'Username':<12} {'Password':<16} {'Role':<10} Details")
        print("-" * 70)
        print(f"{'admin':<12} {'(existing)':<16} {'Admin':<10} Existing admin account")
        for account in DEMO_USERS:
            if 'resident' in account:
                details = f"Flat {account['resident']['building']} / {account['resident']['flat_number']} ({account['resident']['resident_type']})"
            elif 'staff' in account:
                details = f"{account['staff']['designation']} - {account['staff']['department']}"
            else:
                details = f"{account.get('staff', {}).get('designation', '')}"
            print(f"{account['username']:<12} {account['password']:<16} {account['role']:<10} {details}")

    engine.dispose()
    print("\nDemo data seeding complete.")


def main():
    try:
        seed_demo_data()
    except Exception as exc:
        print(f"ERROR: {exc}")
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
