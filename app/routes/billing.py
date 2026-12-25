import os
import uuid
from datetime import date, timedelta
from decimal import Decimal
from flask import (
    Blueprint, render_template, redirect, url_for, flash,
    request, Response, send_file, current_app, jsonify
)
from flask_login import login_required, current_user
from models.db import db
from utils.decorators import role_required
from utils.validators import safe_redirect_target
from utils.payment_methods import get_payment_methods, get_payment_details, PAYMENT_METHOD_KEYS
from utils.formatting import format_inr
from utils.qr import build_upi_uri, qr_data_uri
from utils.society_settings import get_society_settings, save_society_settings, SETTING_LABELS
from utils.email import email_configured
from services.billing_service import BillingService
from services.razorpay_service import RazorpayService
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

billing_bp = Blueprint('billing', __name__, url_prefix='/billing')


def _normalize_payment_method(raw):
    method = (raw or 'UPI').strip()
    if method in ('Cheque / DD',):
        method = 'Cheque'
    elif method in ('Bank Transfer (NEFT/RTGS/IMPS)',):
        method = 'Bank Transfer'
    return method


def _resolve_payment_reference(payment_method, form):
    """Use the explicit reference if given, otherwise synthesise one from method-specific fields."""
    transaction_reference = (form.get('transaction_reference') or '').strip() or None
    if transaction_reference:
        return transaction_reference
    if payment_method in ['Credit Card', 'Debit Card']:
        card_num = (form.get('card_number') or '').replace(' ', '')
        last4 = card_num[-4:] if len(card_num) >= 4 else 'XXXX'
        card_type = form.get('card_type', 'Card')
        return f"{card_type} *{last4}"
    if payment_method == 'UPI':
        upi_id = form.get('upi_id')
        upi_ref = form.get('upi_ref')
        return upi_ref or upi_id or 'UPI-Payment'
    if payment_method == 'Net Banking':
        bank_name = form.get('bank_name') or 'Net Banking'
        bank_ref = form.get('bank_ref')
        return f"{bank_name}: {bank_ref}" if bank_ref else bank_name
    if payment_method in ['Bank Transfer', 'Bank Transfer (NEFT/RTGS/IMPS)']:
        neft_ref = form.get('neft_ref')
        return neft_ref or 'NEFT/IMPS Transfer'
    if payment_method in ['Cheque', 'Cheque / DD']:
        cheque_no = form.get('cheque_number')
        cheque_bank = form.get('cheque_bank')
        return f"Chq #{cheque_no} ({cheque_bank})" if cheque_no else 'Cheque Payment'
    if payment_method == 'Digital Wallet':
        wallet_name = form.get('wallet_name', 'Wallet')
        wallet_phone = form.get('wallet_phone')
        return f"{wallet_name} ({wallet_phone})" if wallet_phone else wallet_name
    if payment_method == 'Cash':
        cash_slip = (form.get('cash_receipt_no') or '').strip()
        return cash_slip or 'Cash at Counter'
    return None


# -----------------------------------------------------------------------------
# 1. Dashboard & Listing Views
# -----------------------------------------------------------------------------
@billing_bp.route('/')
@login_required
def index():
    """
    Landing router for /billing:
    - Admin: redirected to / rendered as admin bills panel
    - Owner/Resident/Tenant: redirected to my_bills
    """
    if current_user.is_admin:
        return admin_bills()
    else:
        return redirect(url_for('billing.my_bills'))


@billing_bp.route('/admin')
@login_required
@role_required('Admin')
def admin_bills():
    BillingService.ensure_default_categories()

    # Query parameters
    flat_id = request.args.get('flat_id', type=int)
    building_id = request.args.get('building_id', type=int)
    category_id = request.args.get('category_id', type=int)
    status = request.args.get('status')
    assigned_to = request.args.get('assigned_to')
    date_from = request.args.get('date_from')
    date_to = request.args.get('date_to')
    search_query = request.args.get('q')

    bills = BillingService.get_admin_bills(
        flat_id=flat_id,
        building_id=building_id,
        category_id=category_id,
        status=status,
        assigned_to=assigned_to,
        date_from=date_from,
        date_to=date_to,
        search_query=search_query
    )

    kpis = BillingService.get_admin_kpis()
    categories = BillingService.get_all_categories()
    buildings = Building.query.order_by(Building.name.asc()).all()
    flats = Flat.query.order_by(Flat.flat_number.asc()).all()
    pending_payments = BillPayment.query.filter_by(status='Pending Verification').order_by(BillPayment.payment_date.desc()).all()

    return render_template(
        'billing/admin_bills.html',
        bills=bills,
        kpis=kpis,
        categories=categories,
        buildings=buildings,
        flats=flats,
        pending_payments=pending_payments,
        current_status=status,
        current_building=building_id,
        current_flat=flat_id,
        current_category=category_id,
        current_assigned_to=assigned_to,
        search_query=search_query
    )


