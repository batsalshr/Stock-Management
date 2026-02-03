"""
Business logic utilities — all scoped per user.
"""
from decimal import Decimal
from datetime import date
from django.db.models import Sum, DecimalField
from django.db.models.functions import Coalesce


def get_portfolio_summary(stocks, user):
    total_investment = Decimal('0.00')
    current_value = Decimal('0.00')
    total_fees = Decimal('0.00')

    for stock in stocks:
        total_investment += stock.total_cost
        current_value += stock.market_value
        total_fees += stock.total_broker_fees

    from .models import BrokerPayment
    standalone_fees = BrokerPayment.objects.filter(user=user).aggregate(
        total=Coalesce(Sum('amount'), Decimal('0.00'), output_field=DecimalField())
    )['total']
    total_fees += standalone_fees

    total_gain_loss = current_value - total_investment
    total_gain_loss_percent = Decimal('0.00')
    if total_investment > 0:
        total_gain_loss_percent = (total_gain_loss / total_investment) * 100

    return {
        'total_investment': total_investment,
        'current_value': current_value,
        'total_gain_loss': total_gain_loss,
        'total_gain_loss_percent': total_gain_loss_percent,
        'total_fees': total_fees,
    }


def get_allocation_data(stocks):
    total_value = sum(s.market_value for s in stocks)
    if total_value == 0:
        return []

    colors = [
        '#2563EB', '#16A34A', '#DC2626', '#F59E0B', '#8B5CF6',
        '#EC4899', '#06B6D4', '#84CC16', '#F97316', '#6366F1',
        '#14B8A6', '#E11D48', '#A855F7', '#0EA5E9', '#22C55E',
    ]

    data = []
    for i, stock in enumerate(stocks):
        if stock.market_value > 0:
            data.append({
                'name': stock.name, 'symbol': stock.symbol,
                'value': float(stock.market_value),
                'percent': float((stock.market_value / total_value) * 100),
                'color': colors[i % len(colors)],
            })
    data.sort(key=lambda x: x['value'], reverse=True)
    return data


def get_top_movers(stocks, limit=5):
    movers = []
    for stock in stocks:
        prices = stock.daily_prices.order_by('-date')[:2]
        if len(prices) >= 2:
            today_close = prices[0].close
            yesterday_close = prices[1].close
            if yesterday_close > 0:
                change = today_close - yesterday_close
                change_pct = (change / yesterday_close) * 100
                movers.append({
                    'stock': stock,
                    'change': float(change),
                    'change_pct': float(change_pct),
                })
    movers.sort(key=lambda x: abs(x['change_pct']), reverse=True)
    return movers[:limit]


def get_missing_price_stocks(user):
    from .models import Stock
    today = date.today()
    stocks = Stock.objects.filter(user=user).exclude(stock_type='WATCHLIST')
    missing = []
    for stock in stocks:
        has_today = stock.daily_prices.filter(date=today).exists()
        if not has_today and stock.total_quantity > 0:
            missing.append(stock)
    return missing


def calculate_ema(prices, period):
    if len(prices) < period:
        return [None] * len(prices)
    multiplier = 2 / (period + 1)
    ema_values = [None] * (period - 1)
    sma = sum(prices[:period]) / period
    ema_values.append(sma)
    for i in range(period, len(prices)):
        ema = (prices[i] - ema_values[-1]) * multiplier + ema_values[-1]
        ema_values.append(ema)
    return ema_values


