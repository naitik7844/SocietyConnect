"""Admin CSV exports and full data backup archive."""
import csv
import io
import json
import zipfile
from datetime import datetime

from models import (
    db, Resident, Visitor, Complaint, BillPayment, PaymentReceipt, Bill, BillAllocation,
    Notice, Staff, Flat, Building, Vehicle, SocietySetting,
)


def _csv(header, rows):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(header)
    for row in rows:
        writer.writerow(['' if v is None else v for v in row])
    return '\ufeff' + out.getvalue()  # UTF-8 BOM for Excel


def _fmt_dt(value):
    return value.strftime('%Y-%m-%d %H:%M') if value else ''


def _fmt_d(value):
    return value.strftime('%Y-%m-%d') if value else ''


def residents_csv():
    rows = []
    for r in Resident.query.order_by(Resident.id).all():
        u = r.user
        rows.append([
            r.id, u.username if u else '', u.email if u else '', u.phone if u else '',
            u.role.name if u and u.role else '', u.status if u else '',
            r.flat.building.name if r.flat and r.flat.building else '',
            r.flat.flat_number if r.flat else '', r.resident_type, r.emergency_contact,
            _fmt_d(r.move_in_date),
        ])
    return _csv(['Resident ID', 'Username', 'Email', 'Phone', 'Role', 'Account Status',
                 'Tower', 'Flat', 'Resident Type', 'Emergency Contact', 'Move-in Date'], rows)


def visitors_csv():
    rows = []
    for v in Visitor.query.order_by(Visitor.id.desc()).all():
        rows.append([
            v.id, v.name, v.phone, v.purpose,
            v.flat.building.name if v.flat and v.flat.building else '',
            v.flat.flat_number if v.flat else '',
            v.vehicle_number or '', v.gate_pass_code or '', 'Yes' if v.is_preapproved else 'No',
            v.status, _fmt_dt(v.check_in_time), _fmt_dt(v.check_out_time), _fmt_dt(v.expected_at),
        ])
    return _csv(['Visitor ID', 'Name', 'Phone', 'Purpose', 'Tower', 'Flat', 'Vehicle',
                 'Gate Pass Code', 'Pre-approved', 'Status', 'Check-in', 'Check-out', 'Expected At'], rows)


def complaints_csv():
    rows = []
    for c in Complaint.query.order_by(Complaint.id.desc()).all():
        rows.append([
            c.id, c.title, c.category,
            c.flat.building.name if c.flat and c.flat.building else '',
            c.flat.flat_number if c.flat else '',
            c.creator.username if c.creator else '',
            c.assigned_staff.name if c.assigned_staff else '',
            c.status, _fmt_dt(c.created_at), _fmt_dt(c.resolved_at),
            c.resolution_notes or '', c.satisfaction_rating or '', c.satisfaction_feedback or '',
        ])
    return _csv(['Complaint ID', 'Title', 'Category', 'Tower', 'Flat', 'Filed By',
                 'Assigned Staff', 'Status', 'Created At', 'Resolved At', 'Resolution Notes',
                 'Satisfaction Rating', 'Satisfaction Feedback'], rows)


def payments_csv():
    rows = []
    for p in BillPayment.query.order_by(BillPayment.id.desc()).all():
        rows.append([
            p.id, p.bill.bill_number if p.bill else '', p.bill.title if p.bill else '',
            p.allocation.recipient_role if p.allocation else '',
            p.user.username if p.user else '', float(p.amount_paid),
            p.payment_method, p.transaction_reference or '', p.status,
            _fmt_dt(p.payment_date), _fmt_dt(p.verified_at),
            p.verified_by.username if p.verified_by else '',
            p.receipt.receipt_number if p.receipt else '', p.notes or '',
        ])
    return _csv(['Payment ID', 'Bill Number', 'Bill Title', 'Share', 'Payer', 'Amount (INR)',
                 'Method', 'Reference', 'Status', 'Submitted At', 'Verified At', 'Verified By',
                 'Receipt Number', 'Notes'], rows)


def payments_and_receipts_csv():
    """Payment ledger with allocation balances for audit/backup."""
    rows = []
    for a in BillAllocation.query.order_by(BillAllocation.id).all():
        rows.append([
            a.id, a.bill.bill_number if a.bill else '', a.user.username if a.user else '',
            a.recipient_role, float(a.allocated_amount), float(a.amount_paid),
            a.total_late_fees, a.balance_due, a.status,
            a.bill.due_date.strftime('%Y-%m-%d') if a.bill and a.bill.due_date else '',
        ])
    return _csv(['Allocation ID', 'Bill Number', 'Resident', 'Share', 'Allocated (INR)',
                 'Paid (INR)', 'Late Fees (INR)', 'Balance Due (INR)', 'Status', 'Due Date'], rows)


EXPORTERS = {
    'residents': ('residents.csv', residents_csv),
    'visitors': ('visitors.csv', visitors_csv),
    'complaints': ('complaints.csv', complaints_csv),
    'payments': ('payments.csv', payments_csv),
    'allocations': ('bill_allocations.csv', payments_and_receipts_csv),
}


def export_csv(kind):
    if kind not in EXPORTERS:
        return None, None
    filename, fn = EXPORTERS[kind]
    return filename, fn()


def build_backup_zip():
    """Zip all CSV exports + non-secret settings for offline safekeeping."""
    buffer = io.BytesIO()
    stamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
        for kind, (filename, fn) in EXPORTERS.items():
            zf.writestr(filename, fn().encode('utf-8'))
        settings = {row.key: row.value for row in SocietySetting.query.all()}
        zf.writestr('society_settings.json', json.dumps(settings, indent=2))
        zf.writestr('README.txt', (
            'SocietyConnect backup archive\n'
            f'Generated: {stamp} UTC\n\n'
            'Contents: CSV exports of residents, visitors, complaints, payments and bill allocations, '
            'plus non-secret society profile settings. Uploaded files live in configured storage '
            '(Supabase bucket or UPLOAD_FOLDER) and are not included in this archive.\n'
        ))
    buffer.seek(0)
    return f'societyconnect_backup_{stamp}.zip', buffer