@billing_bp.route('/my-bills')
@login_required
def my_bills():
    """
    Dedicated Owner and Tenant portal for bills & payments.
    Strictly isolated: users only see allocations linked to their own account.
    """
    BillingService.ensure_default_categories()

    status = request.args.get('status')
    allocations = BillingService.get_resident_allocations(
        user_id=current_user.id,
        status=status
    )
    kpis = BillingService.get_resident_kpis(current_user.id)

    # Fetch user's registered flat(s)
    resident_rec = Resident.query.filter_by(user_id=current_user.id).first()
    flat = resident_rec.flat if resident_rec else None

    # Fetch user's notifications
    notifications = BillingNotification.query.filter_by(
        user_id=current_user.id
    ).order_by(BillingNotification.created_at.desc()).limit(10).all()

    unpaid_allocations = BillingService.get_unpaid_allocations(current_user.id)
    total_due = round(sum((float(a.balance_due) for a in unpaid_allocations), 0.0), 2)
    recent_payments = (
        BillPayment.query
        .filter_by(user_id=current_user.id)
        .order_by(BillPayment.payment_date.desc(), BillPayment.id.desc())
        .limit(10)
        .all()
    )

    return render_template(
        'billing/my_bills.html',
        allocations=allocations,
        kpis=kpis,
        flat=flat,
        resident=resident_rec,
        notifications=notifications,
        current_status=status,
        unpaid_allocations=unpaid_allocations,
        total_due=total_due,
        recent_payments=recent_payments,
    )


# -----------------------------------------------------------------------------
# 2. Bill Creation & Management (Admin Only)
# -----------------------------------------------------------------------------
@billing_bp.route('/create', methods=['GET', 'POST'])
@login_required
@role_required('Admin')
def create_bill():
    BillingService.ensure_default_categories()

    if request.method == 'POST':
        flat_id = request.form.get('flat_id', type=int)
        category_id = request.form.get('category_id', type=int)
        title = request.form.get('title')
        description = request.form.get('description')
        billing_period = request.form.get('billing_period')
        total_amount = request.form.get('total_amount')
        assigned_to = request.form.get('assigned_to')
        split_type = request.form.get('split_type', 'None')
        split_owner_val = request.form.get('split_owner_val')
        split_tenant_val = request.form.get('split_tenant_val')
        issue_date = request.form.get('issue_date')
        due_date = request.form.get('due_date')
        late_fee_type = request.form.get('late_fee_type', 'None')
        late_fee_rate = request.form.get('late_fee_rate', 0.0)
        is_recurring = request.form.get('is_recurring') == '1'
        recurring_frequency = request.form.get('recurring_frequency')

        attachment_file = request.files.get('attachment')

        bill, error = BillingService.create_bill(
            flat_id=flat_id,
            category_id=category_id,
            title=title,
            total_amount=total_amount,
            assigned_to=assigned_to,
            due_date=due_date,
            issue_date=issue_date,
            description=description,
            billing_period=billing_period,
            split_type=split_type,
            split_owner_val=split_owner_val,
            split_tenant_val=split_tenant_val,
            late_fee_type=late_fee_type,
            late_fee_rate=late_fee_rate,
            is_recurring=is_recurring,
            recurring_frequency=recurring_frequency,
            created_by_user_id=current_user.id,
            attachment_file=attachment_file
        )

        if error:
            flash(error, 'danger')
        else:
            flash(f"Bill '{bill.title}' (#{bill.bill_number}) created successfully for ₹{bill.total_amount:.2f}!", 'success')
            return redirect(url_for('billing.admin_bills'))

    categories = BillingService.get_all_categories()
    flats = Flat.query.order_by(Flat.building_id.asc(), Flat.flat_number.asc()).all()
    buildings = Building.query.order_by(Building.name.asc()).all()

    # Pre-build structured flat info for dynamic frontend preview
    flats_data = []
    for f in flats:
        parties = BillingService.get_flat_parties(f.id)
        owner = parties['owner']
        tenant = parties['tenant']
        flats_data.append({
            'id': f.id,
            'flat_number': f.flat_number,
            'building_name': f.building.name if f.building else '',
            'occupancy_status': f.occupancy_status,
            'owner_id': owner.id if owner else None,
            'owner_name': owner.username if owner else None,
            'tenant_id': tenant.id if tenant else None,
            'tenant_name': tenant.username if tenant else None,
        })

    return render_template(
        'billing/create_bill.html',
        categories=categories,
        flats=flats,
        buildings=buildings,
        flats_data=flats_data
    )


