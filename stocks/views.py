"""
Views for the stocks app.
ALL queries are filtered by request.user for data isolation.
"""
import json
from decimal import Decimal
from datetime import date, timedelta

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login
from django.contrib import messages
from django.http import JsonResponse, Http404
from django.db.models import Q

from .models import Stock, Transaction, DailyPrice, BrokerPayment, StockNote, UserProfile, PriceAlert
from .forms import (
    StockForm, TransactionForm, DailyPriceForm,
    BrokerPaymentForm, StockNoteForm,
)
from .utils import (
    get_portfolio_summary, get_allocation_data, get_top_movers,
    get_missing_price_stocks, calculate_ema, get_broker_payment_insights,
    get_dashboard_summary, get_stock_analysis, get_performance_history,
    get_daily_change,
)


# ── Helper: get object owned by current user or 404 ───────────────────
def get_user_stock_or_404(request, pk):
    """Get a stock that belongs to the current user, or raise 404."""
    return get_object_or_404(Stock, pk=pk, user=request.user)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# REGISTRATION
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
def register(request):
    """Create a new user account and log them in immediately."""
    if request.user.is_authenticated:
        return redirect('stocks:dashboard')

    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Welcome, {user.username}! Your account is ready.')
            return redirect('stocks:dashboard')
    else:
        form = UserCreationForm()

    return render(request, 'registration/register.html', {'form': form})


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# DASHBOARD
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@login_required
def dashboard(request):
    type_filter = request.GET.get('type', 'ALL')
    search_query = request.GET.get('q', '')

    # Only this user's stocks, exclude watchlist from portfolio
    stocks = Stock.objects.filter(user=request.user).exclude(stock_type='WATCHLIST')

    if type_filter in ('IPO', 'BOUGHT'):
        stocks = stocks.filter(stock_type=type_filter)
    if search_query:
        stocks = stocks.filter(
            Q(name__icontains=search_query) | Q(symbol__icontains=search_query)
        )

    stocks = list(stocks)

    # All non-watchlist stocks for summary
    all_stocks = list(
        Stock.objects.filter(user=request.user).exclude(stock_type='WATCHLIST')
    )
    
    # Get favorite stocks with daily change data
    favorites = []
    for stock in Stock.objects.filter(user=request.user, is_favorite=True).exclude(stock_type='WATCHLIST'):
        daily_change, daily_change_pct = get_daily_change(stock)
        stock.daily_change = daily_change
        stock.daily_change_pct = daily_change_pct
        favorites.append(stock)
    
    # New dashboard summary (portfolio value, today's change, top/worst performers)
    summary = get_dashboard_summary(all_stocks, request.user)
    allocation = get_allocation_data(all_stocks)
    movers = get_top_movers(all_stocks)

    context = {
        'stocks': stocks,
        'favorites': favorites,
        'summary': summary,
        'allocation_json': json.dumps(allocation),
        'movers': movers,
        'type_filter': type_filter,
        'search_query': search_query,
    }
    return render(request, 'stocks/dashboard.html', context)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# STOCK CRUD
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@login_required
def stock_add(request):
    if request.method == 'POST':
        stock_form = StockForm(request.POST, user=request.user)
        txn_form = TransactionForm(request.POST, user=request.user)

        if stock_form.is_valid() and txn_form.is_valid():
            stock = stock_form.save(commit=False)
            stock.user = request.user
            stock.save()

            if stock.stock_type != 'WATCHLIST':
                txn = txn_form.save(commit=False)
                txn.stock = stock
                txn.save()
                messages.success(request, f'{stock.symbol} added with {txn.quantity} shares.')
            else:
                messages.success(request, f'{stock.symbol} added to watchlist.')

            return redirect('stocks:stock_detail', pk=stock.pk)
    else:
        stock_form = StockForm(user=request.user)
        txn_form = TransactionForm(user=request.user)

    return render(request, 'stocks/stock_add.html', {
        'stock_form': stock_form,
        'txn_form': txn_form,
        'page_title': 'Add New Stock',
    })


