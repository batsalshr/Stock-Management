"""
URL patterns for the stocks app.
All routes are login-required (enforced in views).
"""
from django.urls import path
from . import views

app_name = 'stocks'

urlpatterns = [
    # ── Dashboard ──
    path('', views.dashboard, name='dashboard'),

    # ── Stock CRUD ──
    path('stock/add/', views.stock_add, name='stock_add'),
    path('stock/<int:pk>/', views.stock_detail, name='stock_detail'),
    path('stock/<int:pk>/edit/', views.stock_edit, name='stock_edit'),
    path('stock/<int:pk>/delete/', views.stock_delete, name='stock_delete'),
    path('stock/<int:pk>/toggle-favorite/', views.stock_toggle_favorite, name='stock_toggle_favorite'),

    # ── Daily Price ──
    path('daily-price/add/', views.daily_price_add, name='daily_price_add'),
    path('daily-price/<int:pk>/edit/', views.daily_price_edit, name='daily_price_edit'),
    path('daily-price/<int:pk>/delete/', views.daily_price_delete, name='daily_price_delete'),
    path('quick-log/', views.quick_log, name='quick_log'),

    # ── Broker Payments ──
    path('broker-payments/', views.broker_payment_list, name='broker_payment_list'),
    path('broker-payments/add/', views.broker_payment_add, name='broker_payment_add'),
    path('broker-payments/<int:pk>/edit/', views.broker_payment_edit, name='broker_payment_edit'),
    path('broker-payments/<int:pk>/delete/', views.broker_payment_delete, name='broker_payment_delete'),

    # ── Watchlist ──
    path('watchlist/', views.watchlist, name='watchlist'),

    # ── Analysis ──
    path('analysis/', views.analysis, name='analysis'),
    path('watchlist/analysis/', views.watchlist_analysis, name='watchlist_analysis'),

    # ── Performance ──
    path('performance/', views.performance, name='performance'),

    # ── Alerts & Reminders ──
    path('alerts/', views.alerts, name='alerts'),
    path('alerts/mark-read/', views.alerts_mark_read, name='alerts_mark_read'),

    # ── Profile & Settings ──
    path('profile/', views.profile, name='profile'),
    path('settings/', views.user_settings, name='settings'),
    path('settings/delete-account/', views.delete_account, name='delete_account'),

    # ── API endpoints (JSON for charts) ──
    path('api/stock/<int:pk>/chart/', views.stock_chart_data, name='stock_chart_data'),
    path('api/portfolio/summary/', views.portfolio_summary_api, name='portfolio_summary_api'),
    
    # ── AI Assistant ──
    path('ai/', views.ai_assistant, name='ai_assistant'),
    path('api/ai/chat/', views.ai_chat_api, name='ai_chat_api'),
    path('api/ai/stock/<int:pk>/summary/', views.ai_stock_summary_api, name='ai_stock_summary_api'),
    path('api/ai/briefing/', views.ai_briefing_api, name='ai_briefing_api'),
    
    # ── NEPSE Data Fetching ──
    path('fetch-prices/', views.fetch_prices, name='fetch_prices'),
    path('api/fetch-prices/', views.fetch_prices_api, name='fetch_prices_api'),
    path('api/market-status/', views.market_status_api, name='market_status_api'),
    
    # ── Price Alerts ──
    path('alerts/price/', views.price_alerts, name='price_alerts'),
    path('alerts/price/add/', views.price_alert_add, name='price_alert_add'),
    path('alerts/price/<int:pk>/delete/', views.price_alert_delete, name='price_alert_delete'),
    path('alerts/price/<int:pk>/toggle/', views.price_alert_toggle, name='price_alert_toggle'),
    path('api/alerts/check/', views.check_alerts_api, name='check_alerts_api'),
    
    # ── Analytics ──
    path('analytics/', views.analytics, name='analytics'),
]
