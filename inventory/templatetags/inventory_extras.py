"""Presentation-only template helpers (formatting; no database access)."""
from decimal import Decimal, InvalidOperation

from django import template
from django.utils import timezone

from ..constants import STOCK_IN, STOCK_OUT

register = template.Library()


@register.filter
def peso(value):
    """Format a number as Philippine peso, e.g. 1234.5 -> ₱1,234.50"""
    try:
        amount = Decimal(value or 0)
    except (InvalidOperation, TypeError, ValueError):
        return value
    return f"₱{amount:,.2f}"


@register.filter
def signed(value):
    """Show +5 / −3 for adjustments."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return value
    return f"+{number}" if number > 0 else f"−{abs(number)}" if number < 0 else "0"


@register.filter
def signed_qty(txn):
    """Signed quantity of a stock transaction: Stock In +10, Stock Out −5, Adjustment ±n."""
    if txn.transaction_type == STOCK_IN:
        return f"+{txn.quantity}"
    if txn.transaction_type == STOCK_OUT:
        return f"−{txn.quantity}"
    return signed(txn.quantity)


@register.filter
def display_name(user):
    if not user:
        return "System"
    full = (user.get_full_name() or "").strip() if hasattr(user, "get_full_name") else ""
    return full or user.username


@register.filter
def initials(user):
    """Two-letter avatar initials from the full name or username."""
    if not user:
        return "SY"
    name = display_name(user)
    parts = [p for p in name.replace(".", " ").replace("_", " ").split() if p]
    if len(parts) >= 2:
        return (parts[0][0] + parts[-1][0]).upper()
    return name[:2].upper()


@register.simple_tag
def greeting():
    """Good morning / afternoon / evening based on local (Asia/Manila) time."""
    hour = timezone.localtime().hour
    if hour < 12:
        return "Good morning"
    if hour < 18:
        return "Good afternoon"
    return "Good evening"


@register.filter
def stock_status(product):
    """'out', 'low' or 'in' for status pills."""
    if product.quantity <= 0:
        return "out"
    if product.quantity <= product.reorder_level:
        return "low"
    return "in"


@register.filter
def stock_percent(product):
    """Quantity as a percentage of the reorder level (0-100) for progress bars."""
    if not product.reorder_level:
        return 100
    return max(0, min(100, round(product.quantity * 100 / product.reorder_level)))
