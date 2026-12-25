"""
Payment methods and society collection details rendered on the Payment Wall.

The ``key`` values intentionally match the labels already understood by
``BillingService.submit_payment`` and the manual-payment route so a payment
recorded from the Payment Wall lands in the same verification workflow as the
older offline-slip modals.

Society collection details can be overridden per deployment with environment
variables (for example on Vercel) without editing this file.
"""
import os


PAYMENT_METHODS = [
    {
        'key': 'UPI',
        'label': 'UPI / QR',
        'subtitle': 'GPay, PhonePe, Paytm, BHIM',
        'category': 'online',
        'gateway_prefill': 'upi',
        'description': 'Pay instantly from any UPI app using the society UPI ID or a UPI deep link.',
    },
    {
        'key': 'Credit Card',
        'label': 'Credit Card',
        'subtitle': 'Visa, Mastercard, RuPay, Amex',
        'category': 'online',
        'gateway_prefill': 'card',
        'description': 'Pay with your credit card on the encrypted Razorpay checkout.',
    },
    {
        'key': 'Debit Card',
        'label': 'Debit Card',
        'subtitle': 'Visa, Mastercard, RuPay',
        'category': 'online',
        'gateway_prefill': 'card',
        'description': 'Pay directly from your bank account using a debit card.',
    },
    {
        'key': 'Net Banking',
        'label': 'Net Banking',
        'subtitle': '50+ Indian banks',
        'category': 'online',
        'gateway_prefill': 'netbanking',
        'description': 'Sign in to your bank and authorise the payment securely.',
    },
    {
        'key': 'Digital Wallet',
        'label': 'Wallets',
        'subtitle': 'Paytm, Amazon Pay, PhonePe',
        'category': 'online',
        'gateway_prefill': 'wallet',
        'description': 'Pay from a supported prepaid wallet balance.',
    },
    {
        'key': 'Bank Transfer',
        'label': 'Bank Transfer',
        'subtitle': 'NEFT / RTGS / IMPS',
        'category': 'offline',
        'gateway_prefill': None,
        'description': 'Transfer the amount to the society bank account and share the UTR reference.',
    },
    {
        'key': 'Cheque',
        'label': 'Cheque / DD',
        'subtitle': 'Drop box at clubhouse',
        'category': 'offline',
        'gateway_prefill': None,
        'description': 'Drop a cheque or demand draft in favour of the society and record its details.',
    },
    {
        'key': 'Cash',
        'label': 'Cash',
        'subtitle': 'At society accounts counter',
        'category': 'offline',
        'gateway_prefill': None,
        'description': 'Pay cash at the accounts counter and optionally record the cash slip number.',
    },
]

PAYMENT_METHOD_KEYS = [method['key'] for method in PAYMENT_METHODS]


def get_payment_methods():
    """Return a shallow copy of the supported payment methods."""
    return [dict(method) for method in PAYMENT_METHODS]


def get_payment_details():
    """Return society collection details used by offline / fallback panels."""
    return {
        'society_name': os.environ.get('SOCIETY_PAYMENT_NAME', 'Green Meadows Housing Society'),
        'upi_id': os.environ.get('SOCIETY_UPI_ID', 'greenmeadows@icici'),
        'bank_name': os.environ.get('SOCIETY_BANK_NAME', 'HDFC Bank, Bengaluru Main'),
        'account_number': os.environ.get('SOCIETY_BANK_ACCOUNT', '50200098765432'),
        'ifsc': os.environ.get('SOCIETY_BANK_IFSC', 'HDFC0000240'),
        'office_location': os.environ.get('SOCIETY_PAYMENT_OFFICE', 'Accounts Counter, Clubhouse 1st Floor'),
        'office_hours': os.environ.get('SOCIETY_PAYMENT_HOURS', 'Mon - Sat, 9:00 AM - 6:00 PM'),
    }
