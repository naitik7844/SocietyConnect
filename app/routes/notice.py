import uuid
from datetime import date, datetime

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename

from utils.decorators import role_required
from utils.storage import save_upload, StorageError
from services.notification_service import notify_users, get_active_user_ids
from models import db, Notice, NoticeRead

notice_bp = Blueprint('notice', __name__, url_prefix='/notice')

NOTICE_UPLOAD_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'pdf'}


@notice_bp.route('/')
@login_required
def list_notices():
    notices = Notice.query.order_by(
        Notice.is_pinned.desc(), Notice.created_at.desc(), Notice.id.desc()
    ).all()
    today = date.today()
    show_expired = request.args.get('show') == 'expired' and current_user.is_admin
    if not current_user.is_admin:
        notices = [n for n in notices if not n.expiry_date or n.expiry_date >= today]

    notice_ids = [n.id for n in notices]
    read_ids = set()
    if notice_ids:
        read_ids = {
            row.notice_id for row in NoticeRead.query.filter(
                NoticeRead.user_id == current_user.id,
                NoticeRead.notice_id.in_(notice_ids),
            ).all()
        }

    return render_template(
        'notice/notices.html',
        notices=notices,
        read_ids=read_ids,
        today=today,
        show_expired=show_expired,
    )


@notice_bp.route('/read/<int:notice_id>', methods=['GET', 'POST'])
@login_required
def read_notice(notice_id):
    """Mark a single notice as read, then jump to it on the notice board."""
    notice = Notice.query.get(notice_id)
    if notice:
        existing = NoticeRead.query.filter_by(notice_id=notice.id, user_id=current_user.id).first()
        if not existing:
            try:
                db.session.add(NoticeRead(notice_id=notice.id, user_id=current_user.id))
                db.session.commit()
            except Exception:
                db.session.rollback()
    return redirect(url_for('notice.list_notices') + f'#notice-{notice_id}')


@notice_bp.route('/read-all', methods=['POST'])
@login_required
def read_all_notices():
    notice_ids = [n.id for n in Notice.query.all()]
    if notice_ids:
        already = {
            row.notice_id for row in NoticeRead.query.filter(
                NoticeRead.user_id == current_user.id,
                NoticeRead.notice_id.in_(notice_ids),
            ).all()
        }
        try:
            for nid in notice_ids:
                if nid not in already:
                    db.session.add(NoticeRead(notice_id=nid, user_id=current_user.id))
            db.session.commit()
            flash("All announcements marked as read.", 'success')
        except Exception:
            db.session.rollback()
            flash("Announcements could not be updated. Please try again.", 'danger')
    return redirect(url_for('notice.list_notices'))


@notice_bp.route('/add', methods=['GET', 'POST'])
@login_required
@role_required('Admin')
def add_notice():
    if request.method == 'POST':
        title = (request.form.get('title') or '').strip()
        content = (request.form.get('content') or '').strip()
        expiry_date_str = (request.form.get('expiry_date') or '').strip()
        is_pinned = bool(request.form.get('is_pinned'))

        if not title or not content:
            flash("Title and content are required.", 'warning')
            return render_template('notice/add_notice.html')

        expiry_date = None
        if expiry_date_str:
            try:
                expiry_date = datetime.strptime(expiry_date_str, '%Y-%m-%d').date()
            except ValueError:
                flash("Expiry date must be a valid date.", 'warning')
                return render_template('notice/add_notice.html')

        attachment_path = None
        upload = request.files.get('attachment')
        if upload and upload.filename:
            filename = secure_filename(upload.filename)
            ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
            if ext not in NOTICE_UPLOAD_EXTENSIONS:
                flash("Attachments must be PNG, JPG, GIF, WEBP or PDF files.", 'warning')
                return render_template('notice/add_notice.html')
            rel_path = f"notices/{uuid.uuid4().hex[:10]}_{filename}"
            try:
                save_upload(upload, rel_path)
                attachment_path = rel_path
            except StorageError:
                flash("Attachment could not be uploaded. Please try again.", 'danger')
                return render_template('notice/add_notice.html')

        try:
            notice = Notice(
                title=title,
                content=content,
                created_by_user_id=current_user.id,
                expiry_date=expiry_date,
                attachment_path=attachment_path,
                is_pinned=is_pinned,
            )
            db.session.add(notice)
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            flash(f"Error publishing notice: {str(e)}", 'danger')
            return render_template('notice/add_notice.html')

        try:
            recipients = [uid for uid in get_active_user_ids() if uid != current_user.id]
            notify_users(
                recipients,
                f"New announcement: {notice.title[:90]}",
                f"{current_user.username} posted: {notice.content[:150]}",
                notification_type='Notice',
                link=url_for('notice.read_notice', notice_id=notice.id),
            )
        except Exception:
            pass

        flash("Notice published successfully!" + (" It is pinned to the top of the notice board." if is_pinned else ""), 'success')
        return redirect(url_for('notice.list_notices'))

    return render_template('notice/add_notice.html')


@notice_bp.route('/pin/<int:notice_id>', methods=['POST'])
@login_required
@role_required('Admin')
def toggle_pin(notice_id):
    notice = Notice.query.get(notice_id)
    if not notice:
        flash("Notice not found.", 'danger')
        return redirect(url_for('notice.list_notices'))
    try:
        notice.is_pinned = not bool(notice.is_pinned)
        db.session.commit()
        flash("Notice pinned to the top." if notice.is_pinned else "Notice unpinned.", 'success')
    except Exception:
        db.session.rollback()
        flash("Notice could not be updated. Please try again.", 'danger')
    return redirect(url_for('notice.list_notices'))


@notice_bp.route('/delete/<int:notice_id>', methods=['POST'])
@login_required
@role_required('Admin')
def delete_notice(notice_id):
    notice = Notice.query.get(notice_id)
    if not notice:
        flash("Notice not found.", 'danger')
        return redirect(url_for('notice.list_notices'))

    try:
        db.session.delete(notice)
        db.session.commit()
        flash("Notice deleted successfully.", 'success')
    except Exception as e:
        db.session.rollback()
        flash(f"Error deleting notice: {str(e)}", 'danger')

    return redirect(url_for('notice.list_notices'))
