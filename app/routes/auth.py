import threading
import time

from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app, abort
from flask_login import login_user, logout_user, login_required, current_user

from models import User, Resident
from services.auth_service import AuthService
from utils.email import send_email, email_configured
from utils.validators import split_phone, safe_redirect_target
from utils.decorators import role_required

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')

# Lightweight in-process brute-force protection for the login form.
# Keyed by (client IP, username); for multi-worker deployments swap for a shared store.
LOGIN_MAX_FAILURES = 5
LOGIN_WINDOW_SECONDS = 15 * 60
_login_attempts = {}
_login_lock = threading.Lock()


def _attempt_key(username):
    return f"{request.remote_addr or 'unknown'}:{(username or '').strip().lower()}"


def _is_login_locked(key, now):
    with _login_lock:
        timestamps = [t for t in _login_attempts.get(key, []) if now - t < LOGIN_WINDOW_SECONDS]
        if timestamps:
            _login_attempts[key] = timestamps
        else:
            _login_attempts.pop(key, None)
        return len(timestamps) >= LOGIN_MAX_FAILURES


def _record_login_failure(key, now):
    with _login_lock:
        timestamps = [t for t in _login_attempts.get(key, []) if now - t < LOGIN_WINDOW_SECONDS]
        timestamps.append(now)
        _login_attempts[key] = timestamps


def _clear_login_failures(key):
    with _login_lock:
        _login_attempts.pop(key, None)


def _demo_accounts():
    """Quick-fill accounts shown only when DEMO_MODE is enabled."""
    if not current_app.config.get('DEMO_MODE'):
        return []
    accounts = [
        {'label': 'Owner', 'username': 'owner1', 'password': 'Owner@123', 'hint': 'Bills, dues & visitors'},
        {'label': 'Resident', 'username': 'resident1', 'password': 'Resident@123', 'hint': 'Tenant portal'},
        {'label': 'Security', 'username': 'security', 'password': 'Security@123', 'hint': 'Gate desk'},
    ]
    admin_password = (current_app.config.get('DEMO_ADMIN_PASSWORD') or '').strip()
    if admin_password:
        accounts.insert(0, {'label': 'Admin', 'username': 'admin', 'password': admin_password, 'hint': 'Society office'})
    return accounts


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard.index'))

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        attempt_key = _attempt_key(username)
        now = time.monotonic()

        if _is_login_locked(attempt_key, now):
            flash("Too many failed login attempts. Please try again later.", 'danger')
            return render_template('auth/login.html', demo_accounts=_demo_accounts()), 429

        user, error = AuthService.authenticate_user(username, password)
        if error:
            _record_login_failure(attempt_key, now)
            flash(error, 'danger')
        else:
            _clear_login_failures(attempt_key)
            login_user(user)
            flash(f"Welcome back, {user.username}!", 'success')
            return redirect(url_for('dashboard.index'))

    return render_template('auth/login.html', demo_accounts=_demo_accounts())


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard.index'))

    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        phone = request.form.get('phone')
        country_code = request.form.get('country_code', '+91')
        full_phone = f"{country_code}{phone}"
        resident_type = request.form.get('resident_type')  # Owner or Tenant
        emergency_contact = request.form.get('emergency_contact')

        user, error = AuthService.register_resident(
            username=username,
            email=email,
            password=password,
            phone=full_phone,
            flat_id=None,
            resident_type=resident_type,
            emergency_contact=emergency_contact
        )

        if error:
            flash(error, 'danger')
        else:
            flash("Registration successful! Your account is pending admin approval.", 'info')
            return redirect(url_for('auth.login'))

    return render_template('auth/register.html')


@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash("You have logged out successfully.", 'info')
    return redirect(url_for('home.index'))


@auth_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    resident = Resident.query.filter_by(user_id=current_user.id).first()
    if request.method == 'POST':
        success, message = AuthService.update_profile(
            current_user,
            email=request.form.get('email'),
            phone=request.form.get('phone'),
        )
        if success:
            flash(message, 'success')
            return redirect(url_for('auth.profile'))
        flash(message, 'danger')
    return render_template('auth/profile.html', resident=resident)


@auth_bp.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        current_password = request.form.get('current_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        if new_password != confirm_password:
            flash("New password and confirmation do not match.", 'danger')
        else:
            success, message = AuthService.change_password(current_user, current_password, new_password)
            if success:
                flash(message, 'success')
                return redirect(url_for('auth.profile'))
            flash(message, 'danger')
    return render_template('auth/change_password.html')


@auth_bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    reset_url = None
    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        email = (request.form.get('email') or '').strip().lower()
        user = User.query.filter_by(username=username).first() if username else None
        if user and user.email and user.email.lower() == email and user.status == 'Active':
            raw_token = AuthService.create_password_reset_token(user)
            reset_url = url_for('auth.reset_password', token=raw_token, _external=True)
            if email_configured():
                send_email(
                    user.email,
                    "Reset your SocietyConnect password",
                    f"Hello {user.username},\n\nUse the link below to reset your password. It expires in 60 minutes.\n\n"
                    f"{reset_url}\n\nIf you did not request this, you can safely ignore this email.\n",
                )
                reset_url = None  # Never expose a live reset link when email delivery is configured.
                flash("If the username and email match an active account, a reset link has been emailed to you. It expires in 60 minutes.", 'info')
            else:
                flash("Email delivery is not configured, so your secure reset link is shown below. It expires in 60 minutes.", 'info')
        else:
            # Generic response avoids account enumeration, while still allowing
            # the demo/no-email fallback only on a genuine username+email match.
            flash("We could not verify that username and email combination. Please check and try again.", 'danger')
    return render_template('auth/forgot_password.html', reset_url=reset_url, email_enabled=email_configured())


@auth_bp.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    token_row = AuthService.get_valid_reset_token(token)
    if not token_row:
        flash("This reset link is invalid or has expired. Please request a new one.", 'danger')
        return redirect(url_for('auth.forgot_password'))
    if request.method == 'POST':
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        if new_password != confirm_password:
            flash("Passwords do not match.", 'danger')
        else:
            success, message = AuthService.reset_password_with_token(token, new_password)
            flash(message, 'success' if success else 'danger')
            if success:
                return redirect(url_for('auth.login'))
    return render_template('auth/reset_password.html', token=token, username=token_row.user.username if token_row.user else '')


@auth_bp.route('/admin/reset-password/<int:user_id>', methods=['POST'])
@login_required
@role_required('Admin')
def admin_reset_password(user_id):
    target = User.query.get_or_404(user_id)
    if target.id == current_user.id:
        flash("Use 'Change Password' to update your own password.", 'warning')
        return redirect(safe_redirect_target(request.referrer, url_for('dashboard.index'), request.host_url))
    temporary, error = AuthService.admin_reset_password(user_id)
    if error:
        flash(error, 'danger')
    else:
        flash(
            f"Password for {target.username} was reset. Temporary password: {temporary} — "
            "share it privately and ask them to change it from Profile → Change Password.",
            'warning'
        )
    return redirect(safe_redirect_target(request.referrer, url_for('dashboard.index'), request.host_url))
