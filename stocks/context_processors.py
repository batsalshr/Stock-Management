"""
Context processors — injects user-scoped alert data into every template.
"""
from .utils import get_missing_price_stocks


def global_alerts(request):
    if not request.user.is_authenticated:
        return {'missing_price_count': 0, 'unread_alerts_count': 0}

    missing = get_missing_price_stocks(request.user)
    missing_count = len(missing)
    
    # Check if user has read the alerts
    unread_count = missing_count
    try:
        from .models import UserProfile
        profile = UserProfile.objects.get(user=request.user)
        if profile.notifications_read_at:
            # If user has read alerts after they were generated, show 0
            # For simplicity, we just track if they've viewed the alerts page
            # In a real app, you'd track when each alert was created
            from django.utils import timezone
            from datetime import timedelta
            # Consider alerts "unread" if not viewed in last hour
            if profile.notifications_read_at > timezone.now() - timedelta(hours=1):
                unread_count = 0
    except:
        pass
    
    return {
        'missing_price_count': missing_count,
        'missing_price_stocks': missing,
        'unread_alerts_count': unread_count,
    }
