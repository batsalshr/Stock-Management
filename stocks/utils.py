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
