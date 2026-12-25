from flask import Blueprint, render_template, redirect, url_for, flash, request, abort
from flask_login import login_required, current_user
from utils.decorators import role_required
from utils.validators import safe_redirect_target
from services.complaint_service import ComplaintService
from models import Resident, Staff, Complaint

complaint_bp = Blueprint('complaint', __name__, url_prefix='/complaint')


def _is_staff_user():
    return bool(current_user.role and current_user.role.name == 'Staff')


@complaint_bp.route('/')
@login_required
def list_complaints():
    status = request.args.get('status')
    if _is_staff_user():
        return redirect(url_for('complaint.my_jobs', status=status) if status else url_for('complaint.my_jobs'))
    if current_user.is_admin:
        complaints = ComplaintService.get_all_complaints(status=status)
        # Fetch strictly category-eligible staff for each complaint
        staff_by_complaint = {c.id: ComplaintService.get_staff_for_complaint(c.category) for c in complaints}
        return render_template(
            'complaint/complaints.html',
            complaints=complaints,
            staff_by_complaint=staff_by_complaint,
            current_status=status
        )
    else:
        complaints = ComplaintService.get_complaints_by_user(current_user.id, status=status)
        return render_template('complaint/complaints.html', complaints=complaints, current_status=status)


@complaint_bp.route('/my-jobs')
@login_required
def my_jobs():
    """Staff workspace: tickets assigned to the logged-in staff member."""
    if not (current_user.is_admin or _is_staff_user()):
        abort(403)
    status = request.args.get('status') or None
    staff = current_user.staff
    if current_user.is_admin and not staff:
        # Admins without a staff record see every open job so they can follow up.
        complaints = [c for c in ComplaintService.get_all_complaints(status=status) if c.status != 'Resolved' or status == 'Resolved']
    elif staff:
        complaints = ComplaintService.get_my_jobs(staff.id, status=status)
    else:
        complaints = []

    summary = {
        'assigned': len([c for c in complaints if c.status == 'Assigned']),
        'in_progress': len([c for c in complaints if c.status == 'In Progress']),
        'reopened': len([c for c in complaints if c.status == 'Reopened']),
        'resolved': len([c for c in complaints if c.status == 'Resolved']),
    }
    return render_template(
        'complaint/my_jobs.html',
        complaints=complaints,
        current_status=status,
        staff=staff,
        summary=summary,
    )


@complaint_bp.route('/<int:complaint_id>')
@complaint_bp.route('/view/<int:complaint_id>')
@login_required
def view_complaint(complaint_id):
    complaint = ComplaintService.get_complaint_by_id(complaint_id)
    if not complaint:
        flash("Complaint ticket not found.", 'danger')
        return redirect(url_for('complaint.list_complaints'))

    # Strict privacy and ownership enforcement
    if not ComplaintService.can_user_view_complaint(complaint, current_user):
        flash("You are not authorized to view this complaint ticket or staff contact details.", 'danger')
        return redirect(url_for('complaint.list_complaints')), 403

    eligible_info = None
    if current_user.is_admin:
        eligible_info = ComplaintService.get_staff_for_complaint(complaint.category)

    is_assigned_staff = ComplaintService.is_assigned_staff_user(complaint, current_user)
    can_manage = current_user.is_admin or is_assigned_staff

    return render_template(
        'complaint/complaint_detail.html',
        complaint=complaint,
        eligible_info=eligible_info,
        is_assigned_staff=is_assigned_staff,
        can_manage=can_manage,
        can_rate=(
            complaint.created_by_user_id == current_user.id
            and complaint.status == 'Resolved'
            and not complaint.satisfaction_rating
        ),
    )


