from datetime import datetime

from models.db import db


class NoticeRead(db.Model):
    """Tracks which residents have read each announcement."""
    __tablename__ = 'notice_reads'
    __table_args__ = (db.UniqueConstraint('notice_id', 'user_id', name='uq_notice_read_user'),)

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    notice_id = db.Column(db.Integer, db.ForeignKey('notices.id', ondelete='CASCADE'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    read_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    notice = db.relationship('Notice', backref=db.backref('reads', cascade='all, delete-orphan', lazy=True))
    user = db.relationship('User', backref=db.backref('notice_reads', cascade='all, delete-orphan', lazy=True))
