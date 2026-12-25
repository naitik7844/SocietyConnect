import logging
import uuid
import csv
import io
from datetime import datetime, date
from decimal import Decimal, ROUND_HALF_UP
from werkzeug.utils import secure_filename

from models.db import db
from models.user import User
from models.flat import Flat
from models.building import Building
from models.resident import Resident
from models.billing import (
    BillCategory,
    Bill,
    BillAllocation,
    LateFee,
    BillPayment,
    PaymentReceipt,
    BillAttachment,
    BillingNotification
)
from services.razorpay_service import RazorpayService
from utils.email import send_email
from utils.formatting import format_inr
from utils.storage import StorageError, save_upload

logger = logging.getLogger(__name__)

# Only safe, non-executable document/image types may be uploaded as attachments
ALLOWED_UPLOAD_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg', 'gif', 'webp'}
UNSUPPORTED_UPLOAD_MESSAGE = (
    "Unsupported file type. Allowed attachment types: PDF, PNG, JPG, JPEG, GIF, WEBP."
)


def is_allowed_upload(filename):
    if not filename or '.' not in filename:
        return False
    return filename.rsplit('.', 1)[1].lower() in ALLOWED_UPLOAD_EXTENSIONS


class BillingService:

    # -------------------------------------------------------------------------
    # 1. Categories Management & Seeding
    # -------------------------------------------------------------------------
    DEFAULT_CATEGORIES = [
        # A. Flat-Level Bills
        ('Electricity Bill', 'Flat-Level', 'Both', 'Individual flat electricity consumption charges'),
        ('Water Consumption Bill', 'Flat-Level', 'Both', 'Individual flat water meter usage charges'),
        ('Gas / PNG Bill', 'Flat-Level', 'Both', 'Piped natural gas consumption charges'),
        ('Parking Charges', 'Flat-Level', 'Both', 'Dedicated vehicle parking space fee'),
        ('Clubhouse / Amenities Usage Charges', 'Flat-Level', 'Both', 'Clubhouse, gym, pool, or amenity bookings'),
        ('Move-in Charges', 'Flat-Level', 'Tenant', 'One-time society move-in logistics fee'),
        ('Move-out Charges', 'Flat-Level', 'Tenant', 'One-time society move-out logistics fee'),
        ('Damage Charges', 'Flat-Level', 'Both', 'Charges for damage caused to common society property'),
        ('Other Flat-Level Charges', 'Flat-Level', 'Both', 'Miscellaneous flat-specific charges'),

        # B. Owner-Specific Bills
        ('Property Tax', 'Owner-Specific', 'Owner', 'Local municipal property tax contribution'),
        ('Corpus Fund', 'Owner-Specific', 'Owner', 'Long-term society reserve/corpus capital contribution'),
        ('Sinking Fund', 'Owner-Specific', 'Owner', 'Depreciation & asset replacement reserve fund'),
        ('Structural Repair Contributions', 'Owner-Specific', 'Owner', 'Major building structural reinforcement charges'),
        ('Capital Improvement Fund', 'Owner-Specific', 'Owner', 'Long-term facility enhancement capital investments'),
        ('Major Building Renovation Charges', 'Owner-Specific', 'Owner', 'Facade, lift replacement, or structural painting charges'),
        ('Ownership Transfer Charges', 'Owner-Specific', 'Owner', 'Flat sale/transfer administrative processing fee'),

        # C. Tenant-Specific Bills
        ('Electricity Consumption', 'Tenant-Specific', 'Tenant', 'Sub-metered electricity consumed during tenancy'),
        ('Water Consumption', 'Tenant-Specific', 'Tenant', 'Sub-metered water consumed during tenancy'),
        ('Gas Consumption', 'Tenant-Specific', 'Tenant', 'Gas usage charges assigned to current tenant'),
        ('Parking Charges (Tenant)', 'Tenant-Specific', 'Tenant', 'Tenant vehicle parking slot lease'),
        ('Clubhouse / Amenities Usage (Tenant)', 'Tenant-Specific', 'Tenant', 'Tenant amenity access charges'),
        ('Move-in Charges (Tenant)', 'Tenant-Specific', 'Tenant', 'Tenant move-in fee'),
        ('Move-out Charges (Tenant)', 'Tenant-Specific', 'Tenant', 'Tenant move-out clearance fee'),
        ('Tenant-Caused Damage Charges', 'Tenant-Specific', 'Tenant', 'Repairs for damages identified during tenancy'),
        ('Other Tenant Charges', 'Tenant-Specific', 'Tenant', 'Miscellaneous tenant-assigned billing items')
    ]

    @classmethod
    def ensure_default_categories(cls):
        """Seed default 25 billing categories if not already present."""
        existing = {c.name for c in BillCategory.query.all()}
        added = False
        for name, c_type, default_assign, desc in cls.DEFAULT_CATEGORIES:
            if name not in existing:
                cat = BillCategory(
                    name=name,
                    category_type=c_type,
                    default_assignment=default_assign,
                    description=desc,
                    is_active=True
                )
                db.session.add(cat)
                added = True
        if added:
            try:
                db.session.commit()
            except Exception:
                db.session.rollback()

    @classmethod
    def get_all_categories(cls, active_only=True):
        query = BillCategory.query
        if active_only:
            query = query.filter_by(is_active=True)
        return query.order_by(BillCategory.category_type.asc(), BillCategory.name.asc()).all()

    # -------------------------------------------------------------------------
    # 2. Resident & Flat Lookups
    # -------------------------------------------------------------------------
    @classmethod
    def get_flat_parties(cls, flat_id):
        """
        Returns a dict with 'owner' and 'tenant' User objects linked to the flat.
        """
        flat = Flat.query.get(flat_id)
        if not flat:
            return {'owner': None, 'tenant': None, 'flat': None}

        owner_res = Resident.query.filter_by(flat_id=flat_id, resident_type='Owner').first()
        tenant_res = Resident.query.filter_by(flat_id=flat_id, resident_type='Tenant').first()

        owner_user = owner_res.user if (owner_res and owner_res.user) else None
        tenant_user = tenant_res.user if (tenant_res and tenant_res.user) else None

        return {
            'flat': flat,
            'owner': owner_user,
            'tenant': tenant_user,
            'owner_resident': owner_res,
            'tenant_resident': tenant_res
        }

    # -------------------------------------------------------------------------
    # 3. Bill Creation & Allocation
    # -------------------------------------------------------------------------
    @classmethod
    def generate_bill_number(cls):
        date_str = datetime.utcnow().strftime('%Y%m%d')
        unique_suffix = uuid.uuid4().hex[:6].upper()
        return f"BILL-{date_str}-{unique_suffix}"

    @classmethod
    def generate_receipt_number(cls):
        date_str = datetime.utcnow().strftime('%Y%m%d')
        unique_suffix = uuid.uuid4().hex[:6].upper()
        return f"REC-{date_str}-{unique_suffix}"

    @classmethod
    def create_bill(cls, flat_id, category_id, title, total_amount, assigned_to,
                    due_date, issue_date=None, description=None, billing_period=None,
                    split_type='None', split_owner_val=None, split_tenant_val=None,
                    late_fee_type='None', late_fee_rate=0.0, is_recurring=False,
                    recurring_frequency=None, created_by_user_id=1,
                    attachment_file=None, society_id=None, creator_id=None,
                    owner_percentage=None, tenant_percentage=None,
                    owner_fixed_amount=None, tenant_fixed_amount=None):
        """
        Creates a new Bill, validates allocations, creates BillAllocations,
        saves attachments, and sends initial notifications.
        """
        cls.ensure_default_categories()

        if attachment_file and getattr(attachment_file, 'filename', None):
            if not is_allowed_upload(attachment_file.filename):
                return None, UNSUPPORTED_UPLOAD_MESSAGE

        if creator_id is not None:
            created_by_user_id = creator_id

        if split_owner_val is None:
            if owner_percentage is not None:
                split_owner_val = owner_percentage
            elif owner_fixed_amount is not None:
                split_owner_val = owner_fixed_amount

        if split_tenant_val is None:
            if tenant_percentage is not None:
                split_tenant_val = tenant_percentage
            elif tenant_fixed_amount is not None:
                split_tenant_val = tenant_fixed_amount

        # 1. Basic Validations
        try:
            total_amount = Decimal(str(total_amount)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        except Exception:
            return None, "Invalid total amount."

        if total_amount <= 0:
            return None, "Bill amount must be greater than zero."

        flat = Flat.query.get(flat_id)
        if not flat:
            return None, "Specified flat does not exist."

        category = BillCategory.query.get(category_id)
        if not category:
            return None, "Specified billing category does not exist."

        if not issue_date:
            issue_date = date.today()
        elif isinstance(issue_date, str):
            issue_date = datetime.strptime(issue_date, '%Y-%m-%d').date()

        if isinstance(due_date, str):
            due_date = datetime.strptime(due_date, '%Y-%m-%d').date()

        if due_date < issue_date:
            return None, "Due date cannot be earlier than issue date."

        parties = cls.get_flat_parties(flat_id)
        owner_user = parties['owner']
        tenant_user = parties['tenant']

        # 2. Assignment & Split Validation
        allocations_data = []

        if assigned_to == 'Owner':
            if not owner_user:
                return None, f"Flat {flat.flat_number} does not have a registered Owner to assign this bill."
            allocations_data.append({
                'user_id': owner_user.id,
                'role': 'Owner',
                'amount': total_amount,
                'percentage': Decimal('100.00'),
                'notes': '100% assigned to Owner'
            })

        elif assigned_to == 'Tenant':
            if not tenant_user:
                return None, f"Flat {flat.flat_number} does not have an active Tenant to assign this bill."
            allocations_data.append({
                'user_id': tenant_user.id,
                'role': 'Tenant',
                'amount': total_amount,
                'percentage': Decimal('100.00'),
                'notes': '100% assigned to Tenant'
            })

        elif assigned_to == 'Both':
            if not owner_user:
                return None, f"Flat {flat.flat_number} does not have a registered Owner for shared billing."
            if not tenant_user:
                return None, f"Flat {flat.flat_number} does not have an active Tenant for shared billing."

            if split_type == 'Equal':
                owner_amt = (total_amount / Decimal('2.00')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
                tenant_amt = total_amount - owner_amt
                allocations_data.append({
                    'user_id': owner_user.id,
                    'role': 'Owner',
                    'amount': owner_amt,
                    'percentage': Decimal('50.00'),
                    'notes': '50% shared allocation'
                })
                allocations_data.append({
                    'user_id': tenant_user.id,
                    'role': 'Tenant',
                    'amount': tenant_amt,
                    'percentage': Decimal('50.00'),
                    'notes': '50% shared allocation'
                })

            elif split_type == 'Percentage':
                try:
                    owner_pct = Decimal(str(split_owner_val or 50)).quantize(Decimal('0.01'))
                    tenant_pct = Decimal(str(split_tenant_val or 50)).quantize(Decimal('0.01'))
                except Exception:
                    return None, "Invalid percentage split values."

                if abs((owner_pct + tenant_pct) - Decimal('100.00')) > Decimal('0.01'):
                    return None, f"Split percentages must add up to 100% (currently {owner_pct + tenant_pct}%)."

                owner_amt = ((total_amount * owner_pct) / Decimal('100.00')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
                tenant_amt = total_amount - owner_amt

                allocations_data.append({
                    'user_id': owner_user.id,
                    'role': 'Owner',
                    'amount': owner_amt,
                    'percentage': owner_pct,
                    'notes': f'{owner_pct}% shared allocation'
                })
                allocations_data.append({
                    'user_id': tenant_user.id,
                    'role': 'Tenant',
                    'amount': tenant_amt,
                    'percentage': tenant_pct,
                    'notes': f'{tenant_pct}% shared allocation'
                })

            elif split_type == 'Fixed':
                try:
                    owner_amt = Decimal(str(split_owner_val or 0)).quantize(Decimal('0.01'))
                    tenant_amt = Decimal(str(split_tenant_val or 0)).quantize(Decimal('0.01'))
                except Exception:
                    return None, "Invalid fixed amount split values."

                if (owner_amt + tenant_amt) != total_amount:
                    return None, f"Sum of allocated amounts (₹{owner_amt} + ₹{tenant_amt} = ₹{owner_amt + tenant_amt}) must equal total bill amount (₹{total_amount})."

                allocations_data.append({
                    'user_id': owner_user.id,
                    'role': 'Owner',
                    'amount': owner_amt,
                    'percentage': ((owner_amt / total_amount) * Decimal('100.00')).quantize(Decimal('0.01')),
                    'notes': f'Fixed ₹{owner_amt} allocation'
                })
                allocations_data.append({
                    'user_id': tenant_user.id,
                    'role': 'Tenant',
                    'amount': tenant_amt,
                    'percentage': ((tenant_amt / total_amount) * Decimal('100.00')).quantize(Decimal('0.01')),
                    'notes': f'Fixed ₹{tenant_amt} allocation'
                })
            else:
                return None, "A valid split type ('Equal', 'Percentage', or 'Fixed') must be specified when assigning to Both."
        else:
            return None, "Assigned To must be 'Owner', 'Tenant', or 'Both'."

        # 3. Create Bill Record in DB Transaction
        try:
            bill = Bill(
                bill_number=cls.generate_bill_number(),
                flat_id=flat_id,
                category_id=category_id,
                title=title.strip(),
                description=description.strip() if description else None,
                billing_period=billing_period.strip() if billing_period else None,
                total_amount=total_amount,
                assigned_to=assigned_to,
                split_type=split_type,
                issue_date=issue_date,
                due_date=due_date,
                status='Unpaid',
                late_fee_type=late_fee_type,
                late_fee_rate=Decimal(str(late_fee_rate or 0)).quantize(Decimal('0.01')),
                is_recurring=bool(is_recurring),
                recurring_frequency=recurring_frequency,
                created_by_user_id=created_by_user_id
            )
            db.session.add(bill)
            db.session.flush()  # Flush to get bill.id

            # Create allocations
            for alloc in allocations_data:
                ba = BillAllocation(
                    bill_id=bill.id,
                    user_id=alloc['user_id'],
                    recipient_role=alloc['role'],
                    allocated_amount=alloc['amount'],
                    allocated_percentage=alloc['percentage'],
                    amount_paid=Decimal('0.00'),
                    status='Unpaid',
                    notes=alloc['notes']
                )
                db.session.add(ba)

                # Send targeted notification to each recipient
                notif = BillingNotification(
                    user_id=alloc['user_id'],
                    bill_id=bill.id,
                    title="New Bill Issued",
                    message=f"A new bill '{bill.title}' for ₹{alloc['amount']} has been issued for Flat {flat.flat_number}. Due date: {due_date.strftime('%d-%b-%Y')}.",
                    notification_type='Bill Generated'
                )
                db.session.add(notif)

            # Handle Attachment if provided
            if attachment_file and getattr(attachment_file, 'filename', None):
                filename = secure_filename(attachment_file.filename)
                if filename:
                    unique_fname = f"{uuid.uuid4().hex[:8]}_{filename}"
                    rel_path = f"billing/{unique_fname}"
                    file_size = save_upload(attachment_file, rel_path)

                    attach_rec = BillAttachment(
                        bill_id=bill.id,
                        file_path=rel_path,
                        file_name=filename,
                        file_size=file_size,
                        mime_type=getattr(attachment_file, 'content_type', 'application/octet-stream'),
                        uploaded_by_user_id=created_by_user_id
                    )
                    db.session.add(attach_rec)

            db.session.commit()

            # Optional email notification (safe no-op when email is not configured).
            try:
                for alloc in allocations_data:
                    recipient = User.query.get(alloc['user_id'])
                    if recipient and recipient.email:
                        send_email(
                            recipient.email,
                            f"New bill: {bill.title} ({format_inr(alloc['amount'])})",
                            f"Hello {recipient.username},\n\nA new bill '{bill.title}' (#{bill.bill_number}) for "
                            f"{format_inr(alloc['amount'])} has been issued for Flat {flat.flat_number}.\n"
                            f"Due date: {due_date.strftime('%d %b %Y')}.\n\n"
                            "Log in to SocietyConnect to view the bill and pay online or at the accounts counter.\n",
                        )
            except Exception:
                logger.exception("Bill email notification failed (non-fatal)")

            return bill, None
        except Exception as e:
            db.session.rollback()
            logger.exception("Bill creation failed")
            return None, "Bill could not be created due to a server error. Please try again."

    # -------------------------------------------------------------------------
    # 4. Bill Cancellation
    # -------------------------------------------------------------------------
    @classmethod
    def cancel_bill(cls, bill_id, cancelled_by_user_id=1, reason="Administrative cancellation", admin_user_id=None):
        if admin_user_id is not None:
            cancelled_by_user_id = admin_user_id
        bill = Bill.query.get(bill_id)
        if not bill:
            return False, "Bill not found."

        if bill.status == 'Cancelled':
            return False, "Bill is already cancelled."

        # Check if verified payments exist
        verified_payments = [p for p in bill.payments if p.status == 'Verified']
        if verified_payments:
            return False, "Cannot cancel a bill that already has verified payments."

        try:
            bill.status = 'Cancelled'
            bill.cancelled_at = datetime.utcnow()
            bill.cancelled_by_user_id = cancelled_by_user_id
            bill.cancellation_reason = reason

            for alloc in bill.allocations:
                alloc.status = 'Cancelled'
                # Notify allocation users
                notif = BillingNotification(
                    user_id=alloc.user_id,
                    bill_id=bill.id,
                    title="Bill Cancelled",
                    message=f"Bill '{bill.title}' (#{bill.bill_number}) has been cancelled by administration. Reason: {reason}",
                    notification_type='Bill Cancelled'
                )
                db.session.add(notif)

            db.session.commit()
            return True, None
        except Exception as e:
            db.session.rollback()
            logger.exception("Bill cancellation failed")
            return False, "Bill could not be cancelled due to a server error. Please try again."

    # -------------------------------------------------------------------------
    # 5. Bill Editing (Unpaid only)
    # -------------------------------------------------------------------------
    @classmethod
    def edit_bill(cls, bill_id, title=None, description=None, due_date=None,
                  late_fee_type=None, late_fee_rate=None):
        bill = Bill.query.get(bill_id)
        if not bill:
            return False, "Bill not found."

        if bill.status in ('Paid', 'Cancelled'):
            return False, f"Cannot edit bill in '{bill.status}' status."

        # Cannot edit if payments already submitted or verified
        if bill.payments:
            return False, "Cannot edit bill with associated payment submissions."

        try:
            if title:
                bill.title = title.strip()
            if description is not None:
                bill.description = description.strip()
            if due_date:
                if isinstance(due_date, str):
                    due_date = datetime.strptime(due_date, '%Y-%m-%d').date()
                bill.due_date = due_date
            if late_fee_type:
                bill.late_fee_type = late_fee_type
            if late_fee_rate is not None:
                bill.late_fee_rate = Decimal(str(late_fee_rate)).quantize(Decimal('0.01'))

            db.session.commit()
            return True, None
        except Exception as e:
            db.session.rollback()
            logger.exception("Bill update failed")
            return False, "Bill could not be updated due to a server error. Please try again."

    # -------------------------------------------------------------------------
    # 6. Late Fee Calculation & Application
    # -------------------------------------------------------------------------
    @classmethod
    def apply_late_fees(cls, reference_date=None):
        """
        Scans overdue bills and applies configured late fee to unpaid/partially paid allocations.
        Guarantees no duplicate late fee application for the same bill allocation.
        """
        if not reference_date:
            reference_date = date.today()

        overdue_bills = Bill.query.filter(
            Bill.due_date < reference_date,
            Bill.status.in_(['Unpaid', 'Partially Paid']),
            Bill.late_fee_type.in_(['Fixed', 'Percentage'])
        ).all()

        applied_count = 0
        for bill in overdue_bills:
            for alloc in bill.allocations:
                if alloc.status == 'Paid' or alloc.status == 'Cancelled':
                    continue

                # Check if late fee already applied to this allocation
                existing_fee = LateFee.query.filter_by(bill_id=bill.id, allocation_id=alloc.id).first()
                if existing_fee:
                    continue

                # Calculate fee
                if bill.late_fee_type == 'Fixed':
                    fee_amt = Decimal(str(bill.late_fee_rate))
                elif bill.late_fee_type == 'Percentage':
                    # Percentage of original allocation amount
                    fee_amt = (alloc.allocated_amount * (Decimal(str(bill.late_fee_rate)) / Decimal('100.00'))).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
                else:
                    continue

                if fee_amt > 0:
                    lf = LateFee(
                        bill_id=bill.id,
                        allocation_id=alloc.id,
                        fee_type=bill.late_fee_type,
                        fee_rate=bill.late_fee_rate,
                        fee_amount=fee_amt,
                        applied_date=reference_date
                    )
                    db.session.add(lf)
                    applied_count += 1

                    # Send notification
                    notif = BillingNotification(
                        user_id=alloc.user_id,
                        bill_id=bill.id,
                        title="Late Fee Applied",
                        message=f"A late fee of ₹{fee_amt} has been applied to bill '{bill.title}' due to overdue payment.",
                        notification_type='Late Fee Applied'
                    )
                    db.session.add(notif)

            # Mark bill as Overdue if not partially paid
            if bill.status == 'Unpaid':
                bill.status = 'Overdue'
            for a in bill.allocations:
                if a.status == 'Unpaid':
                    a.status = 'Overdue'

        try:
            db.session.commit()
            return applied_count, None
        except Exception as e:
            db.session.rollback()
            logger.exception("Late fee application failed")
            return 0, "Late fees could not be applied due to a server error. Please try again."

    @classmethod
    def waive_late_fee(cls, late_fee_id, waived_by_user_id=1, reason="Administrative waiver", admin_user_id=None, waiver_reason=None):
        if admin_user_id is not None:
            waived_by_user_id = admin_user_id
        if waiver_reason is not None:
            reason = waiver_reason

        lf = LateFee.query.get(late_fee_id)
        if not lf:
            return False, "Late fee record not found."

        if lf.is_waived:
            return False, "Late fee is already waived."

        if not reason or not reason.strip():
            return False, "A documented waiver reason is required."

        try:
            lf.is_waived = True
            lf.waived_by_user_id = waived_by_user_id
            lf.waived_at = datetime.utcnow()
            lf.waiver_reason = reason.strip()

            if lf.allocation:
                notif = BillingNotification(
                    user_id=lf.allocation.user_id,
                    bill_id=lf.bill_id,
                    title="Late Fee Waived",
                    message=f"Late fee of ₹{lf.fee_amount} for bill '{lf.bill.title}' has been waived by administration. Reason: {reason}",
                    notification_type='Late Fee Waived'
                )
                db.session.add(notif)

            db.session.commit()
            return True, None
        except Exception as e:
            db.session.rollback()
            logger.exception("Late fee waiver failed")
            return False, "Late fee could not be waived due to a server error. Please try again."

    # -------------------------------------------------------------------------
    # 7. Payment Processing & Verification Workflow
    # -------------------------------------------------------------------------
    @classmethod
    def submit_payment(cls, allocation_id, user_id=None, amount_paid=None, payment_method='UPI',
                       transaction_reference=None, notes=None, attachment_file=None,
                       resident_user_id=None, amount=None):
        """
        Resident submits a payment. Payment enters 'Pending Verification' state.
        Bill is NOT marked as paid until an Administrator verifies it.
        """
        if resident_user_id is not None:
            user_id = resident_user_id
        if amount is not None:
            amount_paid = amount

        if attachment_file and getattr(attachment_file, 'filename', None):
            if not is_allowed_upload(attachment_file.filename):
                return None, UNSUPPORTED_UPLOAD_MESSAGE

        alloc = BillAllocation.query.get(allocation_id)
        if not alloc:
            return None, "Bill allocation not found."

        if user_id is not None and alloc.user_id != user_id:
            return None, "You are not authorized to submit payment for this allocation."

        if alloc.status == 'Cancelled':
            return None, "Cannot make payment on a cancelled bill."

        if alloc.status == 'Paid':
            return None, "This allocation is already fully paid."

        try:
            amount_paid = Decimal(str(amount_paid)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        except Exception:
            return None, "Invalid payment amount."

        if amount_paid <= 0:
            return None, "Payment amount must be greater than zero."

        # Verify allocation balance
        balance_due = Decimal(str(alloc.balance_due))
        if amount_paid > balance_due:
            return None, f"Payment amount (₹{amount_paid}) exceeds total balance due (₹{balance_due})."

        rel_path = None
        if attachment_file and getattr(attachment_file, 'filename', None):
            filename = secure_filename(attachment_file.filename)
            if filename:
                unique_fname = f"{uuid.uuid4().hex[:8]}_{filename}"
                rel_path = f"payment_proofs/{unique_fname}"
                try:
                    save_upload(attachment_file, rel_path)
                except StorageError:
                    return None, "Payment proof could not be uploaded due to a server error. Please try again."

        try:
            payment = BillPayment(
                bill_id=alloc.bill_id,
                allocation_id=alloc.id,
                user_id=user_id,
                amount_paid=amount_paid,
                payment_method=payment_method,
                transaction_reference=transaction_reference.strip() if transaction_reference else None,
                status='Pending Verification',
                notes=notes.strip() if notes else None,
                attachment_path=rel_path
            )
            db.session.add(payment)

            # Notify admins of pending verification
            admins = User.query.join(User.role).filter(User.role.has(name='Admin')).all()
            for admin in admins:
                notif = BillingNotification(
                    user_id=admin.id,
                    bill_id=alloc.bill_id,
                    title="Payment Pending Verification",
                    message=f"Payment of ₹{amount_paid} ({payment_method}) submitted by {alloc.user.username} for bill #{alloc.bill.bill_number}. Awaiting verification.",
                    notification_type='Payment Submitted'
                )
                db.session.add(notif)

            db.session.commit()
            return payment, None
        except Exception as e:
            db.session.rollback()
            logger.exception("Payment submission failed")
            return None, "Payment could not be submitted due to a server error. Please try again."

    @classmethod
    def verify_payment(cls, payment_id, admin_user_id, notes=None):
        """
        Administrator verifies submitted payment. Updates allocation and bill paid amounts
        and issues official PaymentReceipt.
        """
        payment = BillPayment.query.get(payment_id)
        if not payment:
            return None, "Payment record not found."

        if payment.status == 'Verified':
            return None, "Payment is already verified."

        if payment.status == 'Rejected':
            return None, "Cannot verify a rejected payment."

        alloc = payment.allocation
        bill = payment.bill

        try:
            payment.status = 'Verified'
            payment.verified_by_user_id = admin_user_id
            payment.verified_at = datetime.utcnow()
            if notes:
                payment.notes = (payment.notes or "") + f" [Admin: {notes}]"

            # Increment paid amount on allocation
            alloc.amount_paid = (Decimal(str(alloc.amount_paid)) + Decimal(str(payment.amount_paid))).quantize(Decimal('0.01'))

            # Check if allocation is now fully paid
            total_alloc_due = Decimal(str(alloc.allocated_amount)) + Decimal(str(alloc.total_late_fees))
            if alloc.amount_paid >= total_alloc_due:
                alloc.status = 'Paid'
            elif alloc.amount_paid > 0:
                alloc.status = 'Partially Paid'

            # Re-evaluate parent Bill status
            all_allocs = bill.allocations
            if all(a.status == 'Paid' for a in all_allocs):
                bill.status = 'Paid'
            elif any(a.amount_paid > 0 for a in all_allocs):
                bill.status = 'Partially Paid'
            elif date.today() > bill.due_date:
                bill.status = 'Overdue'
            else:
                bill.status = 'Unpaid'

            # Generate Payment Receipt
            receipt = PaymentReceipt(
                payment_id=payment.id,
                receipt_number=cls.generate_receipt_number(),
                issued_by_user_id=admin_user_id
            )
            db.session.add(receipt)

            # Notify resident of verified payment & receipt
            notif = BillingNotification(
                user_id=payment.user_id,
                bill_id=bill.id,
                title="Payment Verified",
                message=f"Your payment of ₹{payment.amount_paid} for bill '{bill.title}' (#{bill.bill_number}) has been verified. Official Receipt #{receipt.receipt_number} generated.",
                notification_type='Payment Verified'
            )
            db.session.add(notif)

            db.session.commit()

            # Optional email receipt notification (safe no-op when unconfigured).
            try:
                payer = User.query.get(payment.user_id)
                if payer and payer.email:
                    send_email(
                        payer.email,
                        f"Payment verified - Receipt #{receipt.receipt_number}",
                        f"Hello {payer.username},\n\nYour payment of {format_inr(payment.amount_paid)} for "
                        f"'{bill.title}' (#{bill.bill_number}) has been verified.\n"
                        f"Official receipt number: {receipt.receipt_number}.\n\n"
                        "Log in to SocietyConnect to view or print your receipt.\n",
                    )
            except Exception:
                logger.exception("Payment verification email failed (non-fatal)")

            return receipt, None
        except Exception as e:
            db.session.rollback()
            logger.exception("Payment verification failed")
            return None, "Payment verification failed due to a server error. Please try again."

    @classmethod
    def reject_payment(cls, payment_id, admin_user_id, reason="Payment verification rejected"):
        payment = BillPayment.query.get(payment_id)
        if not payment:
            return False, "Payment record not found."

        if payment.status == 'Verified':
            return False, "Cannot reject an already verified payment."

        try:
            payment.status = 'Rejected'
            payment.verified_by_user_id = admin_user_id
            payment.verified_at = datetime.utcnow()
            payment.notes = (payment.notes or "") + f" [Rejected: {reason}]"

            # Notify user
            notif = BillingNotification(
                user_id=payment.user_id,
                bill_id=payment.bill_id,
                title="Payment Rejected",
                message=f"Your payment of ₹{payment.amount_paid} for bill '{payment.bill.title}' was rejected by administration. Reason: {reason}",
                notification_type='Payment Rejected'
            )
            db.session.add(notif)

            db.session.commit()
            return True, None
        except Exception as e:
            db.session.rollback()
            logger.exception("Payment rejection failed")
            return False, "Payment rejection failed due to a server error. Please try again."

    # -------------------------------------------------------------------------
    # 7b. Real Online Payment Gateway (Razorpay) Workflow
    # -------------------------------------------------------------------------
    @classmethod
    def initiate_online_payment(cls, allocation_id, user_id, amount=None):
        """
        Creates a Razorpay order and a corresponding BillPayment record (status: 'Initiated').
        Enforces backend calculation of payable amount and strict limits (min ₹1.00, max balance).
        """
        alloc = BillAllocation.query.get(allocation_id)
        if not alloc:
            return None, None, "Bill allocation record not found."

        if alloc.user_id != user_id:
            admin_user = User.query.get(user_id)
            if not admin_user or not admin_user.is_admin:
                return None, None, "You are not authorized to pay this bill allocation."

        if alloc.status == 'Cancelled':
            return None, None, "Cannot make payments on a cancelled bill."

        balance_due = Decimal(str(alloc.balance_due))
        if balance_due <= Decimal('0.00'):
            return None, None, "This allocation is already fully settled."

        # Backend determines amount - never trust frontend blindly
        if amount is None or str(amount).strip() == '':
            amount_to_pay = balance_due
        else:
            try:
                amount_to_pay = Decimal(str(amount)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            except Exception:
                return None, None, "Invalid payment amount specified."

        if amount_to_pay < Decimal('1.00'):
            return None, None, "Minimum payment amount is ₹1.00."

        if amount_to_pay > balance_due:
            return None, None, f"Payment amount (₹{amount_to_pay}) cannot exceed outstanding balance (₹{balance_due})."

        receipt_ref = f"rcpt_{alloc.id}_{int(datetime.utcnow().timestamp())}"
        notes = {
            "allocation_id": str(alloc.id),
            "bill_id": str(alloc.bill_id),
            "user_id": str(user_id),
            "bill_number": str(alloc.bill.bill_number),
            "flat": str(alloc.bill.flat.flat_number if alloc.bill.flat else "")
        }

        order, err = RazorpayService.create_order(
            amount=amount_to_pay,
            currency='INR',
            receipt=receipt_ref,
            notes=notes
        )
        if err:
            return None, None, err

        try:
            payment = BillPayment(
                bill_id=alloc.bill_id,
                allocation_id=alloc.id,
                user_id=user_id,
                amount_paid=amount_to_pay,
                currency='INR',
                payment_method='Razorpay',
                transaction_reference=order['id'],
                status='Initiated',
                gateway_name='Razorpay',
                gateway_order_id=order['id'],
                notes=f"Order initiated via Razorpay Checkout. Order ID: {order['id']}"
            )
            db.session.add(payment)
            db.session.commit()
            return payment, order, None
        except Exception as e:
            db.session.rollback()
            logger.exception("Online payment initiation failed")
            return None, None, "Payment could not be initiated due to a server error. Please try again."

    @classmethod
    def verify_and_complete_online_payment(cls, payment_id, razorpay_payment_id,
                                          razorpay_order_id, razorpay_signature,
                                          current_user_id):
        """
        Server-side cryptographic verification of Razorpay payment signature.
        Never trusts client-reported payment state.
        Credits allocation, updates bill, issues receipt, and sends notification.
        """
        payment = BillPayment.query.get(payment_id) if payment_id else None
        if not payment and razorpay_order_id:
            payment = BillPayment.query.filter_by(gateway_order_id=razorpay_order_id).first()

        if not payment:
            return None, "Payment record not found.", False

        if payment.user_id != current_user_id:
            user = User.query.get(current_user_id)
            if not user or not user.is_admin:
                return None, "Unauthorized access to payment transaction.", False

        # Idempotency check: already successful/verified
        if payment.is_successful:
            return payment.receipt, None, True

        # Verify gateway order ID matches
        if payment.gateway_order_id and payment.gateway_order_id != razorpay_order_id:
            return None, "Order ID mismatch. Transaction rejected.", False

        # Cryptographic signature verification
        is_valid_sig = RazorpayService.verify_payment_signature(
            razorpay_order_id=razorpay_order_id,
            razorpay_payment_id=razorpay_payment_id,
            razorpay_signature=razorpay_signature
        )

        if not is_valid_sig:
            payment.status = 'Failed'
            payment.notes = (payment.notes or '') + f" [Signature verification failed for payment {razorpay_payment_id}]"
            try:
                db.session.commit()
            except Exception:
                db.session.rollback()
            return None, "Payment signature verification failed. Possible tampering detected.", False

        # Attempt to fetch payment details from Razorpay to confirm capture and method
        method_str = "Razorpay Online"
        fetched, f_err = RazorpayService.fetch_payment(razorpay_payment_id)
        if fetched:
            rzp_method = fetched.get('method', '').upper()
            if rzp_method:
                method_str = f"Razorpay ({rzp_method})"
            # Validate amount if returned
            fetched_amt_inr = Decimal(str(fetched.get('amount', 0))) / Decimal('100.00')
            if abs(fetched_amt_inr - payment.amount_paid) > Decimal('0.01'):
                payment.status = 'Failed'
                payment.notes = f"Amount mismatch: expected {payment.amount_paid}, got {fetched_amt_inr}"
                db.session.commit()
                return None, "Transaction amount mismatch with gateway records.", False

        try:
            payment.gateway_payment_id = razorpay_payment_id
            payment.gateway_signature = razorpay_signature
            payment.payment_method = method_str
            payment.transaction_reference = razorpay_payment_id
            payment.status = 'Successful'
            payment.verified_at = datetime.utcnow()
            payment.notes = f"Verified via Razorpay Checkout. Gateway Payment ID: {razorpay_payment_id}"

            # Credit allocation
            alloc = payment.allocation
            alloc.amount_paid = Decimal(str(alloc.amount_paid)) + payment.amount_paid
            if alloc.balance_due <= 0:
                alloc.status = 'Paid'
            else:
                alloc.status = 'Partially Paid'

            # Update master bill
            bill = payment.bill
            if all(a.balance_due <= 0 for a in bill.allocations):
                bill.status = 'Paid'
            else:
                bill.status = 'Partially Paid'

            # Issue official PaymentReceipt
            receipt = PaymentReceipt(
                payment_id=payment.id,
                receipt_number=cls.generate_receipt_number(),
                issued_by_user_id=payment.user_id
            )
            db.session.add(receipt)

            # In-app notification
            notif = BillingNotification(
                user_id=payment.user_id,
                bill_id=bill.id,
                title="Payment Successful",
                message=f"Your payment of ₹{payment.amount_paid:.2f} via {method_str} for bill '{bill.title}' (#{bill.bill_number}) was successful. Official Receipt #{receipt.receipt_number} issued.",
                notification_type='Payment Verified'
            )
            db.session.add(notif)

            db.session.commit()
            return receipt, None, False
        except Exception as e:
            db.session.rollback()
            logger.exception("Online payment completion failed")
            return None, "Payment could not be completed due to a server error. Please try again.", False

    @classmethod
    def process_webhook_event(cls, payload, signature, raw_body=None):
        """
        Handles Razorpay webhook events idempotently.
        Verifies signature with RAZORPAY_WEBHOOK_SECRET.
        """
        is_valid = RazorpayService.verify_webhook_signature(
            payload_body=raw_body if raw_body is not None else payload,
            signature=signature
        )
        if not is_valid:
            return False, "Invalid webhook signature"

        event = payload.get('event') if isinstance(payload, dict) else None
        if not event:
            return False, "Malformed webhook payload"

        if event in ('payment.captured', 'order.paid'):
            payment_entity = payload.get('payload', {}).get('payment', {}).get('entity', {})
            order_id = payment_entity.get('order_id')
            payment_id = payment_entity.get('id')

            if not order_id:
                return True, "No order ID in webhook payment entity"

            payment = BillPayment.query.filter_by(gateway_order_id=order_id).first()
            if not payment:
                return True, "No matching payment record for webhook order"

            if payment.is_successful:
                return True, "Payment already completed (idempotent)"

            # Complete payment
            payment.gateway_payment_id = payment_id
            payment.status = 'Successful'
            payment.verified_at = datetime.utcnow()
            rzp_method = payment_entity.get('method', '').upper()
            if rzp_method:
                payment.payment_method = f"Razorpay ({rzp_method})"
            payment.transaction_reference = payment_id

            alloc = payment.allocation
            alloc.amount_paid = Decimal(str(alloc.amount_paid)) + payment.amount_paid
            alloc.status = 'Paid' if alloc.balance_due <= 0 else 'Partially Paid'

            bill = payment.bill
            bill.status = 'Paid' if all(a.balance_due <= 0 for a in bill.allocations) else 'Partially Paid'

            if not payment.receipt:
                receipt = PaymentReceipt(
                    payment_id=payment.id,
                    receipt_number=cls.generate_receipt_number(),
                    issued_by_user_id=payment.user_id
                )
                db.session.add(receipt)

            notif = BillingNotification(
                user_id=payment.user_id,
                bill_id=bill.id,
                title="Payment Verified via Webhook",
                message=f"Your online payment of ₹{payment.amount_paid:.2f} for bill '{bill.title}' (#{bill.bill_number}) was confirmed via webhook.",
                notification_type='Payment Verified'
            )
            db.session.add(notif)
            db.session.commit()
            return True, None

        elif event == 'payment.failed':
            payment_entity = payload.get('payload', {}).get('payment', {}).get('entity', {})
            order_id = payment_entity.get('order_id')
            payment = BillPayment.query.filter_by(gateway_order_id=order_id).first()
            if payment and not payment.is_successful:
                payment.status = 'Failed'
                err_desc = payment_entity.get('error_description') or 'Payment failed at gateway'
                payment.notes = f"Payment failed: {err_desc}"
                db.session.commit()
            return True, None

        elif event in ('refund.created', 'refund.processed'):
            refund_entity = payload.get('payload', {}).get('refund', {}).get('entity', {})
            payment_id = refund_entity.get('payment_id')
            payment = BillPayment.query.filter_by(gateway_payment_id=payment_id).first()
            if payment:
                refund_amt = Decimal(str(refund_entity.get('amount', 0))) / Decimal('100.00')
                payment.status = 'Refunded'
                payment.refund_id = refund_entity.get('id')
                payment.refund_amount = refund_amt
                payment.refunded_at = datetime.utcnow()
                db.session.commit()
            return True, None

        return True, f"Event {event} acknowledged"

    @classmethod
    def record_refund(cls, payment_id, admin_user_id, refund_amount=None, reason=None):
        """
        Records a refund against a successful payment transaction.
        Does not delete original records. Updates payment status and allocation ledger.
        """
        payment = BillPayment.query.get(payment_id)
        if not payment:
            return False, "Payment transaction not found."

        if not payment.is_successful:
            return False, "Only successful or verified payments can be refunded."

        if payment.status == 'Refunded':
            return False, "This transaction has already been refunded."

        max_refundable = Decimal(str(payment.amount_paid)) - Decimal(str(payment.refund_amount or 0.00))
        if refund_amount is None:
            refund_amount = max_refundable
        else:
            try:
                refund_amount = Decimal(str(refund_amount)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            except Exception:
                return False, "Invalid refund amount."

        if refund_amount <= Decimal('0.00'):
            return False, "Refund amount must be greater than zero."

        if refund_amount > max_refundable:
            return False, f"Refund amount (₹{refund_amount}) exceeds maximum refundable amount (₹{max_refundable})."

        refund_id = None
        if payment.gateway_payment_id and RazorpayService.is_configured():
            rzp_refund, r_err = RazorpayService.create_refund(
                razorpay_payment_id=payment.gateway_payment_id,
                amount=refund_amount,
                notes={"admin_id": str(admin_user_id), "reason": reason or "Administrative refund"}
            )
            if rzp_refund:
                refund_id = rzp_refund.get('id')

        try:
            payment.status = 'Refunded'
            payment.refund_id = refund_id or f"RFND-{int(datetime.utcnow().timestamp())}"
            payment.refund_amount = refund_amount
            payment.refund_reason = reason or "Administrative Refund"
            payment.refunded_at = datetime.utcnow()
            payment.refunded_by_user_id = admin_user_id

            # Adjust allocation amount paid
            alloc = payment.allocation
            alloc.amount_paid = max(Decimal('0.00'), Decimal(str(alloc.amount_paid)) - refund_amount)
            if alloc.amount_paid <= Decimal('0.00'):
                alloc.status = 'Unpaid'
            elif alloc.balance_due <= Decimal('0.00'):
                alloc.status = 'Paid'
            else:
                alloc.status = 'Partially Paid'

            # Adjust master bill
            bill = payment.bill
            if all(a.balance_due <= 0 for a in bill.allocations):
                bill.status = 'Paid'
            elif all(a.amount_paid <= 0 for a in bill.allocations):
                bill.status = 'Unpaid'
            else:
                bill.status = 'Partially Paid'

            # Send notification
            notif = BillingNotification(
                user_id=payment.user_id,
                bill_id=bill.id,
                title="Payment Refunded",
                message=f"A refund of ₹{refund_amount:.2f} has been recorded for payment #{payment.id} on bill '{bill.title}'. Reason: {reason or 'Administrative refund'}.",
                notification_type='Payment Refunded'
            )
            db.session.add(notif)
            db.session.commit()
            return True, None
        except Exception as e:
            db.session.rollback()
            logger.exception("Refund recording failed")
            return False, "Refund could not be recorded due to a server error. Please try again."

    # -------------------------------------------------------------------------
    # 8. Query, Filter, and KPI Metrics
    # -------------------------------------------------------------------------
    @classmethod
    def get_admin_bills(cls, flat_id=None, building_id=None, category_id=None,
                        status=None, assigned_to=None, date_from=None, date_to=None,
                        search_query=None):
        query = Bill.query.join(Flat).join(Building).join(BillCategory)

        if flat_id:
            query = query.filter(Bill.flat_id == flat_id)
        if building_id:
            query = query.filter(Flat.building_id == building_id)
        if category_id:
            query = query.filter(Bill.category_id == category_id)
        if status:
            query = query.filter(Bill.status == status)
        if assigned_to:
            query = query.filter(Bill.assigned_to == assigned_to)
        if date_from:
            if isinstance(date_from, str):
                date_from = datetime.strptime(date_from, '%Y-%m-%d').date()
            query = query.filter(Bill.due_date >= date_from)
        if date_to:
            if isinstance(date_to, str):
                date_to = datetime.strptime(date_to, '%Y-%m-%d').date()
            query = query.filter(Bill.due_date <= date_to)
        if search_query:
            sq = f"%{search_query.strip()}%"
            query = query.filter(
                db.or_(
                    Bill.title.ilike(sq),
                    Bill.bill_number.ilike(sq),
                    Flat.flat_number.ilike(sq)
                )
            )

        return query.order_by(Bill.due_date.desc(), Bill.id.desc()).all()

    @classmethod
    def get_resident_allocations(cls, user_id, status=None, flat_id=None):
        """
        Retrieves all bill allocations for a user (Owner or Tenant).
        Enforces tenant / owner privacy rules.
        """
        query = BillAllocation.query.join(Bill).join(Flat).join(BillCategory)
        query = query.filter(BillAllocation.user_id == user_id)

        if status:
            query = query.filter(BillAllocation.status == status)
        if flat_id:
            query = query.filter(Bill.flat_id == flat_id)

        # Do not show cancelled bills in general list unless specifically queried
        if not status:
            query = query.filter(BillAllocation.status != 'Cancelled')

        return query.order_by(Bill.due_date.desc(), BillAllocation.id.desc()).all()

    @classmethod
    def get_admin_kpis(cls):
        bills = Bill.query.filter(Bill.status != 'Cancelled').all()
        total_bills = len(bills)
        total_billed = sum(float(b.total_amount) for b in bills)
        total_paid = sum(b.total_paid for b in bills)
        total_outstanding = sum(b.total_outstanding for b in bills)
        overdue_amt = sum(b.total_outstanding for b in bills if b.is_overdue)
        pending_verifications = BillPayment.query.filter_by(status='Pending Verification').count()

        return {
            'total_bills': total_bills,
            'total_billed': round(total_billed, 2),
            'total_paid': round(total_paid, 2),
            'total_outstanding': round(total_outstanding, 2),
            'overdue_amount': round(overdue_amt, 2),
            'pending_verifications': pending_verifications
        }

    @classmethod
    def get_resident_kpis(cls, user_id):
        allocs = BillAllocation.query.join(Bill).filter(
            BillAllocation.user_id == user_id,
            BillAllocation.status != 'Cancelled'
        ).all()

        total_bills = len(allocs)
        total_allocated = sum(float(a.allocated_amount) for a in allocs)
        total_paid = sum(float(a.amount_paid) for a in allocs)
        total_outstanding = sum(a.balance_due for a in allocs)
        overdue_amt = sum(a.balance_due for a in allocs if a.is_overdue)

        return {
            'total_bills': total_bills,
            'total_allocated': round(total_allocated, 2),
            'total_paid': round(total_paid, 2),
            'total_outstanding': round(total_outstanding, 2),
            'overdue_amount': round(overdue_amt, 2)
        }

    # -------------------------------------------------------------------------
    # 8b. Combined Checkout, Timeline & Bulk Helpers
    # -------------------------------------------------------------------------
    @classmethod
    def get_unpaid_allocations(cls, user_id):
        """All non-cancelled allocations with a positive balance for a resident."""
        allocs = BillAllocation.query.join(Bill).filter(
            BillAllocation.user_id == user_id,
            BillAllocation.status != 'Cancelled',
            Bill.status != 'Cancelled',
        ).order_by(Bill.due_date.asc(), BillAllocation.id.asc()).all()
        return [a for a in allocs if a.balance_due > 0]

    @classmethod
    def get_payment_timeline(cls, allocation):
        """Chronological status timeline shown on the allocation ledger."""
        bill = allocation.bill
        events = [{
            'date': bill.issue_date,
            'title': 'Bill issued',
            'detail': f"Bill #{bill.bill_number} · {bill.billing_period or 'General'} · Due {bill.due_date.strftime('%d %b %Y') if bill.due_date else '—'}",
            'tone': 'done',
        }]
        payments = sorted(allocation.payments, key=lambda p: p.payment_date or datetime.min)
        for p in payments:
            if p.status == 'Verified':
                tone, label = 'done', 'Payment verified'
                detail = f"{format_inr(p.amount_paid)} via {p.payment_method}"
                if p.receipt:
                    detail += f" · Receipt #{p.receipt.receipt_number} issued"
            elif p.status == 'Rejected':
                tone, label = 'danger', 'Payment rejected'
                detail = f"{format_inr(p.amount_paid)} via {p.payment_method} · {p.notes or 'Rejected by admin'}"
            elif p.status in ('Pending Verification', 'Processing', 'Initiated'):
                tone, label = 'pending', 'Payment submitted — awaiting verification'
                detail = f"{format_inr(p.amount_paid)} via {p.payment_method}"
                if p.transaction_reference:
                    detail += f" · Ref {p.transaction_reference}"
            else:
                tone, label = 'muted', f"Payment {p.status}"
                detail = f"{format_inr(p.amount_paid)} via {p.payment_method}"
            events.append({'date': p.payment_date, 'title': label, 'detail': detail, 'tone': tone})

        if allocation.status == 'Paid':
            verified_dates = [p.verified_at for p in payments if p.verified_at]
            events.append({
                'date': max(verified_dates) if verified_dates else bill.due_date,
                'title': 'Allocation fully settled',
                'detail': 'No balance remaining on this bill share.',
                'tone': 'done',
            })
        elif allocation.is_overdue and allocation.balance_due > 0:
            events.append({
                'date': bill.due_date,
                'title': 'Due date passed',
                'detail': f"{format_inr(allocation.balance_due)} still outstanding.",
                'tone': 'danger',
            })
        elif allocation.balance_due <= 0:
            events.append({
                'date': bill.due_date,
                'title': 'Allocation settled',
                'detail': 'No balance remaining on this bill share.',
                'tone': 'done',
            })
        return events

    # -------------------------------------------------------------------------
    # 9. CSV Export Generator
    # -------------------------------------------------------------------------
    @classmethod
    def export_bills_csv(cls, bills):
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            'Bill Number', 'Tower / Building', 'Flat Number', 'Category',
            'Category Type', 'Bill Title', 'Billing Period', 'Total Amount (₹)',
            'Assigned To', 'Split Type', 'Issue Date', 'Due Date', 'Status',
            'Total Paid (₹)', 'Late Fees (₹)', 'Outstanding Balance (₹)'
        ])

        for b in bills:
            writer.writerow([
                b.bill_number,
                b.flat.building.name if b.flat and b.flat.building else '',
                b.flat.flat_number if b.flat else '',
                b.category.name if b.category else '',
                b.category.category_type if b.category else '',
                b.title,
                b.billing_period or '',
                f"{b.total_amount:.2f}",
                b.assigned_to,
                b.split_type,
                b.issue_date.strftime('%Y-%m-%d') if b.issue_date else '',
                b.due_date.strftime('%Y-%m-%d') if b.due_date else '',
                b.status,
                f"{b.total_paid:.2f}",
                f"{b.total_late_fees:.2f}",
                f"{b.total_outstanding:.2f}"
            ])

        return output.getvalue()

