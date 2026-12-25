from flask import Blueprint, render_template, redirect, url_for, flash, request, abort
from flask_login import login_required, current_user

from utils.decorators import role_required
from utils.validators import safe_redirect_target
from utils.society_settings import get_society_settings
from services.visitor_service import VisitorService
from services.notification_service import notify_users, get_security_user_ids
from models import Visitor, Resident, Flat, Building

visitor_bp = Blueprint('visitor', __name__, url_prefix='/visitor')


@visitor_bp.route('/')
@login_required
@role_required('Admin', 'Security')
def list_visitors():
    status = request.args.get('status') or None
    query = (request.args.get('q') or '').strip()
    visitors = VisitorService.search_visitors(query=query or None, status=status)
    return render_template(
        'visitor/visitors.html',
        visitors=visitors,
        current_status=status,
        query=query,
        expected_count=len(VisitorService.get_expected_visitors()),
    )


@visitor_bp.route('/add', methods=['GET', 'POST'])
@login_required
@role_required('Admin', 'Security')
def add_visitor():
    flats = Flat.query.all()
    buildings = Building.query.all()
    if request.method == 'POST':
        name = request.form.get('name')
        phone = request.form.get('phone')
        country_code = request.form.get('country_code', '+91')
        full_phone = f"{country_code}{phone}"
        purpose = request.form.get('purpose')
        flat_id = request.form.get('flat_id')
        vehicle_number = request.form.get('vehicle_number')

        try:
            flat_id_int = int(flat_id)
        except (TypeError, ValueError):
            flash("Please choose the flat being visited.", 'danger')
            return render_template('visitor/add_visitor.html', flats=flats, buildings=buildings)

        visitor, error = VisitorService.log_visitor_entry(
            name=name,
            phone=full_phone,
            purpose=purpose,
            flat_id=flat_id_int,
            vehicle_number=vehicle_number,
            checked_in_by=current_user.id
        )

        if error:
            flash(error, 'danger')
        else:
            flash(f"Visitor entry logged for {visitor.name} (Flat {visitor.flat.flat_number if visitor.flat else ''}).", 'success')
            return redirect(safe_redirect_target(request.form.get('next'), url_for('dashboard.index'), request.host_url))

    return render_template('visitor/add_visitor.html', flats=flats, buildings=buildings)


@visitor_bp.route('/check-in/<int:visitor_id>', methods=['POST'])
@login_required
@role_required('Admin', 'Security')
def check_in_visitor(visitor_id):
    """One-tap check-in for a resident's pre-approved gate pass."""
    visitor, error = VisitorService.check_in_preapproved(visitor_id, security_user_id=current_user.id)
    if error and (not visitor or visitor.status != 'Checked-In'):
        flash(error, 'danger')
    elif visitor:
        flash(f"{visitor.name} checked in against gate pass {visitor.gate_pass_code or ''}.".strip(), 'success')
    fallback = url_for('visitor.list_visitors', status='Expected')
    return redirect(safe_redirect_target(request.form.get('next') or request.referrer, fallback, request.host_url))


@visitor_bp.route('/checkout/<int:visitor_id>', methods=['POST'])
@login_required
@role_required('Admin', 'Security')
def checkout_visitor(visitor_id):
    success, error = VisitorService.log_visitor_checkout(visitor_id)
    if not success:
        flash(error, 'danger')
    else:
        flash("Visitor checked out successfully.", 'success')
    return redirect(safe_redirect_target(request.form.get('next') or request.referrer, url_for('dashboard.index'), request.host_url))


