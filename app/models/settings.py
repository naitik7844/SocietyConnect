from datetime import datetime

from models.db import db


class SocietySetting(db.Model):
    """Key/value store for admin-editable society profile and payment details."""
    __tablename__ = 'society_settings'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    key = db.Column(db.String(100), nullable=False, unique=True)
    value = db.Column(db.Text, nullable=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
