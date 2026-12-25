from datetime import date
from decimal import Decimal
from io import BytesIO

from flask import Blueprint, render_template, redirect, url_for, send_file, abort
from flask_login import login_required, current_user

from models import (
    db, Resident, Visitor, Complaint, Notice, NoticeRead, Vehicle, User, Flat,
    Building, Staff, Bill, BillPayment, Role,
)
from services.billing_service import BillingService
from services.visitor_service import VisitorService
from services.complaint_service import ComplaintService
from utils.decorators import role_required
from utils.society_settings import has_custom_society_profile
from utils.email import email_configured
from utils.exports import export_csv, build_backup_zip

dashboard_bp = Blueprint('dashboard', __name__, url_prefix='/dashboard')


def _active_notices(limit=6):
    today = date.today()
    notices = Notice.query.order_by(
        Notice.is_pinned.desc(), Notice.created_at.desc(), Notice.id.desc()
    ).all()
    return [n for n in notices if not n.expiry_date or n.expiry_date >= today][:limit]


@dashboard_bp.route('/')
@login_required
def index():
    if current_user.is_admin:
        active_complaints = Complaint.query.filter(Complaint.status != 'Resolved').all()
        overdue_count = sum(1 for c in active_complaints if c.is_overdue)
        billing_kpis = BillingService.get_admin_kpis()

        stats = {
            'total_residents': Resident.query.count(),
            'active_visitors': Visitor.query.filter_by(status='Checked-In').count(),
            'expected_visitors': Visitor.query.filter_by(status='Expected').count(),
            'pending_complaints': Complaint.query.filter(Complaint.status.in_(['Pending', 'Reopened'])).count(),
            'overdue_complaints': overdue_count,
            'total_vehicles': Vehicle.query.count(),
            'total_staff': Staff.query.count(),
            'pending_verifications': BillPayment.query.filter_by(status='Pending Verification').count(),
            'total_outstanding': billing_kpis['total_outstanding'],
            'total_bills': billing_kpis['total_bills'],
        }

        recent_complaints = Complaint.query.order_by(Complaint.created_at.desc()).limit(5).all()
        recent_notices = Notice.query.order_by(Notice.created_at.desc()).limit(5).all()
        recent_visitors = Visitor.query.order_by(Visitor.id.desc()).limit(6).all()

        has_bills = stats['total_bills'] > 0
        setup_steps = [
            {
                'label': 'Add your society profile & payment details',
                'description': 'Name, UPI ID, bank account and office timings shown on bills and receipts.',
                'url': url_for('billing.settings'),
                'cta': 'Open settings',
                'done': has_custom_society_profile(),
            },
            {
                'label': 'Register residents and flats',
                'description': 'Add owners and tenants so bills and gate passes reach the right people.',
                'url': url_for('resident.list_residents'),
                'cta': 'Manage residents',
                'done': stats['total_residents'] > 0,
            },
            {
                'label': 'Add your service staff',
                'description': 'Plumbing, electrical, security and cleaning staff can be assigned complaints.',
                'url': url_for('staff.list_staff'),
                'cta': 'Manage staff',
                'done': stats['total_staff'] > 0,
            },
            {
                'label': 'Create your first bill',
                'description': 'Generate a single bill or bill many flats together for monthly maintenance.',
                'url': url_for('billing.bulk_bills') if stats['total_bills'] == 0 else url_for('billing.admin_bills'),
                'cta': 'Bulk bill flats' if stats['total_bills'] == 0 else 'Open bills',
                'done': has_bills,
            },
            {
                'label': 'Publish an announcement',
                'description': 'Notices appear on every resident dashboard with optional attachment and expiry.',
                'url': url_for('notice.add_notice'),
                'cta': 'Add notice',
                'done': Notice.query.count() > 0,
            },
            {
                'label': 'Turn on optional email notifications',
                'description': 'Add RESEND_API_KEY (or BREVO_API_KEY) and EMAIL_FROM to email bills and receipts.',
                'url': url_for('billing.settings'),
                'cta': 'Email status',
                'done': email_configured(),
            },
        ]
        setup_done = sum(1 for step in setup_steps if step['done'])
        setup_complete = setup_done == len(setup_steps)

        return render_template(
            'dashboard/admin_dashboard.html',
            stats=stats,
            recent_complaints=recent_complaints,
            recent_notices=recent_notices,
            recent_visitors=recent_visitors,
            setup_steps=setup_steps,
            setup_done=setup_done,
            setup_total=len(setup_steps),
            setup_complete=setup_complete,
            show_setup=not setup_complete,
        )

    elif current_user.is_security:
        expected_today = VisitorService.get_expected_today()
        today_start = date.today()
        all_visitors = VisitorService.get_all_visitors()
        today_visitors = [v for v in all_visitors if v.check_in_time and v.check_in_time.date() == today_start]

        stats = {
            'active_visitors': Visitor.query.filter_by(status='Checked-In').count(),
            'total_today': len(today_visitors),
            'expected_today': len(expected_today),
        }

        active_visitors = VisitorService.get_active_visitors()
        flats = Flat.query.all()
        buildings = Building.query.all()

        return render_template(
            'dashboard/security_dashboard.html',
            stats=stats,
            active_visitors=active_visitors,
            expected_today=expected_today,
            flats=flats,
            buildings=buildings,
        )

    elif current_user.is_resident:
        resident = Resident.query.filter_by(user_id=current_user.id).first()
        flat = resident.flat if resident else None

        allocations = BillingService.get_resident_allocations(current_user.id)
        kpis = BillingService.get_resident_kpis(current_user.id)
        unpaid_allocations = BillingService.get_unpaid_allocations(current_user.id)
        total_due = round(sum((float(a.balance_due) for a in unpaid_allocations), 0.0), 2)
        next_due_bill = unpaid_allocations[0].bill if unpaid_allocations else None

        complaint_query = Complaint.query.filter(Complaint.created_by_user_id == current_user.id)
        if flat is not None:
            complaint_query = Complaint.query.filter(
                db.or_(Complaint.created_by_user_id == current_user.id, Complaint.flat_id == flat.id)
            )
        complaints = complaint_query.order_by(Complaint.created_at.desc()).limit(6).all()
        open_complaints = sum(1 for c in complaints if c.status != 'Resolved')

        notices = _active_notices(6)
        read_notice_ids = set()
        notice_ids = [n.id for n in notices]
        if notice_ids:
            read_notice_ids = {
                row.notice_id for row in NoticeRead.query.filter(
                    NoticeRead.user_id == current_user.id,
                    NoticeRead.notice_id.in_(notice_ids),
                ).all()
            }

        gate_passes = Visitor.query.filter_by(
            created_by_user_id=current_user.id, status='Expected'
        ).order_by(Visitor.expected_at.asc(), Visitor.id.desc()).all()

        stats = {
            'flat_number': flat.flat_number if flat else '—',
            'building_name': flat.building.name if flat and flat.building else society_settings_name(),
            'occupancy_status': flat.occupancy_status if flat else '—',
            'unpaid_bills_count': len(unpaid_allocations),
            'pending_complaints_count': open_complaints,
            'total_due': total_due,
            'total_paid': kpis['total_paid'],
            'next_due_date': next_due_bill.due_date if next_due_bill else None,
            'expected_visitors': len(gate_passes),
        }

        return render_template(
            'dashboard/resident_dashboard.html',
            resident=resident,
            flat=flat,
            stats=stats,
            kpis=kpis,
            allocations=allocations[:6],
            unpaid_allocations=unpaid_allocations,
            total_due=total_due,
            next_due_bill=next_due_bill,
            complaints=complaints,
            notices=notices,
            read_notice_ids=read_notice_ids,
            gate_passes=gate_passes,
        )

    elif current_user.role and current_user.role.name == 'Staff':
        return redirect(url_for('complaint.my_jobs'))

    return redirect(url_for('auth.login'))


