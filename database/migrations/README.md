# Database Migrations

This directory keeps the historical SQL migrations that built the SocietyConnect schema. The **current full schema** lives in [`database/schema.sql`](../schema.sql) (27 tables) and is what `scripts/init_db.py` and `scripts/apply_schema_updates.py` use.

## History

| Version | File | What it adds |
| :--- | :--- | :--- |
| **001** | `001_initial_schema.sql` | Baseline schema: 13 core tables (`roles`, `users`, `buildings`, `flats`, `residents`, `visitors`, `staff`, `complaints`, `complaint_history`, `maintenance`, `payments`, `notices`, `events`, `vehicles`) |
| **002** | `002_owner_tenant_billing.sql` | Owner & tenant billing: `bill_categories`, `bills`, `bill_allocations`, `late_fees`, `bill_payments`, `payment_receipts`, `bill_attachments`, `billing_notifications` |
| **003** | `003_razorpay_gateway.sql` | Razorpay checkout, webhook and refund columns on `bill_payments` |
| **schema update** | `scripts/apply_schema_updates.py` | Post-003 additions applied idempotently: visitor gate passes (`is_preapproved`, `gate_pass_code`, `expected_at`, `created_by_user_id`), notice pinning (`is_pinned`), notification deep links (`link`), complaint ratings (`satisfaction_rating`, `satisfaction_feedback`), and the tables `society_settings`, `password_reset_tokens`, `notice_reads`, `complaint_comments`, `complaint_attachments` |

## Applying migrations

- **New local/test database:** `python scripts/init_db.py` loads the complete `database/schema.sql` (no need to run 001–003 separately).
- **Existing database (including production):** run the idempotent updater with the target database configured:

  ```bash
  python scripts/apply_schema_updates.py
  ```

  It is safe to re-run and adds only what is missing.

## Adding a new migration

1. Create the next sequential file, e.g. `004_<description>.sql`.
2. Update `database/schema.sql` with the same change so fresh installs match.
3. Add a corresponding idempotent statement to `scripts/apply_schema_updates.py` for existing databases.
4. Update `database/documentation/DATABASE_SCHEMA.md`.
5. Test locally before applying to production.
