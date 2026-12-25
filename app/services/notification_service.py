"""In-app notification helpers built on the existing billing_notifications table."""
import logging

from flask import url_for

from models import db, BillingNotification, User, Role

logger = logging.getLogger(__name__)


def notify_user(user_id, title, message, notification_type='General', link=None, bill_id=None, commit=True):
    """Create one in-app notification. Returns the notification or None."""
    if not user_id:
        return None
    try:
        notif = BillingNotification(
            user_id=user_id,
            bill_id=bill_id,
            title=title,
            message=message,
            notification_type=notification_type,
            link=(link or '')[:255] or None,
        )
        db.session.add(notif)
        if commit:
            db.session.commit()
        return notif
    except Exception:
        if commit:
            db.session.rollback()
        logger.exception("Could not create notification for user %s", user_id)
        return None


def notify_users(user_ids, title, message, notification_type='General', link=None, bill_id=None, commit=True):
    created = []
    for uid in sorted(set(uid for uid in user_ids if uid)):
        notif = notify_user(uid, title, message, notification_type=notification_type, link=link,
                            bill_id=bill_id, commit=False)
        if notif:
            created.append(notif)
    if commit:
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            logger.exception("Could not create bulk notifications")
            return []
    return created


def get_admin_user_ids():
    return [u.id for u in User.query.join(Role).filter(Role.name == 'Admin', User.status == 'Active').all()]


def get_security_user_ids():
    return [u.id for u in User.query.join(Role).filter(Role.name.in_(['Security', 'Admin']), User.status == 'Active').all()]


def get_active_user_ids():
    return [u.id for u in User.query.filter_by(status='Active').all()]


def resolve_notification_link(notification, user=None):
    """Choose the most useful destination for a notification."""
    if notification is None:
        return '#'
    if getattr(notification, 'link', None):
        return notification.link
    try:
        if user is not None and getattr(user, 'is_admin', False):
            if notification.notification_type in ('Payment Submitted',):
                return url_for('billing.verifications')
            return url_for('billing.admin_bills')
        if notification.bill_id and user is not None:
            from models.billing import BillAllocation
            alloc = BillAllocation.query.filter_by(bill_id=notification.bill_id, user_id=user.id).first()
            if alloc:
                return url_for('billing.allocation_detail', allocation_id=alloc.id)
        if notification.notification_type in ('Payment Verified', 'Payment Rejected', 'Payment Submitted'):
            return url_for('billing.my_bills')
    except Exception:
        pass
    return url_for('notifications.list_notifications') if 'notifications' in _blueprints() else '/notifications/'


def _blueprints():
    try:
        from flask import current_app
        return current_app.blueprints
    except Exception:
        return {}
