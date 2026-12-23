import threading
import time
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from services.auth_service import AuthService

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
            return render_template('auth/login.html'), 429

        user, error = AuthService.authenticate_user(username, password)
        if error:
            _record_login_failure(attempt_key, now)
            flash(error, 'danger')
        else:
            _clear_login_failures(attempt_key)
            login_user(user)
            flash(f"Welcome back, {user.username}!", 'success')
            return redirect(url_for('dashboard.index'))

    return render_template('auth/login.html')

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
