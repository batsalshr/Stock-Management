"""
Context processors — injects user-scoped alert data into every template.
"""
from .utils import get_missing_price_stocks


def global_alerts(request):
    if not request.user.is_authenticated:
        return {'missing_price_count': 0}

    missing = get_missing_price_stocks(request.user)
    return {
        'missing_price_count': len(missing),
        'missing_price_stocks': missing,
    }
