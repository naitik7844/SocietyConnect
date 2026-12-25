from datetime import datetime

from models.db import db


class ComplaintComment(db.Model):
    """Two-way conversation thread on a complaint ticket."""
    __tablename__ = 'complaint_comments'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    complaint_id = db.Column(db.Integer, db.ForeignKey('complaints.id', ondelete='CASCADE'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    complaint = db.relationship('Complaint', back_populates='comments')
    author = db.relationship('User', foreign_keys=[user_id])


class ComplaintAttachment(db.Model):
    """Photo / document attached to a complaint, optionally as resolution proof."""
    __tablename__ = 'complaint_attachments'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    complaint_id = db.Column(db.Integer, db.ForeignKey('complaints.id', ondelete='CASCADE'), nullable=False)
    file_path = db.Column(db.String(255), nullable=False)
    file_name = db.Column(db.String(255), nullable=False)
    mime_type = db.Column(db.String(100), nullable=True)
    is_resolution_proof = db.Column(db.Boolean, default=False, nullable=False)
    uploaded_by_user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    complaint = db.relationship('Complaint', back_populates='attachments')
    uploader = db.relationship('User', foreign_keys=[uploaded_by_user_id])
