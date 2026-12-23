import unittest
import hmac
import hashlib
import json
from datetime import datetime, date, timedelta
from decimal import Decimal
from app import create_app
from config import TestConfig
from app.models import (
    db, User, Role, Building, Flat, Resident,
    BillCategory, Bill, BillAllocation, LateFee, BillPayment,
    PaymentReceipt, BillingNotification
)
from app.services.billing_service import BillingService
from app.services.razorpay_service import RazorpayService


class RazorpayCheckoutTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(TestConfig)
        self.app.config['RAZORPAY_KEY_ID'] = 'rzp_test_mockkey12345'
        self.app.config['RAZORPAY_KEY_SECRET'] = 'testsecretkeyabcdef987654321'
        self.app.config['RAZORPAY_WEBHOOK_SECRET'] = 'webhooksecretkey999'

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
        # Roles
        self.admin_role = Role(name="Admin", description="Administrator")
        self.owner_role = Role(name="Owner", description="Flat Owner")
        self.tenant_role = Role(name="Resident", description="Tenant / Resident")
        db.session.add_all([self.admin_role, self.owner_role, self.tenant_role])
        db.session.commit()

        # Users
        self.admin = User(
            username="society_admin",
            email="admin@society.com",
            role_id=self.admin_role.id
        )
        self.admin.set_password("AdminPass123!")

        self.owner = User(
            username="owner_user",
            email="owner@society.com",
            role_id=self.owner_role.id
        )
        self.owner.set_password("OwnerPass123!")

        self.tenant = User(
            username="tenant_user",
            email="tenant@society.com",
            role_id=self.tenant_role.id
        )
        self.tenant.set_password("TenantPass123!")

        db.session.add_all([self.admin, self.owner, self.tenant])
        db.session.commit()

        # Building & Flat
        self.building = Building(name="Tower Blue", floors_count=10)
        db.session.add(self.building)
        db.session.commit()

        self.flat = Flat(
            building_id=self.building.id,
            flat_number="B-402",
            floor_number=4,
            occupancy_status="Rented"
        )
        db.session.add(self.flat)
        db.session.commit()

        # Link Owner and Tenant residents to Flat
        self.owner_link = Resident(
            user_id=self.owner.id,
            flat_id=self.flat.id,
            resident_type="Owner"
        )
        self.tenant_link = Resident(
            user_id=self.tenant.id,
            flat_id=self.flat.id,
            resident_type="Tenant"
        )
        db.session.add_all([self.owner_link, self.tenant_link])
        db.session.commit()

        # Default Categories
        BillingService.ensure_default_categories()
        self.category = BillCategory.query.filter_by(name="Water Consumption Bill").first()

        # Create a bill allocated to Owner
        self.bill, error = BillingService.create_bill(
            society_id=1,
            flat_id=self.flat.id,
            category_id=self.category.id,
            title="Monthly Water Utility Bill",
            description="Water charges for April 2026",
            total_amount=Decimal('1500.00'),
            billing_period="Apr 2026",
            issue_date=date.today() - timedelta(days=5),
            due_date=date.today() + timedelta(days=10),
            assigned_to='Owner',
            created_by_user_id=self.admin.id
        )
        self.allocation = self.bill.allocations[0]

    def _login(self, username, password):
        return self.client.post('/auth/login', data={
            'username': username,
            'password': password
        }, follow_redirects=True)

    def _generate_valid_signature(self, order_id, payment_id):
        secret = self.app.config['RAZORPAY_KEY_SECRET']
        msg = f"{order_id}|{payment_id}".encode('utf-8')
        return hmac.new(secret.encode('utf-8'), msg, hashlib.sha256).hexdigest()

    def _generate_webhook_signature(self, raw_bytes):
        secret = self.app.config['RAZORPAY_WEBHOOK_SECRET']
        return hmac.new(secret.encode('utf-8'), raw_bytes, hashlib.sha256).hexdigest()

    # -------------------------------------------------------------------------
    # 1. Checkout Page Access & IDOR Security
    # -------------------------------------------------------------------------
    def test_checkout_page_access_owner(self):
        """Owner can access their own bill checkout page."""
        self._login("owner_user", "OwnerPass123!")
        res = self.client.get(f'/billing/checkout/{self.allocation.id}')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Secure Checkout", res.data)
        self.assertIn(b"B-402", res.data)
        self.assertIn(b"1500.00", res.data)

    def test_checkout_page_idor_protection(self):
        """Tenant cannot view or access checkout for owner's allocated bill."""
        self._login("tenant_user", "TenantPass123!")
        res = self.client.get(f'/billing/checkout/{self.allocation.id}', follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"You are not authorized to view checkout for this bill", res.data)

    def test_checkout_settled_allocation_redirects(self):
        """Fully settled allocation cannot be paid again via checkout."""
        self.allocation.amount_paid = Decimal('1500.00')
        self.allocation.status = 'Paid'
        db.session.commit()

        self._login("owner_user", "OwnerPass123!")
        res = self.client.get(f'/billing/checkout/{self.allocation.id}', follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"This bill allocation is already fully settled", res.data)

    # -------------------------------------------------------------------------
    # 2. Server-side Order Creation & Strict Backend Amount Validation
    # -------------------------------------------------------------------------
    def test_create_order_full_balance(self):
        """Creates order for the exact full balance due."""
        self._login("owner_user", "OwnerPass123!")
        res = self.client.post(
            f'/billing/checkout/{self.allocation.id}/create-order',
            json={'payment_type': 'full'}
        )
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data['success'])
        self.assertEqual(data['amount'], 1500.0)
        self.assertEqual(data['currency'], 'INR')
        self.assertTrue(data['order']['id'].startswith('order_'))

        # Payment record stored as 'Initiated'
        payment = BillPayment.query.get(data['payment_id'])
        self.assertIsNotNone(payment)
        self.assertEqual(payment.status, 'Initiated')
        self.assertEqual(payment.gateway_name, 'Razorpay')
        self.assertEqual(payment.gateway_order_id, data['order']['id'])

    def test_create_order_partial_amount(self):
        """Allows valid partial payment within [₹1.00, balance_due]."""
        self._login("owner_user", "OwnerPass123!")
        res = self.client.post(
            f'/billing/checkout/{self.allocation.id}/create-order',
            json={'payment_type': 'partial', 'amount': '500.00'}
        )
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data['success'])
        self.assertEqual(data['amount'], 500.0)

    def test_create_order_rejects_amount_exceeding_balance(self):
        """Frontend tampering attempt: amount > balance_due must be rejected by backend."""
        self._login("owner_user", "OwnerPass123!")
        res = self.client.post(
            f'/billing/checkout/{self.allocation.id}/create-order',
            json={'payment_type': 'partial', 'amount': '2000.00'}
        )
        self.assertEqual(res.status_code, 400)
        data = res.get_json()
        self.assertFalse(data['success'])
        self.assertIn("cannot exceed outstanding balance", data['error'])

    def test_create_order_rejects_amount_below_minimum(self):
        """Amount < ₹1.00 is rejected."""
        self._login("owner_user", "OwnerPass123!")
        res = self.client.post(
            f'/billing/checkout/{self.allocation.id}/create-order',
            json={'payment_type': 'partial', 'amount': '0.50'}
        )
        self.assertEqual(res.status_code, 400)
        data = res.get_json()
        self.assertFalse(data['success'])
        self.assertIn("Minimum payment amount is ₹1.00", data['error'])

    def test_create_order_unauthorized_user_blocked(self):
        """Tenant cannot initiate order on owner's allocation."""
        self._login("tenant_user", "TenantPass123!")
        res = self.client.post(
            f'/billing/checkout/{self.allocation.id}/create-order',
            json={'payment_type': 'full'}
        )
        self.assertEqual(res.status_code, 403)

    # -------------------------------------------------------------------------
    # 3. Cryptographic Signature Verification & Completion
    # -------------------------------------------------------------------------
    def test_verify_valid_signature_completes_payment(self):
        """Valid HMAC-SHA256 signature marks payment Successful, credits allocation, generates receipt."""
        self._login("owner_user", "OwnerPass123!")
        # 1. Initiate
        init_res = self.client.post(
            f'/billing/checkout/{self.allocation.id}/create-order',
            json={'payment_type': 'full'}
        )
        init_data = init_res.get_json()
        payment_id = init_data['payment_id']
        order_id = init_data['order']['id']

        # 2. Generate authentic HMAC signature
        mock_payment_id = "pay_test_capture_987654"
        valid_signature = self._generate_valid_signature(order_id, mock_payment_id)

        # 3. Verify
        verify_res = self.client.post(
            '/billing/checkout/verify-payment',
            json={
                'payment_id': payment_id,
                'razorpay_payment_id': mock_payment_id,
                'razorpay_order_id': order_id,
                'razorpay_signature': valid_signature
            }
        )
        self.assertEqual(verify_res.status_code, 200)
        verify_data = verify_res.get_json()
        self.assertTrue(verify_data['success'])
        self.assertIn(f"/billing/payment-success/{payment_id}", verify_data['redirect_url'])

        # Check DB state
        payment = BillPayment.query.get(payment_id)
        self.assertEqual(payment.status, 'Successful')
        self.assertEqual(payment.gateway_payment_id, mock_payment_id)
        self.assertEqual(payment.gateway_signature, valid_signature)
        self.assertIsNotNone(payment.receipt)
        self.assertTrue(payment.is_successful)

        # Allocation settled
        db.session.refresh(self.allocation)
        self.assertEqual(self.allocation.status, 'Paid')
        self.assertEqual(self.allocation.amount_paid, Decimal('1500.00'))
        self.assertEqual(self.allocation.balance_due, Decimal('0.00'))

        # Bill status updated
        db.session.refresh(self.bill)
        self.assertEqual(self.bill.status, 'Paid')

        # In-app notification sent
        notif = BillingNotification.query.filter_by(user_id=self.owner.id).order_by(BillingNotification.id.desc()).first()
        self.assertIsNotNone(notif)
        self.assertIn("Payment Successful", notif.title)

    def test_verify_tampered_signature_fails(self):
        """Tampered signature marks payment Failed and rejects transaction."""
        self._login("owner_user", "OwnerPass123!")
        init_res = self.client.post(
            f'/billing/checkout/{self.allocation.id}/create-order',
            json={'payment_type': 'full'}
        )
        init_data = init_res.get_json()
        payment_id = init_data['payment_id']
        order_id = init_data['order']['id']

        tampered_signature = "invalid_tampered_fake_signature_abc123"

        verify_res = self.client.post(
            '/billing/checkout/verify-payment',
            json={
                'payment_id': payment_id,
                'razorpay_payment_id': 'pay_test_99999',
                'razorpay_order_id': order_id,
                'razorpay_signature': tampered_signature
            }
        )
        self.assertEqual(verify_res.status_code, 400)
        verify_data = verify_res.get_json()
        self.assertFalse(verify_data['success'])
        self.assertIn("tampering detected", verify_data['error'].lower())

        payment = BillPayment.query.get(payment_id)
        self.assertEqual(payment.status, 'Failed')
        self.assertIsNone(payment.receipt)

        # Allocation balance intact
        db.session.refresh(self.allocation)
        self.assertEqual(self.allocation.balance_due, Decimal('1500.00'))

    def test_verify_idempotency(self):
        """Second verification call does not double-credit balance."""
        self._login("owner_user", "OwnerPass123!")
        init_res = self.client.post(
            f'/billing/checkout/{self.allocation.id}/create-order',
            json={'payment_type': 'full'}
        )
        init_data = init_res.get_json()
        payment_id = init_data['payment_id']
        order_id = init_data['order']['id']
        mock_payment_id = "pay_test_idempotent_111"
        valid_signature = self._generate_valid_signature(order_id, mock_payment_id)

        # First verification
        res1 = self.client.post('/billing/checkout/verify-payment', json={
            'payment_id': payment_id,
            'razorpay_payment_id': mock_payment_id,
            'razorpay_order_id': order_id,
            'razorpay_signature': valid_signature
        })
        self.assertTrue(res1.get_json()['success'])

        # Second verification
        res2 = self.client.post('/billing/checkout/verify-payment', json={
            'payment_id': payment_id,
            'razorpay_payment_id': mock_payment_id,
            'razorpay_order_id': order_id,
            'razorpay_signature': valid_signature
        })
        self.assertTrue(res2.get_json()['success'])
        self.assertTrue(res2.get_json()['already_verified'])

        # Allocation amount paid should remain 1500.00, not 3000.00
        db.session.refresh(self.allocation)
        self.assertEqual(self.allocation.amount_paid, Decimal('1500.00'))

    def test_cancel_checkout_payment(self):
        """User dismissing checkout marks Initiated payment as Cancelled."""
        self._login("owner_user", "OwnerPass123!")
        init_res = self.client.post(
            f'/billing/checkout/{self.allocation.id}/create-order',
            json={'payment_type': 'full'}
        )
        payment_id = init_res.get_json()['payment_id']

        cancel_res = self.client.post('/billing/checkout/cancel-payment', json={
            'payment_id': payment_id
        })
        self.assertEqual(cancel_res.status_code, 200)

        payment = BillPayment.query.get(payment_id)
        self.assertEqual(payment.status, 'Cancelled')

    # -------------------------------------------------------------------------
    # 4. Razorpay Webhooks
    # -------------------------------------------------------------------------
    def test_webhook_payment_captured(self):
        """Authoritative webhook marks payment as Successful and generates receipt."""
        payment, order, err = BillingService.initiate_online_payment(
            allocation_id=self.allocation.id,
            user_id=self.owner.id,
            amount=Decimal('1500.00')
        )
        self.assertIsNone(err)

        payload_dict = {
            "entity": "event",
            "account_id": "acc_test",
            "event": "payment.captured",
            "contains": ["payment"],
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_webhook_captured_555",
                        "entity": "payment",
                        "amount": 150000,
                        "currency": "INR",
                        "status": "captured",
                        "order_id": order['id'],
                        "method": "upi"
                    }
                }
            }
        }
        raw_body = json.dumps(payload_dict).encode('utf-8')
        sig = self._generate_webhook_signature(raw_body)

        res = self.client.post(
            '/billing/webhook/razorpay',
            data=raw_body,
            headers={
                'Content-Type': 'application/json',
                'X-Razorpay-Signature': sig
            }
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()['status'], 'ok')

        # Check DB
        db.session.refresh(payment)
        self.assertEqual(payment.status, 'Successful')
        self.assertEqual(payment.gateway_payment_id, 'pay_webhook_captured_555')
        self.assertIsNotNone(payment.receipt)

        db.session.refresh(self.allocation)
        self.assertEqual(self.allocation.status, 'Paid')

    def test_webhook_invalid_signature_rejected(self):
        """Webhook with invalid signature returns 400 and rejects update."""
        raw_body = b'{"event": "payment.captured"}'
        res = self.client.post(
            '/billing/webhook/razorpay',
            data=raw_body,
            headers={
                'Content-Type': 'application/json',
                'X-Razorpay-Signature': 'bogus_signature'
            }
        )
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.get_json()['status'], 'error')

    # -------------------------------------------------------------------------
    # 5. Admin Refund & Ledger Reversal
    # -------------------------------------------------------------------------
    def test_admin_refund_reverses_balance(self):
        """Admin can record refund, updating payment to Refunded and restoring balance."""
        # Setup verified payment
        payment, order, err = BillingService.initiate_online_payment(
            allocation_id=self.allocation.id,
            user_id=self.owner.id,
            amount=Decimal('1500.00')
        )
        sig = self._generate_valid_signature(order['id'], 'pay_test_refund_target')
        BillingService.verify_and_complete_online_payment(
            payment_id=payment.id,
            razorpay_payment_id='pay_test_refund_target',
            razorpay_order_id=order['id'],
            razorpay_signature=sig,
            current_user_id=self.owner.id
        )

        db.session.refresh(self.allocation)
        self.assertEqual(self.allocation.status, 'Paid')
        self.assertEqual(self.allocation.balance_due, Decimal('0.00'))

        # Admin performs refund
        self._login("society_admin", "AdminPass123!")
        res = self.client.post(
            f'/billing/payment/refund/{payment.id}',
            data={
                'refund_amount': '1500.00',
                'refund_reason': 'Duplicate charge reported by resident'
            },
            follow_redirects=True
        )
        self.assertEqual(res.status_code, 200)

        db.session.refresh(payment)
        self.assertEqual(payment.status, 'Refunded')
        self.assertEqual(payment.refund_amount, Decimal('1500.00'))
        self.assertEqual(payment.refund_reason, 'Duplicate charge reported by resident')

        # Ledger balance restored
        db.session.refresh(self.allocation)
        self.assertEqual(self.allocation.status, 'Unpaid')
        self.assertEqual(self.allocation.balance_due, Decimal('1500.00'))

    def test_non_admin_cannot_refund(self):
        """Non-admin user cannot trigger refund action."""
        payment = BillPayment(
            bill_id=self.bill.id,
            allocation_id=self.allocation.id,
            user_id=self.owner.id,
            amount_paid=Decimal('500.00'),
            currency='INR',
            payment_method='Razorpay',
            status='Successful'
        )
        db.session.add(payment)
        db.session.commit()

        self._login("tenant_user", "TenantPass123!")
        res = self.client.post(f'/billing/payment/refund/{payment.id}', data={
            'refund_amount': '500.00'
        }, follow_redirects=True)
        # Unauthorized access redirects or flashes danger
        self.assertNotEqual(payment.status, 'Refunded')


if __name__ == '__main__':
    unittest.main()