@complaint_bp.route('/add', methods=['GET', 'POST'])
@login_required
@role_required('Resident', 'Owner')
def add_complaint():
    resident = Resident.query.filter_by(user_id=current_user.id).first()
    if not resident:
        flash("You are not registered to a flat to file a complaint.", 'danger')
        return redirect(url_for('dashboard.index'))

    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        category = request.form.get('category')

        complaint, error = ComplaintService.file_complaint(
            title=title,
            description=description,
            category=category,
            flat_id=resident.flat_id,
            created_by_user_id=current_user.id
        )

        if error:
            flash(error, 'danger')
        else:
            photo = request.files.get('photo') or request.files.get('attachment')
            if photo and photo.filename:
                _attachment, attach_error = ComplaintService.add_attachment(
                    complaint.id, photo, uploaded_by_user_id=current_user.id
                )
                if attach_error:
                    flash(f"Complaint filed, but the photo could not be attached: {attach_error}", 'warning')
                else:
                    flash("Complaint ticket submitted with photo!", 'success')
            else:
                flash("Complaint ticket submitted successfully!", 'success')
            return redirect(url_for('complaint.view_complaint', complaint_id=complaint.id))

    return render_template('complaint/add_complaint.html')


@complaint_bp.route('/assign/<int:complaint_id>', methods=['POST'])
@login_required
@role_required('Admin')
def assign_complaint(complaint_id):
    staff_id = request.form.get('staff_id')
    if not staff_id:
        flash("Please select an eligible staff member.", 'warning')
        return redirect(safe_redirect_target(request.referrer, url_for('complaint.list_complaints'), request.host_url))

    try:
        parsed_staff_id = int(staff_id)
    except (ValueError, TypeError):
        flash("Invalid staff selection.", 'warning')
        return redirect(safe_redirect_target(request.referrer, url_for('complaint.list_complaints'), request.host_url))

    success, message = ComplaintService.assign_complaint(complaint_id, parsed_staff_id, admin_user_id=current_user.id)
    if not success:
        flash(message, 'danger')
    else:
        flash(message, 'success')

    next_url = safe_redirect_target(request.form.get('next') or request.referrer, url_for('complaint.list_complaints'), request.host_url)
    return redirect(next_url)


@complaint_bp.route('/start/<int:complaint_id>', methods=['POST'])
@login_required
def start_complaint(complaint_id):
    complaint = ComplaintService.get_complaint_by_id(complaint_id)
    if not complaint:
        flash("Complaint not found.", 'danger')
        return redirect(url_for('complaint.list_complaints'))

    # Only admins or the staff member assigned to this ticket can start work.
    if not (current_user.is_admin or ComplaintService.is_assigned_staff_user(complaint, current_user)):
        abort(403)

    notes = request.form.get('notes')
    success, message = ComplaintService.mark_in_progress(complaint_id, admin_user_id=current_user.id, notes=notes)
    if not success:
        flash(message, 'danger')
    else:
        flash(message, 'success')

    fallback = url_for('complaint.my_jobs') if _is_staff_user() else url_for('complaint.list_complaints')
    next_url = safe_redirect_target(request.form.get('next') or request.referrer, fallback, request.host_url)
    return redirect(next_url)


@complaint_bp.route('/resolve/<int:complaint_id>', methods=['POST'])
@login_required
def resolve_complaint(complaint_id):
    complaint = ComplaintService.get_complaint_by_id(complaint_id)
    if not complaint:
        flash("Complaint not found.", 'danger')
        return redirect(url_for('complaint.list_complaints'))

    # Strict authorization: Only Admin or authorized owner/tenant for this complaint
    if not ComplaintService.can_user_manage_complaint(complaint, current_user):
        flash("You are not authorized to resolve this complaint.", 'danger')
        return redirect(url_for('complaint.list_complaints')), 403

    resolution_notes = request.form.get('resolution_notes')
    success, message = ComplaintService.resolve_complaint(complaint_id, resolution_notes, resolved_by_user_id=current_user.id)
    if not success:
        flash(message, 'danger')
    else:
        flash(message, 'success')
        proof = request.files.get('resolution_proof') or request.files.get('resolution_photo')
        if proof and proof.filename:
            _attachment, proof_error = ComplaintService.add_attachment(
                complaint.id, proof, uploaded_by_user_id=current_user.id, is_resolution_proof=True
            )
            if proof_error:
                flash(f"Ticket resolved, but the proof photo could not be uploaded: {proof_error}", 'warning')
            else:
                flash("Resolution proof photo attached.", 'success')

    next_url = safe_redirect_target(request.form.get('next') or request.referrer, url_for('complaint.view_complaint', complaint_id=complaint.id), request.host_url)
    return redirect(next_url)


