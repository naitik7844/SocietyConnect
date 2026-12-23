import os
import sys
import tempfile
from flask import Flask, render_template, send_from_directory, redirect, url_for, abort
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

    # Razorpay calls the webhook server-to-server and authenticates via its own
    # HMAC signature header, so it is exempt from browser CSRF tokens.
    from routes.billing import razorpay_webhook
    csrf.exempt(razorpay_webhook)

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

            return False

        if not _is_authorized():
            abort(403)

        folder = app.config.get('UPLOAD_FOLDER')
        if folder and os.path.exists(os.path.join(folder, rel_path)):
            response = send_from_directory(folder, rel_path)
        else:
            static_uploads = os.path.join(app.root_path, 'static', 'uploads')
            if os.path.exists(os.path.join(static_uploads, rel_path)):
                response = send_from_directory(static_uploads, rel_path)
            else:
                return render_template('errors/404.html'), 404

        # Prevent browsers from sniffing uploaded content into an executable type
        response.headers['X-Content-Type-Options'] = 'nosniff'
        return response

    # Graceful fallback for deployments or proxies requesting /app.py directly
    @app.route('/app.py')
    def app_py_fallback():
        return redirect(url_for('home.index'))

    return app


app = create_app()