@login_required
def stock_detail(request, pk):
    stock = get_user_stock_or_404(request, pk)

    # Handle new transaction
    if request.method == 'POST' and 'add_transaction' in request.POST:
        txn_form = TransactionForm(request.POST, user=request.user)
        if txn_form.is_valid():
            txn = txn_form.save(commit=False)
            txn.stock = stock
            txn.save()
            if stock.stock_type == 'WATCHLIST':
                stock.stock_type = 'BOUGHT'
                stock.save()
            messages.success(request, f'Added {txn.quantity} shares at Rs.{txn.buy_price}')
            return redirect('stocks:stock_detail', pk=pk)
    else:
        txn_form = TransactionForm(user=request.user)

    # Handle new note
    note_form = StockNoteForm()
    if request.method == 'POST' and 'add_note' in request.POST:
        note_form = StockNoteForm(request.POST)
        if note_form.is_valid():
            note = note_form.save(commit=False)
            note.stock = stock
            note.save()
            messages.success(request, 'Note saved.')
            return redirect('stocks:stock_detail', pk=pk)

    context = {
        'stock': stock,
        'txn_form': txn_form,
        'note_form': note_form,
        'transactions': stock.transactions.all(),
        'daily_prices': stock.daily_prices.all()[:30],
        'fees': stock.broker_payments.all(),
        'notes': stock.stock_notes.all(),
        'active_tab': request.GET.get('tab', 'daily_prices'),
    }
    return render(request, 'stocks/stock_detail.html', context)


@login_required
def stock_edit(request, pk):
    stock = get_user_stock_or_404(request, pk)

    if request.method == 'POST':
        form = StockForm(request.POST, instance=stock, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, f'{stock.symbol} updated.')
            return redirect('stocks:stock_detail', pk=pk)
    else:
        form = StockForm(instance=stock, user=request.user)

    return render(request, 'stocks/stock_edit.html', {
        'form': form, 'stock': stock, 'page_title': f'Edit {stock.symbol}',
    })


@login_required
def stock_delete(request, pk):
    stock = get_user_stock_or_404(request, pk)
    if request.method == 'POST':
        symbol = stock.symbol
        stock.delete()
        messages.success(request, f'{symbol} deleted.')
        return redirect('stocks:dashboard')
    return render(request, 'stocks/stock_confirm_delete.html', {'stock': stock})


@login_required
def stock_toggle_favorite(request, pk):
    """Toggle favorite status of a stock."""
    stock = get_user_stock_or_404(request, pk)
    stock.is_favorite = not stock.is_favorite
    stock.save()
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'is_favorite': stock.is_favorite})
    
    messages.success(request, f'{stock.symbol} {"added to" if stock.is_favorite else "removed from"} favorites.')
    return redirect(request.META.get('HTTP_REFERER', 'stocks:dashboard'))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# DAILY PRICE
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@login_required
def daily_price_add(request):
    initial = {}
    stock_id = request.GET.get('stock')
    if stock_id:
        initial['stock'] = stock_id

    # Last entry for this user only
    last_entry = DailyPrice.objects.filter(stock__user=request.user).first()

    if request.method == 'POST':
        form = DailyPriceForm(request.POST, user=request.user)
        if form.is_valid():
            # Verify the selected stock belongs to this user
            dp = form.save(commit=False)
            if dp.stock.user != request.user:
                raise Http404
            dp.save()
            messages.success(request, f"Price saved for {dp.stock.symbol} on {dp.date}")
            if 'save_another' in request.POST:
                return redirect(f"{request.path}?stock={dp.stock.pk}")
            return redirect('stocks:stock_detail', pk=dp.stock.pk)
    else:
        form = DailyPriceForm(initial=initial, user=request.user)

    return render(request, 'stocks/daily_price_form.html', {
        'form': form, 'page_title': 'Log Daily Price', 'last_entry': last_entry,
    })


@login_required
def quick_log(request):
    """Batch entry for all stocks at once — spreadsheet style."""
    stocks = Stock.objects.filter(user=request.user).exclude(stock_type='WATCHLIST')
    today = date.today()
    
    if request.method == 'POST':
        saved_count = 0
        for stock in stocks:
            prefix = f'stock_{stock.pk}_'
            open_val = request.POST.get(f'{prefix}open')
            high_val = request.POST.get(f'{prefix}high')
            low_val = request.POST.get(f'{prefix}low')
            close_val = request.POST.get(f'{prefix}close')
            volume_val = request.POST.get(f'{prefix}volume', '0')
            
            if open_val and high_val and low_val and close_val:
                try:
                    DailyPrice.objects.update_or_create(
                        stock=stock,
                        date=today,
                        defaults={
                            'open': Decimal(open_val),
                            'high': Decimal(high_val),
                            'low': Decimal(low_val),
                            'close': Decimal(close_val),
                            'volume': int(volume_val) if volume_val else 0,
                        }
                    )
                    saved_count += 1
                except (ValueError, TypeError):
                    pass
        
        messages.success(request, f'Saved prices for {saved_count} stocks.')
        return redirect('stocks:dashboard')
    
    # Prepare stocks with yesterday's prices for "copy" feature
    stocks_data = []
    for stock in stocks:
        yesterday = stock.daily_prices.exclude(date=today).order_by('-date').first()
        today_entry = stock.daily_prices.filter(date=today).first()
        stocks_data.append({
            'stock': stock,
            'yesterday': yesterday,
            'today': today_entry,
        })
    
    return render(request, 'stocks/quick_log.html', {
        'stocks_data': stocks_data,
        'today': today,
        'page_title': 'Quick Log',
    })


