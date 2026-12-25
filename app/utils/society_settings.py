"""Database-backed society profile/payment settings with env + default fallback."""
import os

from models.db import db


DEFAULT_SOCIETY_SETTINGS = {
    'society_name': 'Green Meadows Housing Society',
    'upi_id': 'greenmeadows@icici',
    'bank_name': 'HDFC Bank, Bengaluru Main',
    'account_number': '50200098765432',
    'ifsc': 'HDFC0000240',
    'office_location': 'Accounts Counter, Clubhouse 1st Floor',
    'office_hours': 'Mon - Sat, 9:00 AM - 6:00 PM',
    'contact_email': 'accounts@greenmeadows.example',
    'contact_phone': '+91 80 4567 8900',
    'society_address': 'Green Meadows Layout, Bengaluru, Karnataka',
}

ENV_OVERRIDES = {
    'society_name': 'SOCIETY_PAYMENT_NAME',
    'upi_id': 'SOCIETY_UPI_ID',
    'bank_name': 'SOCIETY_BANK_NAME',
    'account_number': 'SOCIETY_BANK_ACCOUNT',
    'ifsc': 'SOCIETY_BANK_IFSC',
    'office_location': 'SOCIETY_PAYMENT_OFFICE',
    'office_hours': 'SOCIETY_PAYMENT_HOURS',
    'contact_email': 'SOCIETY_CONTACT_EMAIL',
    'contact_phone': 'SOCIETY_CONTACT_PHONE',
    'society_address': 'SOCIETY_ADDRESS',
}

SETTING_LABELS = {
    'society_name': 'Society name',
    'upi_id': 'UPI ID (VPA)',
    'bank_name': 'Bank & branch',
    'account_number': 'Bank account number',
    'ifsc': 'IFSC code',
    'office_location': 'Accounts office location',
    'office_hours': 'Office hours',
    'contact_email': 'Contact email',
    'contact_phone': 'Contact phone',
    'society_address': 'Society address',
}


def get_society_settings(include_env=True):
    """Merge built-in defaults, optional env overrides and DB values."""
    values = dict(DEFAULT_SOCIETY_SETTINGS)
    if include_env:
        for key, env_name in ENV_OVERRIDES.items():
            if os.environ.get(env_name):
                values[key] = os.environ[env_name]
    try:
        from models.settings import SocietySetting
        rows = SocietySetting.query.all()
        for row in rows:
            if row.key in values and row.value is not None and str(row.value).strip() != '':
                values[row.key] = row.value.strip()
    except Exception:
        # Outside app context, before migration, or during tests without tables.
        try:
            db.session.rollback()
        except Exception:
            pass
    return values


def save_society_settings(data):
    """Persist only known setting keys. Returns the number of updated keys."""
    from models.settings import SocietySetting
    updated = 0
    for key in DEFAULT_SOCIETY_SETTINGS:
        if key not in data:
            continue
        value = (data.get(key) or '').strip()
        if not value:
            continue
        row = SocietySetting.query.filter_by(key=key).first()
        if row:
            if row.value != value:
                row.value = value
                updated += 1
        else:
            db.session.add(SocietySetting(key=key, value=value))
            updated += 1
    db.session.commit()
    return updated


def has_custom_society_profile():
    try:
        from models.settings import SocietySetting
        return SocietySetting.query.count() > 0
    except Exception:
        try:
            db.session.rollback()
        except Exception:
            pass
        return False
