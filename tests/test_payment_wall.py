import unittest
from datetime import date, timedelta
from decimal import Decimal

from app import create_app
from config import TestConfig
from app.models import (
    db, User, Role, Building, Flat, Resident,
    BillCategory, BillPayment
)
from app.services.billing_service import BillingService
from app.utils.payment_methods import PAYMENT_METHODS, PAYMENT_METHOD_KEYS, get_payment_details


class PaymentWallTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(TestConfig)
        self.app_context = self.app.app_context()
        self.app_context.push()
        self.client = self.app.test_client()

        db.create_all()
        self._seed_data()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.app_context.pop()

    def _seed_data(self):
        admin_role = Role(name='Admin', description='Administrator')
        owner_role = Role(name='Owner', description='Flat Owner')
        tenant_role = Role(name='Resident', description='Tenant / Resident')
        db.session.add_all([admin_role, owner_role, tenant_role])
        db.session.commit()

        self.admin = User(username='admin_wall', email='admin_wall@society.com', role_id=admin_role.id)
        self.admin.set_password('AdminPass123!')
        self.owner = User(username='owner_wall', email='owner_wall@society.com', role_id=owner_role.id)
        self.owner.set_password('OwnerPass123!')
        self.tenant = User(username='tenant_wall', email='tenant_wall@society.com', role_id=tenant_role.id)
        self.tenant.set_password('TenantPass123!')
        db.session.add_all([self.admin, self.owner, self.tenant])
        db.session.commit()

        self.building = Building(name='Tower Payment', floors_count=8)
        db.session.add(self.building)
        db.session.commit()

        self.flat = Flat(
            building_id=self.building.id,
            flat_number='P-701',
            floor_number=7,
            occupancy_status='Rented'
        )
        db.session.add(self.flat)
        db.session.commit()

        db.session.add_all([
            Resident(user_id=self.owner.id, flat_id=self.flat.id, resident_type='Owner'),
            Resident(user_id=self.tenant.id, flat_id=self.flat.id, resident_type='Tenant'),
        ])
        db.session.commit()

        BillingService.ensure_default_categories()
        self.category = BillCategory.query.filter_by(name='Water Consumption Bill').first()

        self.bill, error = BillingService.create_bill(
            flat_id=self.flat.id,
            category_id=self.category.id,
            title='Payment Wall Test Bill',
            description='Bill used to exercise the Payment Wall',
            billing_period='Dec 2026',
            total_amount=Decimal('1500.00'),
            issue_date=date.today() - timedelta(days=2),
            due_date=date.today() + timedelta(days=12),
            assigned_to='Owner',
            created_by_user_id=self.admin.id
        )
        self.assertIsNone(error)
        self.allocation = self.bill.allocations[0]

    def _login(self, username, password):
        return self.client.post('/auth/login', data={
            'username': username,
            'password': password
        }, follow_redirects=True)

    def _clear_razorpay_config(self):
        self.app.config['RAZORPAY_KEY_ID'] = ''
        self.app.config['RAZORPAY_KEY_SECRET'] = ''
        self.app.config['RAZORPAY_WEBHOOK_SECRET'] = ''

    def test_method_catalog_is_unique_and_complete(self):
        self.assertEqual(
            PAYMENT_METHOD_KEYS,
            ['UPI', 'Credit Card', 'Debit Card', 'Net Banking', 'Digital Wallet',
             'Bank Transfer', 'Cheque', 'Cash']
        )
        self.assertEqual(len(PAYMENT_METHOD_KEYS), len(set(PAYMENT_METHOD_KEYS)))
        self.assertTrue(all(method['label'] and method['category'] in ('online', 'offline')
                            for method in PAYMENT_METHODS))
        details = get_payment_details()
        self.assertIn('upi_id', details)
        self.assertIn('account_number', details)
        self.assertIn('ifsc', details)

    def test_payment_wall_renders_all_methods_and_society_details(self):
        self._login('owner_wall', 'OwnerPass123!')
        res = self.client.get(f'/billing/checkout/{self.allocation.id}')
        self.assertEqual(res.status_code, 200)
        body = res.get_data(as_text=True)

        self.assertIn('Secure Checkout', body)
        self.assertIn('Payment Wall', body)
        self.assertIn('P-701', body)
        self.assertIn('1500.00', body)
        self.assertIn('data-gateway-configured="true"', body)
        self.assertIn('/static/css/payment-wall.css', body)
        self.assertIn('https://checkout.razorpay.com/v1/checkout.js', body)

        for method in PAYMENT_METHODS:
            self.assertIn(f'data-method="{method["key"]}"', body)
            self.assertIn(f'data-method-panel="{method["key"]}"', body)
            self.assertIn(method['label'], body)

        details = get_payment_details()
        self.assertIn(details['upi_id'], body)
        self.assertIn(details['account_number'], body)
        self.assertIn(details['ifsc'], body)
        self.assertIn('Pay Now', body)

    def test_payment_wall_verification_mode_without_razorpay_keys(self):
        self._clear_razorpay_config()
        self._login('owner_wall', 'OwnerPass123!')
        res = self.client.get(f'/billing/checkout/{self.allocation.id}')
        self.assertEqual(res.status_code, 200)
        body = res.get_data(as_text=True)

        self.assertIn('data-gateway-configured="false"', body)
        self.assertIn('Payment Wall is in verification mode', body)
        self.assertIn('Razorpay gateway keys are not configured', body)
        self.assertNotIn('https://checkout.razorpay.com/v1/checkout.js', body)
        # All eight methods remain selectable in verification mode.
        for method_key in PAYMENT_METHOD_KEYS:
            self.assertIn(f'data-method="{method_key}"', body)

    def test_manual_payments_from_wall_cover_every_method(self):
        self._clear_razorpay_config()
        self._login('owner_wall', 'OwnerPass123!')
        checkout_url = f'http://localhost/billing/checkout/{self.allocation.id}'

        samples = [
            ('UPI', {'upi_id': 'owner@okhdfcbank', 'upi_ref': '423456789012'}),
            ('Credit Card', {'transaction_reference': 'CC-AUTH-987654'}),
            ('Debit Card', {'transaction_reference': 'DC-AUTH-123456'}),
            ('Net Banking', {'bank_name': 'HDFC Bank', 'bank_ref': 'NB784930129'}),
            ('Digital Wallet', {'wallet_name': 'Amazon Pay', 'wallet_phone': '9876543210',
                                'transaction_reference': 'WLT-92837465'}),
            ('Bank Transfer', {'neft_ref': 'HDFCN26023849102'}),
            ('Cheque', {'cheque_number': '000124', 'cheque_date': '2026-12-20',
                        'cheque_bank': 'State Bank of India'}),
            ('Cash', {'cash_receipt_no': 'CASH-REC-2026-089'}),
        ]
        self.assertEqual(sorted(method for method, _ in samples), sorted(PAYMENT_METHOD_KEYS))

        for method, extra in samples:
            data = {
                'amount': '10.00',
                'payment_method': method,
                'notes': f'Paid via {method}',
            }
            data.update(extra)
            res = self.client.post(
                f'/billing/submit-payment/{self.allocation.id}',
                data=data,
                headers={'Referer': checkout_url},
                follow_redirects=False
            )
            self.assertEqual(res.status_code, 302, method)
            self.assertTrue(res.headers['Location'].endswith(f'/billing/my-bills/{self.allocation.id}'), method)

        payments = BillPayment.query.filter_by(allocation_id=self.allocation.id).all()
        self.assertEqual(len(payments), 8)
        self.assertEqual({p.payment_method for p in payments}, set(PAYMENT_METHOD_KEYS))
        for payment in payments:
            self.assertEqual(payment.status, 'Pending Verification')
            self.assertIsNotNone(payment.transaction_reference)
            self.assertTrue(payment.transaction_reference.strip())

        # Pending payments must not reduce the outstanding balance.
        db.session.refresh(self.allocation)
        self.assertEqual(self.allocation.status, 'Unpaid')
        self.assertEqual(float(self.allocation.balance_due), 1500.0)

    def test_unsupported_payment_method_is_rejected(self):
        self._login('owner_wall', 'OwnerPass123!')
        res = self.client.post(
            f'/billing/submit-payment/{self.allocation.id}',
            data={'amount': '100.00', 'payment_method': 'Bitcoin'},
            follow_redirects=True
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn('Unsupported payment method', res.get_data(as_text=True))
        self.assertEqual(BillPayment.query.count(), 0)

    def test_tenant_cannot_pay_owners_allocation_through_wall_endpoint(self):
        """Manual wall endpoint keeps IDOR protection for other residents."""
        self._login('tenant_wall', 'TenantPass123!')
        res = self.client.post(
            f'/billing/submit-payment/{self.allocation.id}',
            data={'amount': '100.00', 'payment_method': 'UPI', 'upi_ref': '423456789012'},
            follow_redirects=True
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn('Unauthorized payment submission', res.get_data(as_text=True))
        self.assertEqual(BillPayment.query.count(), 0)


if __name__ == '__main__':
    unittest.main()