@login_required
def daily_price_edit(request, pk):
    entry = get_object_or_404(DailyPrice, pk=pk, stock__user=request.user)
    if request.method == 'POST':
        form = DailyPriceForm(request.POST, instance=entry, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, f"Price updated for {entry.stock.symbol} on {entry.date}")
            return redirect('stocks:stock_detail', pk=entry.stock.pk)
    else:
        form = DailyPriceForm(instance=entry, user=request.user)
    return render(request, 'stocks/daily_price_form.html', {
        'form': form, 'page_title': f'Edit Price — {entry.stock.symbol}', 'entry': entry,
    })


@login_required
def daily_price_delete(request, pk):
    entry = get_object_or_404(DailyPrice, pk=pk, stock__user=request.user)
    stock_pk = entry.stock.pk
    if request.method == 'POST':
        entry.delete()
        messages.success(request, 'Price entry deleted.')
    return redirect('stocks:stock_detail', pk=stock_pk)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# BROKER PAYMENTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@login_required
def broker_payment_list(request):
    payments = BrokerPayment.objects.filter(user=request.user)
    insights = get_broker_payment_insights(request.user)
    return render(request, 'stocks/broker_payment.html', {
        'payments': payments, 'insights': insights, 'page_title': 'Broker Payments',
    })


@login_required
def broker_payment_add(request):
    if request.method == 'POST':
        form = BrokerPaymentForm(request.POST, user=request.user)
        if form.is_valid():
            payment = form.save(commit=False)
            payment.user = request.user
            payment.save()
            messages.success(request, f"Payment of Rs.{payment.amount} recorded.")
            return redirect('stocks:broker_payment_list')
    else:
        form = BrokerPaymentForm(user=request.user)
    return render(request, 'stocks/broker_payment_form.html', {
        'form': form, 'page_title': 'Add Broker Payment',
    })