@billing_bp.route('/edit/<int:bill_id>', methods=['GET', 'POST'])
@login_required
@role_required('Admin')
def edit_bill(bill_id):
    bill = Bill.query.get_or_404(bill_id)

    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        due_date = request.form.get('due_date')
        late_fee_type = request.form.get('late_fee_type')
        late_fee_rate = request.form.get('late_fee_rate')

        success, error = BillingService.edit_bill(
            bill_id=bill_id,
            title=title,
            description=description,
            due_date=due_date,
            late_fee_type=late_fee_type,
            late_fee_rate=late_fee_rate
        )

        if error:
            flash(error, 'danger')
        else:
            flash("Bill updated successfully.", 'success')
            return redirect(url_for('billing.bill_details', bill_id=bill_id))

    return render_template('billing/edit_bill.html', bill=bill)


@billing_bp.route('/cancel/<int:bill_id>', methods=['POST'])
@login_required
@role_required('Admin')
def cancel_bill(bill_id):
    reason = request.form.get('cancellation_reason', 'Administrative cancellation')
    success, error = BillingService.cancel_bill(
        bill_id=bill_id,
        cancelled_by_user_id=current_user.id,
        reason=reason
    )

    if error:
        flash(error, 'danger')
    else:
        flash("Bill has been cancelled successfully.", 'info')

    return redirect(url_for('billing.admin_bills'))


# -----------------------------------------------------------------------------
# 3. Bill & Allocation Details Views
# -----------------------------------------------------------------------------
@billing_bp.route('/details/<int:bill_id>')
@login_required
def bill_details(bill_id):
    bill = Bill.query.get_or_404(bill_id)

    # Security check: Admin or allocated user can view
    if not current_user.is_admin:
        user_allocations = [a for a in bill.allocations if a.user_id == current_user.id]
        if not user_allocations:
            flash("You are not authorized to view this bill.", 'danger')
            return redirect(url_for('billing.my_bills'))

    return render_template('billing/bill_detail.html', bill=bill)


@billing_bp.route('/my-bills/<int:allocation_id>')
@login_required
def allocation_detail(allocation_id):
    alloc = BillAllocation.query.get_or_404(allocation_id)

    # Strict IDOR check
    if not current_user.is_admin and alloc.user_id != current_user.id:
        flash("Unauthorized access attempt.", 'danger')
        return redirect(url_for('billing.my_bills'))

    timeline = BillingService.get_payment_timeline(alloc)
    return render_template(
        'billing/allocation_detail.html',
        allocation=alloc,
        bill=alloc.bill,
        timeline=timeline,
        payment_details=get_payment_details(),
    )


