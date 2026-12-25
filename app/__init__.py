import os
import sys
import tempfile
from datetime import date, datetime

from flask import Flask, render_template, redirect, url_for, abort, Response, jsonify, send_from_directory, make_response
from flask_login import LoginManager, current_user, login_required
from flask_wtf.csrf import CSRFProtect

# Ensure root and app directories are in sys.path
current_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(current_dir)
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from config import Config
from models.db import db
from models.user import User
from utils.storage import load_upload

# Import Blueprints
from routes.home import home_bp
from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.resident import resident_bp
from routes.visitor import visitor_bp
from routes.complaint import complaint_bp
from routes.maintenance import maintenance_bp
from routes.notice import notice_bp
from routes.vehicle import vehicle_bp
from routes.staff import staff_bp
from routes.billing import billing_bp
from routes.notifications import notifications_bp


def _init_monitoring(app):
    """Opt-in Sentry error monitoring. Safe no-op when SENTRY_DSN is absent."""
    dsn = (app.config.get('SENTRY_DSN') or '').strip()
    if not dsn or app.config.get('TESTING'):
        return
    try:
        import sentry_sdk
        sentry_sdk.init(
            dsn=dsn,
            traces_sample_rate=0.1,
            environment=os.environ.get('VERCEL_ENV', os.environ.get('FLASK_ENV', 'production')),
            send_default_pii=False,
        )
        app.logger.info("Sentry error monitoring enabled.")
    except Exception as exc:  # pragma: no cover - monitoring must never break boot
        app.logger.warning("Sentry could not be initialised: %s", exc)


