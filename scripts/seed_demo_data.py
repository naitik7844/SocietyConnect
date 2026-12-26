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
from datetime import date, datetime, timedelta

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from werkzeug.security import generate_password_hash

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

load_dotenv(os.path.join(PROJECT_ROOT, '.env'))

from config.settings import get_database_config  # noqa: E402

TOWERS = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J']

# Unpaid demo bills so every resident account can open the Payment Wall.
# Bill numbers are stable, so re-running the script never duplicates them.
DEMO_BILLS = [
    {
        'username': 'owner1', 'bill_number': 'DEMO-MAINT-2026-12',
        'title': 'Monthly Maintenance - December 2026',
        'description': 'Monthly society maintenance contribution for December 2026.',
        'billing_period': 'Dec 2026', 'category': 'Other Flat-Level Charges',
        'amount': 2500.00,
    },
    {
        'username': 'owner2', 'bill_number': 'DEMO-WATER-2026-12',
        'title': 'Water Consumption - December 2026',
        'description': 'Water consumption charges for December 2026.',
        'billing_period': 'Dec 2026', 'category': 'Water Consumption Bill',
        'amount': 640.00,
    },
    {
        'username': 'owner3', 'bill_number': 'DEMO-PROPERTY-2026-Q4',
        'title': 'Property Tax - Q4 2026',
        'description': 'Quarterly property tax contribution.',
        'billing_period': '2026-Q4', 'category': 'Property Tax',
        'amount': 3200.00,
    },
    {
        'username': 'resident1', 'bill_number': 'DEMO-ELEC-2026-12',
        'title': 'Electricity Charges - December 2026',
        'description': 'Electricity consumption charges for December 2026.',
        'billing_period': 'Dec 2026', 'category': 'Electricity Bill',
        'amount': 1250.00,
    },
    {
        'username': 'resident2', 'bill_number': 'DEMO-PARKING-2026-12',
        'title': 'Parking Charges - December 2026',
        'description': 'Monthly tenant parking slot charges.',
        'billing_period': 'Dec 2026', 'category': 'Parking Charges (Tenant)',
        'amount': 500.00,
    },
    {
        'username': 'resident3', 'bill_number': 'DEMO-WATER-2026-12-B',
        'title': 'Water Consumption - December 2026',
        'description': 'Water consumption charges for December 2026.',
        'billing_period': 'Dec 2026', 'category': 'Water Consumption Bill',
        'amount': 480.00,
    },
]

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

        # 4. Unpaid demo bills + allocations (for the Payment Wall)
        admin_row = conn.execute(text("SELECT id FROM users WHERE username = 'admin'")).fetchone()
        admin_id = admin_row[0] if admin_row else 1
        created_bills = 0
        for bill_info in DEMO_BILLS:
            existing_bill = conn.execute(
                text("SELECT id FROM bills WHERE bill_number = :bn"), {'bn': bill_info['bill_number']}
            ).fetchone()
            if existing_bill:
                continue
            resident = conn.execute(
                text(
                    "SELECT r.user_id, r.flat_id, r.resident_type, f.flat_number "
                    "FROM users u JOIN residents r ON r.user_id = u.id "
                    "JOIN flats f ON f.id = r.flat_id WHERE u.username = :u"
                ),
                {'u': bill_info['username']},
            ).fetchone()
            if not resident:
                print(f"WARNING: skipping bill {bill_info['bill_number']} - resident {bill_info['username']} not linked to a flat")
                continue
            category = conn.execute(
                text("SELECT id FROM bill_categories WHERE name = :name"), {'name': bill_info['category']}
            ).fetchone()
            if not category:
                print(f"WARNING: skipping bill {bill_info['bill_number']} - category {bill_info['category']} not found")
                continue
            user_id, flat_id, resident_type, flat_number = resident
            recipient_role = 'Owner' if resident_type == 'Owner' else 'Tenant'
            issue_date = date.today()
            due_date = issue_date + timedelta(days=10)
            result = conn.execute(
                text(
                    "INSERT INTO bills (bill_number, flat_id, category_id, title, description, billing_period, "
                    "total_amount, assigned_to, split_type, issue_date, due_date, status, late_fee_type, "
                    "late_fee_rate, is_recurring, created_by_user_id) "
                    "VALUES (:bill_number, :flat_id, :category_id, :title, :description, :billing_period, "
                    ":total_amount, :assigned_to, 'None', :issue_date, :due_date, 'Unpaid', 'None', 0.00, 0, :created_by)"
                ),
                {
                    'bill_number': bill_info['bill_number'], 'flat_id': flat_id, 'category_id': category[0],
                    'title': bill_info['title'], 'description': bill_info['description'],
                    'billing_period': bill_info['billing_period'], 'total_amount': bill_info['amount'],
                    'assigned_to': recipient_role, 'issue_date': issue_date, 'due_date': due_date,
                    'created_by': admin_id,
                },
            )
            bill_id = result.lastrowid
            conn.execute(
                text(
                    "INSERT INTO bill_allocations (bill_id, user_id, recipient_role, allocated_amount, "
                    "allocated_percentage, amount_paid, status, notes) "
                    "VALUES (:bill_id, :user_id, :recipient_role, :amount, 100.00, 0.00, 'Unpaid', :notes)"
                ),
                {
                    'bill_id': bill_id, 'user_id': user_id, 'recipient_role': recipient_role,
                    'amount': bill_info['amount'], 'notes': f'100% assigned to {recipient_role}',
                },
            )
            conn.execute(
                text(
                    "INSERT INTO billing_notifications (user_id, bill_id, title, message, notification_type, is_read) "
                    "VALUES (:user_id, :bill_id, 'New Bill Issued', :message, 'Bill Generated', 0)"
                ),
                {
                    'user_id': user_id, 'bill_id': bill_id,
                    'message': (
                        f"A new bill '{bill_info['title']}' for Rs.{bill_info['amount']:.2f} has been issued for "
                        f"Flat {flat_number}. Due date: {due_date.strftime('%d-%b-%Y')}."
                    ),
                },
            )
            created_bills += 1
            print(f"Bill {bill_info['bill_number']} created for {bill_info['username']} (Flat {flat_number}, Rs.{bill_info['amount']:.2f}).")

        bill_total = conn.execute(text("SELECT COUNT(*) FROM bills")).scalar()
        print(f"Demo bills: {bill_total} total ({created_bills} added).")

        # 5. Sample announcements (pinned + expiring) so the notice board feels real
        demo_notices = [
            {
                'title': 'Water supply maintenance this Saturday',
                'content': (
                    "Dear residents,\n\nThe overhead water tanks will be cleaned this Saturday between "
                    "10:00 AM and 2:00 PM. Water supply may be at low pressure during this window. "
                    "Please store drinking water in advance.\n\n- Society Office"
                ),
                'is_pinned': 1,
                'expiry_days': 20,
            },
            {
                'title': 'Annual General Meeting (AGM) - all owners invited',
                'content': (
                    "The Annual General Meeting will be held in the Clubhouse Community Hall at 6:30 PM. "
                    "Agenda: maintenance budget review, lift AMC renewal and parking policy.\n\n"
                    "Kindly bring your owner ID and society dues clearance receipt."
                ),
                'is_pinned': 0,
                'expiry_days': 45,
            },
            {
                'title': 'Lift AMC - emergency helpline number updated',
                'content': (
                    "The lift maintenance agency has updated its 24x7 emergency helpline. "
                    "For any lift emergency, please contact the security desk; the new number is "
                    "displayed in all lift lobbies."
                ),
                'is_pinned': 0,
                'expiry_days': None,
            },
        ]
        created_notices = 0
        for notice in demo_notices:
            exists = conn.execute(
                text("SELECT id FROM notices WHERE title = :title LIMIT 1"), {'title': notice['title']}
            ).fetchone()
            if exists:
                continue
            expiry = (date.today() + timedelta(days=notice['expiry_days'])) if notice['expiry_days'] else None
            conn.execute(
                text(
                    "INSERT INTO notices (title, content, created_by_user_id, expiry_date, is_pinned) "
                    "VALUES (:title, :content, :created_by, :expiry, :is_pinned)"
                ),
                {
                    'title': notice['title'], 'content': notice['content'], 'created_by': admin_id,
                    'expiry': expiry, 'is_pinned': notice['is_pinned'],
                },
            )
            created_notices += 1
        notice_total = conn.execute(text("SELECT COUNT(*) FROM notices")).scalar()
        print(f"Demo notices: {notice_total} total ({created_notices} added).")

        # 6. A pre-approved expected visitor for resident1 (gate pass demo)
        existing_pass = conn.execute(
            text("SELECT id FROM visitors WHERE gate_pass_code = 'GM-DEMO01' LIMIT 1")
        ).fetchone()
        if not existing_pass:
            r1 = conn.execute(
                text(
                    "SELECT u.id, r.flat_id, f.flat_number FROM users u "
                    "JOIN residents r ON r.user_id = u.id JOIN flats f ON f.id = r.flat_id "
                    "WHERE u.username = 'resident1'"
                )
            ).fetchone()
            if r1:
                # Expected later today so the Security Desk "Expected today" panel is populated.
                expected_dt = datetime.combine(date.today(), datetime.min.time()).replace(hour=18, minute=0)
                conn.execute(
                    text(
                        "INSERT INTO visitors (name, phone, purpose, flat_id, status, vehicle_number, "
                        "is_preapproved, gate_pass_code, expected_at, created_by_user_id, check_in_time) "
                        "VALUES (:name, :phone, :purpose, :flat_id, 'Expected', :vehicle, 1, 'GM-DEMO01', "
                        ":expected_at, :created_by, NULL)"
                    ),
                    {
                        'name': 'Ramesh (Plumber)', 'phone': '+919812345678',
                        'purpose': 'Bathroom tap repair', 'flat_id': r1[1],
                        'vehicle': 'KA-01-AB-1234', 'expected_at': expected_dt, 'created_by': r1[0],
                    },
                )
                print(f"Expected visitor gate pass GM-DEMO01 created for resident1 (Flat {r1[2]}).")

        # 7. Demo complaints (in progress, resolved + rated, pending) so the
        #    complaint registry, ticket conversation/rating and staff My Jobs have data.
        now = datetime.utcnow()

        def _user_id(username):
            row = conn.execute(text("SELECT id FROM users WHERE username = :u"), {'u': username}).fetchone()
            return row[0] if row else None

        def _flat_of(username):
            row = conn.execute(
                text("SELECT r.flat_id FROM residents r JOIN users u ON u.id = r.user_id WHERE u.username = :u"),
                {'u': username},
            ).fetchone()
            return row[0] if row else None

        def _staff_id(username):
            uid = _user_id(username)
            if not uid:
                return None
            row = conn.execute(text("SELECT id FROM staff WHERE user_id = :uid"), {'uid': uid}).fetchone()
            return row[0] if row else None

        def _ago(**kwargs):
            return now - timedelta(**kwargs)

        demo_complaints = [
            {
                'title': 'Kitchen sink leaking under the cabinet',
                'description': (
                    "There is a steady drip from the drain pipe under the kitchen sink. Water is pooling in "
                    "the cabinet and the wood is starting to swell.\n\nPlease send a plumber at the earliest."
                ),
                'category': 'Plumbing', 'created_by': 'owner1', 'flat_of': 'owner1', 'status': 'In Progress',
                'assigned_staff': 'staff1', 'assigned_by': 'admin',
                'created_at': _ago(days=1, hours=4), 'assigned_at': _ago(days=1, hours=2), 'updated_at': _ago(hours=6),
                'history': [
                    ('Created', None, 'Pending', 'owner1', None,
                     'Complaint ticket filed under Plumbing category', _ago(days=1, hours=4)),
                    ('Assigned', 'Pending', 'Assigned', 'admin', 'staff1',
                     'Assigned to Suresh Kumar (Senior Plumber)', _ago(days=1, hours=2)),
                    ('In Progress', 'Assigned', 'In Progress', 'staff1', 'staff1',
                     'Work started by Suresh Kumar', _ago(hours=6)),
                ],
                'comments': [
                    ('owner1', "Water is pooling under the sink cabinet. I've kept a bucket underneath for now.", _ago(hours=10)),
                    ('staff1', "Opened the trap - the seal ring has worn out. I'll replace it with a new kit tomorrow morning around 10 AM.", _ago(hours=5)),
                    ('owner1', "Thank you! I'll be home till 11 AM.", _ago(hours=4)),
                ],
            },
            {
                'title': 'Corridor tube light flickering near lift lobby',
                'description': (
                    "The tube light in the second-floor corridor near the lift lobby flickers all night. "
                    "It is very bright and disturbing for the flats right next to it."
                ),
                'category': 'Electrical', 'created_by': 'resident1', 'flat_of': 'resident1', 'status': 'Resolved',
                'assigned_staff': 'staff2', 'assigned_by': 'admin',
                'created_at': _ago(days=3, hours=6), 'assigned_at': _ago(days=3, hours=5), 'updated_at': _ago(days=2, hours=12),
                'resolved_at': _ago(days=2, hours=12), 'resolved_by': 'staff2',
                'resolution_notes': (
                    "Replaced the faulty choke and the 20W LED tube light. Tested for 30 minutes - no flicker."
                ),
                'rating': 5, 'feedback': 'Fixed the same day. Very polite electrician!',
                'history': [
                    ('Created', None, 'Pending', 'resident1', None,
                     'Complaint ticket filed under Electrical category', _ago(days=3, hours=6)),
                    ('Assigned', 'Pending', 'Assigned', 'admin', 'staff2',
                     'Assigned to Anil Sharma (Electrician)', _ago(days=3, hours=5)),
                    ('In Progress', 'Assigned', 'In Progress', 'staff2', 'staff2',
                     'Work started by Anil Sharma', _ago(days=3, hours=4)),
                    ('Resolved', 'In Progress', 'Resolved', 'staff2', 'staff2',
                     "Replaced the faulty choke and the 20W LED tube light. Tested for 30 minutes - no flicker.",
                     _ago(days=2, hours=12)),
                ],
                'comments': [
                    ('resident1', 'The tube light near the lift lobby on the 2nd floor flickers all night.', _ago(days=3, hours=6)),
                    ('staff2', 'Replaced the choke and tube light. All good now.', _ago(days=2, hours=12)),
                    ('resident1', 'Confirmed, working perfectly. Thanks!', _ago(days=2, hours=11)),
                ],
            },
            {
                'title': 'Garbage not collected from B-wing lobby on Tuesday',
                'description': (
                    "The dry and wet waste bins in the B-wing ground floor lobby were not emptied on Tuesday "
                    "morning. Please instruct the housekeeping team."
                ),
                'category': 'Cleaning', 'created_by': 'owner3', 'flat_of': 'owner3', 'status': 'Pending',
                'created_at': _ago(hours=3), 'updated_at': _ago(hours=3),
                'history': [
                    ('Created', None, 'Pending', 'owner3', None,
                     'Complaint ticket filed under Cleaning category', _ago(hours=3)),
                ],
                'comments': [],
            },
        ]

        created_complaints = 0
        for item in demo_complaints:
            exists = conn.execute(
                text("SELECT id FROM complaints WHERE title = :t LIMIT 1"), {'t': item['title']}
            ).fetchone()
            if exists:
                continue
            creator_id = _user_id(item['created_by'])
            flat_id = _flat_of(item['flat_of'])
            if not creator_id or not flat_id:
                continue
            assigned_staff_id = _staff_id(item['assigned_staff']) if item.get('assigned_staff') else None
            result = conn.execute(
                text(
                    "INSERT INTO complaints (title, description, category, flat_id, created_by_user_id, "
                    "assigned_to_staff_id, assigned_at, assigned_by_user_id, status, created_at, updated_at, "
                    "resolution_notes, resolved_at, resolved_by_user_id, satisfaction_rating, satisfaction_feedback) "
                    "VALUES (:title, :description, :category, :flat_id, :created_by, :assigned_staff_id, :assigned_at, "
                    ":assigned_by, :status, :created_at, :updated_at, :resolution_notes, :resolved_at, :resolved_by, "
                    ":rating, :feedback)"
                ),
                {
                    'title': item['title'], 'description': item['description'], 'category': item['category'],
                    'flat_id': flat_id, 'created_by': creator_id, 'assigned_staff_id': assigned_staff_id,
                    'assigned_at': item.get('assigned_at'),
                    'assigned_by': _user_id(item['assigned_by']) if item.get('assigned_by') else None,
                    'status': item['status'], 'created_at': item['created_at'], 'updated_at': item['updated_at'],
                    'resolution_notes': item.get('resolution_notes'), 'resolved_at': item.get('resolved_at'),
                    'resolved_by': _user_id(item['resolved_by']) if item.get('resolved_by') else None,
                    'rating': item.get('rating'), 'feedback': item.get('feedback'),
                },
            )
            complaint_id = result.lastrowid
            for action, prev_status, new_status, changed_by, staff_user, notes, when in item['history']:
                conn.execute(
                    text(
                        "INSERT INTO complaint_history (complaint_id, action, previous_staff_id, assigned_staff_id, "
                        "previous_status, new_status, changed_by_user_id, notes, created_at) "
                        "VALUES (:cid, :action, :prev_staff, :staff, :prev_status, :new_status, :changed_by, :notes, :when)"
                    ),
                    {
                        'cid': complaint_id, 'action': action, 'prev_staff': assigned_staff_id,
                        'staff': assigned_staff_id if action != 'Created' else None,
                        'prev_status': prev_status, 'new_status': new_status,
                        'changed_by': _user_id(changed_by), 'notes': notes, 'when': when,
                    },
                )
            for author, message, when in item.get('comments', []):
                conn.execute(
                    text(
                        "INSERT INTO complaint_comments (complaint_id, user_id, message, created_at) "
                        "VALUES (:cid, :uid, :msg, :when)"
                    ),
                    {'cid': complaint_id, 'uid': _user_id(author), 'msg': message, 'when': when},
                )
            created_complaints += 1

        complaint_total = conn.execute(text("SELECT COUNT(*) FROM complaints")).scalar()
        print(f"Demo complaints: {complaint_total} total ({created_complaints} added).")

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