# -----------------------------------------------------------------------------
# 4. Payment Submission & Verification
# -----------------------------------------------------------------------------
@billing_bp.route('/pay/<int:allocation_id>', methods=['POST'])
@billing_bp.route('/submit-payment/<int:allocation_id>', methods=['POST'], endpoint='submit_allocation_payment')
@login_required
def submit_payment(allocation_id):
    alloc = BillAllocation.query.get_or_404(allocation_id)

    # Strict IDOR check
    if not current_user.is_admin and alloc.user_id != current_user.id:
        flash("Unauthorized payment submission.", 'danger')
        return redirect(url_for('billing.my_bills'))

    amount = request.form.get('amount')
    payment_method = _normalize_payment_method(request.form.get('payment_method'))
    if payment_method not in PAYMENT_METHOD_KEYS:
        flash("Unsupported payment method selected.", 'danger')
        return redirect(safe_redirect_target(request.referrer, url_for('billing.my_bills'), request.host_url))

    transaction_reference = _resolve_payment_reference(payment_method, request.form)
    notes = request.form.get('notes')
    proof_file = request.files.get('payment_proof')

    payment, error = BillingService.submit_payment(
        allocation_id=allocation_id,
        user_id=current_user.id,
        amount_paid=amount,
        payment_method=payment_method,
        transaction_reference=transaction_reference,
        notes=notes,
        attachment_file=proof_file
    )

    if error:
        flash(error, 'danger')
    else:
        flash(
            f"Payment of ₹{payment.amount_paid:.2f} submitted successfully via {payment_method}! "
            f"Status is 'Pending Verification' until verified by the society administrator.",
            'success'
        )
        # Payments recorded from the Payment Wall return to the allocation ledger
        # so the resident can immediately see the pending entry in history.
        if request.referrer and f'/billing/checkout/{allocation_id}' in request.referrer:
            return redirect(url_for('billing.allocation_detail', allocation_id=allocation_id))

    return redirect(safe_redirect_target(request.referrer, url_for('billing.my_bills'), request.host_url))


@billing_bp.route('/payment/verify/<int:payment_id>', methods=['POST'])
@login_required
@role_required('Admin')
def verify_payment(payment_id):
    notes = request.form.get('verification_notes')
    receipt, error = BillingService.verify_payment(
        payment_id=payment_id,
        admin_user_id=current_user.id,
        notes=notes
    )

    if error:
        flash(error, 'danger')
    else:
        flash(f"Payment verified successfully! Receipt #{receipt.receipt_number} issued.", 'success')

    return redirect(safe_redirect_target(request.referrer, url_for('billing.admin_bills'), request.host_url))


@billing_bp.route('/payment/reject/<int:payment_id>', methods=['POST'])
@login_required
@role_required('Admin')
def reject_payment(payment_id):
    reason = request.form.get('rejection_reason', 'Payment verification failed')
    success, error = BillingService.reject_payment(
        payment_id=payment_id,
        admin_user_id=current_user.id,
        reason=reason
    )

    if error:
        flash(error, 'danger')
    else:
        flash("Payment has been marked as Rejected.", 'warning')

    return redirect(safe_redirect_target(request.referrer, url_for('billing.admin_bills'), request.host_url))


# -----------------------------------------------------------------------------
# 5. Late Fee Operations
# -----------------------------------------------------------------------------
@billing_bp.route('/late-fee/waive/<int:late_fee_id>', methods=['POST'])
@login_required
@role_required('Admin')
def waive_late_fee(late_fee_id):
    reason = request.form.get('waiver_reason')
    success, error = BillingService.waive_late_fee(
        late_fee_id=late_fee_id,
        waived_by_user_id=current_user.id,
        reason=reason
    )

    if error:
        flash(error, 'danger')
    else:
        flash("Late fee waived successfully with audit record.", 'success')

    return redirect(safe_redirect_target(request.referrer, url_for('billing.admin_bills'), request.host_url))


@billing_bp.route('/late-fee/apply', methods=['POST'])
@login_required
@role_required('Admin')
def trigger_late_fees():
    count, error = BillingService.apply_late_fees()
    if error:
        flash(error, 'danger')
    else:
        flash(f"Applied {count} late fee(s) to overdue bills.", 'info')

    return redirect(url_for('billing.admin_bills'))


# -----------------------------------------------------------------------------
# 6. Export and Printable Documents (PDF/Print)
# -----------------------------------------------------------------------------
@billing_bp.route('/export')
@login_required
@role_required('Admin')
def export_csv():
    bills = BillingService.get_admin_bills()
    csv_data = BillingService.export_bills_csv(bills)

    return Response(
        csv_data,
        mimetype='text/csv',
        headers={
            'Content-Disposition': 'attachment; filename=societyconnect_bills_export.csv'
        }
    )


