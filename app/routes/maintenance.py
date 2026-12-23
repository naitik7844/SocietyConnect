from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from utils.decorators import role_required
from utils.validators import safe_redirect_target
from services.maintenance_service import MaintenanceService
from services.payment_service import PaymentService
from models import Flat, Building, Resident, Maintenance

maintenance_bp = Blueprint('maintenance', __name__, url_prefix='/maintenance')

@maintenance_bp.route('/')
@login_required
def list_bills():
    status = request.args.get('status')
    if current_user.is_admin:
        if status:
            bills = Maintenance.query.filter_by(status=status).order_by(Maintenance.due_date.desc()).all()
        else:
            bills = MaintenanceService.get_all_bills()
        buildings = Building.query.all()
        flats = Flat.query.all()
        return render_template('maintenance/maintenance.html', bills=bills, buildings=buildings, flats=flats, current_status=status)
    else:
        resident = Resident.query.filter_by(user_id=current_user.id).first()
        if not resident:
            flash("No flat associated with your resident profile.", 'warning')
            return redirect(url_for('dashboard.index'))
        if status:
            bills = Maintenance.query.filter_by(flat_id=resident.flat_id, status=status).order_by(Maintenance.due_date.desc()).all()
        else:
            bills = MaintenanceService.get_bills_by_flat(resident.flat_id)
        return render_template('maintenance/maintenance.html', bills=bills, current_status=status)

@maintenance_bp.route('/add_bill', methods=['GET', 'POST'])
@login_required
@role_required('Admin')
def add_bill():
    flats = Flat.query.all()
    buildings = Building.query.all()
    
    flats_data = []
    for flat in flats:
        res_names = ", ".join([r.user.username for r in flat.residents if r.user]) if flat.residents else "Vacant"
        flats_data.append({
            'id': flat.id,
            'flat_number': flat.flat_number,
            'building_name': flat.building.name if flat.building else '',
            'resident_name': res_names
        })

    if request.method == 'POST':
        bill_type = request.form.get('bill_type')  # Individual or Bulk
        title = request.form.get('title')
        due_date = request.form.get('due_date')

        try:
            amount = float(request.form.get('amount'))
            if amount <= 0 or amount != amount:  # reject non-positive and NaN
                raise ValueError
        except (TypeError, ValueError):
            flash("Please enter a valid, positive bill amount.", 'danger')
            return render_template(
                'maintenance/add_bill.html', flats=flats, buildings=buildings, flats_data=flats_data
            ), 400

        if bill_type == 'Individual':
            try:
                flat_id = int(request.form.get('flat_id'))
            except (TypeError, ValueError):
                flash("Please select a valid flat.", 'danger')
                return render_template(
                    'maintenance/add_bill.html', flats=flats, buildings=buildings, flats_data=flats_data
                ), 400
            bill, error = MaintenanceService.generate_bill(
                flat_id=flat_id,
                title=title,
                amount=amount,
                due_date=due_date
            )
            if error:
                flash(error, 'danger')
            else:
                flash("Maintenance bill generated successfully!", 'success')
        else:
            # Bulk bill per Building
            try:
                building_id = int(request.form.get('building_id'))
            except (TypeError, ValueError):
                flash("Please select a valid building.", 'danger')
                return render_template(
                    'maintenance/add_bill.html', flats=flats, buildings=buildings, flats_data=flats_data
                ), 400
            count, error = MaintenanceService.generate_bulk_bills(
                building_id=building_id,
                title=title,
                amount=amount,
                due_date=due_date
            )
            if error:
                flash(error, 'danger')
            else:
                flash(f"Successfully generated {count} bills for the selected building.", 'success')
        
        return redirect(url_for('maintenance.list_bills'))

    return render_template('maintenance/add_bill.html', flats=flats, buildings=buildings, flats_data=flats_data)


@maintenance_bp.route('/pay/<int:bill_id>', methods=['POST'])
@login_required
@role_required('Admin')
def pay_bill(bill_id):
    # Legacy manual settlement path: restricted to Admin so residents cannot
    # self-mark bills as paid without verified payment evidence.
    bill = MaintenanceService.get_bill_by_id(bill_id)
    if not bill:
        flash("Bill not found.", 'danger')
        return redirect(url_for('dashboard.index'))

    # Verify authorization
    if not current_user.is_admin:
        resident = Resident.query.filter_by(user_id=current_user.id).first()
        if not resident or resident.flat_id != bill.flat_id:
            flash("You are not authorized to pay this bill.", 'danger')
            return redirect(url_for('dashboard.index'))

    payment_method = request.form.get('payment_method', 'Card')
    transaction_id = request.form.get('transaction_id') or request.form.get('transaction_reference')
    
    # Synthesize transaction ID if specific method provided
    if not transaction_id:
        import uuid
        if payment_method in ['Card', 'Credit Card', 'Debit Card']:
            card_num = (request.form.get('card_number') or '').replace(' ', '')
            last4 = card_num[-4:] if len(card_num) >= 4 else 'XXXX'
            transaction_id = f"CARD-{last4}-{uuid.uuid4().hex[:6].upper()}"
        elif payment_method == 'UPI':
            upi_ref = request.form.get('upi_ref') or request.form.get('upi_id')
            transaction_id = f"UPI-{upi_ref}" if upi_ref else None
        elif payment_method == 'NetBanking':
            bank_ref = request.form.get('bank_ref')
            transaction_id = f"NB-{bank_ref}" if bank_ref else None
        elif payment_method == 'Bank Transfer':
            neft_ref = request.form.get('neft_ref')
            transaction_id = f"NEFT-{neft_ref}" if neft_ref else None
        elif payment_method == 'Cheque':
            cheque_no = request.form.get('cheque_number')
            transaction_id = f"CHQ-{cheque_no}" if cheque_no else None

    payment, error = PaymentService.process_payment(
        maintenance_id=bill_id,
        payment_method=payment_method,
        amount_paid=bill.amount,
        transaction_id=transaction_id
    )

    if error:
        flash(error, 'danger')
    else:
        flash(f"Payment of ${bill.amount} processed successfully via {payment_method}! Transaction: {payment.transaction_id}", 'success')

    return redirect(safe_redirect_target(request.referrer, url_for('dashboard.index'), request.host_url))