@visitor_bp.route('/gate-pass/<int:visitor_id>')
@login_required
def gate_pass(visitor_id):
    """Printable / shareable gate pass with a scannable code for the guard."""
    from utils.qr import qr_data_uri
    visitor = Visitor.query.get_or_404(visitor_id)
    user = current_user
    is_owner = visitor.created_by_user_id == user.id
    is_flat_resident = bool(
        visitor.flat_id and Resident.query.filter_by(user_id=user.id, flat_id=visitor.flat_id).first()
    )
    if not (user.is_admin or user.is_security or is_owner or is_flat_resident):
        abort(403)

    settings = get_society_settings()
    pass_payload = (
        f"SocietyConnect gate pass {visitor.gate_pass_code or ''}\n"
        f"Visitor: {visitor.name}\nFlat: {visitor.flat.building.name if visitor.flat and visitor.flat.building else ''} - {visitor.flat.flat_number if visitor.flat else ''}\n"
        f"Expected: {visitor.expected_at.strftime('%d %b %Y, %I:%M %p') if visitor.expected_at else ''}\n"
        f"Society: {settings.get('society_name', '')}"
    )
    return render_template(
        'visitor/gate_pass.html',
        visitor=visitor,
        settings=settings,
        pass_qr=qr_data_uri(pass_payload),
        can_cancel=is_owner and visitor.status == 'Expected',
    )


@visitor_bp.route('/my')
@login_required
@role_required('Resident', 'Owner')
def my_gate_passes():
    """Resident's pre-approval desk: create gate passes and track expected visitors."""
    resident = Resident.query.filter_by(user_id=current_user.id).first()
    flat = resident.flat if resident else None
    passes = (
        Visitor.query
        .filter_by(created_by_user_id=current_user.id)
        .order_by(Visitor.id.desc())
        .limit(50)
        .all()
    )
    expected = [v for v in passes if v.status == 'Expected']
    history = [v for v in passes if v.status != 'Expected']
    return render_template(
        'visitor/my_gate_passes.html',
        flat=flat,
        resident=resident,
        expected=expected,
        history=history,
        today=__import__('datetime').date.today().isoformat(),
    )


@visitor_bp.route('/my/add', methods=['POST'])
@login_required
@role_required('Resident', 'Owner')
def create_gate_pass():
    resident = Resident.query.filter_by(user_id=current_user.id).first()
    if not resident or not resident.flat:
        flash("Your account is not linked to a flat yet. Contact the society office.", 'danger')
        return redirect(url_for('visitor.my_gate_passes'))

    country_code = (request.form.get('country_code') or '+91').strip()
    local_phone = (request.form.get('phone') or '').strip()
    full_phone = f"{country_code}{local_phone}"

    visitor, error = VisitorService.create_preapproval(
        name=request.form.get('name'),
        phone=full_phone,
        purpose=request.form.get('purpose'),
        flat_id=resident.flat_id,
        expected_at=request.form.get('expected_at'),
        vehicle_number=request.form.get('vehicle_number'),
        created_by_user_id=current_user.id,
    )
    if error:
        flash(error, 'danger')
        return redirect(url_for('visitor.my_gate_passes'))

    try:
        notify_users(
            get_security_user_ids(),
            f"New gate pass {visitor.gate_pass_code}",
            f"{visitor.name} is expected at Flat {resident.flat.flat_number} ({visitor.purpose}) "
            f"{'on ' + visitor.expected_at.strftime('%d %b, %I:%M %p') if visitor.expected_at else ''}.",
            notification_type='Visitor',
            link=url_for('visitor.gate_pass', visitor_id=visitor.id),
        )
    except Exception:
        pass

    flash(
        f"Gate pass created for {visitor.name}. Code {visitor.gate_pass_code} — share it with your visitor; security can check them in with one tap.",
        'success',
    )
    return redirect(url_for('visitor.my_gate_passes'))


@visitor_bp.route('/preapprove/<int:visitor_id>/cancel', methods=['POST'])
@login_required
@role_required('Resident', 'Owner', 'Admin')
def cancel_gate_pass(visitor_id):
    visitor = Visitor.query.get_or_404(visitor_id)
    if not current_user.is_admin and visitor.created_by_user_id != current_user.id:
        abort(403)
    success, message = VisitorService.cancel_preapproval(visitor_id, user=current_user, is_admin=current_user.is_admin)
    flash(message, 'success' if success else 'danger')
    return redirect(url_for('visitor.my_gate_passes'))
