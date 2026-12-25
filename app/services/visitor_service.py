import logging
import secrets
import string
from datetime import datetime

from models import db, Visitor, Flat
from utils.validators import validate_phone

logger = logging.getLogger(__name__)

GATE_CODE_ALPHABET = string.ascii_uppercase + string.digits


def _generate_gate_code():
    """Create a short, human-readable gate pass code (avoiding ambiguous chars)."""
    alphabet = GATE_CODE_ALPHABET.replace('O', '').replace('0', '').replace('I', '').replace('1', '')
    return 'GM-' + ''.join(secrets.choice(alphabet) for _ in range(6))


class VisitorService:
    @staticmethod
    def get_all_visitors():
        return Visitor.query.order_by(Visitor.check_in_time.desc(), Visitor.id.desc()).all()

    @staticmethod
    def get_active_visitors():
        return Visitor.query.filter_by(status='Checked-In').order_by(Visitor.check_in_time.desc()).all()

    @staticmethod
    def get_expected_visitors():
        return Visitor.query.filter_by(status='Expected').order_by(Visitor.expected_at.asc(), Visitor.id.desc()).all()

    @staticmethod
    def get_expected_today():
        today = datetime.utcnow().date()
        expected = VisitorService.get_expected_visitors()
        return [v for v in expected if not v.expected_at or v.expected_at.date() <= today]

    @staticmethod
    def search_visitors(query=None, status=None):
        q = (query or '').strip()
        if status == 'Checked-In':
            visitors = VisitorService.get_active_visitors()
        elif status == 'Checked-Out':
            visitors = Visitor.query.filter_by(status='Checked-Out').order_by(Visitor.check_out_time.desc()).all()
        elif status == 'Expected':
            visitors = VisitorService.get_expected_visitors()
        else:
            visitors = VisitorService.get_all_visitors()
        if not q:
            return visitors
        needle = q.lower()
        matches = []
        for v in visitors:
            haystack = ' '.join(filter(None, [
                v.name, v.phone, v.vehicle_number, v.purpose, v.gate_pass_code,
                v.flat.flat_number if v.flat else '',
                v.flat.building.name if v.flat and v.flat.building else '',
            ])).lower()
            if needle in haystack:
                matches.append(v)
        return matches

    @staticmethod
    def log_visitor_entry(name, phone, purpose, flat_id, vehicle_number=None, checked_in_by=None):
        name = (name or '').strip()
        purpose = (purpose or '').strip()
        if not name or not purpose:
            return None, "Visitor name and purpose are required."
        if not validate_phone(phone):
            return None, "Invalid phone number. Must include a country code and 10 digits."

        # If an Expected pre-approval matches this phone + flat today, check it in
        # instead of creating a duplicate log entry.
        try:
            existing = Visitor.query.filter_by(
                phone=phone, flat_id=flat_id, status='Expected'
            ).order_by(Visitor.id.desc()).first()
            if existing:
                existing.status = 'Checked-In'
                existing.check_in_time = datetime.utcnow()
                existing.checked_in_by = checked_in_by
                if vehicle_number:
                    existing.vehicle_number = vehicle_number
                db.session.commit()
                return existing, None

            visitor = Visitor(
                name=name,
                phone=phone,
                purpose=purpose,
                flat_id=flat_id,
                vehicle_number=vehicle_number,
                status='Checked-In',
                check_in_time=datetime.utcnow(),
                checked_in_by=checked_in_by,
                is_preapproved=False,
            )
            db.session.add(visitor)
            db.session.commit()
            return visitor, None
        except Exception:
            db.session.rollback()
            logger.exception("Visitor log creation failed")
            return None, "Visitor entry could not be logged due to a server error. Please try again."

    @staticmethod
    def create_preapproval(name, phone, purpose, flat_id, expected_at=None, vehicle_number=None, created_by_user_id=None):
        name = (name or '').strip()
        purpose = (purpose or '').strip() or 'Personal Visit'
        if not name:
            return None, "Visitor name is required."
        if not validate_phone(phone):
            return None, "Invalid phone number. Must include a country code and 10 digits."
        if not flat_id:
            return None, "Flat is required."
        if isinstance(expected_at, str):
            raw = expected_at.strip()
            if raw:
                for fmt in ('%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M', '%Y-%m-%d'):
                    try:
                        expected_at = datetime.strptime(raw[:16], fmt)
                        break
                    except ValueError:
                        continue
                else:
                    expected_at = None
            else:
                expected_at = None
        if expected_at is None:
            expected_at = datetime.utcnow()

        code = _generate_gate_code()
        for _ in range(8):
            if not Visitor.query.filter_by(gate_pass_code=code).first():
                break
            code = _generate_gate_code()

        try:
            visitor = Visitor(
                name=name,
                phone=phone,
                purpose=purpose,
                flat_id=flat_id,
                vehicle_number=(vehicle_number or '').strip() or None,
                status='Expected',
                check_in_time=None,
                is_preapproved=True,
                gate_pass_code=code,
                expected_at=expected_at,
                created_by_user_id=created_by_user_id,
            )
            db.session.add(visitor)
            db.session.commit()
            return visitor, None
        except Exception:
            db.session.rollback()
            logger.exception("Visitor pre-approval failed")
            return None, "Gate pass could not be created due to a server error. Please try again."

    @staticmethod
    def check_in_preapproved(visitor_id, security_user_id=None):
        visitor = Visitor.query.get(visitor_id)
        if not visitor:
            return None, "Visitor not found."
        if visitor.status == 'Checked-In':
            return visitor, "Visitor is already checked in."
        if visitor.status != 'Expected':
            return None, "Only pre-approved visitors awaiting arrival can be checked in."
        try:
            visitor.status = 'Checked-In'
            visitor.check_in_time = datetime.utcnow()
            visitor.checked_in_by = security_user_id
            db.session.commit()
            return visitor, None
        except Exception:
            db.session.rollback()
            logger.exception("Pre-approved visitor check-in failed")
            return None, "Visitor could not be checked in due to a server error."

    @staticmethod
    def cancel_preapproval(visitor_id, user=None, is_admin=False):
        visitor = Visitor.query.get(visitor_id)
        if not visitor:
            return False, "Visitor not found."
        if visitor.status != 'Expected':
            return False, "Only expected visitors can be cancelled."
        if not is_admin and user is not None and visitor.created_by_user_id != user.id:
            return False, "You can only cancel gate passes you created."
        try:
            visitor.status = 'Cancelled'
            db.session.commit()
            return True, "Gate pass cancelled."
        except Exception:
            db.session.rollback()
            logger.exception("Gate pass cancellation failed")
            return False, "Gate pass could not be cancelled."

    @staticmethod
    def log_visitor_checkout(visitor_id):
        visitor = Visitor.query.get(visitor_id)
        if not visitor:
            return False, "Visitor not found"
        try:
            visitor.check_out_time = datetime.utcnow()
            visitor.status = 'Checked-Out'
            db.session.commit()
            return True, "Visitor checked out successfully"
        except Exception:
            db.session.rollback()
            logger.exception("Visitor checkout failed")
            return False, "Visitor checkout could not be completed due to a server error. Please try again."

    @staticmethod
    def get_visitors_by_flat(flat_id):
        return Visitor.query.filter_by(flat_id=flat_id).order_by(Visitor.id.desc()).all()