@login_required
def broker_payment_edit(request, pk):
    payment = get_object_or_404(BrokerPayment, pk=pk, user=request.user)
    if request.method == 'POST':
        form = BrokerPaymentForm(request.POST, instance=payment, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Payment updated.')
            return redirect('stocks:broker_payment_list')
    else:
        form = BrokerPaymentForm(instance=payment, user=request.user)
    return render(request, 'stocks/broker_payment_form.html', {
        'form': form, 'page_title': 'Edit Payment', 'payment': payment,
    })


@login_required
def broker_payment_delete(request, pk):
    payment = get_object_or_404(BrokerPayment, pk=pk, user=request.user)
    if request.method == 'POST':
        payment.delete()
        messages.success(request, 'Payment deleted.')
    return redirect('stocks:broker_payment_list')


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# WATCHLIST
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@login_required
def watchlist(request):
    stocks = Stock.objects.filter(user=request.user, stock_type='WATCHLIST')
    return render(request, 'stocks/watchlist.html', {
        'stocks': stocks, 'page_title': 'Watchlist',
    })


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ANALYSIS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@login_required
def analysis(request):
    """Analysis page for portfolio stocks."""
    stocks = Stock.objects.filter(user=request.user).exclude(stock_type='WATCHLIST')
    
    analyses = []
    for stock in stocks:
        stock_analysis = get_stock_analysis(stock)
        analyses.append({
            'stock': stock,
            'analysis': stock_analysis,
        })
    
    # Sort by health score (strongest first)
    analyses.sort(key=lambda x: x['analysis'].get('score', 0) if x['analysis'].get('has_data') else -999, reverse=True)
    
    return render(request, 'stocks/analysis.html', {
        'analyses': analyses,
        'page_title': 'Portfolio Analysis',
    })


@login_required
def watchlist_analysis(request):
    """Analysis page for watchlist stocks."""
    stocks = Stock.objects.filter(user=request.user, stock_type='WATCHLIST')
    
    analyses = []
    for stock in stocks:
        stock_analysis = get_stock_analysis(stock)
        analyses.append({
            'stock': stock,
            'analysis': stock_analysis,
        })
    
    analyses.sort(key=lambda x: x['analysis'].get('score', 0) if x['analysis'].get('has_data') else -999, reverse=True)
    
    return render(request, 'stocks/watchlist_analysis.html', {
        'analyses': analyses,
        'page_title': 'Watchlist Analysis',
    })


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PERFORMANCE
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@login_required
def performance(request):
    """Historical performance page with investment vs value comparison."""
    all_stocks = list(Stock.objects.filter(user=request.user).exclude(stock_type='WATCHLIST'))
    
    # Get full portfolio summary (with investment)
    full_summary = get_portfolio_summary(all_stocks, request.user)
    
    # Get performance history for chart
    history = get_performance_history(request.user, days=60)
    
    return render(request, 'stocks/performance.html', {
        'summary': full_summary,
        'history_json': json.dumps(history),
        'page_title': 'Performance',
    })


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ALERTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@login_required
def alerts(request):
    missing = get_missing_price_stocks(request.user)
    
    # Mark notifications as read
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    from django.utils import timezone
    profile.notifications_read_at = timezone.now()
    profile.save()
    
    return render(request, 'stocks/alerts.html', {
        'missing_stocks': missing, 'page_title': 'Reminders & Alerts',
    })


@login_required
def alerts_mark_read(request):
    """Mark all alerts as read."""
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    from django.utils import timezone
    profile.notifications_read_at = timezone.now()
    profile.save()
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'success': True})
    return redirect('stocks:alerts')


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PROFILE & SETTINGS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@login_required
def profile(request):
    """User profile page — account info and password change."""
    from django.contrib.auth.forms import PasswordChangeForm
    from django.contrib.auth import update_session_auth_hash
    
    password_form = PasswordChangeForm(request.user)
    
    if request.method == 'POST':
        if 'update_profile' in request.POST:
            # Update basic info
            email = request.POST.get('email', '').strip()
            first_name = request.POST.get('first_name', '').strip()
            last_name = request.POST.get('last_name', '').strip()
            
            request.user.email = email
            request.user.first_name = first_name
            request.user.last_name = last_name
            request.user.save()
            messages.success(request, 'Profile updated successfully.')
            return redirect('stocks:profile')
        
        elif 'change_password' in request.POST:
            password_form = PasswordChangeForm(request.user, request.POST)
            if password_form.is_valid():
                user = password_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, 'Password changed successfully.')
                return redirect('stocks:profile')
    
    return render(request, 'stocks/profile.html', {
        'password_form': password_form,
        'page_title': 'Profile',
    })


@login_required
def user_settings(request):
    """User settings page — preferences and API keys."""
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    
    if request.method == 'POST':
        # Update preferences
        currency = request.POST.get('currency', 'NPR')
        date_format = request.POST.get('date_format', 'Y-m-d')
        groq_api_key = request.POST.get('groq_api_key', '').strip()
        
        profile.currency = currency
        profile.date_format = date_format
        profile.groq_api_key = groq_api_key
        profile.save()
        
        messages.success(request, 'Settings saved successfully.')
        return redirect('stocks:settings')
    
    return render(request, 'stocks/settings.html', {
        'profile': profile,
        'page_title': 'Settings',
    })


