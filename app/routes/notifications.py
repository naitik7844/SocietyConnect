from datetime import datetime

from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user

from models import db, BillingNotification
from services.notification_service import resolve_notification_link

notifications_bp = Blueprint('notifications', __name__, url_prefix='/notifications')


def _own_notification(notification_id):
    return BillingNotification.query.filter_by(id=notification_id, user_id=current_user.id).first()


@notifications_bp.route('/')
@login_required
def list_notifications():
    notifications = (
        BillingNotification.query
        .filter_by(user_id=current_user.id)
        .order_by(BillingNotification.created_at.desc(), BillingNotification.id.desc())
        .limit(200)
        .all()
    )
    items = [
        {
            'notification': n,
            'link': resolve_notification_link(n, current_user),
            'type': n.notification_type or 'General',
        }
        for n in notifications
    ]
    unread = sum(1 for n in notifications if not n.is_read)
    return render_template('notifications/list.html', items=items, unread_count=unread)


@notifications_bp.route('/<int:notification_id>/open')
@login_required
def open_notification(notification_id):
    """Mark a notification as read and send the user to its destination."""
    n = _own_notification(notification_id)
    if not n:
        flash("Notification not found.", 'danger')
        return redirect(url_for('notifications.list_notifications'))
    if not n.is_read:
        n.is_read = True
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
    target = resolve_notification_link(n, current_user)
    if target and target.startswith('/'):
        return redirect(target)
    return redirect(url_for('notifications.list_notifications'))


@notifications_bp.route('/read-all', methods=['POST'])
@login_required
def read_all():
    try:
        BillingNotification.query.filter_by(user_id=current_user.id, is_read=False).update(
            {'is_read': True}
        )
        db.session.commit()
        flash("All notifications marked as read.", 'success')
    except Exception:
        db.session.rollback()
        flash("Notifications could not be updated. Please try again.", 'danger')
    return redirect(request.referrer or url_for('notifications.list_notifications'))


@notifications_bp.route('/<int:notification_id>/delete', methods=['POST'])
@login_required
def delete_notification(notification_id):
    n = _own_notification(notification_id)
    if not n:
        flash("Notification not found.", 'danger')
        return redirect(url_for('notifications.list_notifications'))
    try:
        db.session.delete(n)
        db.session.commit()
        flash("Notification removed.", 'info')
    except Exception:
        db.session.rollback()
        flash("Notification could not be removed.", 'danger')
    return redirect(url_for('notifications.list_notifications'))


@notifications_bp.route('/unread-count')
@login_required
def unread_count():
    """Lightweight JSON endpoint used by the navbar bell to refresh its badge."""
    count = BillingNotification.query.filter_by(user_id=current_user.id, is_read=False).count()
    return jsonify({'count': count, 'checked_at': datetime.utcnow().isoformat()})
