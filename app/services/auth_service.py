import hashlib
import logging
import secrets
import string
from datetime import datetime, timedelta

from models import db, User, Role, PasswordResetToken
from flask_login import login_user, logout_user
from utils.validators import validate_phone

logger = logging.getLogger(__name__)

PASSWORD_MIN_LENGTH = 8

class AuthService:
    @staticmethod
    def load_user(user_id):
        return User.query.get(int(user_id))

    @staticmethod
    def authenticate_user(username, password):
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            if user.status != 'Active':
                return None, "Your account is not active. Please contact administrator."
            return user, None
        return None, "Invalid username or password"

    @staticmethod
    def register_resident(username, email, password, phone, flat_id=None, resident_type='Tenant', emergency_contact=None):
        # Check if phone number is valid
        if not validate_phone(phone):
            return None, "Invalid phone number. Must include a country code and 10 digits."

        # Check if user already exists
        if User.query.filter_by(username=username).first():
            return None, "Username already exists"
        if User.query.filter_by(email=email).first():
            return None, "Email already exists"

        # Get role ID for Resident/Owner
        role_name = 'Owner' if resident_type == 'Owner' else 'Resident'
        role = Role.query.filter_by(name=role_name).first()
        if not role:
            # Fallback to Resident role
            role = Role.query.filter_by(name='Resident').first()

        try:
            # Create user
            user = User(
                username=username,
                email=email,
                phone=phone,
                role_id=role.id,
                status='Pending'  # Pending admin approval
            )
            user.set_password(password)
            db.session.add(user)
            db.session.flush()  # Get user ID

            # Create resident link
            from models import Resident
            resident = Resident(
                user_id=user.id,
                flat_id=flat_id,
                resident_type=resident_type,
                emergency_contact=emergency_contact
            )
            db.session.add(resident)
            db.session.commit()
            return user, None
        except Exception as e:
            db.session.rollback()
            logger.exception("Registration failed")
            return None, "Registration failed due to a server error. Please try again."
            
    @staticmethod
    def change_password(user, current_password, new_password):
        if not user.check_password(current_password):
            return False, "Current password is incorrect"
        if not new_password or len(new_password) < PASSWORD_MIN_LENGTH:
            return False, f"New password must be at least {PASSWORD_MIN_LENGTH} characters long."
        if current_password == new_password:
            return False, "New password must be different from the current password."
        try:
            user.set_password(new_password)
            db.session.commit()
            return True, "Password updated successfully"
        except Exception as e:
            db.session.rollback()
            logger.exception("Password update failed")
            return False, "Password could not be updated due to a server error. Please try again."

    @staticmethod
    def update_profile(user, email=None, phone=None):
        email = (email or '').strip().lower()
        phone = (phone or '').strip()
        if not email or '@' not in email:
            return False, "Please enter a valid email address."
        if not validate_phone(phone):
            return False, "Invalid phone number. Must include a country code and 10 digits."
        existing_email = User.query.filter(User.email == email, User.id != user.id).first()
        if existing_email:
            return False, "That email address is already in use."
        try:
            user.email = email
            user.phone = phone
            db.session.commit()
            return True, "Profile updated successfully."
        except Exception:
            db.session.rollback()
            logger.exception("Profile update failed")
            return False, "Profile could not be updated. Please try again."

    @staticmethod
    def _hash_token(token):
        return hashlib.sha256((token or '').encode('utf-8')).hexdigest()

    @staticmethod
    def create_password_reset_token(user, expires_minutes=60):
        raw_token = secrets.token_urlsafe(32)
        now = datetime.utcnow()
        # Invalidate any earlier unused tokens for this user.
        PasswordResetToken.query.filter_by(user_id=user.id, used_at=None).update({'used_at': now})
        db.session.add(PasswordResetToken(
            user_id=user.id,
            token_hash=AuthService._hash_token(raw_token),
            expires_at=now + timedelta(minutes=expires_minutes),
        ))
        db.session.commit()
        return raw_token

    @staticmethod
    def get_valid_reset_token(raw_token):
        if not raw_token:
            return None
        token = PasswordResetToken.query.filter_by(token_hash=AuthService._hash_token(raw_token)).first()
        if not token or token.used_at is not None:
            return None
        if token.expires_at < datetime.utcnow():
            return None
        return token

    @staticmethod
    def reset_password_with_token(raw_token, new_password):
        if not new_password or len(new_password) < PASSWORD_MIN_LENGTH:
            return False, f"Password must be at least {PASSWORD_MIN_LENGTH} characters long."
        token = AuthService.get_valid_reset_token(raw_token)
        if not token:
            return False, "This reset link is invalid or has expired. Please request a new one."
        try:
            user = User.query.get(token.user_id)
            if not user:
                return False, "Account not found."
            user.set_password(new_password)
            token.used_at = datetime.utcnow()
            db.session.commit()
            return True, "Password reset successfully. You can now log in with your new password."
        except Exception:
            db.session.rollback()
            logger.exception("Password reset failed")
            return False, "Password could not be reset due to a server error. Please try again."

    @staticmethod
    def generate_temporary_password():
        alphabet = string.ascii_letters + string.digits
        random_part = ''.join(secrets.choice(alphabet) for _ in range(7))
        return f"Sc@{random_part}"

    @staticmethod
    def admin_reset_password(user_id):
        user = User.query.get(user_id)
        if not user:
            return None, "User not found."
        temporary = AuthService.generate_temporary_password()
        try:
            user.set_password(temporary)
            # Invalidate any outstanding reset tokens.
            PasswordResetToken.query.filter_by(user_id=user.id, used_at=None).update({'used_at': datetime.utcnow()})
            db.session.commit()
            return temporary, None
        except Exception:
            db.session.rollback()
            logger.exception("Admin password reset failed")
            return None, "Password could not be reset due to a server error."
