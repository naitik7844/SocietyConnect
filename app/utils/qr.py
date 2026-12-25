"""Server-side QR generation (SVG data URIs, no Pillow needed)."""
import base64
import io
import logging
from urllib.parse import urlencode

logger = logging.getLogger(__name__)


def qr_data_uri(text):
    """Return a data:image/svg+xml;base64,... QR code for *text*, or '' on failure."""
    if not text:
        return ''
    try:
        import qrcode
        import qrcode.image.svg

        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=10,
            border=2,
            image_factory=qrcode.image.svg.SvgPathImage,
        )
        qr.add_data(str(text))
        qr.make(fit=True)
        image = qr.make_image()
        buffer = io.BytesIO()
        image.save(buffer)
        encoded = base64.b64encode(buffer.getvalue()).decode('ascii')
        return f'data:image/svg+xml;base64,{encoded}'
    except Exception:
        logger.exception("QR generation failed")
        return ''


def build_upi_uri(upi_id, payee_name, amount=None, note=None):
    """Build a standards-compliant UPI deep link with amount embedded."""
    if not upi_id:
        return ''
    params = {'pa': upi_id, 'pn': payee_name or 'Housing Society', 'cu': 'INR'}
    if amount is not None:
        params['am'] = f"{float(amount):.2f}"
    if note:
        params['tn'] = str(note)[:50]
    return 'upi://pay?' + urlencode(params)


def build_upi_qr(upi_id, payee_name, amount=None, note=None):
    uri = build_upi_uri(upi_id, payee_name, amount=amount, note=note)
    return qr_data_uri(uri)