@billing_bp.route('/bill/<int:bill_id>/print')
@billing_bp.route('/bill/<int:bill_id>/print-view', endpoint='print_bill')
@login_required
def printable_bill(bill_id):
    bill = Bill.query.get_or_404(bill_id)

    # Security check: Admin or allocated user
    if not current_user.is_admin:
        user_allocations = [a for a in bill.allocations if a.user_id == current_user.id]
        if not user_allocations:
            flash("Unauthorized access.", 'danger')
            return redirect(url_for('billing.my_bills'))

    return render_template('billing/printable_bill.html', bill=bill)


@billing_bp.route('/receipt/<int:receipt_id>/print')
@billing_bp.route('/receipt/<int:receipt_id>/print-view', endpoint='print_receipt')
@login_required
def printable_receipt(receipt_id):
    receipt = PaymentReceipt.query.get_or_404(receipt_id)
    payment = receipt.payment

    # Security check: Admin or payer
    if not current_user.is_admin and payment.user_id != current_user.id:
        flash("Unauthorized access.", 'danger')
        return redirect(url_for('billing.my_bills'))

    return render_template('billing/printable_receipt.html', receipt=receipt, payment=payment, bill=payment.bill)


# -----------------------------------------------------------------------------
# 7. Dynamic JSON API for Frontend
# -----------------------------------------------------------------------------
@billing_bp.route('/api/flat-parties/<int:flat_id>')
@login_required
@role_required('Admin')
def get_flat_parties_api(flat_id):
    parties = BillingService.get_flat_parties(flat_id)
    return jsonify({
        'owner_id': parties['owner'].id if parties['owner'] else None,
        'owner_name': parties['owner'].username if parties['owner'] else None,
        'tenant_id': parties['tenant'].id if parties['tenant'] else None,
        'tenant_name': parties['tenant'].username if parties['tenant'] else None,
        'occupancy_status': parties['flat'].occupancy_status if parties['flat'] else 'Vacant'
    })


# -----------------------------------------------------------------------------
# 8. Real Online Payment Gateway (Razorpay Checkout) Workflow
# -----------------------------------------------------------------------------
@billing_bp.route('/checkout/<int:allocation_id>')
@login_required
def checkout(allocation_id):
    """
    Dedicated payment checkout page for an allocation.
    Calculates payable amount securely on the backend from database records.
    """
    alloc = BillAllocation.query.get_or_404(allocation_id)
    if not current_user.is_admin and alloc.user_id != current_user.id:
        flash("You are not authorized to view checkout for this bill.", "danger")
        return redirect(url_for('billing.my_bills'))

    if alloc.status == 'Cancelled':
        flash("This bill allocation has been cancelled.", "warning")
        return redirect(url_for('billing.my_bills'))

    if alloc.balance_due <= 0:
        flash("This bill allocation is already fully settled.", "info")
        return redirect(url_for('billing.allocation_detail', allocation_id=alloc.id))

    key_id, _, _ = RazorpayService.get_credentials()
    is_configured = RazorpayService.is_configured()

    details = get_payment_details()
    upi_uri = build_upi_uri(
        details['upi_id'], details['society_name'],
        amount=alloc.balance_due,
        note=f"Bill {alloc.bill.bill_number}",
    )

    return render_template(
        'billing/checkout.html',
        allocation=alloc,
        bill=alloc.bill,
        razorpay_key_id=key_id,
        is_configured=is_configured,
        payment_methods=get_payment_methods(),
        payment_details=details,
        upi_uri=upi_uri,
        upi_qr=qr_data_uri(upi_uri) if upi_uri else '',
        user=current_user
    )


@billing_bp.route('/checkout/<int:allocation_id>/create-order', methods=['POST'])
@login_required
def create_checkout_order(allocation_id):
    """
    Initiates payment and creates an authentic Razorpay order server-side.
    Strictly validates the payable amount against database balance records.
    """
    alloc = BillAllocation.query.get(allocation_id)
    if not alloc:
        return jsonify({'success': False, 'error': 'Allocation record not found.'}), 404

    if not current_user.is_admin and alloc.user_id != current_user.id:
        return jsonify({'success': False, 'error': 'Unauthorized to initiate payment on this allocation.'}), 403

    data = request.get_json(silent=True) or request.form
    payment_type = data.get('payment_type', 'full')
    custom_amount = data.get('amount')

    amount_to_pay = None
    if payment_type == 'partial' and custom_amount:
        amount_to_pay = custom_amount

    payment, order, error = BillingService.initiate_online_payment(
        allocation_id=alloc.id,
        user_id=current_user.id,
        amount=amount_to_pay
    )

    if error:
        return jsonify({'success': False, 'error': error}), 400

    key_id, _, _ = RazorpayService.get_credentials()

    return jsonify({
        'success': True,
        'order': order,
        'payment_id': payment.id,
        'key_id': key_id,
        'amount': float(payment.amount_paid),
        'currency': payment.currency,
        'bill_title': alloc.bill.title,
        'bill_number': alloc.bill.bill_number,
        'user_name': current_user.username,
        'user_email': getattr(current_user, 'email', '') or '',
        'user_phone': getattr(current_user, 'phone', '') or ''
    })


