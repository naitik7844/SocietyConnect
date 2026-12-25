from models.db import db
from datetime import datetime, date
from decimal import Decimal
import uuid


class BillCategory(db.Model):
    __tablename__ = 'bill_categories'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    category_type = db.Column(db.String(50), nullable=False)  # 'Flat-Level', 'Owner-Specific', 'Tenant-Specific'
    default_assignment = db.Column(db.String(20), default='Both')  # 'Owner', 'Tenant', 'Both'
    description = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    bills = db.relationship('Bill', back_populates='category', lazy=True)

    @property
    def scope(self):
        if 'Flat' in self.category_type:
            return 'Flat'
        elif 'Owner' in self.category_type:
            return 'Owner'
        elif 'Tenant' in self.category_type:
            return 'Tenant'
        return self.category_type

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'category_type': self.category_type,
            'default_assignment': self.default_assignment,
            'description': self.description,
            'is_active': self.is_active
        }


class Bill(db.Model):
    __tablename__ = 'bills'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    bill_number = db.Column(db.String(50), unique=True, nullable=False)
    flat_id = db.Column(db.Integer, db.ForeignKey('flats.id', ondelete='CASCADE'), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('bill_categories.id', ondelete='RESTRICT'), nullable=False)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=True)
    billing_period = db.Column(db.String(100), nullable=True)  # e.g., 'Nov 2026', '2026-Q4'
    billing_period_start = db.Column(db.Date, nullable=True)
    billing_period_end = db.Column(db.Date, nullable=True)
    total_amount = db.Column(db.Numeric(10, 2), nullable=False)
    assigned_to = db.Column(db.String(20), nullable=False, default='Both')  # 'Owner', 'Tenant', 'Both'
    split_type = db.Column(db.String(20), default='None')  # 'None', 'Equal', 'Percentage', 'Fixed'
    issue_date = db.Column(db.Date, nullable=False, default=date.today)
    due_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(30), default='Unpaid')  # 'Unpaid', 'Partially Paid', 'Paid', 'Overdue', 'Cancelled'
    
    # Late fee configuration
    late_fee_type = db.Column(db.String(20), default='None')  # 'None', 'Fixed', 'Percentage'
    late_fee_rate = db.Column(db.Numeric(10, 2), default=0.00)
    
    # Recurring metadata
    is_recurring = db.Column(db.Boolean, default=False)
    recurring_frequency = db.Column(db.String(20), nullable=True)  # 'Monthly', 'Quarterly', 'Yearly'

    # Audit fields
    created_by_user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    cancelled_at = db.Column(db.DateTime, nullable=True)
    cancelled_by_user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    cancellation_reason = db.Column(db.Text, nullable=True)

    # Relationships
    flat = db.relationship('Flat', backref=db.backref('utility_bills', cascade='all, delete-orphan', lazy=True))
    category = db.relationship('BillCategory', back_populates='bills')
    creator = db.relationship('User', foreign_keys=[created_by_user_id])
    canceller = db.relationship('User', foreign_keys=[cancelled_by_user_id])
    allocations = db.relationship('BillAllocation', back_populates='bill', cascade='all, delete-orphan', lazy=True)
    late_fees = db.relationship('LateFee', back_populates='bill', cascade='all, delete-orphan', lazy=True)
    payments = db.relationship('BillPayment', back_populates='bill', cascade='all, delete-orphan', lazy=True)
    attachments = db.relationship('BillAttachment', back_populates='bill', cascade='all, delete-orphan', lazy=True)

    @property
    def total_paid(self):
        """Total verified paid amount across allocations."""
        return sum(float(a.amount_paid) for a in self.allocations)

    @property
    def paid_amount(self):
        """Decimal alias for total_paid."""
        return Decimal(str(self.total_paid))

    @property
    def total_late_fees(self):
        """Total active (non-waived) late fees."""
        return sum(float(lf.fee_amount) for lf in self.late_fees if not lf.is_waived)

    @property
    def total_outstanding(self):
        """Original amount + active late fees - total paid."""
        total = float(self.total_amount) + self.total_late_fees - self.total_paid
        return max(0.0, round(total, 2))

    @property
    def is_overdue(self):
        return self.status != 'Paid' and self.status != 'Cancelled' and date.today() > self.due_date

    def to_dict(self):
        return {
            'id': self.id,
            'bill_number': self.bill_number,
            'flat_id': self.flat_id,
            'flat_number': self.flat.flat_number if self.flat else '',
            'building_name': self.flat.building.name if self.flat and self.flat.building else '',
            'category_id': self.category_id,
            'category_name': self.category.name if self.category else '',
            'title': self.title,
            'description': self.description,
            'billing_period': self.billing_period,
            'total_amount': float(self.total_amount),
            'total_paid': self.total_paid,
            'total_late_fees': self.total_late_fees,
            'total_outstanding': self.total_outstanding,
            'assigned_to': self.assigned_to,
            'split_type': self.split_type,
            'issue_date': self.issue_date.strftime('%Y-%m-%d') if self.issue_date else None,
            'due_date': self.due_date.strftime('%Y-%m-%d') if self.due_date else None,
            'status': self.status,
            'late_fee_type': self.late_fee_type,
            'late_fee_rate': float(self.late_fee_rate or 0),
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None
        }