@complaint_bp.route('/reopen/<int:complaint_id>', methods=['POST'])
@login_required
def reopen_complaint(complaint_id):
    complaint = ComplaintService.get_complaint_by_id(complaint_id)
    if not complaint:
        flash("Complaint ticket not found.", 'danger')
        return redirect(url_for('complaint.list_complaints'))

    # Verify authorization (Admin or authorized resident/owner)
    if not ComplaintService.can_user_view_complaint(complaint, current_user):
        flash("You are not authorized to reopen this complaint.", 'danger')
        return redirect(url_for('complaint.list_complaints')), 403

    reason = request.form.get('reason')
    success, message = ComplaintService.reopen_complaint(complaint_id, reason=reason, user_id=current_user.id)
    if not success:
        flash(message, 'danger')
    else:
        flash(message, 'success')

    next_url = safe_redirect_target(request.form.get('next') or request.referrer, url_for('complaint.view_complaint', complaint_id=complaint.id), request.host_url)
    return redirect(next_url)


@complaint_bp.route('/<int:complaint_id>/comment', methods=['POST'])
@login_required
def add_comment(complaint_id):
    complaint = ComplaintService.get_complaint_by_id(complaint_id)
    if not complaint:
        flash("Complaint ticket not found.", 'danger')
        return redirect(url_for('complaint.list_complaints'))

    if not ComplaintService.can_user_view_complaint(complaint, current_user):
        flash("You are not authorized to comment on this complaint.", 'danger')
        return redirect(url_for('complaint.list_complaints')), 403

    _comment, error = ComplaintService.add_comment(
        complaint.id, current_user.id, request.form.get('message')
    )
    if error:
        flash(error, 'danger')
    else:
        flash("Comment posted.", 'success')

    return redirect(url_for('complaint.view_complaint', complaint_id=complaint.id) + '#comments')


@complaint_bp.route('/<int:complaint_id>/attachment', methods=['POST'])
@login_required
def add_attachment(complaint_id):
    complaint = ComplaintService.get_complaint_by_id(complaint_id)
    if not complaint:
        flash("Complaint ticket not found.", 'danger')
        return redirect(url_for('complaint.list_complaints'))

    if not ComplaintService.can_user_view_complaint(complaint, current_user):
        flash("You are not authorized to add attachments to this complaint.", 'danger')
        return redirect(url_for('complaint.list_complaints')), 403

    upload = request.files.get('attachment') or request.files.get('photo')
    wants_proof = bool(request.form.get('is_resolution_proof')) and (
        current_user.is_admin or ComplaintService.is_assigned_staff_user(complaint, current_user)
    )
    _attachment, error = ComplaintService.add_attachment(
        complaint.id,
        upload,
        uploaded_by_user_id=current_user.id,
        is_resolution_proof=wants_proof,
    )
    if error:
        flash(error, 'danger')
    else:
        flash("Resolution proof uploaded." if wants_proof else "Attachment uploaded.", 'success')

    return redirect(url_for('complaint.view_complaint', complaint_id=complaint.id) + '#attachments')


@complaint_bp.route('/<int:complaint_id>/rate', methods=['POST'])
@login_required
def rate_complaint(complaint_id):
    complaint = ComplaintService.get_complaint_by_id(complaint_id)
    if not complaint:
        flash("Complaint ticket not found.", 'danger')
        return redirect(url_for('complaint.list_complaints'))

    if complaint.created_by_user_id != current_user.id:
        flash("Only the resident who filed this complaint can rate the resolution.", 'danger')
        return redirect(url_for('complaint.list_complaints')), 403

    success, message = ComplaintService.rate_complaint(
        complaint.id,
        current_user.id,
        request.form.get('rating'),
        request.form.get('feedback'),
    )
    flash(message, 'success' if success else 'danger')
    return redirect(url_for('complaint.view_complaint', complaint_id=complaint.id) + '#rating')
