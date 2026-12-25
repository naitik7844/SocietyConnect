"""Regression tests for the UX / usability roadmap features.

Covers: dashboards for every role, first-run checklist data, exports & backup,
health/manifest/service-worker endpoints, profile & password flows (including
forgot-password and admin reset), combined Pay All checkout, verification queue,
bulk bills, DB-backed society settings, notification centre, notice pin/read/
attachment/expiry, visitor pre-approval gate passes with one-tap check-in,
complaint comments/photos/resolution proof/ratings/staff jobs.
"""
import io
import os
import re
import unittest
import zipfile
from datetime import date, datetime, timedelta

from app import create_app
from config import TestConfig
from app.models import (
    db, Role, User, Building, Flat, Resident, Staff, BillCategory, Bill,
    BillAllocation, BillPayment, Notice, NoticeRead, Visitor, Complaint,
    ComplaintComment, ComplaintAttachment, SocietySetting, BillingNotification,
)
from app.services.billing_service import BillingService
from app.services.complaint_service import ComplaintService
from app.utils.society_settings import get_society_settings


class UXRoadmapTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(TestConfig)
        self.app_context = self.app.app_context()
        self.app_context.push()
        self.client = self.app.test_client()
        self.uploaded_paths = []

        db.create_all()
        self._seed()

    def tearDown(self):
        # Remove any files written to the temp upload folder during a test.
        upload_folder = self.app.config.get('UPLOAD_FOLDER')
        for rel_path in self.uploaded_paths:
            try:
                os.remove(os.path.join(upload_folder, rel_path))
            except OSError:
                pass
        db.session.remove()
        db.drop_all()
        self.app_context.pop()

    # ------------------------------------------------------------------
    # Fixtures / helpers
    # ------------------------------------------------------------------
    def _seed(self):
        roles = {}
        for name in ('Admin', 'Owner', 'Resident', 'Security', 'Staff'):
            role = Role(name=name, description=f'{name} role')
            db.session.add(role)
            roles[name] = role
        db.session.commit()

        def make_user(username, role, email=None):
            user = User(
                username=username,
                email=email or f'{username}@test.com',
                role_id=roles[role].id,
                phone='9876543210',
                status='Active',
            )
            user.set_password('Passw0rd!23')
            db.session.add(user)
            return user

        self.admin = make_user('admin', 'Admin')
        self.owner = make_user('owner', 'Owner')
        self.owner2 = make_user('owner2', 'Owner')
        self.security = make_user('security', 'Security')
        self.staff_user = make_user('staff_user', 'Staff')
        db.session.commit()

        building = Building(name='Tower A', floors_count=4)
        db.session.add(building)
        db.session.commit()

        self.flat1 = Flat(building_id=building.id, flat_number='A-101', floor_number=1, occupancy_status='Owner-Occupied')
        self.flat2 = Flat(building_id=building.id, flat_number='A-102', floor_number=1, occupancy_status='Owner-Occupied')
        db.session.add_all([self.flat1, self.flat2])
        db.session.commit()

        db.session.add_all([
            Resident(user_id=self.owner.id, flat_id=self.flat1.id, resident_type='Owner', emergency_contact='9876543210'),
            Resident(user_id=self.owner2.id, flat_id=self.flat2.id, resident_type='Owner', emergency_contact='9876543211'),
        ])
        self.electrician = Staff(
            user_id=self.staff_user.id,
            full_name='Anil Sharma',
            phone='9876500012',
            department='Electrical',
            staff_type='Maintenance',
            designation='Electrician',
            is_active=True,
        )
        db.session.add(self.electrician)
        db.session.commit()

        BillingService.ensure_default_categories()
        self.category = BillCategory.query.first()

        today = date.today()
        self.bill1, err1 = BillingService.create_bill(
            flat_id=self.flat1.id, category_id=self.category.id,
            title='Maintenance - December 2026', total_amount=1500.00,
            assigned_to='Owner', due_date=today + timedelta(days=10),
            issue_date=today, billing_period='Dec 2026', created_by_user_id=self.admin.id,
        )
        self.bill2, err2 = BillingService.create_bill(
            flat_id=self.flat1.id, category_id=self.category.id,
            title='Water - December 2026', total_amount=500.00,
            assigned_to='Owner', due_date=today + timedelta(days=5),
            issue_date=today, billing_period='Dec 2026', created_by_user_id=self.admin.id,
        )
        self.assertIsNone(err1)
        self.assertIsNone(err2)
        self.alloc1 = BillAllocation.query.filter_by(bill_id=self.bill1.id, user_id=self.owner.id).first()
        self.alloc2 = BillAllocation.query.filter_by(bill_id=self.bill2.id, user_id=self.owner.id).first()
        self.assertIsNotNone(self.alloc1)
        self.assertIsNotNone(self.alloc2)

    def _login(self, username, password='Passw0rd!23'):
        self.client.get('/auth/logout')
        return self.client.post(
            '/auth/login',
            data={'username': username, 'password': password},
            follow_redirects=True,
        )

    def _track_upload(self, rel_path):
        self.uploaded_paths.append(rel_path)

    # ------------------------------------------------------------------
    # Dashboards, PWA endpoints, exports
    # ------------------------------------------------------------------
    def test_dashboards_render_for_all_roles(self):
        self._login('admin')
        res = self.client.get('/dashboard/')
        self.assertEqual(res.status_code, 200)
        body = res.get_data(as_text=True)
        self.assertIn('Society Overview', body)
        self.assertIn('Getting started checklist', body)
        self.assertIn('Exports', body)

        self._login('owner')
        res = self.client.get('/dashboard/')
        self.assertEqual(res.status_code, 200)
        body = res.get_data(as_text=True)
        self.assertIn('My Recent Bills', body)
        self.assertIn('Pay All Dues', body)
        self.assertIn('Maintenance - December 2026', body)
        self.assertIn('Gate Passes', body)

        self._login('security')
        res = self.client.get('/dashboard/')
        self.assertEqual(res.status_code, 200)
        body = res.get_data(as_text=True)
        self.assertIn('Security Checkpoint', body)
        self.assertIn('Expected Visitors Today', body)

        self._login('staff_user')
        res = self.client.get('/dashboard/')
        self.assertEqual(res.status_code, 302)
        self.assertIn('/complaint/my-jobs', res.headers['Location'])
        res = self.client.get('/complaint/my-jobs')
        self.assertEqual(res.status_code, 200)
        self.assertIn('My Jobs', res.get_data(as_text=True))

    def test_health_manifest_service_worker_and_favicon(self):
        res = self.client.get('/healthz')
        self.assertEqual(res.status_code, 200)
        payload = res.get_json()
        self.assertEqual(payload.get('status'), 'ok')
        self.assertIn('database', payload)

        res = self.client.get('/manifest.webmanifest')
        self.assertEqual(res.status_code, 200)
        self.assertIn('SocietyConnect', res.get_data(as_text=True))

        res = self.client.get('/sw.js')
        self.assertEqual(res.status_code, 200)
        self.assertIn('javascript', res.content_type)

        res = self.client.get('/favicon.ico')
        self.assertEqual(res.status_code, 200)

    def test_exports_backup_and_authorization(self):
        # A visitor + complaint so every export has at least a header row.
        self._login('admin')
        res = self.client.get('/dashboard/exports')
        self.assertEqual(res.status_code, 200)
        self.assertIn('Exports &amp; Backup', res.get_data(as_text=True))

        res = self.client.get('/dashboard/export/residents')
        self.assertEqual(res.status_code, 200)
        self.assertIn('text/csv', res.content_type)
        csv_body = res.get_data(as_text=True)
        self.assertIn('owner@test.com', csv_body)

        res = self.client.get('/dashboard/export/allocations')
        self.assertEqual(res.status_code, 200)
        self.assertIn('bill_allocations', res.headers.get('Content-Disposition', ''))

        res = self.client.get('/dashboard/export/does-not-exist')
        self.assertEqual(res.status_code, 404)

        res = self.client.get('/dashboard/backup')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.mimetype, 'application/zip')
        with zipfile.ZipFile(io.BytesIO(res.data)) as zf:
            names = set(zf.namelist())
            self.assertIn('residents.csv', names)
            self.assertIn('payments.csv', names)
            self.assertIn('society_settings.json', names)

        self._login('owner')
        self.assertIn(self.client.get('/dashboard/exports').status_code, (302, 403))
        self.assertIn(self.client.get('/dashboard/export/residents').status_code, (302, 403))

    # ------------------------------------------------------------------
    # Auth: profile, change password, forgot/reset, admin reset
    # ------------------------------------------------------------------
    def test_profile_and_change_password(self):
        self._login('owner')
        res = self.client.get('/auth/profile')
        self.assertEqual(res.status_code, 200)
        self.assertIn('owner@test.com', res.get_data(as_text=True))

        res = self.client.post(
            '/auth/profile',
            data={'email': 'owner.new@test.com', 'phone': '9123456780'},
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        db.session.refresh(self.owner)
        self.assertEqual(self.owner.email, 'owner.new@test.com')
        self.assertEqual(self.owner.phone, '9123456780')

        # Wrong current password must not change anything.
        res = self.client.post(
            '/auth/change-password',
            data={'current_password': 'wrong-pass', 'new_password': 'NewPassw0rd!45', 'confirm_password': 'NewPassw0rd!45'},
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        db.session.refresh(self.owner)
        self.assertTrue(self.owner.check_password('Passw0rd!23'))

        # Correct current password rotates the hash.
        res = self.client.post(
            '/auth/change-password',
            data={'current_password': 'Passw0rd!23', 'new_password': 'NewPassw0rd!45', 'confirm_password': 'NewPassw0rd!45'},
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        db.session.refresh(self.owner)
        self.assertTrue(self.owner.check_password('NewPassw0rd!45'))
        self.assertFalse(self.owner.check_password('Passw0rd!23'))

    def test_forgot_password_inline_reset_link_flow(self):
        self.client.get('/auth/logout')
        # Unknown combination gets a generic error and no link.
        res = self.client.post('/auth/forgot-password', data={'username': 'owner', 'email': 'wrong@test.com'})
        self.assertEqual(res.status_code, 200)
        self.assertNotIn('/auth/reset-password/', res.get_data(as_text=True))

        res = self.client.post('/auth/forgot-password', data={'username': 'owner', 'email': 'owner@test.com'})
        self.assertEqual(res.status_code, 200)
        body = res.get_data(as_text=True)
        match = re.search(r'/auth/reset-password/([A-Za-z0-9_\-]+)', body)
        self.assertIsNotNone(match, 'Reset link should be shown when email delivery is not configured')
        token = match.group(1)

        res = self.client.get(f'/auth/reset-password/{token}')
        self.assertEqual(res.status_code, 200)

        res = self.client.post(
            f'/auth/reset-password/{token}',
            data={'new_password': 'ResetPassw0rd!99', 'confirm_password': 'ResetPassw0rd!99'},
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn('/auth/login', res.request.path)
        db.session.refresh(self.owner)
        self.assertTrue(self.owner.check_password('ResetPassw0rd!99'))

        # The same token cannot be reused.
        res = self.client.post(
            f'/auth/reset-password/{token}',
            data={'new_password': 'AnotherPassw0rd!11', 'confirm_password': 'AnotherPassw0rd!11'},
            follow_redirects=True,
        )
        self.assertIn('/auth/forgot-password', res.request.path)
        db.session.refresh(self.owner)
        self.assertTrue(self.owner.check_password('ResetPassw0rd!99'))

    def test_admin_can_reset_another_users_password(self):
        self._login('admin')
        res = self.client.post(f'/auth/admin/reset-password/{self.owner.id}', follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn('Temporary password', res.get_data(as_text=True))
        db.session.refresh(self.owner)
        self.assertFalse(self.owner.check_password('Passw0rd!23'))

        # Non-admin cannot reset passwords.
        self._login('owner2')
        res = self.client.post(f'/auth/admin/reset-password/{self.owner.id}')
        self.assertEqual(res.status_code, 403)

    # ------------------------------------------------------------------
    # Billing: Pay All, verification queue, bulk, settings
    # ------------------------------------------------------------------
    def test_pay_all_combined_checkout_and_verification_queue(self):
        self._login('owner')
        res = self.client.get('/billing/pay-all')
        self.assertEqual(res.status_code, 200)
        body = res.get_data(as_text=True)
        self.assertIn('Pay All', body)
        self.assertIn('Maintenance - December 2026', body)

        res = self.client.post(
            '/billing/pay-all',
            data={
                'allocation_ids': [str(self.alloc1.id), str(self.alloc2.id)],
                'payment_method': 'UPI',
                'upi_id': 'owner@okaxis',
                'notes': 'Clearing December dues',
            },
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)

        payments = BillPayment.query.filter_by(user_id=self.owner.id).order_by(BillPayment.id.asc()).all()
        self.assertEqual(len(payments), 2)
        self.assertEqual({p.allocation_id for p in payments}, {self.alloc1.id, self.alloc2.id})
        self.assertEqual(round(sum(float(p.amount_paid) for p in payments), 2), 2000.00)
        for p in payments:
            self.assertEqual(p.status, 'Pending Verification')
            self.assertEqual(p.payment_method, 'UPI')
            self.assertEqual(p.transaction_reference, 'owner@okaxis')
            self.assertIn('[Pay-all: 2 bill(s) in one payment]', p.notes or '')

        # The owner's bills page shows the pending-verification state and totals.
        res = self.client.get('/billing/my-bills')
        self.assertEqual(res.status_code, 200)
        page = res.get_data(as_text=True)
        self.assertIn('Pending verification', page)

        # Admin verification queue lists both payments and can verify one.
        self._login('admin')
        res = self.client.get('/billing/verifications')
        self.assertEqual(res.status_code, 200)
        queue_body = res.get_data(as_text=True)
        self.assertIn('owner@okaxis', queue_body)
        self.assertIn('Maintenance - December 2026', queue_body)

        res = self.client.post(f'/billing/payment/verify/{payments[0].id}', data={}, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        db.session.refresh(payments[0])
        self.assertEqual(payments[0].status, 'Verified')
        self.assertIsNotNone(payments[0].receipt)

        # Owner received notifications for submission / verification.
        notes = BillingNotification.query.filter_by(user_id=self.owner.id).all()
        self.assertTrue(len(notes) > 0)

    def test_admin_can_update_society_settings_and_generate_bulk_bills(self):
        self._login('admin')
        res = self.client.get('/billing/settings')
        self.assertEqual(res.status_code, 200)

        res = self.client.post(
            '/billing/settings',
            data={
                'society_name': 'Palm Grove Residency',
                'upi_id': 'palmgrove@okicici',
                'bank_name': 'ICICI Bank, Pune',
                'account_number': '123400001234',
                'ifsc': 'ICIC0001234',
                'office_location': 'Clubhouse Reception',
                'office_hours': 'Mon-Sat 10 AM - 5 PM',
                'contact_email': 'office@palmgrove.test',
                'contact_phone': '+91 20 4000 1234',
                'society_address': 'Baner Road, Pune',
            },
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertGreaterEqual(SocietySetting.query.count(), 1)
        settings = get_society_settings()
        self.assertEqual(settings['society_name'], 'Palm Grove Residency')
        self.assertEqual(settings['upi_id'], 'palmgrove@okicici')

        # The new name propagates to owner-facing pages (Payment Wall / bills).
        self._login('owner')
        res = self.client.get('/billing/checkout/%d' % self.alloc1.id)
        self.assertEqual(res.status_code, 200)
        checkout_body = res.get_data(as_text=True)
        self.assertIn('Secure Checkout', checkout_body)
        self.assertIn('Payment Wall', checkout_body)
        self.assertIn('1500.00', checkout_body)
        self.assertIn('Pay Now', checkout_body)

        # Bulk bill generation creates one bill per selected flat.
        self._login('admin')
        res = self.client.post(
            '/billing/bulk',
            data={
                'flat_ids': [str(self.flat2.id)],
                'category_id': str(self.category.id),
                'title': 'Bulk Maintenance - January 2027',
                'billing_period': 'Jan 2027',
                'total_amount': '1800',
                'assigned_to': 'Owner',
                'issue_date': date.today().isoformat(),
                'due_date': (date.today() + timedelta(days=15)).isoformat(),
            },
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        bill = Bill.query.filter_by(title='Bulk Maintenance - January 2027').first()
        self.assertIsNotNone(bill)
        self.assertEqual(bill.flat_id, self.flat2.id)
        alloc = BillAllocation.query.filter_by(bill_id=bill.id, user_id=self.owner2.id).first()
        self.assertIsNotNone(alloc)
        self.assertEqual(float(alloc.allocated_amount), 1800.0)

    def test_owner_bills_and_allocation_ledger_pages(self):
        self._login('owner')
        res = self.client.get('/billing/my-bills')
        self.assertEqual(res.status_code, 200)
        body = res.get_data(as_text=True)
        self.assertIn('Pay All', body)
        self.assertIn('Maintenance - December 2026', body)

        res = self.client.get(f'/billing/my-bills/{self.alloc1.id}')
        self.assertEqual(res.status_code, 200)
        detail = res.get_data(as_text=True)
        self.assertIn('Payment Status Timeline', detail)
        self.assertIn('Bill issued', detail)

        # Another owner cannot view this allocation.
        self._login('owner2')
        res = self.client.get(f'/billing/my-bills/{self.alloc1.id}')
        self.assertIn(res.status_code, (302, 403, 404))

    # ------------------------------------------------------------------
    # Notifications
    # ------------------------------------------------------------------
    def test_notification_centre_and_open_flow(self):
        self._login('owner')
        self.client.post(
            '/billing/pay-all',
            data={
                'allocation_ids': [str(self.alloc1.id)],
                'payment_method': 'UPI',
                'upi_id': 'owner@okaxis',
            },
        )
        self._login('admin')
        notif = BillingNotification.query.filter_by(user_id=self.admin.id).order_by(BillingNotification.id.desc()).first()
        self.assertIsNotNone(notif)

        res = self.client.get('/notifications/')
        self.assertEqual(res.status_code, 200)
        self.assertIn(notif.title, res.get_data(as_text=True))

        res = self.client.get(f'/notifications/{notif.id}/open')
        self.assertEqual(res.status_code, 302)
        db.session.refresh(notif)
        self.assertTrue(notif.is_read)

        # A user cannot open somebody else's notification.
        other = BillingNotification(user_id=self.owner.id, title='Private', message='For owner only', notification_type='General')
        db.session.add(other)
        db.session.commit()
        res = self.client.get(f'/notifications/{other.id}/open')
        self.assertIn(res.status_code, (302, 403, 404))
        db.session.refresh(other)
        self.assertFalse(other.is_read)

    # ------------------------------------------------------------------
    # Notices: pin, expiry, read tracking, attachment
    # ------------------------------------------------------------------
    def test_notice_pin_expiry_read_tracking_and_attachment(self):
        self._login('admin')
        res = self.client.post(
            '/notice/add',
            data={
                'title': 'Pinned AGM Notice',
                'content': 'AGM on Sunday at 6 PM in the clubhouse.',
                'is_pinned': '1',
                'expiry_date': (date.today() + timedelta(days=10)).isoformat(),
            },
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        pinned = Notice.query.filter_by(title='Pinned AGM Notice').first()
        self.assertIsNotNone(pinned)
        self.assertTrue(pinned.is_pinned)
        self.assertIsNotNone(pinned.expiry_date)

        # Attachment upload (PDF) on a second notice.
        res = self.client.post(
            '/notice/add',
            data={
                'title': 'Circular with attachment',
                'content': 'See attached circular.',
                'attachment': (io.BytesIO(b'%PDF-1.4 test circular'), 'circular.pdf'),
            },
            content_type='multipart/form-data',
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        with_att = Notice.query.filter_by(title='Circular with attachment').first()
        self.assertIsNotNone(with_att)
        self.assertTrue(with_att.attachment_path)
        self.assertTrue(with_att.attachment_path.startswith('notices/'))
        self._track_upload(with_att.attachment_path)

        # Expired notice: hidden from residents, visible to admin with ?show=expired.
        expired = Notice(
            title='Old Expired Notice', content='This should be hidden.',
            created_by_user_id=self.admin.id,
            expiry_date=date.today() - timedelta(days=1),
        )
        db.session.add(expired)
        db.session.commit()

        res = self.client.get('/notice/')
        self.assertEqual(res.status_code, 200)
        self.assertIn('Pinned AGM Notice', res.get_data(as_text=True))

        self._login('owner')
        res = self.client.get('/notice/')
        body = res.get_data(as_text=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn('Pinned AGM Notice', body)
        self.assertIn('Pinned', body)
        self.assertNotIn('Old Expired Notice', body)
        # Pinned notices are listed before non-pinned ones (ignore the navbar previews).
        main_body = body[body.index('<main'):]
        self.assertLess(main_body.index('Pinned AGM Notice'), main_body.index('Circular with attachment'))

        # Mark as read creates a NoticeRead row exactly once.
        self.client.post(f'/notice/read/{pinned.id}')
        self.client.post(f'/notice/read/{pinned.id}')
        self.assertEqual(NoticeRead.query.filter_by(notice_id=pinned.id, user_id=self.owner.id).count(), 1)

        # Resident cannot pin or publish.
        res = self.client.post(f'/notice/pin/{with_att.id}')
        self.assertEqual(res.status_code, 403)

        # Admin toggles pin.
        self._login('admin')
        res = self.client.get('/notice/?show=expired')
        self.assertIn('Old Expired Notice', res.get_data(as_text=True))
        self.client.post(f'/notice/pin/{with_att.id}', follow_redirects=True)
        db.session.refresh(with_att)
        self.assertTrue(with_att.is_pinned)

        # Publishing a notice notifies other active members.
        owner_notes = BillingNotification.query.filter_by(user_id=self.owner.id, notification_type='Notice').count()
        self.assertGreaterEqual(owner_notes, 2)

    # ------------------------------------------------------------------
    # Visitors: pre-approval, gate pass QR, check-in, search
    # ------------------------------------------------------------------
    def test_visitor_gate_pass_flow(self):
        self._login('owner')
        res = self.client.get('/visitor/my')
        self.assertEqual(res.status_code, 200)

        res = self.client.post(
            '/visitor/my/add',
            data={
                'name': 'Ramesh Plumber',
                'country_code': '+91',
                'phone': '9812345678',
                'purpose': 'Tap repair',
                'expected_at': (datetime.now() + timedelta(hours=3)).strftime('%Y-%m-%dT%H:%M'),
                'vehicle_number': 'KA-01-AB-1234',
            },
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        visitor = Visitor.query.filter_by(name='Ramesh Plumber').first()
        self.assertIsNotNone(visitor)
        self.assertEqual(visitor.status, 'Expected')
        self.assertTrue(visitor.is_preapproved)
        self.assertTrue(visitor.gate_pass_code and visitor.gate_pass_code.startswith('GM-'))
        self.assertEqual(visitor.flat_id, self.flat1.id)
        self.assertEqual(visitor.created_by_user_id, self.owner.id)

        res = self.client.get(f'/visitor/gate-pass/{visitor.id}')
        self.assertEqual(res.status_code, 200)
        pass_body = res.get_data(as_text=True)
        self.assertIn(visitor.gate_pass_code, pass_body)
        self.assertIn('data:image', pass_body)

        # Another resident cannot view this pass.
        self._login('owner2')
        res = self.client.get(f'/visitor/gate-pass/{visitor.id}')
        self.assertIn(res.status_code, (302, 403))

        # Residents cannot check visitors in.
        res = self.client.post(f'/visitor/check-in/{visitor.id}')
        self.assertEqual(res.status_code, 403)

        # Security sees the expected visitor on the dashboard and ledger.
        self._login('security')
        res = self.client.get('/dashboard/')
        self.assertEqual(res.status_code, 200)
        dash = res.get_data(as_text=True)
        self.assertIn('Ramesh Plumber', dash)
        self.assertIn(visitor.gate_pass_code, dash)

        res = self.client.get('/visitor/?status=Expected')
        self.assertEqual(res.status_code, 200)
        self.assertIn('Ramesh Plumber', res.get_data(as_text=True))

        # Search by vehicle number finds the visitor.
        res = self.client.get('/visitor/?q=KA-01-AB-1234')
        self.assertEqual(res.status_code, 200)
        self.assertIn('Ramesh Plumber', res.get_data(as_text=True))

        # One-tap check-in then check-out.
        res = self.client.post(f'/visitor/check-in/{visitor.id}', follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        db.session.refresh(visitor)
        self.assertEqual(visitor.status, 'Checked-In')
        self.assertIsNotNone(visitor.check_in_time)

        res = self.client.post(f'/visitor/checkout/{visitor.id}', follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        db.session.refresh(visitor)
        self.assertEqual(visitor.status, 'Checked-Out')

    def test_resident_can_cancel_own_gate_pass(self):
        self._login('owner')
        self.client.post(
            '/visitor/my/add',
            data={
                'name': 'Cancelled Guest', 'country_code': '+91', 'phone': '9812345679',
                'purpose': 'Guest',
            },
        )
        visitor = Visitor.query.filter_by(name='Cancelled Guest').first()
        self.assertIsNotNone(visitor)
        res = self.client.post(f'/visitor/preapprove/{visitor.id}/cancel', follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        db.session.refresh(visitor)
        self.assertEqual(visitor.status, 'Cancelled')

        # Another resident cannot cancel it.
        self._login('owner2')
        res = self.client.post(f'/visitor/preapprove/{visitor.id}/cancel')
        self.assertEqual(res.status_code, 403)

    # ------------------------------------------------------------------
    # Complaints: photo, comments, staff job flow, proof, rating
    # ------------------------------------------------------------------
    def test_complaint_thread_proof_rating_and_staff_jobs(self):
        self._login('owner')
        res = self.client.post(
            '/complaint/add',
            data={
                'title': 'Lobby light flickering',
                'description': 'The lobby tube light flickers all night.',
                'category': 'Electrical',
                'photo': (io.BytesIO(b'\x89PNG\r\n\x1a\n fake image bytes'), 'lobby.png'),
            },
            content_type='multipart/form-data',
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        complaint = Complaint.query.filter_by(title='Lobby light flickering').first()
        self.assertIsNotNone(complaint)
        initial_att = ComplaintAttachment.query.filter_by(complaint_id=complaint.id).all()
        self.assertEqual(len(initial_att), 1)
        self._track_upload(initial_att[0].file_path)
        self.assertFalse(initial_att[0].is_resolution_proof)

        # Resident can comment on their own ticket.
        res = self.client.post(
            f'/complaint/{complaint.id}/comment',
            data={'message': 'It stops flickering when someone holds the switch.'},
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(ComplaintComment.query.filter_by(complaint_id=complaint.id).count(), 1)
        self.assertIn('flickering', res.get_data(as_text=True))

        # Admin assigns the eligible electrician.
        self._login('admin')
        res = self.client.post(
            f'/complaint/assign/{complaint.id}',
            data={'staff_id': str(self.electrician.id)},
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        db.session.refresh(complaint)
        self.assertEqual(complaint.status, 'Assigned')
        self.assertEqual(complaint.assigned_to_staff_id, self.electrician.id)

        # Staff lands on My Jobs and sees the assigned ticket.
        self._login('staff_user')
        res = self.client.get('/complaint/')
        self.assertEqual(res.status_code, 302)
        self.assertIn('/complaint/my-jobs', res.headers['Location'])
        res = self.client.get('/complaint/my-jobs')
        self.assertEqual(res.status_code, 200)
        self.assertIn('Lobby light flickering', res.get_data(as_text=True))

        # Assigned staff can view, comment, start and resolve with proof.
        res = self.client.get(f'/complaint/{complaint.id}')
        self.assertEqual(res.status_code, 200)
        res = self.client.post(
            f'/complaint/{complaint.id}/comment',
            data={'message': 'Replacing the starter and tube today.'},
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(ComplaintComment.query.filter_by(complaint_id=complaint.id).count(), 2)

        res = self.client.post(f'/complaint/start/{complaint.id}', follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        db.session.refresh(complaint)
        self.assertEqual(complaint.status, 'In Progress')

        res = self.client.post(
            f'/complaint/resolve/{complaint.id}',
            data={
                'resolution_notes': 'Replaced tube light starter and 20W LED tube.',
                'resolution_proof': (io.BytesIO(b'\x89PNG\r\n\x1a\n proof image'), 'fixed.png'),
            },
            content_type='multipart/form-data',
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        db.session.refresh(complaint)
        self.assertEqual(complaint.status, 'Resolved')
        proofs = ComplaintAttachment.query.filter_by(complaint_id=complaint.id, is_resolution_proof=True).all()
        self.assertEqual(len(proofs), 1)
        self._track_upload(proofs[0].file_path)

        # Unrelated resident cannot view, comment or rate.
        self._login('owner2')
        self.assertIn(self.client.get(f'/complaint/{complaint.id}').status_code, (302, 403))
        self.assertIn(
            self.client.post(f'/complaint/{complaint.id}/comment', data={'message': 'Snooping'}).status_code,
            (302, 403),
        )
        self.assertIn(
            self.client.post(f'/complaint/{complaint.id}/rate', data={'rating': '1'}).status_code,
            (302, 403),
        )
        db.session.refresh(complaint)
        self.assertIsNone(complaint.satisfaction_rating)

        # The creator rates the resolution; the rating is shown on the ticket.
        self._login('owner')
        res = self.client.post(
            f'/complaint/{complaint.id}/rate',
            data={'rating': '5', 'feedback': 'Quick fix, very polite electrician.'},
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        db.session.refresh(complaint)
        self.assertEqual(complaint.satisfaction_rating, 5)
        self.assertEqual(complaint.satisfaction_feedback, 'Quick fix, very polite electrician.')
        detail = self.client.get(f'/complaint/{complaint.id}').get_data(as_text=True)
        self.assertIn('Quick fix, very polite electrician.', detail)
        self.assertIn('Conversation', detail)
        self.assertIn('fixed.png', detail)

        # Invalid ratings are rejected.
        res = self.client.post(f'/complaint/{complaint.id}/rate', data={'rating': '9'}, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        db.session.refresh(complaint)
        self.assertEqual(complaint.satisfaction_rating, 5)

    def test_unassigned_staff_cannot_start_someone_elses_job(self):
        complaint, err = ComplaintService.file_complaint(
            title='Other flat issue', description='Not mine', category='Electrical',
            flat_id=self.flat2.id, created_by_user_id=self.owner2.id,
        )
        self.assertIsNone(err)
        self._login('staff_user')
        res = self.client.post(f'/complaint/start/{complaint.id}')
        self.assertEqual(res.status_code, 403)
        res = self.client.get(f'/complaint/{complaint.id}')
        self.assertIn(res.status_code, (302, 403))

    # ------------------------------------------------------------------
    # Page smoke checks for new screens
    # ------------------------------------------------------------------
    def test_new_pages_smoke(self):
        self._login('admin')
        for url in (
            '/billing/admin', '/billing/verifications', '/billing/bulk', '/billing/settings',
            '/notice/', '/notice/add', '/visitor/', '/visitor/add', '/complaint/',
            '/complaint/my-jobs', '/resident/', '/staff/', '/auth/profile',
            '/auth/change-password', '/notifications/', '/dashboard/exports',
        ):
            res = self.client.get(url)
            self.assertEqual(res.status_code, 200, f'GET {url} as admin returned {res.status_code}')

        self._login('owner')
        for url in (
            '/billing/my-bills', f'/billing/my-bills/{self.alloc1.id}', '/billing/pay-all',
            '/visitor/my', '/complaint/', '/complaint/add', '/notice/',
            '/notifications/', '/auth/profile', '/auth/change-password', '/dashboard/',
        ):
            res = self.client.get(url)
            self.assertEqual(res.status_code, 200, f'GET {url} as owner returned {res.status_code}')

        self._login('security')
        for url in ('/visitor/', '/visitor/add', '/dashboard/', '/notifications/', '/auth/profile'):
            res = self.client.get(url)
            self.assertEqual(res.status_code, 200, f'GET {url} as security returned {res.status_code}')

        self._login('staff_user')
        for url in ('/complaint/my-jobs', '/notifications/', '/auth/profile'):
            res = self.client.get(url)
            self.assertEqual(res.status_code, 200, f'GET {url} as staff returned {res.status_code}')


if __name__ == '__main__':
    unittest.main()
