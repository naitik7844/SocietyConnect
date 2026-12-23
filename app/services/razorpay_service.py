import os
import hmac
import hashlib
import time
from decimal import Decimal
from flask import current_app
import razorpay


class RazorpayService:
    """
    Official Razorpay Payment Gateway integration for SocietyConnect.
    Handles order creation, signature verification, webhook validation,
    and refunds strictly using server-side secrets.
    """

    @classmethod
    def get_credentials(cls):
        """
        Fetch key_id, key_secret, and webhook_secret from Flask current_app config or os.environ.
        """
        key_id = current_app.config.get('RAZORPAY_KEY_ID') or os.environ.get('RAZORPAY_KEY_ID', '')
        key_secret = current_app.config.get('RAZORPAY_KEY_SECRET') or os.environ.get('RAZORPAY_KEY_SECRET', '')
        webhook_secret = current_app.config.get('RAZORPAY_WEBHOOK_SECRET') or os.environ.get('RAZORPAY_WEBHOOK_SECRET', '')
        return key_id.strip(), key_secret.strip(), webhook_secret.strip()

    @classmethod
    def is_configured(cls):
        """Returns True if Razorpay Key ID and Secret are configured."""
        key_id, key_secret, _ = cls.get_credentials()
        return bool(key_id and key_secret)

    @classmethod
    def get_client(cls):
        """Returns an authenticated razorpay.Client instance or None if not configured."""
        key_id, key_secret, _ = cls.get_credentials()
        if not key_id or not key_secret:
            return None
        return razorpay.Client(auth=(key_id, key_secret))

    @classmethod
    def create_order(cls, amount, currency='INR', receipt=None, notes=None):
        """
        Creates a Razorpay order.
        Amount must be provided in INR (e.g. Decimal or float) and is converted to paise.
        """
        key_id, key_secret, _ = cls.get_credentials()
        if not key_id or not key_secret:
            return None, "Razorpay API credentials are not configured on the server."

        try:
            amount_decimal = Decimal(str(amount))
            if amount_decimal <= 0:
                return None, "Order amount must be greater than zero."
            amount_in_paise = int(round(float(amount_decimal) * 100))
        except Exception:
            return None, "Invalid order amount."

        if not receipt:
            receipt = f"rcpt_{int(time.time())}"

        data = {
            "amount": amount_in_paise,
            "currency": currency.upper(),
            "receipt": receipt[:40],
            "notes": notes or {}
        }

        # Offline test mode when running automated unit tests
        if current_app and current_app.config.get('TESTING'):
            import uuid
            return {
                "id": f"order_test_{int(time.time())}_{uuid.uuid4().hex[:8]}",
                "entity": "order",
                "amount": amount_in_paise,
                "amount_paid": 0,
                "amount_due": amount_in_paise,
                "currency": currency.upper(),
                "receipt": receipt[:40],
                "status": "created",
                "attempts": 0,
                "notes": notes or {},
                "created_at": int(time.time())
            }, None

        client = cls.get_client()
        try:
            order = client.order.create(data=data)
            return order, None
        except Exception as e:
            return None, f"Razorpay order creation failed: {str(e)}"

    @classmethod
    def verify_payment_signature(cls, razorpay_order_id, razorpay_payment_id, razorpay_signature):
        """
        Cryptographically verifies the Razorpay payment signature using HMAC SHA-256.
        Formula: HMAC-SHA256(order_id + "|" + payment_id, secret) == signature
        """
        _, key_secret, _ = cls.get_credentials()
        if not key_secret:
            return False

        if not razorpay_order_id or not razorpay_payment_id or not razorpay_signature:
            return False

        msg = f"{razorpay_order_id}|{razorpay_payment_id}".encode('utf-8')
        generated_signature = hmac.new(
            key_secret.encode('utf-8'),
            msg,
            hashlib.sha256
        ).hexdigest()

        return hmac.compare_digest(generated_signature, razorpay_signature)

    @classmethod
    def verify_webhook_signature(cls, payload_body, signature):
        """
        Cryptographically verifies incoming webhook signature from Razorpay.
        Uses RAZORPAY_WEBHOOK_SECRET.
        """
        _, _, webhook_secret = cls.get_credentials()
        if not webhook_secret or not signature:
            return False

        if isinstance(payload_body, str):
            payload_bytes = payload_body.encode('utf-8')
        elif isinstance(payload_body, bytes):
            payload_bytes = payload_body
        else:
            return False

        expected_signature = hmac.new(
            webhook_secret.encode('utf-8'),
            payload_bytes,
            hashlib.sha256
        ).hexdigest()

        return hmac.compare_digest(expected_signature, signature)

    @classmethod
    def fetch_payment(cls, razorpay_payment_id):
        """Fetches payment entity from Razorpay API to verify method and captured status."""
        if current_app and current_app.config.get('TESTING'):
            return {
                "id": razorpay_payment_id,
                "entity": "payment",
                "amount": 150000,
                "currency": "INR",
                "status": "captured",
                "method": "upi"
            }, None

        client = cls.get_client()
        if not client:
            return None, "Razorpay client not configured"
        try:
            payment = client.payment.fetch(razorpay_payment_id)
            return payment, None
        except Exception as e:
            return None, str(e)

    @classmethod
    def create_refund(cls, razorpay_payment_id, amount=None, notes=None):
        """Creates a refund against a captured Razorpay payment."""
        if current_app and current_app.config.get('TESTING'):
            import uuid
            return {
                "id": f"rfnd_test_{uuid.uuid4().hex[:10]}",
                "entity": "refund",
                "amount": int(round(float(Decimal(str(amount))) * 100)) if amount else 150000,
                "currency": "INR",
                "payment_id": razorpay_payment_id,
                "status": "processed"
            }, None

        client = cls.get_client()
        if not client:
            return None, "Razorpay client not configured"

        data = {}
        if amount:
            try:
                data['amount'] = int(round(float(Decimal(str(amount))) * 100))
            except Exception:
                return None, "Invalid refund amount"
        if notes:
            data['notes'] = notes

        try:
            refund = client.payment.refund(razorpay_payment_id, data=data)
            return refund, None
        except Exception as e:
            return None, f"Razorpay refund failed: {str(e)}"