@login_required
def delete_account(request):
    """Delete user account permanently."""
    if request.method == 'POST':
        confirm = request.POST.get('confirm', '')
        if confirm == request.user.username:
            user = request.user
            from django.contrib.auth import logout
            logout(request)
            user.delete()
            messages.success(request, 'Your account has been deleted.')
            return redirect('login')
        else:
            messages.error(request, 'Username confirmation did not match.')
    
    return render(request, 'stocks/delete_account.html', {
        'page_title': 'Delete Account',
    })


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# API ENDPOINTS (JSON)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@login_required
def stock_chart_data(request, pk):
    stock = get_user_stock_or_404(request, pk)

    range_param = request.GET.get('range', 'ALL')
    prices = stock.daily_prices.order_by('date')

    if range_param != 'ALL':
        from datetime import timedelta
        today = date.today()
        range_map = {'1M': 30, '3M': 90, '6M': 180, '1Y': 365}
        days = range_map.get(range_param)
        if days:
            prices = prices.filter(date__gte=today - timedelta(days=days))

    prices = list(prices)

    candles = []
    closes = []
    for p in prices:
        candles.append({
            'time': p.date.isoformat(),
            'open': float(p.open), 'high': float(p.high),
            'low': float(p.low), 'close': float(p.close),
        })
        closes.append(float(p.close))

    ema5_values = calculate_ema(closes, 5)
    ema20_values = calculate_ema(closes, 20)

    ema5_data = [{'time': p.date.isoformat(), 'value': round(v, 2)}
                 for p, v in zip(prices, ema5_values) if v is not None]
    ema20_data = [{'time': p.date.isoformat(), 'value': round(v, 2)}
                  for p, v in zip(prices, ema20_values) if v is not None]

    volume_data = [{
        'time': p.date.isoformat(), 'value': p.volume,
        'color': '#16A34A66' if p.close >= p.open else '#DC262666',
    } for p in prices]

    markers = [{
        'time': t.date.isoformat(), 'position': 'belowBar',
        'color': '#2563EB', 'shape': 'arrowUp',
        'text': f'Buy {t.quantity}@{float(t.buy_price)}',
    } for t in stock.transactions.order_by('date')]

    return JsonResponse({
        'candles': candles, 'ema5': ema5_data, 'ema20': ema20_data,
        'volume': volume_data, 'markers': markers,
    })


@login_required
def portfolio_summary_api(request):
    stocks = list(Stock.objects.filter(user=request.user).exclude(stock_type='WATCHLIST'))
    allocation = get_allocation_data(stocks)
    summary = get_portfolio_summary(stocks, request.user)
    return JsonResponse({
        'allocation': allocation,
        'summary': {k: float(v) for k, v in summary.items()},
    })


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# AI ASSISTANT
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@login_required
def ai_assistant(request):
    """AI Assistant chat page."""
    from .ai_service import get_groq_client
    
    ai_configured = get_groq_client(request.user) is not None
    
    return render(request, 'stocks/ai_assistant.html', {
        'page_title': 'AI Assistant',
        'ai_configured': ai_configured,
    })


@login_required
def ai_chat_api(request):
    """API endpoint for AI chat."""
    import json
    from .ai_service import chat_with_ai
    
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'POST required'}, status=405)
    
    try:
        data = json.loads(request.body)
        message = data.get('message', '').strip()
        stock_id = data.get('stock_id')
        
        if not message:
            return JsonResponse({'success': False, 'error': 'Message required'})
        
        # Get specific stock if provided
        stock = None
        if stock_id:
            stock = Stock.objects.filter(pk=stock_id, user=request.user).first()
        
        result = chat_with_ai(message, request.user, stock=stock)
        return JsonResponse(result)
    
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON'}, status=400)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
def ai_stock_summary_api(request, pk):
    """Get AI summary for a specific stock."""
    from .ai_service import get_ai_stock_summary
    
    stock = get_user_stock_or_404(request, pk)
    result = get_ai_stock_summary(stock)
    return JsonResponse(result)


@login_required 
def ai_briefing_api(request):
    """Get daily portfolio briefing."""
    from .ai_service import get_ai_portfolio_briefing
    
    result = get_ai_portfolio_briefing(request.user)
    return JsonResponse(result)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# NEPSE DATA FETCHING
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@login_required
def fetch_prices(request):
    """Fetch latest prices from NEPSE (Merolagani/ShareSansar)."""
    from .nepse_service import update_stock_prices, get_market_status
    
    if request.method == 'POST':
        results = update_stock_prices(request.user)
        
        if results['success'] > 0:
            messages.success(request, f"Updated {results['success']} stock(s) successfully!")
        
        if results['failed']:
            messages.warning(request, f"Failed to fetch: {', '.join(results['failed'])}")
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse(results)
        
        return redirect('stocks:dashboard')
    
    # GET request - show status
    market_status = get_market_status()
    return JsonResponse(market_status)


@login_required
def fetch_prices_api(request):
    """API endpoint for fetching prices."""
    from .nepse_service import update_stock_prices, get_market_status
    
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    
    results = update_stock_prices(request.user)
    results['market_status'] = get_market_status()
    
    return JsonResponse(results)