@billing_bp.route('/checkout/verify-payment', methods=['POST'])
@login_required
def verify_checkout_payment():
    """
    Cryptographically verifies the HMAC-SHA256 signature from Razorpay.
    Only completes payment and issues receipt if signature is valid.
    """
    data = request.get_json(silent=True) or request.form
    payment_id = data.get('payment_id')
    razorpay_payment_id = data.get('razorpay_payment_id')
    razorpay_order_id = data.get('razorpay_order_id')
    razorpay_signature = data.get('razorpay_signature')

    if not razorpay_payment_id or not razorpay_order_id or not razorpay_signature:
        return jsonify({'success': False, 'error': 'Missing gateway verification parameters.'}), 400

    receipt, error, already_verified = BillingService.verify_and_complete_online_payment(
        payment_id=payment_id,
        razorpay_payment_id=razorpay_payment_id,
        razorpay_order_id=razorpay_order_id,
        razorpay_signature=razorpay_signature,
        current_user_id=current_user.id
    )

    if error:
        return jsonify({'success': False, 'error': error}), 400

    actual_payment_id = receipt.payment_id if receipt else payment_id
    redirect_url = url_for('billing.payment_success', payment_id=actual_payment_id)

    return jsonify({
        'success': True,
        'already_verified': already_verified,
        'redirect_url': redirect_url
    })


@billing_bp.route('/checkout/cancel-payment', methods=['POST'])
@login_required
def cancel_checkout_payment():
    """
    Records when a user dismisses the gateway modal.
    """
    data = request.get_json(silent=True) or request.form
    payment_id = data.get('payment_id')
    if payment_id:
        payment = BillPayment.query.get(payment_id)
        if payment and (payment.user_id == current_user.id or current_user.is_admin):
            if payment.status == 'Initiated':
                payment.status = 'Cancelled'
                payment.notes = (payment.notes or '') + " [Cancelled by user in checkout]"
                db.session.commit()
    return jsonify({'success': True})


@billing_bp.route('/payment-success/<int:payment_id>')
@login_required
def payment_success(payment_id):
    """
    Dedicated confirmation page after verified online payment.
    """
    payment = BillPayment.query.get_or_404(payment_id)
    if not current_user.is_admin and payment.user_id != current_user.id:
        flash("Unauthorized access to payment details.", "danger")
        return redirect(url_for('billing.my_bills'))

    receipt = payment.receipt
    return render_template(
        'billing/payment_success.html',
        payment=payment,
        receipt=receipt,
        bill=payment.bill,
        allocation=payment.allocation
    )


@billing_bp.route('/webhook/razorpay', methods=['POST'])
def razorpay_webhook():
    """
    Authoritative server-to-server webhook endpoint for Razorpay.
    Verifies payload signature against RAZORPAY_WEBHOOK_SECRET and handles events idempotently.
    """
    signature = request.headers.get('X-Razorpay-Signature')
    if not signature:
        return jsonify({'status': 'error', 'message': 'Missing X-Razorpay-Signature header'}), 400

    raw_body = request.get_data()
    payload = request.get_json(silent=True) or {}

    success, message = BillingService.process_webhook_event(
        payload=payload,
        signature=signature,
        raw_body=raw_body
    )

    if not success:
        return jsonify({'status': 'error', 'message': message}), 400

    return jsonify({'status': 'ok', 'message': message or 'Webhook processed successfully'}), 200