class BillAllocation(db.Model):
    """
    Allocates a share of a bill to a specific user (Owner or Tenant).
    Preserves historical identity even when a tenant moves out.
    """
    __tablename__ = 'bill_allocations'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    bill_id = db.Column(db.Integer, db.ForeignKey('bills.id', ondelete='CASCADE'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT'), nullable=False)
    recipient_role = db.Column(db.String(20), nullable=False)  # 'Owner', 'Tenant'
    allocated_amount = db.Column(db.Numeric(10, 2), nullable=False)
    allocated_percentage = db.Column(db.Numeric(5, 2), nullable=True)
    amount_paid = db.Column(db.Numeric(10, 2), default=0.00, nullable=False)
    status = db.Column(db.String(30), default='Unpaid')  # 'Unpaid', 'Partially Paid', 'Paid', 'Overdue', 'Cancelled'
    notes = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    bill = db.relationship('Bill', back_populates='allocations')
    user = db.relationship('User', backref=db.backref('bill_allocations', lazy=True))
    payments = db.relationship('BillPayment', back_populates='allocation', cascade='all, delete-orphan', lazy=True)
    late_fees = db.relationship('LateFee', back_populates='allocation', cascade='all, delete-orphan', lazy=True)

    @property
    def total_late_fees(self):
        return sum(float(lf.fee_amount) for lf in self.late_fees if not lf.is_waived)

    @property
    def party_type(self):
        return self.recipient_role

    @property
    def paid_amount(self):
        return Decimal(str(self.amount_paid))

    @property
    def balance_amount(self):
        return Decimal(str(self.balance_due))

    @property
    def late_fee_amount(self):
        return Decimal(str(self.total_late_fees))

    @property
    def balance_due(self):
        bal = float(self.allocated_amount) + self.total_late_fees - float(self.amount_paid)
        return max(0.0, round(bal, 2))

    @property
    def is_overdue(self):
        return self.status != 'Paid' and self.status != 'Cancelled' and date.today() > self.bill.due_date

    def to_dict(self):
        return {
            'id': self.id,
            'bill_id': self.bill_id,
            'user_id': self.user_id,
            'recipient_name': self.user.username if self.user else '',
            'recipient_role': self.recipient_role,
            'allocated_amount': float(self.allocated_amount),
            'allocated_percentage': float(self.allocated_percentage) if self.allocated_percentage is not None else None,
            'amount_paid': float(self.amount_paid),
            'balance_due': self.balance_due,
            'total_late_fees': self.total_late_fees,
            'status': self.status
        }


class LateFee(db.Model):
    """
    Late payment charge applied to a bill or specific allocation.
    Includes full audit trail for administrative waivers.
    """
    __tablename__ = 'late_fees'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    bill_id = db.Column(db.Integer, db.ForeignKey('bills.id', ondelete='CASCADE'), nullable=False)
    allocation_id = db.Column(db.Integer, db.ForeignKey('bill_allocations.id', ondelete='CASCADE'), nullable=True)
    fee_type = db.Column(db.String(20), nullable=False)  # 'Fixed', 'Percentage'
    fee_rate = db.Column(db.Numeric(10, 2), nullable=False)
    fee_amount = db.Column(db.Numeric(10, 2), nullable=False)
    applied_date = db.Column(db.Date, nullable=False, default=date.today)
    
    # Waiver fields
    is_waived = db.Column(db.Boolean, default=False, nullable=False)
    waived_by_user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    waived_at = db.Column(db.DateTime, nullable=True)
    waiver_reason = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    bill = db.relationship('Bill', back_populates='late_fees')
    allocation = db.relationship('BillAllocation', back_populates='late_fees')
    waived_by = db.relationship('User', foreign_keys=[waived_by_user_id])

    def to_dict(self):
        return {
            'id': self.id,
            'bill_id': self.bill_id,
            'allocation_id': self.allocation_id,
            'fee_type': self.fee_type,
            'fee_rate': float(self.fee_rate),
            'fee_amount': float(self.fee_amount),
            'applied_date': self.applied_date.strftime('%Y-%m-%d') if self.applied_date else None,
            'is_waived': self.is_waived,
            'waiver_reason': self.waiver_reason,
            'waived_at': self.waived_at.strftime('%Y-%m-%d %H:%M:%S') if self.waived_at else None
        }


class BillPayment(db.Model):
    """
    Payment transaction against a specific bill allocation.
    Requires administrator verification before marking bill as paid.
    """
    __tablename__ = 'bill_payments'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    bill_id = db.Column(db.Integer, db.ForeignKey('bills.id', ondelete='CASCADE'), nullable=False)
    allocation_id = db.Column(db.Integer, db.ForeignKey('bill_allocations.id', ondelete='CASCADE'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT'), nullable=False)
    amount_paid = db.Column(db.Numeric(10, 2), nullable=False)
    currency = db.Column(db.String(10), default='INR', nullable=False)
    payment_method = db.Column(db.String(50), nullable=False)  # 'UPI', 'Credit Card', 'Debit Card', 'Net Banking', 'Razorpay', etc.
    transaction_reference = db.Column(db.String(100), nullable=True)
    payment_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    status = db.Column(db.String(30), default='Pending Verification', nullable=False)
    # Valid statuses: 'Initiated', 'Pending', 'Processing', 'Successful', 'Verified', 'Failed', 'Cancelled', 'Refunded'

    # Payment Gateway fields (Razorpay)
    gateway_name = db.Column(db.String(50), nullable=True, default='Manual')
    gateway_order_id = db.Column(db.String(100), nullable=True, index=True)
    gateway_payment_id = db.Column(db.String(100), nullable=True, index=True)
    gateway_signature = db.Column(db.String(255), nullable=True)

    # Refund fields
    refund_id = db.Column(db.String(100), nullable=True)
    refund_amount = db.Column(db.Numeric(10, 2), default=0.00, nullable=True)
    refund_reason = db.Column(db.Text, nullable=True)
    refunded_at = db.Column(db.DateTime, nullable=True)
    refunded_by_user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    
    # Verification audit
    verified_by_user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    verified_at = db.Column(db.DateTime, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    attachment_path = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    bill = db.relationship('Bill', back_populates='payments')
    allocation = db.relationship('BillAllocation', back_populates='payments')
    user = db.relationship('User', foreign_keys=[user_id], backref=db.backref('submitted_bill_payments', lazy=True))
    verified_by = db.relationship('User', foreign_keys=[verified_by_user_id])
    refunded_by = db.relationship('User', foreign_keys=[refunded_by_user_id])
    receipt = db.relationship('PaymentReceipt', back_populates='payment', uselist=False, cascade='all, delete-orphan')

    @property
    def amount(self):
        return self.amount_paid

    @property
    def resident(self):
        return self.user

    @property
    def is_successful(self):
        return self.status in ('Successful', 'Verified')

    def to_dict(self):
        return {
            'id': self.id,
            'bill_id': self.bill_id,
            'allocation_id': self.allocation_id,
            'user_id': self.user_id,
            'payer_username': self.user.username if self.user else '',
            'amount_paid': float(self.amount_paid),
            'currency': self.currency,
            'payment_method': self.payment_method,
            'transaction_reference': self.transaction_reference,
            'gateway_name': self.gateway_name,
            'gateway_order_id': self.gateway_order_id,
            'gateway_payment_id': self.gateway_payment_id,
            'refund_id': self.refund_id,
            'refund_amount': float(self.refund_amount or 0.0),
            'payment_date': self.payment_date.strftime('%Y-%m-%d %H:%M:%S') if self.payment_date else None,
            'status': self.status,
            'verified_at': self.verified_at.strftime('%Y-%m-%d %H:%M:%S') if self.verified_at else None,
            'notes': self.notes,
            'receipt_number': self.receipt.receipt_number if self.receipt else None
        }


class PaymentReceipt(db.Model):
    """
    Official receipt generated upon payment verification.
    """
    __tablename__ = 'payment_receipts'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    payment_id = db.Column(db.Integer, db.ForeignKey('bill_payments.id', ondelete='CASCADE'), unique=True, nullable=False)
    receipt_number = db.Column(db.String(50), unique=True, nullable=False)
    receipt_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    issued_by_user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    payment = db.relationship('BillPayment', back_populates='receipt')
    issuer = db.relationship('User', foreign_keys=[issued_by_user_id])

    @property
    def amount_paid(self):
        return self.payment.amount_paid if self.payment else Decimal('0.00')

    @property
    def issued_at(self):
        return self.receipt_date

    @property
    def verifier(self):
        return self.issuer

    def to_dict(self):
        return {
            'id': self.id,
            'payment_id': self.payment_id,
            'receipt_number': self.receipt_number,
            'receipt_date': self.receipt_date.strftime('%Y-%m-%d %H:%M:%S') if self.receipt_date else None,
            'issued_by': self.issuer.username if self.issuer else 'Admin'
        }


class BillAttachment(db.Model):
    """
    Document or invoice file attached to a bill.
    """
    __tablename__ = 'bill_attachments'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    bill_id = db.Column(db.Integer, db.ForeignKey('bills.id', ondelete='CASCADE'), nullable=False)
    file_path = db.Column(db.String(255), nullable=False)
    file_name = db.Column(db.String(255), nullable=False)
    file_size = db.Column(db.Integer, nullable=True)
    mime_type = db.Column(db.String(100), nullable=True)
    uploaded_by_user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    bill = db.relationship('Bill', back_populates='attachments')
    uploader = db.relationship('User', foreign_keys=[uploaded_by_user_id])

    def to_dict(self):
        return {
            'id': self.id,
            'bill_id': self.bill_id,
            'file_name': self.file_name,
            'file_size': self.file_size,
            'mime_type': self.mime_type,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None
        }


class BillingNotification(db.Model):
    """
    Targeted user notifications for billing events.
    """
    __tablename__ = 'billing_notifications'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    bill_id = db.Column(db.Integer, db.ForeignKey('bills.id', ondelete='CASCADE'), nullable=True)
    title = db.Column(db.String(150), nullable=False)
    message = db.Column(db.Text, nullable=False)
    notification_type = db.Column(db.String(50), nullable=False)  # 'Bill Generated', 'Payment Submitted', 'Payment Verified', 'Overdue', 'Late Fee Applied', 'Bill Cancelled', 'Complaint', 'Visitor', 'Notice'
    link = db.Column(db.String(255), nullable=True)
    is_read = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    user = db.relationship('User', backref=db.backref('billing_notifications', cascade='all, delete-orphan', lazy=True))
    bill = db.relationship('Bill')

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'bill_id': self.bill_id,
            'title': self.title,
            'message': self.message,
            'notification_type': self.notification_type,
            'link': self.link,
            'is_read': self.is_read,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None
        }