def society_settings_name():
    try:
        from utils.society_settings import get_society_settings
        return get_society_settings().get('society_name', 'SocietyConnect')
    except Exception:
        return 'SocietyConnect'


# -----------------------------------------------------------------------------
# Admin data exports & backup
# -----------------------------------------------------------------------------
@dashboard_bp.route('/exports')
@login_required
@role_required('Admin')
def exports():
    from models import BillAllocation
    from utils.exports import EXPORTERS
    export_list = [
        {'kind': 'residents', 'filename': EXPORTERS['residents'][0], 'label': 'Residents', 'count': Resident.query.count(), 'description': 'All resident accounts with flat, contact and occupancy details.'},
        {'kind': 'visitors', 'filename': EXPORTERS['visitors'][0], 'label': 'Visitors & gate passes', 'count': Visitor.query.count(), 'description': 'Visitor log including pre-approvals, gate codes and timings.'},
        {'kind': 'complaints', 'filename': EXPORTERS['complaints'][0], 'label': 'Complaints', 'count': Complaint.query.count(), 'description': 'Complaints with status, assigned staff, resolution notes and satisfaction ratings.'},
        {'kind': 'payments', 'filename': EXPORTERS['payments'][0], 'label': 'Payments & receipts', 'count': BillPayment.query.count(), 'description': 'Every payment submission with method, reference, status and receipt number.'},
        {'kind': 'allocations', 'filename': EXPORTERS['allocations'][0], 'label': 'Bill allocations', 'count': BillAllocation.query.count(), 'description': 'Per-resident bill shares with paid amount, late fees, balance and due date.'},
    ]
    return render_template('dashboard/exports.html', export_list=export_list)


@dashboard_bp.route('/export/<kind>')
@login_required
@role_required('Admin')
def export_download(kind):
    filename, content = export_csv(kind)
    if filename is None:
        abort(404)
    return send_file(
        BytesIO(content.encode('utf-8')),
        mimetype='text/csv; charset=utf-8',
        as_attachment=True,
        download_name=filename,
    )


@dashboard_bp.route('/backup')
@login_required
@role_required('Admin')
def backup_download():
    filename, buffer = build_backup_zip()
    return send_file(
        buffer,
        mimetype='application/zip',
        as_attachment=True,
        download_name=filename,
    )