def get_broker_payment_insights(user):
    from .models import BrokerPayment
    today = date.today()

    fees_this_month = BrokerPayment.objects.filter(
        user=user, date__gte=today.replace(day=1)
    ).aggregate(
        total=Coalesce(Sum('amount'), Decimal('0.00'), output_field=DecimalField())
    )['total']

    fees_ytd = BrokerPayment.objects.filter(
        user=user, date__gte=today.replace(month=1, day=1)
    ).aggregate(
        total=Coalesce(Sum('amount'), Decimal('0.00'), output_field=DecimalField())
    )['total']

    biggest_type = BrokerPayment.objects.filter(user=user).values('fee_type').annotate(
        total=Sum('amount')
    ).order_by('-total').first()

    biggest_type_label = ''
    biggest_type_amount = Decimal('0.00')
    if biggest_type:
        type_map = dict(BrokerPayment.FEE_TYPES)
        biggest_type_label = type_map.get(biggest_type['fee_type'], biggest_type['fee_type'])
        biggest_type_amount = biggest_type['total']

    return {
        'fees_this_month': fees_this_month,
        'fees_ytd': fees_ytd,
        'biggest_type_label': biggest_type_label,
        'biggest_type_amount': biggest_type_amount,
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# TECHNICAL ANALYSIS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def calculate_sma(prices, period):
    """Simple Moving Average."""
    if len(prices) < period:
        return [None] * len(prices)
    sma_values = [None] * (period - 1)
    for i in range(period - 1, len(prices)):
        sma_values.append(sum(prices[i - period + 1:i + 1]) / period)
    return sma_values


def calculate_rsi(prices, period=14):
    """Relative Strength Index (0-100)."""
    if len(prices) < period + 1:
        return [None] * len(prices)
    
    rsi_values = [None] * period
    gains = []
    losses = []
    
    for i in range(1, len(prices)):
        change = prices[i] - prices[i - 1]
        gains.append(max(0, change))
        losses.append(max(0, -change))
    
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    
    if avg_loss == 0:
        rsi_values.append(100)
    else:
        rs = avg_gain / avg_loss
        rsi_values.append(100 - (100 / (1 + rs)))
    
    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        if avg_loss == 0:
            rsi_values.append(100)
        else:
            rs = avg_gain / avg_loss
            rsi_values.append(100 - (100 / (1 + rs)))
    
    return rsi_values


def calculate_macd(prices, fast=12, slow=26, signal=9):
    """
    MACD (Moving Average Convergence Divergence).
    Returns: (macd_line, signal_line, histogram)
    """
    if len(prices) < slow + signal:
        return [None] * len(prices), [None] * len(prices), [None] * len(prices)
    
    ema_fast = calculate_ema(prices, fast)
    ema_slow = calculate_ema(prices, slow)
    
    macd_line = []
    for f, s in zip(ema_fast, ema_slow):
        if f is not None and s is not None:
            macd_line.append(f - s)
        else:
            macd_line.append(None)
    
    macd_values = [v for v in macd_line if v is not None]
    if len(macd_values) < signal:
        return macd_line, [None] * len(prices), [None] * len(prices)
    
    signal_ema = calculate_ema(macd_values, signal)
    
    signal_line = [None] * (len(prices) - len(signal_ema))
    signal_line.extend(signal_ema)
    
    histogram = []
    for m, s in zip(macd_line, signal_line):
        if m is not None and s is not None:
            histogram.append(m - s)
        else:
            histogram.append(None)
    
    return macd_line, signal_line, histogram


def get_daily_change(stock):
    """Get today's change vs yesterday."""
    prices = stock.daily_prices.order_by('-date')[:2]
    if len(prices) < 2:
        return Decimal('0'), Decimal('0')
    
    today_close = prices[0].close
    yesterday_close = prices[1].close
    
    change = today_close - yesterday_close
    change_pct = Decimal('0')
    if yesterday_close > 0:
        change_pct = (change / yesterday_close) * 100
    
    return change, change_pct


def get_dashboard_summary(stocks, user):
    """
    New dashboard summary with today's change and top/worst performers.
    """
    total_value = Decimal('0.00')
    today_change = Decimal('0.00')
    top_gainer = None
    top_gainer_pct = Decimal('-9999')
    top_loser = None
    top_loser_pct = Decimal('9999')
    
    for stock in stocks:
        total_value += stock.market_value
        
        change, change_pct = get_daily_change(stock)
        today_change += change * stock.total_quantity
        
        if change_pct > top_gainer_pct:
            top_gainer_pct = change_pct
            top_gainer = stock
        
        if change_pct < top_loser_pct:
            top_loser_pct = change_pct
            top_loser = stock
    
    yesterday_value = total_value - today_change
    today_change_pct = Decimal('0')
    if yesterday_value > 0:
        today_change_pct = (today_change / yesterday_value) * 100
    
    return {
        'portfolio_value': total_value,
        'today_change': today_change,
        'today_change_pct': today_change_pct,
        'top_gainer': top_gainer,
        'top_gainer_pct': float(top_gainer_pct) if top_gainer else 0,
        'top_loser': top_loser,
        'top_loser_pct': float(top_loser_pct) if top_loser else 0,
    }


def get_stock_analysis(stock):
    """
    Comprehensive technical analysis for a single stock.
    Returns signals, indicators, and plain English interpretation.
    """
    prices = list(stock.daily_prices.order_by('date').values_list('close', flat=True))
    
    if len(prices) < 26:
        return {
            'has_data': False,
            'message': f'Need at least 26 days of data (have {len(prices)})',
        }
    
    prices_float = [float(p) for p in prices]
    current_price = prices_float[-1]
    
    # Calculate indicators
    ema5 = calculate_ema(prices_float, 5)
    ema20 = calculate_ema(prices_float, 20)
    rsi = calculate_rsi(prices_float, 14)
    macd_line, signal_line, histogram = calculate_macd(prices_float)
    
    current_ema5 = ema5[-1] if ema5[-1] else 0
    current_ema20 = ema20[-1] if ema20[-1] else 0
    current_rsi = rsi[-1] if rsi[-1] else 50
    current_macd = macd_line[-1] if macd_line[-1] else 0
    current_signal = signal_line[-1] if signal_line[-1] else 0
    current_hist = histogram[-1] if histogram[-1] else 0
    prev_hist = histogram[-2] if len(histogram) > 1 and histogram[-2] else 0
    
    # Signals list
    signals = []
    bullish_count = 0
    bearish_count = 0
    
    # EMA Analysis
    if current_price > current_ema5 and current_price > current_ema20:
        signals.append({
            'indicator': 'Price vs EMA',
            'signal': 'bullish',
            'text': 'Price is above both EMA 5 and EMA 20',
            'explanation': 'The stock is trading above its short and long-term averages, indicating strength.'
        })
        bullish_count += 1
    elif current_price < current_ema5 and current_price < current_ema20:
        signals.append({
            'indicator': 'Price vs EMA',
            'signal': 'bearish',
            'text': 'Price is below both EMA 5 and EMA 20',
            'explanation': 'The stock is trading below its moving averages, showing weakness.'
        })
        bearish_count += 1
    else:
        signals.append({
            'indicator': 'Price vs EMA',
            'signal': 'neutral',
            'text': 'Price is between EMA 5 and EMA 20',
            'explanation': 'Mixed signals — price is between short and long-term averages.'
        })
    
    # EMA Crossover
    if len(ema5) > 5 and len(ema20) > 5:
        prev_ema5 = ema5[-5] if ema5[-5] else 0
        prev_ema20 = ema20[-5] if ema20[-5] else 0
        
        if prev_ema5 < prev_ema20 and current_ema5 > current_ema20:
            signals.append({
                'indicator': 'EMA Crossover',
                'signal': 'bullish',
                'text': 'Golden Cross — EMA 5 crossed above EMA 20',
                'explanation': 'Short-term momentum has turned positive. This is often a buy signal.'
            })
            bullish_count += 2
        elif prev_ema5 > prev_ema20 and current_ema5 < current_ema20:
            signals.append({
                'indicator': 'EMA Crossover',
                'signal': 'bearish',
                'text': 'Death Cross — EMA 5 crossed below EMA 20',
                'explanation': 'Short-term momentum has turned negative. Consider caution.'
            })
            bearish_count += 2
    
    # RSI Analysis
    if current_rsi > 70:
        signals.append({
            'indicator': 'RSI',
            'signal': 'bearish',
            'text': f'RSI at {current_rsi:.1f} — Overbought',
            'explanation': 'Stock may be overvalued. Could see a pullback soon.'
        })
        bearish_count += 1
    elif current_rsi < 30:
        signals.append({
            'indicator': 'RSI',
            'signal': 'bullish',
            'text': f'RSI at {current_rsi:.1f} — Oversold',
            'explanation': 'Stock may be undervalued. Could be a buying opportunity.'
        })
        bullish_count += 1
    elif current_rsi > 50:
        signals.append({
            'indicator': 'RSI',
            'signal': 'bullish',
            'text': f'RSI at {current_rsi:.1f} — Bullish momentum',
            'explanation': 'RSI above 50 indicates buyers are in control.'
        })
        bullish_count += 0.5
    else:
        signals.append({
            'indicator': 'RSI',
            'signal': 'bearish',
            'text': f'RSI at {current_rsi:.1f} — Bearish momentum',
            'explanation': 'RSI below 50 indicates sellers are in control.'
        })
        bearish_count += 0.5
    
    # MACD Analysis
    if current_macd > current_signal:
        signals.append({
            'indicator': 'MACD',
            'signal': 'bullish',
            'text': 'MACD above signal line',
            'explanation': 'Momentum is positive. The trend may continue upward.'
        })
        bullish_count += 1
    else:
        signals.append({
            'indicator': 'MACD',
            'signal': 'bearish',
            'text': 'MACD below signal line',
            'explanation': 'Momentum is negative. The trend may continue downward.'
        })
        bearish_count += 1
    
    # MACD Histogram momentum
    if current_hist > 0 and current_hist > prev_hist:
        signals.append({
            'indicator': 'MACD Histogram',
            'signal': 'bullish',
            'text': 'MACD histogram rising',
            'explanation': 'Bullish momentum is increasing.'
        })
        bullish_count += 0.5
    elif current_hist < 0 and current_hist < prev_hist:
        signals.append({
            'indicator': 'MACD Histogram',
            'signal': 'bearish',
            'text': 'MACD histogram falling',
            'explanation': 'Bearish momentum is increasing.'
        })
        bearish_count += 0.5
    
    # Overall score and recommendation
    score = bullish_count - bearish_count
    
    if score >= 3:
        health = 'strong'
        health_label = 'Strong Buy'
        health_color = 'gain'
        suggestion = 'Multiple bullish signals present. Consider holding or adding to position.'
    elif score >= 1:
        health = 'bullish'
        health_label = 'Bullish'
        health_color = 'gain'
        suggestion = 'Showing positive signals. Trend appears favorable.'
    elif score <= -3:
        health = 'weak'
        health_label = 'Weak'
        health_color = 'loss'
        suggestion = 'Multiple bearish signals. Consider reducing exposure or setting stop-loss.'
    elif score <= -1:
        health = 'bearish'
        health_label = 'Bearish'
        health_color = 'loss'
        suggestion = 'Showing negative signals. Monitor closely for reversal.'
    else:
        health = 'neutral'
        health_label = 'Neutral'
        health_color = 'neutral'
        suggestion = 'Mixed signals. Wait for clearer direction before acting.'
    
    return {
        'has_data': True,
        'current_price': current_price,
        'ema5': round(current_ema5, 2),
        'ema20': round(current_ema20, 2),
        'rsi': round(current_rsi, 1),
        'macd': round(current_macd, 2),
        'macd_signal': round(current_signal, 2),
        'macd_histogram': round(current_hist, 2),
        'signals': signals,
        'bullish_count': bullish_count,
        'bearish_count': bearish_count,
        'score': score,
        'health': health,
        'health_label': health_label,
        'health_color': health_color,
        'suggestion': suggestion,
    }


def get_performance_history(user, days=30):
    """
    Get portfolio value history for the performance page.
    Returns daily snapshots of total portfolio value.
    """
    from .models import Stock, DailyPrice
    from datetime import timedelta
    
    today = date.today()
    stocks = Stock.objects.filter(user=user).exclude(stock_type='WATCHLIST')
    
    history = []
    for i in range(days, -1, -1):
        d = today - timedelta(days=i)
        day_value = Decimal('0')
        
        for stock in stocks:
            price_entry = stock.daily_prices.filter(date__lte=d).order_by('-date').first()
            if price_entry:
                qty = stock.total_quantity
                day_value += price_entry.close * qty
        
        if day_value > 0:
            history.append({
                'date': d.isoformat(),
                'value': float(day_value),
            })
    
    return history
