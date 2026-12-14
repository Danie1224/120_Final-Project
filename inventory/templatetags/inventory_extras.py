from decimal import Decimal, InvalidOperation

from django import template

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
    """Show +5 / -3 for adjustments."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return value
    return f"+{number}" if number > 0 else str(number)
