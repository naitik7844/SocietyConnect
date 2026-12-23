# Database Migrations

This directory tracks the historical schema evolution of **SocietyConnect**.

## Migration History

| Version | Migration File | Description | Applied On |
| :--- | :--- | :--- | :--- |
| **001** | `001_initial_schema.sql` | Baseline schema: 13 core tables (roles, users, buildings, flats, residents, visitors, staff, complaints, complaint_history, maintenance, payments, notices, events, vehicles). | Initial setup |

## Applying Migrations

For new local or test environments, the initialization script applies the baseline schema automatically:

```bash
python scripts/init_db.py
```

For incremental changes in production:
1. Create a sequential file: `XXX_<description>.sql` (e.g., `002_add_facility_booking.sql`).
2. Include both `UP` (schema alterations) and `DOWN` (rollback) SQL instructions.
3. Test locally against a test database before applying to production.