@login_required
def market_status_api(request):
    """Get current market status."""
    from .nepse_service import get_market_status
    return JsonResponse(get_market_status())


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PRICE ALERTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@login_required
def price_alerts(request):
    """Price alerts management page."""
    alerts = PriceAlert.objects.filter(user=request.user).select_related('stock')
    active_alerts = alerts.filter(is_active=True, is_triggered=False)
    triggered_alerts = alerts.filter(is_triggered=True)[:10]
    
    stocks = Stock.objects.filter(user=request.user).exclude(stock_type='WATCHLIST')
    
    return render(request, 'stocks/price_alerts.html', {
        'active_alerts': active_alerts,
        'triggered_alerts': triggered_alerts,
        'stocks': stocks,
        'alert_types': PriceAlert.ALERT_TYPES,
        'page_title': 'Price Alerts',
    })


@login_required
def price_alert_add(request):
    """Add a new price alert."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    
    try:
        stock_id = request.POST.get('stock')
        alert_type = request.POST.get('alert_type')
        threshold = request.POST.get('threshold')
        
        stock = Stock.objects.get(pk=stock_id, user=request.user)
        
        alert = PriceAlert.objects.create(
            user=request.user,
            stock=stock,
            alert_type=alert_type,
            threshold=Decimal(threshold) if threshold else None,
        )
        
        messages.success(request, f'Alert created for {stock.symbol}')
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': True, 'id': alert.pk})
        
    except Exception as e:
        messages.error(request, f'Error creating alert: {str(e)}')
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'error': str(e)})
    
    return redirect('stocks:price_alerts')


@login_required
def price_alert_delete(request, pk):
    """Delete a price alert."""
    alert = get_object_or_404(PriceAlert, pk=pk, user=request.user)
    alert.delete()
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'success': True})
    
    messages.success(request, 'Alert deleted')
    return redirect('stocks:price_alerts')


@login_required
def price_alert_toggle(request, pk):
    """Toggle alert active status."""
    alert = get_object_or_404(PriceAlert, pk=pk, user=request.user)
    alert.is_active = not alert.is_active
    alert.save()
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'success': True, 'is_active': alert.is_active})
    
    return redirect('stocks:price_alerts')


@login_required
def check_alerts_api(request):
    """Check all active alerts for the user."""
    alerts = PriceAlert.objects.filter(
        user=request.user,
        is_active=True,
        is_triggered=False
    ).select_related('stock')
    
    triggered = []
    
    for alert in alerts:
        is_triggered, value = alert.check_alert()
        if is_triggered:
            alert.trigger(value)
            triggered.append({
                'id': alert.pk,
                'stock': alert.stock.symbol,
                'type': alert.get_alert_type_display(),
                'value': float(value) if value else None,
            })
    
    return JsonResponse({
        'checked': alerts.count(),
        'triggered': triggered,
    })


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PORTFOLIO ANALYTICS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@login_required
def analytics(request):
    """Advanced portfolio analytics page."""
    stocks = list(Stock.objects.filter(user=request.user).exclude(stock_type='WATCHLIST'))
    
    if not stocks:
        return render(request, 'stocks/analytics.html', {
            'page_title': 'Analytics',
            'has_data': False,
        })
    
    # Calculate analytics
    analytics_data = calculate_portfolio_analytics(stocks, request.user)
    
    return render(request, 'stocks/analytics.html', {
        'page_title': 'Analytics',
        'has_data': True,
        'analytics': analytics_data,
        'analytics_json': json.dumps(analytics_data, default=str),
    })


def calculate_portfolio_analytics(stocks, user):
    """Calculate comprehensive portfolio analytics."""
    from .utils import get_portfolio_summary
    from decimal import Decimal
    
    summary = get_portfolio_summary(stocks, user)
    total_value = summary['current_value']
    
    # Sector allocation (simplified - based on stock name patterns)
    sectors = {}
    sector_keywords = {
        'Banking': ['bank', 'nabil', 'nic', 'sanima', 'mega', 'global', 'citizens', 'prime', 'sunrise', 'everest', 'himalayan', 'kumari', 'laxmi', 'machhapuchchhre', 'siddhartha'],
        'Finance': ['finance', 'capital', 'merchant', 'leasing'],
        'Insurance': ['insurance', 'life', 'lic', 'prudential', 'gurans'],
        'Hydropower': ['hydro', 'power', 'electricity', 'jal', 'energy'],
        'Hotels': ['hotel', 'resort', 'tourism'],
        'Manufacturing': ['cement', 'steel', 'plastic', 'bottlers', 'unilever', 'dairy'],
        'Trading': ['trading', 'import', 'export'],
        'Development Bank': ['development', 'bikas'],
        'Microfinance': ['microfinance', 'laghubitta'],
    }
    
    for stock in stocks:
        name_lower = stock.name.lower()
        symbol_lower = stock.symbol.lower()
        found_sector = 'Others'
        
        for sector, keywords in sector_keywords.items():
            if any(kw in name_lower or kw in symbol_lower for kw in keywords):
                found_sector = sector
                break
        
        market_val = float(stock.market_value)
        sectors[found_sector] = sectors.get(found_sector, 0) + market_val
    
    # Sector percentages
    sector_data = []
    for sector, value in sorted(sectors.items(), key=lambda x: -x[1]):
        pct = (value / float(total_value) * 100) if total_value else 0
        sector_data.append({
            'name': sector,
            'value': round(value, 2),
            'percentage': round(pct, 2),
        })
    
    # Concentration risk (top holding percentage)
    stock_allocations = []
    for stock in stocks:
        market_val = float(stock.market_value)
        pct = (market_val / float(total_value) * 100) if total_value else 0
        stock_allocations.append({
            'symbol': stock.symbol,
            'name': stock.name,
            'value': round(market_val, 2),
            'percentage': round(pct, 2),
            'profit_loss': float(stock.profit_loss),
            'profit_loss_pct': float(stock.profit_loss_percent),
        })
    
    stock_allocations.sort(key=lambda x: -x['percentage'])
    
    # Concentration metrics
    top_holding_pct = stock_allocations[0]['percentage'] if stock_allocations else 0
    top_3_pct = sum(s['percentage'] for s in stock_allocations[:3])
    
    # Risk score (0-100, higher = riskier)
    risk_factors = []
    
    # Concentration risk
    if top_holding_pct > 50:
        risk_factors.append(('High concentration', 30))
    elif top_holding_pct > 30:
        risk_factors.append(('Moderate concentration', 15))
    
    # Diversification
    if len(sectors) < 3:
        risk_factors.append(('Low sector diversity', 20))
    elif len(sectors) < 5:
        risk_factors.append(('Moderate sector diversity', 10))
    
    # Number of stocks
    if len(stocks) < 3:
        risk_factors.append(('Too few stocks', 15))
    
    risk_score = min(100, sum(r[1] for r in risk_factors))
    
    if risk_score < 30:
        risk_label = 'Low'
        risk_color = 'gain'
    elif risk_score < 60:
        risk_label = 'Medium'
        risk_color = 'warn'
    else:
        risk_label = 'High'
        risk_color = 'loss'
    
    # Performance metrics
    total_invested = float(summary['total_investment'])
    total_pl = float(summary['total_gain_loss'])
    total_pl_pct = float(summary['total_gain_loss_percent'])
    
    # Winners vs losers
    winners = [s for s in stock_allocations if s['profit_loss'] > 0]
    losers = [s for s in stock_allocations if s['profit_loss'] < 0]
    
    # Best and worst performers
    best_performer = max(stock_allocations, key=lambda x: x['profit_loss_pct']) if stock_allocations else None
    worst_performer = min(stock_allocations, key=lambda x: x['profit_loss_pct']) if stock_allocations else None
    
    return {
        'summary': {
            'total_invested': round(total_invested, 2),
            'current_value': round(float(total_value), 2),
            'total_pl': round(total_pl, 2),
            'total_pl_pct': round(total_pl_pct, 2),
            'num_stocks': len(stocks),
            'num_sectors': len(sectors),
        },
        'sectors': sector_data,
        'stocks': stock_allocations,
        'concentration': {
            'top_holding': stock_allocations[0] if stock_allocations else None,
            'top_holding_pct': round(top_holding_pct, 2),
            'top_3_pct': round(top_3_pct, 2),
        },
        'risk': {
            'score': risk_score,
            'label': risk_label,
            'color': risk_color,
            'factors': risk_factors,
        },
        'performance': {
            'winners': len(winners),
            'losers': len(losers),
            'best': best_performer,
            'worst': worst_performer,
        },
    }
