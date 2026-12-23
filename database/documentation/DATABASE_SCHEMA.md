# SocietyConnect Database Schema Reference

This document provides a comprehensive reference for the relational database schema supporting the SocietyConnect Housing Society Management Portal.

---

## Database Overview

- **Engine**: MySQL 8.x (InnoDB) / MariaDB
- **Character Set**: `utf8mb4`
- **Collation**: `utf8mb4_unicode_ci`
- **ORM**: Flask-SQLAlchemy (PyMySQL driver)

---

## Entity Relationship Overview

```
+---------------+        1:N        +---------------+
|     roles     | ----------------> |     users     |
+---------------+                   +---------------+
                                      |     |     |
                 +--------------------+     |     +--------------------+
                 | 1:1                      | 1:1                      | 1:N
                 v                          v                          v
          +---------------+          +---------------+          +---------------+
          |   residents   |          |     staff     |          |    notices    |
          +---------------+          +---------------+          +---------------+
                 |                          |
                 | N:1                      | 1:N
                 v                          v
          +---------------+          +---------------+
          |     flats     | <------- |  complaints   |
          +---------------+   N:1    +---------------+
                 |                          |
                 | N:1                      | 1:N
                 v                          v
          +---------------+          +---------------+
          |   buildings   |          |complaint_hist |
          +---------------+          +---------------+
```

---

## Table Definitions

### 1. `roles`
Stores role-based access control (RBAC) tiers.
- `id` (INT, PRIMARY KEY, AUTO_INCREMENT)
- `name` (VARCHAR(50), UNIQUE, NOT NULL): Role identifier (`Admin`, `Owner`, `Resident`, `Security`)
- `description` (TEXT): Description of privileges

### 2. `users`
Core user credentials, authentication attributes, and status.
- `id` (INT, PRIMARY KEY, AUTO_INCREMENT)
- `username` (VARCHAR(80), UNIQUE, NOT NULL)
- `email` (VARCHAR(120), UNIQUE, NOT NULL)
- `password_hash` (VARCHAR(255), NOT NULL): Werkzeug-generated password hash
- `phone` (VARCHAR(20), NULL): Contact phone number
- `role_id` (INT, NOT NULL, FOREIGN KEY -> `roles.id`)
- `status` (ENUM('Active', 'Pending', 'Suspended'), DEFAULT 'Pending')
- `created_at` (TIMESTAMP, DEFAULT CURRENT_TIMESTAMP)
- `updated_at` (TIMESTAMP, DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP)

### 3. `buildings`
Residential towers within the society complex.
- `id` (INT, PRIMARY KEY, AUTO_INCREMENT)
- `name` (VARCHAR(100), NOT NULL): Tower name (e.g., "Tower A")
- `description` (TEXT): Tower details
- `floors_count` (INT, DEFAULT 4): Number of floors
- `created_at` (TIMESTAMP, DEFAULT CURRENT_TIMESTAMP)

### 4. `flats`
Individual apartment units inside buildings.
- `id` (INT, PRIMARY KEY, AUTO_INCREMENT)
- `building_id` (INT, NOT NULL, FOREIGN KEY -> `buildings.id`)
- `flat_number` (VARCHAR(20), NOT NULL): Wing and flat identifier (e.g., "A1-101")
- `floor_number` (INT, NOT NULL)
- `flat_type` (VARCHAR(20), DEFAULT '2BHK')
- `occupancy_status` (ENUM('Vacant', 'Owner-Occupied', 'Tenant-Occupied'), DEFAULT 'Vacant')
- `created_at` (TIMESTAMP, DEFAULT CURRENT_TIMESTAMP)

### 5. `residents`
Links users to their occupied flats with emergency contacts.
- `id` (INT, PRIMARY KEY, AUTO_INCREMENT)
- `user_id` (INT, NOT NULL, FOREIGN KEY -> `users.id`)
- `flat_id` (INT, NOT NULL, FOREIGN KEY -> `flats.id`)
- `resident_type` (ENUM('Owner', 'Tenant'), DEFAULT 'Tenant')
- `emergency_contact` (VARCHAR(20), NULL)
- `move_in_date` (DATE, NULL)
- `move_out_date` (DATE, NULL)
- `created_at` (TIMESTAMP, DEFAULT CURRENT_TIMESTAMP)

### 6. `visitors`
Security checkpoint entry and exit logs.
- `id` (INT, PRIMARY KEY, AUTO_INCREMENT)
- `name` (VARCHAR(100), NOT NULL)
- `phone` (VARCHAR(20), NOT NULL)
- `purpose` (VARCHAR(255), NULL)
- `flat_id` (INT, NOT NULL, FOREIGN KEY -> `flats.id`)
- `check_in` (TIMESTAMP, DEFAULT CURRENT_TIMESTAMP)
- `check_out` (TIMESTAMP, NULL)
- `vehicle_number` (VARCHAR(20), NULL)
- `created_by` (INT, NULL, FOREIGN KEY -> `users.id`)

