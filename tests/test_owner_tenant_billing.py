import unittest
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


class OwnerTenantBillingTestCase(unittest.TestCase):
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
        self.society_id = 1

        # 2. Roles
        self.admin_role = Role(name="Admin", description="Administrator")
        self.owner_role = Role(name="Owner", description="Flat Owner")
        self.tenant_role = Role(name="Resident", description="Tenant / Resident")
        db.session.add_all([self.admin_role, self.owner_role, self.tenant_role])
        db.session.commit()

        # 3. Users
        self.admin = User(
            username="society_admin",
            email="admin@society.com",
            role_id=self.admin_role.id
        )
        self.admin.set_password("AdminPass123!")

        self.owner_user = User(
            username="flat_owner_101",
            email="owner101@society.com",
            role_id=self.owner_role.id
        )
        self.owner_user.set_password("OwnerPass123!")

        self.tenant_user = User(
            username="tenant_user_101",
            email="tenant101@society.com",
            role_id=self.tenant_role.id
        )
        self.tenant_user.set_password("TenantPass123!")

        self.other_resident = User(
            username="other_resident_202",
            email="other202@society.com",
            role_id=self.tenant_role.id
        )
        self.other_resident.set_password("OtherPass123!")

        db.session.add_all([self.admin, self.owner_user, self.tenant_user, self.other_resident])
        db.session.commit()

        # 4. Building & Flats
        self.building = Building(name="Tower A", floors_count=5)
        db.session.add(self.building)
        db.session.commit()

        self.flat = Flat(
            building_id=self.building.id,
            flat_number="101",
            floor_number=1,
            occupancy_status="Rented"
        )
        self.other_flat = Flat(
            building_id=self.building.id,
            flat_number="202",
            floor_number=2,
            occupancy_status="Owner Occupied"
        )
        db.session.add_all([self.flat, self.other_flat])
        db.session.commit()

        # 5. Link Residents to Flats
        self.owner_link = Resident(
            user_id=self.owner_user.id,
            flat_id=self.flat.id,
            resident_type="Owner",
            emergency_contact="9876543210"
        )
        self.tenant_link = Resident(
            user_id=self.tenant_user.id,
            flat_id=self.flat.id,
            resident_type="Tenant",
            emergency_contact="9876543211"
        )
        self.other_link = Resident(
            user_id=self.other_resident.id,
            flat_id=self.other_flat.id,
            resident_type="Owner",
            emergency_contact="9876543212"
        )
        db.session.add_all([self.owner_link, self.tenant_link, self.other_link])
        db.session.commit()

        # 6. Ensure default categories
        BillingService.ensure_default_categories()

    # -------------------------------------------------------------------------
    # 1. Billing Categories & Seeding
    # -------------------------------------------------------------------------
    def test_default_categories_seeded(self):
        """Verify that default 25 categories are seeded across all scopes."""
        count = BillCategory.query.count()
        self.assertEqual(count, 25)

        flat_cat = BillCategory.query.filter_by(name="Electricity Bill").first()
        self.assertIsNotNone(flat_cat)
        self.assertEqual(flat_cat.scope, "Flat")

        owner_cat = BillCategory.query.filter_by(name="Property Tax").first()
        self.assertIsNotNone(owner_cat)
        self.assertEqual(owner_cat.scope, "Owner")

        tenant_cat = BillCategory.query.filter_by(name="Tenant-Caused Damage Charges").first()
        self.assertIsNotNone(tenant_cat)
        self.assertEqual(tenant_cat.scope, "Tenant")

    # -------------------------------------------------------------------------
    # 2. Bill Creation Scenarios (Owner, Tenant, Both)
    # -------------------------------------------------------------------------
    def test_create_bill_owner_only(self):
        """Verify bill creation assigned strictly to Owner."""
        cat = BillCategory.query.filter_by(name="Property Tax").first()
        due = date.today() + timedelta(days=15)

        bill, err = BillingService.create_bill(
            society_id=self.society_id,
            flat_id=self.flat.id,
            category_id=cat.id,
            title="Q3 Property Tax",
            description="Municipal property tax dues",
            billing_period="2026-Q3",
            total_amount=Decimal("5000.00"),
            due_date=due,
            assigned_to="Owner",
            creator_id=self.admin.id
        )

        self.assertIsNone(err)
        self.assertIsNotNone(bill)
        self.assertEqual(bill.assigned_to, "Owner")
        self.assertEqual(bill.total_amount, Decimal("5000.00"))
        self.assertEqual(bill.status, "Unpaid")
        self.assertEqual(len(bill.allocations), 1)

        alloc = bill.allocations[0]
        self.assertEqual(alloc.party_type, "Owner")
        self.assertEqual(alloc.user_id, self.owner_user.id)
        self.assertEqual(alloc.allocated_amount, Decimal("5000.00"))
        self.assertEqual(alloc.balance_amount, Decimal("5000.00"))

    def test_create_bill_tenant_only(self):
        """Verify bill creation assigned strictly to Tenant."""
        cat = BillCategory.query.filter_by(name="Water Consumption Bill").first()
        due = date.today() + timedelta(days=10)

        bill, err = BillingService.create_bill(
            society_id=self.society_id,
            flat_id=self.flat.id,
            category_id=cat.id,
            title="June Water Bill",
            description="Flat sub-meter water reading",
            billing_period="June 2026",
            total_amount=Decimal("1200.00"),
            due_date=due,
            assigned_to="Tenant",
            creator_id=self.admin.id
        )

        self.assertIsNone(err)
        self.assertIsNotNone(bill)
        self.assertEqual(len(bill.allocations), 1)

        alloc = bill.allocations[0]
        self.assertEqual(alloc.party_type, "Tenant")
        self.assertEqual(alloc.user_id, self.tenant_user.id)
        self.assertEqual(alloc.allocated_amount, Decimal("1200.00"))

    def test_create_bill_both_equal_split(self):
        """Verify bill creation split equally (50/50) between Owner and Tenant."""
        cat = BillCategory.query.filter_by(name="Structural Repair Contributions").first()
        due = date.today() + timedelta(days=20)

        bill, err = BillingService.create_bill(
            society_id=self.society_id,
            flat_id=self.flat.id,
            category_id=cat.id,
            title="Balcony Waterproofing",
            description="Repair work shared between owner and resident",
            billing_period="2026-H1",
            total_amount=Decimal("4000.00"),
            due_date=due,
            assigned_to="Both",
            split_type="Equal",
            creator_id=self.admin.id
        )

        self.assertIsNone(err)
        self.assertIsNotNone(bill)
        self.assertEqual(len(bill.allocations), 2)

        alloc_sum = sum(a.allocated_amount for a in bill.allocations)
        self.assertEqual(alloc_sum, Decimal("4000.00"))

        owner_alloc = next(a for a in bill.allocations if a.party_type == "Owner")
        tenant_alloc = next(a for a in bill.allocations if a.party_type == "Tenant")

        self.assertEqual(owner_alloc.allocated_amount, Decimal("2000.00"))
        self.assertEqual(tenant_alloc.allocated_amount, Decimal("2000.00"))

    def test_create_bill_both_percentage_split(self):
        """Verify percentage split (e.g. 70% Owner, 30% Tenant)."""
        cat = BillCategory.query.filter_by(name="Clubhouse / Amenities Usage Charges").first()
        due = date.today() + timedelta(days=15)

        bill, err = BillingService.create_bill(
            society_id=self.society_id,
            flat_id=self.flat.id,
            category_id=cat.id,
            title="Clubhouse Renovation & Usage",
            description="70% Owner capital, 30% Tenant operational",
            billing_period="2026-07",
            total_amount=Decimal("10000.00"),
            due_date=due,
            assigned_to="Both",
            split_type="Percentage",
            owner_percentage=Decimal("70.00"),
            tenant_percentage=Decimal("30.00"),
            creator_id=self.admin.id
        )

        self.assertIsNone(err)
        self.assertIsNotNone(bill)

        owner_alloc = next(a for a in bill.allocations if a.party_type == "Owner")
        tenant_alloc = next(a for a in bill.allocations if a.party_type == "Tenant")

        self.assertEqual(owner_alloc.allocated_amount, Decimal("7000.00"))
        self.assertEqual(tenant_alloc.allocated_amount, Decimal("3000.00"))
        self.assertEqual(owner_alloc.allocated_amount + tenant_alloc.allocated_amount, bill.total_amount)

    def test_create_bill_split_validation_failure(self):
        """Verify that fixed splits that don't match the total bill amount fail with an error."""
        cat = BillCategory.query.first()
        due = date.today() + timedelta(days=15)

        bill, err = BillingService.create_bill(
            society_id=self.society_id,
            flat_id=self.flat.id,
            category_id=cat.id,
            title="Invalid Split Bill",
            description="Mismatch",
            billing_period="2026-07",
            total_amount=Decimal("1000.00"),
            due_date=due,
            assigned_to="Both",
            split_type="Fixed",
            owner_fixed_amount=Decimal("400.00"),
            tenant_fixed_amount=Decimal("400.00"),  # Sum = 800 != 1000
            creator_id=self.admin.id
        )

        self.assertIsNone(bill)
        self.assertIn("must equal total bill amount", err)

    # -------------------------------------------------------------------------
    # 3. Payment Workflow: Submission, Verification, Receipts
    # -------------------------------------------------------------------------
    def test_payment_submission_requires_verification(self):
        """
        Verify that resident payment submission enters 'Pending Verification'
        and does NOT immediately mark the bill as paid.
        """
        cat = BillCategory.query.first()
        due = date.today() + timedelta(days=10)

        bill, _ = BillingService.create_bill(
            society_id=self.society_id,
            flat_id=self.flat.id,
            category_id=cat.id,
            title="Electricity Bill",
            description="Power consumption",
            billing_period="2026-07",
            total_amount=Decimal("1500.00"),
            due_date=due,
            assigned_to="Tenant",
            creator_id=self.admin.id
        )

        alloc = bill.allocations[0]

        # Tenant submits payment
        payment, err = BillingService.submit_payment(
            allocation_id=alloc.id,
            resident_user_id=self.tenant_user.id,
            amount=Decimal("1500.00"),
            payment_method="UPI",
            transaction_reference="UPI/2026/987654321"
        )

        self.assertIsNone(err)
        self.assertIsNotNone(payment)
        self.assertEqual(payment.status, "Pending Verification")

        # Crucial: Bill and Allocation must remain Unpaid until verified!
        db.session.refresh(alloc)
        db.session.refresh(bill)
        self.assertEqual(alloc.status, "Unpaid")
        self.assertEqual(alloc.balance_amount, Decimal("1500.00"))
        self.assertEqual(bill.status, "Unpaid")

    def test_payment_verification_issues_receipt(self):
        """Verify admin payment verification marks allocation paid and generates receipt."""
        cat = BillCategory.query.first()
        due = date.today() + timedelta(days=10)

        bill, _ = BillingService.create_bill(
            society_id=self.society_id,
            flat_id=self.flat.id,
            category_id=cat.id,
            title="Gas Pipeline Bill",
            description="Monthly piped gas",
            billing_period="2026-07",
            total_amount=Decimal("800.00"),
            due_date=due,
            assigned_to="Tenant",
            creator_id=self.admin.id
        )

        alloc = bill.allocations[0]

        payment, _ = BillingService.submit_payment(
            allocation_id=alloc.id,
            resident_user_id=self.tenant_user.id,
            amount=Decimal("800.00"),
            payment_method="Net Banking",
            transaction_reference="HDFC/NB/123456"
        )

        # Admin verifies payment
        success, err = BillingService.verify_payment(
            payment_id=payment.id,
            admin_user_id=self.admin.id
        )

        self.assertTrue(success)
        self.assertIsNone(err)

        db.session.refresh(payment)
        db.session.refresh(alloc)
        db.session.refresh(bill)

        self.assertEqual(payment.status, "Verified")
        self.assertIsNotNone(payment.receipt)
        self.assertTrue(payment.receipt.receipt_number.startswith("REC-"))
        self.assertEqual(payment.receipt.amount_paid, Decimal("800.00"))

        self.assertEqual(alloc.status, "Paid")
        self.assertEqual(alloc.balance_amount, Decimal("0.00"))
        self.assertEqual(alloc.paid_amount, Decimal("800.00"))

        self.assertEqual(bill.status, "Paid")
        self.assertEqual(bill.paid_amount, Decimal("800.00"))

    def test_supported_payment_methods_matrix(self):
        """
        Verify that all supported payment methods (UPI, Credit Card, Debit Card,
        Net Banking, Bank Transfer, Cheque, Cash, Digital Wallet) are successfully
        processed, verified, and issued official receipts.
        """
        methods = [
            ("UPI", "UPI-REF-492019482910"),
            ("Credit Card", "Card *4242"),
            ("Debit Card", "Debit *8921"),
            ("Net Banking", "HDFC: NB83920194"),
            ("Bank Transfer", "NEFT-HDFCN26023849"),
            ("Cheque", "Chq #000142 (SBI Indiranagar)"),
            ("Cash", "CASH-REC-2026-001"),
            ("Digital Wallet", "Amazon Pay (9876543210)")
        ]

        cat = BillCategory.query.first()
        due = date.today() + timedelta(days=10)

        for method, ref in methods:
            bill, err = BillingService.create_bill(
                society_id=self.society_id,
                flat_id=self.flat.id,
                category_id=cat.id,
                title=f"Utility Charge - {method}",
                description=f"Testing {method}",
                billing_period="2026-08",
                total_amount=Decimal("500.00"),
                due_date=due,
                assigned_to="Tenant",
                creator_id=self.admin.id
            )
            self.assertIsNone(err)
            alloc = bill.allocations[0]

            payment, p_err = BillingService.submit_payment(
                allocation_id=alloc.id,
                resident_user_id=self.tenant_user.id,
                amount=Decimal("500.00"),
                payment_method=method,
                transaction_reference=ref
            )
            self.assertIsNone(p_err)
            self.assertEqual(payment.payment_method, method)
            self.assertEqual(payment.transaction_reference, ref)
            self.assertEqual(payment.status, "Pending Verification")

            # Admin verifies
            receipt, v_err = BillingService.verify_payment(
                payment_id=payment.id,
                admin_user_id=self.admin.id
            )
            self.assertIsNone(v_err)
            self.assertIsNotNone(receipt)
            self.assertTrue(receipt.receipt_number.startswith("REC-"))
            self.assertEqual(payment.status, "Verified")
            self.assertEqual(alloc.status, "Paid")

    def test_partial_payments_workflow(self):
        """Verify multiple partial payments update balances incrementally."""
        cat = BillCategory.query.first()
        due = date.today() + timedelta(days=10)

        bill, _ = BillingService.create_bill(
            society_id=self.society_id,
            flat_id=self.flat.id,
            category_id=cat.id,
            title="Major Renovation Contribution",
            description="Lift overhaul",
            billing_period="2026-H2",
            total_amount=Decimal("10000.00"),
            due_date=due,
            assigned_to="Owner",
            creator_id=self.admin.id
        )

        alloc = bill.allocations[0]

        # 1. First partial payment of 4000
        p1, _ = BillingService.submit_payment(
            allocation_id=alloc.id,
            resident_user_id=self.owner_user.id,
            amount=Decimal("4000.00"),
            payment_method="Bank Transfer",
            transaction_reference="NEFT123"
        )
        BillingService.verify_payment(payment_id=p1.id, admin_user_id=self.admin.id)

        db.session.refresh(alloc)
        db.session.refresh(bill)
        self.assertEqual(alloc.status, "Partially Paid")
        self.assertEqual(alloc.paid_amount, Decimal("4000.00"))
        self.assertEqual(alloc.balance_amount, Decimal("6000.00"))
        self.assertEqual(bill.status, "Partially Paid")

        # 2. Second partial payment of 6000
        p2, _ = BillingService.submit_payment(
            allocation_id=alloc.id,
            resident_user_id=self.owner_user.id,
            amount=Decimal("6000.00"),
            payment_method="UPI",
            transaction_reference="UPI456"
        )
        BillingService.verify_payment(payment_id=p2.id, admin_user_id=self.admin.id)

        db.session.refresh(alloc)
        db.session.refresh(bill)
        self.assertEqual(alloc.status, "Paid")
        self.assertEqual(alloc.paid_amount, Decimal("10000.00"))
        self.assertEqual(alloc.balance_amount, Decimal("0.00"))
        self.assertEqual(bill.status, "Paid")

    def test_payment_rejection(self):
        """Verify payment rejection updates status to Rejected and does not alter balance."""
        cat = BillCategory.query.first()
        due = date.today() + timedelta(days=10)

        bill, _ = BillingService.create_bill(
            society_id=self.society_id,
            flat_id=self.flat.id,
            category_id=cat.id,
            title="Parking Space Fee",
            description="Slot B-12",
            billing_period="2026-07",
            total_amount=Decimal("500.00"),
            due_date=due,
            assigned_to="Tenant",
            creator_id=self.admin.id
        )

        alloc = bill.allocations[0]

        payment, _ = BillingService.submit_payment(
            allocation_id=alloc.id,
            resident_user_id=self.tenant_user.id,
            amount=Decimal("500.00"),
            payment_method="Cheque",
            transaction_reference="CHQ-99999"
        )

        # Admin rejects
        success, err = BillingService.reject_payment(
            payment_id=payment.id,
            admin_user_id=self.admin.id,
            reason="Cheque bounced due to signature mismatch"
        )

        self.assertTrue(success)
        db.session.refresh(payment)
        db.session.refresh(alloc)

        self.assertEqual(payment.status, "Rejected")
        self.assertIn("Cheque bounced due to signature mismatch", payment.notes)
        self.assertEqual(alloc.status, "Unpaid")
        self.assertEqual(alloc.balance_amount, Decimal("500.00"))

    # -------------------------------------------------------------------------
    # 4. Late Fee Application, Duplicate Prevention & Waiver
    # -------------------------------------------------------------------------
    def test_late_fee_application_and_waiver(self):
        """Verify late fee application, duplicate prevention, and waiver."""
        cat = BillCategory.query.first()
        past_due = date.today() - timedelta(days=5)
        issue_date = past_due - timedelta(days=20)

        bill, _ = BillingService.create_bill(
            society_id=self.society_id,
            flat_id=self.flat.id,
            category_id=cat.id,
            title="Overdue Maintenance Add-on",
            description="Overdue item",
            billing_period="2026-06",
            total_amount=Decimal("2000.00"),
            issue_date=issue_date,
            due_date=past_due,
            assigned_to="Tenant",
            late_fee_type="Fixed",
            late_fee_rate=Decimal("150.00"),
            creator_id=self.admin.id
        )

        alloc = bill.allocations[0]
        initial_balance = alloc.balance_amount

        # 1. Apply late fees
        count, _ = BillingService.apply_late_fees()
        self.assertGreaterEqual(count, 1)

        db.session.refresh(alloc)
        self.assertEqual(alloc.late_fee_amount, Decimal("150.00"))
        self.assertEqual(alloc.balance_amount, initial_balance + Decimal("150.00"))

        # 2. Prevent duplicate fee
        count_repeat, _ = BillingService.apply_late_fees()
        self.assertEqual(count_repeat, 0)

        # 3. Waive late fee
        late_fee_rec = LateFee.query.filter_by(allocation_id=alloc.id, is_waived=False).first()
        self.assertIsNotNone(late_fee_rec)

        success, err = BillingService.waive_late_fee(
            late_fee_id=late_fee_rec.id,
            admin_user_id=self.admin.id,
            waiver_reason="Special approval by society president"
        )

        self.assertTrue(success)
        db.session.refresh(late_fee_rec)
        db.session.refresh(alloc)

        self.assertTrue(late_fee_rec.is_waived)
        self.assertEqual(late_fee_rec.waiver_reason, "Special approval by society president")
        self.assertEqual(alloc.late_fee_amount, Decimal("0.00"))
        self.assertEqual(alloc.balance_amount, initial_balance)

    # -------------------------------------------------------------------------
    # 5. Bill Cancellation with Audit
    # -------------------------------------------------------------------------
    def test_cancel_bill_with_audit(self):
        """Verify bill cancellation with reason and immutability for payments."""
        cat = BillCategory.query.first()
        due = date.today() + timedelta(days=10)

        bill, _ = BillingService.create_bill(
            society_id=self.society_id,
            flat_id=self.flat.id,
            category_id=cat.id,
            title="Erroneous Charge",
            description="Billed incorrectly",
            billing_period="2026-07",
            total_amount=Decimal("500.00"),
            due_date=due,
            assigned_to="Tenant",
            creator_id=self.admin.id
        )

        alloc = bill.allocations[0]

        # Cancel bill
        success, err = BillingService.cancel_bill(
            bill_id=bill.id,
            admin_user_id=self.admin.id,
            reason="Mistaken duplicate entry by accounting"
        )

        self.assertTrue(success)
        db.session.refresh(bill)
        db.session.refresh(alloc)

        self.assertEqual(bill.status, "Cancelled")
        self.assertEqual(bill.cancellation_reason, "Mistaken duplicate entry by accounting")
        self.assertEqual(alloc.status, "Cancelled")

        # Attempting to submit payment on cancelled bill must fail
        p, p_err = BillingService.submit_payment(
            allocation_id=alloc.id,
            resident_user_id=self.tenant_user.id,
            amount=Decimal("500.00"),
            payment_method="UPI"
        )
        self.assertIsNone(p)
        self.assertIn("cancelled", p_err.lower())

    # -------------------------------------------------------------------------
    # 6. Historical Preservation of Tenant Records
    # -------------------------------------------------------------------------
    def test_historical_preservation_when_tenant_moves(self):
        """
        Verify that allocations remain strictly tied to the resident user_id
        even if a new resident/tenant moves into the flat later.
        """
        cat = BillCategory.query.first()
        due = date.today() + timedelta(days=10)

        bill, _ = BillingService.create_bill(
            society_id=self.society_id,
            flat_id=self.flat.id,
            category_id=cat.id,
            title="Tenant Move-in Cleanliness Fee",
            description="Old tenant charge",
            billing_period="2026-05",
            total_amount=Decimal("1500.00"),
            due_date=due,
            assigned_to="Tenant",
            creator_id=self.admin.id
        )

        old_alloc = bill.allocations[0]
        self.assertEqual(old_alloc.user_id, self.tenant_user.id)

        # Simulate tenant moving out and new tenant registering in flat
        new_tenant_user = User(
            username="new_tenant_2026",
            email="newtenant@society.com",
            role_id=self.tenant_role.id
        )
        new_tenant_user.set_password("NewPass123!")
        db.session.add(new_tenant_user)
        db.session.commit()

        # Update flat resident to new tenant
        self.tenant_link.user_id = new_tenant_user.id
        db.session.commit()

        # Ensure historical allocation still references the old tenant's user_id!
        db.session.refresh(old_alloc)
        self.assertEqual(old_alloc.user_id, self.tenant_user.id)
        self.assertNotEqual(old_alloc.user_id, new_tenant_user.id)

        # New tenant querying /my-bills should NOT see this old tenant's allocation
        new_allocations = BillingService.get_resident_allocations(new_tenant_user.id)
        self.assertEqual(len(new_allocations), 0)

        # Old tenant still sees their historical allocation
        old_allocations = BillingService.get_resident_allocations(self.tenant_user.id)
        self.assertEqual(len(old_allocations), 1)

    # -------------------------------------------------------------------------
    # 7. Authorization & IDOR Protection
    # -------------------------------------------------------------------------
    def test_idor_protection_resident_cannot_pay_others_bill(self):
        """Verify that a resident cannot submit payment for an allocation belonging to another user."""
        cat = BillCategory.query.first()
        due = date.today() + timedelta(days=10)

        bill, _ = BillingService.create_bill(
            society_id=self.society_id,
            flat_id=self.flat.id,
            category_id=cat.id,
            title="Electricity Bill",
            description="Power bill",
            billing_period="2026-07",
            total_amount=Decimal("1000.00"),
            due_date=due,
            assigned_to="Tenant",
            creator_id=self.admin.id
        )

        alloc = bill.allocations[0]

        # Other resident (Flat 202) attempts to pay Flat 101's bill
        p, err = BillingService.submit_payment(
            allocation_id=alloc.id,
            resident_user_id=self.other_resident.id,
            amount=Decimal("1000.00"),
            payment_method="UPI"
        )

        self.assertIsNone(p)
        self.assertIn("authorized", err.lower())


if __name__ == "__main__":
    unittest.main()