@billing_bp.route('/payment/refund/<int:payment_id>', methods=['POST'])
@login_required
@role_required('Admin')
def refund_payment(payment_id):
    """
    Admin action to record a refund and adjust the allocation balance ledger.
    """
    reason = request.form.get('refund_reason')
    refund_amount_raw = request.form.get('refund_amount')
    refund_amount = None
    if refund_amount_raw and refund_amount_raw.strip():
        try:
            refund_amount = Decimal(refund_amount_raw.strip())
        except Exception:
            flash("Invalid refund amount specified.", "danger")
            return redirect(safe_redirect_target(request.referrer, url_for('billing.admin_bills'), request.host_url))

    success, error = BillingService.record_refund(
        payment_id=payment_id,
        admin_user_id=current_user.id,
        refund_amount=refund_amount,
        reason=reason
    )

    if error:
        flash(f"Refund failed: {error}", "danger")
    else:
        flash("Payment refund recorded successfully. Ledger balance updated.", "success")

    return redirect(safe_redirect_target(request.referrer, url_for('billing.admin_bills'), request.host_url))


# -----------------------------------------------------------------------------
# 9. Verification Queue (Admin)
# -----------------------------------------------------------------------------
@billing_bp.route('/verifications')
@login_required
@role_required('Admin')
def verifications():
    """Dedicated queue with large proof previews and one-click Verify / Reject."""
    pending = BillPayment.query.filter_by(status='Pending Verification').order_by(
        BillPayment.payment_date.asc(), BillPayment.id.asc()
    ).all()
    recent = BillPayment.query.filter(
        BillPayment.status.in_(['Verified', 'Rejected', 'Refunded'])
    ).order_by(BillPayment.verified_at.desc(), BillPayment.id.desc()).limit(15).all()
    return render_template(
        'billing/verifications.html',
        pending_payments=pending,
        recent_payments=recent,
    )


# -----------------------------------------------------------------------------
# 10. Combined "Pay All Dues" Checkout
# -----------------------------------------------------------------------------
@billing_bp.route('/pay-all', methods=['GET', 'POST'])
@login_required
def pay_all():
    """
    Combined cart checkout: pays every selected unpaid allocation in one step.
    Each selected allocation gets its own pending payment record so the admin
    can verify them individually and a receipt is issued per bill share.
    """
    BillingService.ensure_default_categories()
    unpaid = BillingService.get_unpaid_allocations(current_user.id)

    if not unpaid:
        flash("You have no outstanding dues — everything is settled!", 'info')
        return redirect(url_for('billing.my_bills'))

    if request.method == 'POST':
        selected_ids = set()
        for raw in request.form.getlist('allocation_ids'):
            try:
                selected_ids.add(int(raw))
            except (TypeError, ValueError):
                continue
        chosen = [a for a in unpaid if a.id in selected_ids]
        if not chosen:
            flash("Select at least one due to pay.", 'warning')
            return redirect(url_for('billing.pay_all'))

        method = _normalize_payment_method(request.form.get('payment_method'))
        if method not in PAYMENT_METHOD_KEYS:
            flash("Unsupported payment method selected.", 'danger')
            return redirect(url_for('billing.pay_all'))

        reference = _resolve_payment_reference(method, request.form)
        if not reference or reference in ('UPI-Payment', 'NEFT/IMPS Transfer', 'Cheque Payment', 'Cash at Counter'):
            reference = f"PAYALL-{uuid.uuid4().hex[:8].upper()}"
        notes = (request.form.get('notes') or '').strip()
        proof = request.files.get('payment_proof')

        created = 0
        total_submitted = Decimal('0.00')
        errors = []
        for index, alloc in enumerate(chosen):
            amount = alloc.balance_due
            if amount <= 0:
                continue
            batch_note = f"{notes} [Pay-all: {len(chosen)} bill(s) in one payment]".strip()
            payment, error = BillingService.submit_payment(
                allocation_id=alloc.id,
                user_id=current_user.id,
                amount_paid=amount,
                payment_method=method,
                transaction_reference=reference,
                notes=batch_note,
                attachment_file=proof if index == 0 else None,
            )
            if error:
                errors.append(f"{alloc.bill.title}: {error}")
            else:
                created += 1
                total_submitted += Decimal(str(payment.amount_paid or 0))

        if created:
            flash(
                f"Submitted {created} payment(s) totalling {format_inr(total_submitted)} via {method}. "
                "They stay 'Pending Verification' until the society admin confirms them.",
                'success',
            )
            if errors:
                flash("Some bills could not be submitted: " + "; ".join(errors), 'warning')
            return redirect(url_for('billing.my_bills'))

        flash("Payments could not be submitted: " + "; ".join(errors or ['Unknown error']), 'danger')
        return redirect(url_for('billing.pay_all'))

    total_due = round(sum((float(a.balance_due) for a in unpaid), 0.0), 2)
    details = get_payment_details()
    upi_uri = build_upi_uri(
        details['upi_id'], details['society_name'], amount=total_due,
        note='Society dues',
    )
    return render_template(
        'billing/pay_all.html',
        allocations=unpaid,
        total_due=total_due,
        payment_methods=get_payment_methods(),
        payment_details=details,
        upi_uri=upi_uri,
        upi_qr=qr_data_uri(upi_uri) if upi_uri else '',
    )