def create_app(config_class=Config):
    """
    Application Factory Pattern for SocietyConnect.
    Initializes Flask application, configuration, extensions, blueprints, and error handlers.
    """
    app = Flask(
        __name__,
        template_folder='templates',
        static_folder='static'
    )
    app.config.from_object(config_class)

    # Fail fast outside development/testing if no real SECRET_KEY is configured.
    if not app.config.get('TESTING') and not app.config.get('SECRET_KEY'):
        raise RuntimeError(
            "SECRET_KEY environment variable is not set. "
            "Configure a strong, unique SECRET_KEY before starting SocietyConnect."
        )

    # Ensure Upload Folder exists safely without failing on read-only filesystems (e.g., Vercel /var/task)
    upload_folder = app.config.get('UPLOAD_FOLDER')
    if upload_folder:
        try:
            os.makedirs(upload_folder, exist_ok=True)
        except (OSError, PermissionError) as e:
            # Fallback to temp directory if specified location is read-only
            fallback_dir = os.path.join(tempfile.gettempdir(), 'society_connect_uploads')
            try:
                os.makedirs(fallback_dir, exist_ok=True)
                app.config['UPLOAD_FOLDER'] = fallback_dir
            except Exception as fb_err:
                app.logger.warning(
                    f"Unable to create upload folder '{upload_folder}': {e}. "
                    f"Fallback to '{fallback_dir}' also failed: {fb_err}"
                )
                app.config['UPLOAD_FOLDER'] = tempfile.gettempdir()

    _init_monitoring(app)

    # Initialize extensions
    db.init_app(app)

    # CSRF protection for all state-changing requests (disabled in TestConfig)
    csrf = CSRFProtect()
    csrf.init_app(app)

    # Configure Login Manager
    login_manager = LoginManager()
    login_manager.login_view = 'auth.login'
    login_manager.login_message_category = 'warning'
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # -------------------------------------------------------------------------
    # Jinja helpers: Indian currency/date formatting, cache-busted assets, share links
    # -------------------------------------------------------------------------
    from utils.formatting import format_inr, format_date_in, whatsapp_share_url

    def _asset(filename):
        version = app.config.get('ASSET_VERSION', '1')
        try:
            return url_for('static', filename=filename, v=version)
        except RuntimeError:
            return f'/static/{filename}?v={version}'

    app.jinja_env.filters['inr'] = format_inr
    app.jinja_env.filters['inr_plain'] = lambda value: format_inr(value, symbol=False)
    app.jinja_env.filters['date_in'] = format_date_in
    app.jinja_env.filters['wa_share'] = whatsapp_share_url
    app.jinja_env.globals['asset_url'] = _asset

    # -------------------------------------------------------------------------
    # Global template context: notification bell, nav badges, society profile
    # -------------------------------------------------------------------------
    @app.context_processor
    def inject_globals():
        from models import BillingNotification, BillPayment, Complaint, Visitor, Staff
        from services.notification_service import resolve_notification_link
        from utils.society_settings import get_society_settings

        ctx = {
            'asset_version': app.config.get('ASSET_VERSION', '1'),
            'demo_mode': bool(app.config.get('DEMO_MODE')),
            'current_year': datetime.utcnow().year,
            'now_date': date.today(),
            'unread_notifications_count': 0,
            'recent_notifications': [],
            'pending_verifications_count': 0,
            'nav_badges': {},
            'society_settings': {},
        }
        try:
            ctx['society_settings'] = get_society_settings()
        except Exception:
            ctx['society_settings'] = {}

        if current_user.is_authenticated:
            try:
                unread_count = BillingNotification.query.filter_by(
                    user_id=current_user.id, is_read=False
                ).count()
                ctx['unread_notifications_count'] = unread_count
                recent = (
                    BillingNotification.query
                    .filter_by(user_id=current_user.id)
                    .order_by(BillingNotification.created_at.desc(), BillingNotification.id.desc())
                    .limit(6)
                    .all()
                )
                ctx['recent_notifications'] = [
                    {'n': n, 'link': resolve_notification_link(n, current_user)}
                    for n in recent
                ]

                badges = {}
                if current_user.is_admin:
                    pending_verifications = BillPayment.query.filter_by(
                        status='Pending Verification'
                    ).count()
                    ctx['pending_verifications_count'] = pending_verifications
                    badges['pending_verifications'] = pending_verifications
                    badges['complaints'] = Complaint.query.filter(
                        Complaint.status.in_(['Pending', 'Reopened'])
                    ).count()
                    badges['expected_visitors'] = Visitor.query.filter_by(status='Expected').count()
                elif current_user.is_security:
                    badges['expected_visitors'] = Visitor.query.filter_by(status='Expected').count()
                elif current_user.is_resident:
                    badges['complaints'] = Complaint.query.filter(
                        Complaint.created_by_user_id == current_user.id,
                        Complaint.status != 'Resolved',
                    ).count()
                    badges['expected_visitors'] = Visitor.query.filter_by(
                        created_by_user_id=current_user.id, status='Expected'
                    ).count()
                elif current_user.role and current_user.role.name == 'Staff':
                    staff = Staff.query.filter_by(user_id=current_user.id).first()
                    if staff:
                        badges['my_jobs'] = Complaint.query.filter(
                            Complaint.assigned_to_staff_id == staff.id,
                            Complaint.status != 'Resolved',
                        ).count()
                ctx['nav_badges'] = badges
            except Exception:
                try:
                    db.session.rollback()
                except Exception:
                    pass
        return ctx

    # Register Blueprints
    app.register_blueprint(home_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(resident_bp)
    app.register_blueprint(visitor_bp)
    app.register_blueprint(complaint_bp)
    app.register_blueprint(maintenance_bp)
    app.register_blueprint(notice_bp)
    app.register_blueprint(vehicle_bp)
    app.register_blueprint(staff_bp)
    app.register_blueprint(billing_bp)
    app.register_blueprint(notifications_bp)

    # Razorpay calls the webhook server-to-server and authenticates via its own
    # HMAC signature header, so it is exempt from browser CSRF tokens.
    from routes.billing import razorpay_webhook
    csrf.exempt(razorpay_webhook)

    # -------------------------------------------------------------------------
    # Health, PWA and favicon endpoints
    # -------------------------------------------------------------------------
    @app.route('/healthz')
    def healthz():
        from sqlalchemy import text
        db_ok = True
        try:
            db.session.execute(text('SELECT 1'))
        except Exception:
            db_ok = False
            try:
                db.session.rollback()
            except Exception:
                pass
        payload = {
            'status': 'ok' if db_ok else 'degraded',
            'database': db_ok,
            'time': datetime.utcnow().isoformat() + 'Z',
        }
        return jsonify(payload), (200 if db_ok else 503)

    @app.route('/favicon.ico')
    def favicon():
        response = make_response(send_from_directory(app.static_folder, 'favicon.svg', mimetype='image/svg+xml'))
        response.headers['Cache-Control'] = 'public, max-age=86400'
        return response

    @app.route('/manifest.webmanifest')
    def web_manifest():
        response = make_response(send_from_directory(
            app.static_folder, 'manifest.webmanifest', mimetype='application/manifest+json'
        ))
        response.headers['Cache-Control'] = 'public, max-age=3600'
        return response

    @app.route('/sw.js')
    def service_worker():
        response = make_response(send_from_directory(
            os.path.join(app.static_folder, 'js'), 'sw.js', mimetype='application/javascript'
        ))
        response.headers['Service-Worker-Allowed'] = '/'
        response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
        return response

    # Error Handlers
    @app.errorhandler(401)
    def unauthorized(e):
        return render_template('errors/401.html'), 401

    @app.errorhandler(403)
    def forbidden(e):
        return render_template('errors/403.html'), 403

    @app.errorhandler(404)
    def page_not_found(e):
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def internal_error(e):
        return render_template('errors/500.html'), 500

    # Route for serving uploaded files (supports local static/uploads and temporary uploads).
    # Requires authentication and verifies the current user owns the referenced bill/payment.
    @app.route('/uploads/<path:filename>')
    @login_required
    def uploaded_file(filename):
        rel_path = filename.replace('\\', '/').lstrip('/')

        def _is_authorized():
            if current_user.is_admin:
                return True

            from models.billing import BillPayment, BillAttachment, BillAllocation

            payment = BillPayment.query.filter_by(attachment_path=rel_path).first()
            if payment and payment.user_id == current_user.id:
                return True

            attachment = BillAttachment.query.filter_by(file_path=rel_path).first()
            if attachment and attachment.bill_id:
                owns_allocation = (
                    BillAllocation.query
                    .filter_by(bill_id=attachment.bill_id, user_id=current_user.id)
                    .first()
                )
                if owns_allocation:
                    return True

            # Announcements (attachments) are readable by every signed-in member.
            from models.notice import Notice
            if Notice.query.filter_by(attachment_path=rel_path).first():
                return True

            # Complaint photos / resolution proof: creator, same-flat residents,
            # assigned staff member and admins may view.
            from models.complaint_extra import ComplaintAttachment
            from services.complaint_service import ComplaintService
            complaint_attachment = ComplaintAttachment.query.filter_by(file_path=rel_path).first()
            if complaint_attachment and complaint_attachment.complaint:
                if ComplaintService.can_user_view_complaint(complaint_attachment.complaint, current_user):
                    return True

            return False

        if not _is_authorized():
            abort(403)

        stored = load_upload(rel_path)
        if not stored:
            return render_template('errors/404.html'), 404
        data, content_type = stored

        # Prevent browsers from sniffing uploaded content into an executable type
        response = Response(data, mimetype=content_type)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        return response

    # Graceful fallback for deployments or proxies requesting /app.py directly
    @app.route('/app.py')
    def app_py_fallback():
        return redirect(url_for('home.index'))

    return app


app = create_app()
