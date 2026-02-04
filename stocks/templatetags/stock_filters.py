"""
Custom template filters for stock portfolio templates.
Usage: {% load stock_filters %}
       {{ value|currency }}
       {{ value|gain_loss_class }}
"""
from django import template
from decimal import Decimal

register = template.Library()


@register.filter
def currency(value):
    """Format a number as Nepali Rupees: Rs.1,234.56"""
    if value is None:
        return 'Rs.0.00'
    try:
        value = Decimal(str(value))
        return f"Rs.{value:,.2f}"
    except (ValueError, TypeError):
        return 'Rs.0.00'


@register.filter
def currency_abs(value):
    """Format absolute value as currency (no negative sign)."""
    if value is None:
        return 'Rs.0.00'
    try:
        value = abs(Decimal(str(value)))
        return f"Rs.{value:,.2f}"
    except (ValueError, TypeError):
        return 'Rs.0.00'


@register.filter
def percent(value):
    """Format as percentage: +12.34% or -5.67%"""
    if value is None:
        return '0.00%'
    try:
        value = Decimal(str(value))
        sign = '+' if value >= 0 else ''
        return f"{sign}{value:.2f}%"
    except (ValueError, TypeError):
        return '0.00%'


@register.filter
def gain_loss_class(value):
    """
    Returns CSS class based on positive/negative value.
    Usage: <span class="{{ value|gain_loss_class }}">
    """
    if value is None:
        return ''
    try:
        value = Decimal(str(value))
        if value > 0:
            return 'text-success'
        elif value < 0:
            return 'text-danger'
        return 'text-secondary'
    except (ValueError, TypeError):
        return ''


@register.filter
def gain_loss_icon(value):
    """
    Returns FontAwesome arrow icon based on positive/negative.
    Usage: <i class="{{ value|gain_loss_icon }}"></i>
    """
    if value is None:
        return ''
    try:
        value = Decimal(str(value))
        if value > 0:
            return 'fa-solid fa-arrow-up'
        elif value < 0:
            return 'fa-solid fa-arrow-down'
        return 'fa-solid fa-minus'
    except (ValueError, TypeError):
        return ''


@register.filter
def stock_type_badge(stock_type):
    """
    Returns Bootstrap badge class for stock type.
    Usage: <span class="badge {{ stock.stock_type|stock_type_badge }}">
    """
    badges = {
        'IPO': 'bg-primary',
        'BOUGHT': 'bg-success',
        'WATCHLIST': 'bg-warning text-dark',
    }
    return badges.get(stock_type, 'bg-secondary')


@register.filter
def format_number(value):
    """Format number with commas: 1,234,567"""
    if value is None:
        return '0'
    try:
        return f"{int(value):,}"
    except (ValueError, TypeError):
        return str(value)


@register.filter
def sector_color(index):
    """Return color for sector chart based on index."""
    colors = ['#6C63FF', '#10B981', '#F59E0B', '#3B82F6', '#EF4444', '#8B5CF6', '#EC4899', '#14B8A6']
    try:
        idx = int(index) - 1
        return colors[idx % len(colors)]
    except (ValueError, TypeError):
        return colors[0]
