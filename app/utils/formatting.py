"""Indian currency/date formatting helpers and WhatsApp share link builder."""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from urllib.parse import quote


def _to_decimal(value):
    if value is None:
        return Decimal('0')
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return Decimal('0')


def format_inr(value, symbol=True, decimals=2):
    """Format a number using the Indian digit grouping system, e.g. ₹12,34,567.89."""
    amount = _to_decimal(value).quantize(Decimal('1.' + '0' * decimals) if decimals else Decimal('1'), rounding=ROUND_HALF_UP)
    negative = amount < 0
    amount = abs(amount)
    plain = f"{amount:.{decimals}f}"
    whole, _, fraction = plain.partition('.')
    if len(whole) > 3:
        last3 = whole[-3:]
        rest = whole[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        whole = ','.join(groups + [last3])
    formatted = whole + ('.' + fraction if decimals else '')
    prefix = '₹' if symbol else ''
    return f"{'-' if negative else ''}{prefix}{formatted}"


def format_date_in(value, fmt='%d %b %Y'):
    """Display dates consistently as 25 Dec 2026 (never raw ISO strings)."""
    if not value:
        return '—'
    if isinstance(value, str):
        text = value.strip()
        for pattern in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M', '%Y-%m-%d'):
            try:
                value = datetime.strptime(text[:19], pattern)
                break
            except ValueError:
                continue
        else:
            return text
    if isinstance(value, datetime):
        return value.strftime(fmt + ' · %I:%M %p' if fmt == '%d %b %Y' else fmt)
    if isinstance(value, date):
        return value.strftime(fmt)
    return str(value)


def whatsapp_share_url(text):
    """Return a wa.me share URL prefilled with text."""
    return 'https://wa.me/?text=' + quote(text or '', safe='')


def json_safe(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value