# -----------------------------------------------------------------------------
# 11. Bulk Bill Generation (Admin)
# -----------------------------------------------------------------------------
@billing_bp.route('/bulk', methods=['GET', 'POST'])
@login_required
@role_required('Admin')
def bulk_bills():
    """Generate the same bill for many flats in one pass (e.g. monthly maintenance)."""
    BillingService.ensure_default_categories()
    categories = BillingService.get_all_categories()
    flats = Flat.query.order_by(Flat.building_id.asc(), Flat.flat_number.asc()).all()

    if request.method == 'POST':
        flat_ids = request.form.getlist('flat_ids')
        category_id = request.form.get('category_id', type=int)
        title = (request.form.get('title') or '').strip()
        description = (request.form.get('description') or '').strip()
        billing_period = (request.form.get('billing_period') or '').strip() or None
        total_amount = request.form.get('total_amount')
        assigned_to = request.form.get('assigned_to', 'Owner')
        issue_date = request.form.get('issue_date') or None
        due_date = request.form.get('due_date') or None

        if not flat_ids:
            flash("Select at least one flat to bill.", 'warning')
            return redirect(url_for('billing.bulk_bills'))
        if not title:
            flash("Enter a bill title.", 'warning')
            return redirect(url_for('billing.bulk_bills'))

        created = 0
        total_billed = Decimal('0.00')
        failures = []
        for raw_id in flat_ids:
            try:
                flat_id = int(raw_id)
            except (TypeError, ValueError):
                continue
            flat = Flat.query.get(flat_id)
            if not flat:
                continue
            bill, error = BillingService.create_bill(
                flat_id=flat.id,
                category_id=category_id,
                title=title,
                description=description,
                billing_period=billing_period,
                total_amount=total_amount,
                assigned_to=assigned_to,
                issue_date=issue_date,
                due_date=due_date,
                created_by_user_id=current_user.id,
            )
            if error:
                failures.append(f"Flat {flat.flat_number}: {error}")
            else:
                created += 1
                total_billed += Decimal(str(bill.total_amount or 0))

        if created:
            flash(f"{created} bill(s) generated totalling {format_inr(total_billed)}.", 'success')
            if failures:
                shown = '; '.join(failures[:5])
                more = f" (+{len(failures) - 5} more)" if len(failures) > 5 else ''
                flash(f"Skipped {len(failures)} flat(s): {shown}{more}", 'warning')
            return redirect(url_for('billing.admin_bills'))

        flash("No bills were generated. " + "; ".join(failures[:4] or ['Check the form and try again.']), 'danger')

    return render_template(
        'billing/bulk_bills.html',
        categories=categories,
        flats=flats,
        today=date.today().isoformat(),
        default_due=(date.today() + timedelta(days=15)).isoformat(),
    )


# -----------------------------------------------------------------------------
# 12. Society & Payment Settings (Admin, stored in DB)
# -----------------------------------------------------------------------------
@billing_bp.route('/settings', methods=['GET', 'POST'])
@login_required
@role_required('Admin')
def settings():
    """Admin-editable society profile and collection details used across the app."""
    if request.method == 'POST':
        updated = save_society_settings(request.form)
        flash(
            f"Society & payment settings saved ({updated} change(s)). "
            "They are now used on the Payment Wall, bills, receipts and gate passes.",
            'success',
        )
        return redirect(url_for('billing.settings'))

    return render_template(
        'billing/settings.html',
        settings=get_society_settings(),
        labels=SETTING_LABELS,
        email_enabled=email_configured(),
    )