### 7. `staff`
Staff members (security guards, maintenance workers, supervisors).
- `id` (INT, PRIMARY KEY, AUTO_INCREMENT)
- `user_id` (INT, NOT NULL, FOREIGN KEY -> `users.id`)
- `staff_type` (VARCHAR(50), NOT NULL): Department / specialty (e.g. Electrical, Plumbing, Security, Admin)
- `designation` (VARCHAR(100), NOT NULL)
- `salary` (DECIMAL(10,2), DEFAULT 0.00)
- `joining_date` (DATE, NOT NULL)
- `created_at` (TIMESTAMP, DEFAULT CURRENT_TIMESTAMP)

### 8. `complaints`
Tickets filed by residents for society maintenance.
- `id` (INT, PRIMARY KEY, AUTO_INCREMENT)
- `resident_id` (INT, NOT NULL, FOREIGN KEY -> `residents.id`)
- `flat_id` (INT, NOT NULL, FOREIGN KEY -> `flats.id`)
- `title` (VARCHAR(200), NOT NULL)
- `description` (TEXT, NOT NULL)
- `category` (VARCHAR(50), NOT NULL): Plumbing, Electrical, Cleaning, Security, Other
- `priority` (ENUM('Low', 'Medium', 'High', 'Urgent'), DEFAULT 'Medium')
- `status` (ENUM('Pending', 'In Progress', 'Resolved', 'Closed'), DEFAULT 'Pending')
- `assigned_to` (INT, NULL, FOREIGN KEY -> `staff.id`)
- `created_at` (TIMESTAMP, DEFAULT CURRENT_TIMESTAMP)
- `assigned_at` (TIMESTAMP, NULL)
- `resolved_at` (TIMESTAMP, NULL)

### 9. `complaint_history`
Audit trail of complaint status changes, assignments, and resolution notes.
- `id` (INT, PRIMARY KEY, AUTO_INCREMENT)
- `complaint_id` (INT, NOT NULL, FOREIGN KEY -> `complaints.id`)
- `action` (VARCHAR(50), NOT NULL)
- `performed_by` (INT, NULL, FOREIGN KEY -> `users.id`)
- `notes` (TEXT, NULL)
- `created_at` (TIMESTAMP, DEFAULT CURRENT_TIMESTAMP)

### 10. `maintenance`
Maintenance bills and invoices issued per flat.
- `id` (INT, PRIMARY KEY, AUTO_INCREMENT)
- `flat_id` (INT, NOT NULL, FOREIGN KEY -> `flats.id`)
- `title` (VARCHAR(100), NOT NULL)
- `amount` (DECIMAL(10,2), NOT NULL)
- `due_date` (DATE, NOT NULL)
- `status` (ENUM('Unpaid', 'Paid', 'Overdue'), DEFAULT 'Unpaid')
- `created_at` (TIMESTAMP, DEFAULT CURRENT_TIMESTAMP)

### 11. `payments`
Financial transaction records for maintenance bills.
- `id` (INT, PRIMARY KEY, AUTO_INCREMENT)
- `maintenance_id` (INT, NOT NULL, FOREIGN KEY -> `maintenance.id`)
- `amount` (DECIMAL(10,2), NOT NULL)
- `payment_date` (TIMESTAMP, DEFAULT CURRENT_TIMESTAMP)
- `payment_method` (VARCHAR(50), DEFAULT 'Simulated')
- `transaction_id` (VARCHAR(100), NULL)
- `status` (VARCHAR(20), DEFAULT 'Completed')

### 12. `notices`
Broadcast announcements for residents.
- `id` (INT, PRIMARY KEY, AUTO_INCREMENT)
- `title` (VARCHAR(200), NOT NULL)
- `content` (TEXT, NOT NULL)
- `posted_by` (INT, NOT NULL, FOREIGN KEY -> `users.id`)
- `expiry_date` (DATE, NULL)
- `created_at` (TIMESTAMP, DEFAULT CURRENT_TIMESTAMP)

### 13. `vehicles`
Resident vehicle registry.
- `id` (INT, PRIMARY KEY, AUTO_INCREMENT)
- `flat_id` (INT, NOT NULL, FOREIGN KEY -> `flats.id`)
- `vehicle_type` (ENUM('Two Wheeler', 'Four Wheeler'), NOT NULL)
- `vehicle_number` (VARCHAR(20), NOT NULL)
- `parking_slot` (VARCHAR(20), NULL)
- `created_at` (TIMESTAMP, DEFAULT CURRENT_TIMESTAMP)

