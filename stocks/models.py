"""
Data models for Stock Portfolio Tracker.
ALL data is scoped per user — each user sees only their own data.

Model hierarchy:
    Broker          → per user (name, contact)
    Stock           → per user (name, symbol, type)
      ├─ Transaction    → inherits user via Stock FK
      ├─ DailyPrice     → inherits user via Stock FK
      ├─ BrokerPayment  → per user (optional FK to stock & broker)
      └─ StockNote      → inherits user via Stock FK
    UserProfile     → per user (preferences, settings)
"""
from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator
from decimal import Decimal


# ─── UserProfile ─────────────────────────────────────────────────────
class UserProfile(models.Model):
    CURRENCY_CHOICES = [
        ('NPR', 'Nepali Rupee (Rs.)'),
        ('USD', 'US Dollar ($)'),
        ('INR', 'Indian Rupee (₹)'),
    ]
    
    DATE_FORMAT_CHOICES = [
        ('Y-m-d', 'YYYY-MM-DD'),
        ('d/m/Y', 'DD/MM/YYYY'),
        ('m/d/Y', 'MM/DD/YYYY'),
        ('d M Y', 'DD Mon YYYY'),
    ]
    
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile'
    )
    currency = models.CharField(max_length=3, choices=CURRENCY_CHOICES, default='NPR')
    date_format = models.CharField(max_length=10, choices=DATE_FORMAT_CHOICES, default='Y-m-d')
    groq_api_key = models.CharField(max_length=255, blank=True, default='')
    notifications_read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.user.username}'s profile"


# ─── PriceAlert ──────────────────────────────────────────────────────
class PriceAlert(models.Model):
    ALERT_TYPES = [
        ('PRICE_ABOVE', 'Price goes above'),
        ('PRICE_BELOW', 'Price goes below'),
        ('CHANGE_UP', 'Daily change up %'),
        ('CHANGE_DOWN', 'Daily change down %'),
        ('RSI_ABOVE', 'RSI goes above'),
        ('RSI_BELOW', 'RSI goes below'),
        ('EMA_CROSS_UP', 'EMA 5 crosses above EMA 20'),
        ('EMA_CROSS_DOWN', 'EMA 5 crosses below EMA 20'),
        ('VOLUME_SPIKE', 'Volume spike (2x average)'),
        ('52W_HIGH', 'Near 52-week high'),
        ('52W_LOW', 'Near 52-week low'),
    ]
    
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='price_alerts'
    )
    stock = models.ForeignKey(
        'Stock',
        on_delete=models.CASCADE,
        related_name='alerts'
    )
    alert_type = models.CharField(max_length=20, choices=ALERT_TYPES)
    threshold = models.DecimalField(
        max_digits=12, decimal_places=2,
        null=True, blank=True,
        help_text='Threshold value for price/percentage alerts'
    )
    is_active = models.BooleanField(default=True)
    is_triggered = models.BooleanField(default=False)
    triggered_at = models.DateTimeField(null=True, blank=True)
    triggered_value = models.DecimalField(
        max_digits=12, decimal_places=2,
        null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.stock.symbol} — {self.get_alert_type_display()} {self.threshold or ''}"
    
    def check_alert(self):
        """Check if alert condition is met. Returns (triggered, value) tuple."""
        from .utils import calculate_rsi, calculate_ema
        
        stock = self.stock
        current_price = stock.latest_price
        
        if not current_price:
            return False, None
        
        if self.alert_type == 'PRICE_ABOVE':
            if current_price >= self.threshold:
                return True, current_price
        
        elif self.alert_type == 'PRICE_BELOW':
            if current_price <= self.threshold:
                return True, current_price
        
        elif self.alert_type == 'CHANGE_UP':
            prices = list(stock.daily_prices.order_by('-date')[:2])
            if len(prices) >= 2:
                change_pct = ((prices[0].close - prices[1].close) / prices[1].close) * 100
                if change_pct >= self.threshold:
                    return True, change_pct
        
        elif self.alert_type == 'CHANGE_DOWN':
            prices = list(stock.daily_prices.order_by('-date')[:2])
            if len(prices) >= 2:
                change_pct = ((prices[0].close - prices[1].close) / prices[1].close) * 100
                if change_pct <= -self.threshold:
                    return True, change_pct
        
        elif self.alert_type == 'RSI_ABOVE':
            prices = list(stock.daily_prices.order_by('date').values_list('close', flat=True))
            if len(prices) >= 14:
                rsi = calculate_rsi([float(p) for p in prices])[-1]
                if rsi and rsi >= float(self.threshold):
                    return True, Decimal(str(round(rsi, 2)))
        
        elif self.alert_type == 'RSI_BELOW':
            prices = list(stock.daily_prices.order_by('date').values_list('close', flat=True))
            if len(prices) >= 14:
                rsi = calculate_rsi([float(p) for p in prices])[-1]
                if rsi and rsi <= float(self.threshold):
                    return True, Decimal(str(round(rsi, 2)))
        
        elif self.alert_type == 'EMA_CROSS_UP':
            prices = list(stock.daily_prices.order_by('date').values_list('close', flat=True))
            if len(prices) >= 20:
                closes = [float(p) for p in prices]
                ema5 = calculate_ema(closes, 5)
                ema20 = calculate_ema(closes, 20)
                if ema5[-1] and ema20[-1] and ema5[-2] and ema20[-2]:
                    # Cross up: EMA5 was below EMA20, now above
                    if ema5[-2] <= ema20[-2] and ema5[-1] > ema20[-1]:
                        return True, current_price
        
        elif self.alert_type == 'EMA_CROSS_DOWN':
            prices = list(stock.daily_prices.order_by('date').values_list('close', flat=True))
            if len(prices) >= 20:
                closes = [float(p) for p in prices]
                ema5 = calculate_ema(closes, 5)
                ema20 = calculate_ema(closes, 20)
                if ema5[-1] and ema20[-1] and ema5[-2] and ema20[-2]:
                    # Cross down: EMA5 was above EMA20, now below
                    if ema5[-2] >= ema20[-2] and ema5[-1] < ema20[-1]:
                        return True, current_price
        
        elif self.alert_type == 'VOLUME_SPIKE':
            volumes = list(stock.daily_prices.order_by('-date')[:21].values_list('volume', flat=True))
            if len(volumes) >= 2:
                today_vol = volumes[0]
                avg_vol = sum(volumes[1:]) / len(volumes[1:]) if volumes[1:] else 0
                if avg_vol > 0 and today_vol >= avg_vol * 2:
                    return True, Decimal(str(today_vol))
        
        elif self.alert_type == '52W_HIGH':
            high = stock.week_52_high
            if high and current_price:
                pct_from_high = (current_price / high) * 100
                if pct_from_high >= 95:  # Within 5% of 52W high
                    return True, current_price
        
        elif self.alert_type == '52W_LOW':
            low = stock.week_52_low
            if low and current_price:
                pct_from_low = (current_price / low) * 100
                if pct_from_low <= 105:  # Within 5% of 52W low
                    return True, current_price
        
        return False, None
    
    def trigger(self, value):
        """Mark alert as triggered."""
        from django.utils import timezone
        self.is_triggered = True
        self.triggered_at = timezone.now()
        self.triggered_value = value
        self.save()


# ─── Broker ───────────────────────────────────────────────────────────
class Broker(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='brokers'
    )
    name = models.CharField(max_length=100)
    contact_info = models.CharField(max_length=255, blank=True, default='')
    is_default = models.BooleanField(default=False, help_text='Primary broker')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_default', 'name']
        unique_together = ['user', 'name']

    def __str__(self):
        return f"{self.name}{'  ★' if self.is_default else ''}"

    def save(self, *args, **kwargs):
        if self.is_default:
            Broker.objects.filter(
                user=self.user, is_default=True
            ).exclude(pk=self.pk).update(is_default=False)
        super().save(*args, **kwargs)


# ─── Stock ────────────────────────────────────────────────────────────
class Stock(models.Model):
    STOCK_TYPES = [
        ('IPO', 'IPO'),
        ('BOUGHT', 'Bought'),
        ('WATCHLIST', 'Watchlist'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='stocks'
    )
    name = models.CharField(max_length=150, help_text='Company name')
    symbol = models.CharField(max_length=20, help_text='Ticker symbol (e.g., NABIL)')
    stock_type = models.CharField(max_length=10, choices=STOCK_TYPES, default='BOUGHT')
    is_favorite = models.BooleanField(default=False, help_text='Mark as favorite')
    notes = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-is_favorite', 'name']
        unique_together = ['user', 'symbol']

    def __str__(self):
        return f"{self.symbol} — {self.name}"

    @property
    def total_quantity(self):
        result = self.transactions.aggregate(total=models.Sum('quantity'))['total']
        return result or 0

    @property
    def total_cost(self):
        txns = self.transactions.all()
        return sum(t.quantity * t.buy_price for t in txns)

    @property
    def total_broker_fees(self):
        result = self.transactions.aggregate(total=models.Sum('broker_fee'))['total']
        return result or Decimal('0.00')

    @property
    def actual_cost(self):
        return self.total_cost + self.total_broker_fees

    @property
    def wacc(self):
        qty = self.total_quantity
        if qty == 0:
            return Decimal('0.00')
        return self.total_cost / qty

    @property
    def wacc_with_fees(self):
        qty = self.total_quantity
        if qty == 0:
            return Decimal('0.00')
        return self.actual_cost / qty

    @property
    def latest_price(self):
        latest = self.daily_prices.order_by('-date').first()
        return latest.close if latest else None

    @property
    def latest_price_date(self):
        latest = self.daily_prices.order_by('-date').first()
        return latest.date if latest else None

    @property
    def market_value(self):
        price = self.latest_price
        if price is None:
            return Decimal('0.00')
        return price * self.total_quantity

    @property
    def profit_loss(self):
        return self.market_value - self.total_cost

    @property
    def profit_loss_percent(self):
        cost = self.total_cost
        if cost == 0:
            return Decimal('0.00')
        return (self.profit_loss / cost) * 100

    @property
    def profit_loss_with_fees(self):
        return self.market_value - self.actual_cost

    @property
    def profit_loss_with_fees_percent(self):
        cost = self.actual_cost
        if cost == 0:
            return Decimal('0.00')
        return (self.profit_loss_with_fees / cost) * 100

    @property
    def week_52_high(self):
        """52-week high price."""
        from datetime import date, timedelta
        one_year_ago = date.today() - timedelta(days=365)
        result = self.daily_prices.filter(date__gte=one_year_ago).aggregate(
            high=models.Max('high')
        )['high']
        return result

    @property
    def week_52_low(self):
        """52-week low price."""
        from datetime import date, timedelta
        one_year_ago = date.today() - timedelta(days=365)
        result = self.daily_prices.filter(date__gte=one_year_ago).aggregate(
            low=models.Min('low')
        )['low']
        return result

    @property
    def week_52_range_position(self):
        """
        Where current price sits in 52-week range (0-100%).
        0% = at 52-week low, 100% = at 52-week high.
        """
        high = self.week_52_high
        low = self.week_52_low
        current = self.latest_price
        if not all([high, low, current]) or high == low:
            return None
        return float((current - low) / (high - low) * 100)


# ─── Transaction ──────────────────────────────────────────────────────
class Transaction(models.Model):
    stock = models.ForeignKey(Stock, on_delete=models.CASCADE, related_name='transactions')
    date = models.DateField(help_text='Purchase date')
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    buy_price = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))]
    )
    broker_fee = models.DecimalField(
        max_digits=10, decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))]
    )
    broker = models.ForeignKey(
        Broker, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='transactions'
    )
    notes = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-created_at']

    def __str__(self):
        return f"{self.stock.symbol} | {self.date} | {self.quantity}×{self.buy_price}"

    @property
    def total_cost(self):
        return self.quantity * self.buy_price

    @property
    def total_cost_with_fee(self):
        return self.total_cost + self.broker_fee

    @property
    def effective_price_per_share(self):
        if self.quantity == 0:
            return Decimal('0.00')
        return self.total_cost_with_fee / self.quantity


# ─── DailyPrice ───────────────────────────────────────────────────────
class DailyPrice(models.Model):
    stock = models.ForeignKey(Stock, on_delete=models.CASCADE, related_name='daily_prices')
    date = models.DateField(help_text='Trading date')
    open = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    high = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    low = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    close = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    volume = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['stock', 'date']
        ordering = ['-date']
        verbose_name_plural = 'Daily prices'

    def __str__(self):
        return f"{self.stock.symbol} | {self.date} | C:{self.close}"

    def clean(self):
        from django.core.exceptions import ValidationError
        errors = {}
        if self.low and self.high and self.low > self.high:
            errors['low'] = 'Low cannot be greater than High.'
        if self.open and self.high and self.open > self.high:
            errors['open'] = 'Open cannot be greater than High.'
        if self.open and self.low and self.open < self.low:
            errors['open'] = 'Open cannot be less than Low.'
        if self.close and self.high and self.close > self.high:
            errors['close'] = 'Close cannot be greater than High.'
        if self.close and self.low and self.close < self.low:
            errors['close'] = 'Close cannot be less than Low.'
        if errors:
            raise ValidationError(errors)


# ─── BrokerPayment ────────────────────────────────────────────────────
class BrokerPayment(models.Model):
    FEE_TYPES = [
        ('BROKERAGE', 'Brokerage'),
        ('DP_CHARGE', 'DP Charge'),
        ('TAX', 'Tax'),
        ('OTHER', 'Other'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='broker_payments'
    )
    date = models.DateField(help_text='Payment date')
    fee_type = models.CharField(max_length=20, choices=FEE_TYPES, default='BROKERAGE')
    amount = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))]
    )
    stock = models.ForeignKey(
        Stock, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='broker_payments'
    )
    broker = models.ForeignKey(
        Broker, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='payments'
    )
    notes = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-created_at']

    def __str__(self):
        stock_label = self.stock.symbol if self.stock else 'General'
        return f"{self.date} | {self.get_fee_type_display()} | Rs.{self.amount} | {stock_label}"


# ─── StockNote ────────────────────────────────────────────────────────
class StockNote(models.Model):
    stock = models.ForeignKey(Stock, on_delete=models.CASCADE, related_name='stock_notes')
    date = models.DateField(help_text='Note date')
    title = models.CharField(max_length=200, blank=True, default='')
    content = models.TextField(help_text='Note content / journal entry')
    tags = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date', '-created_at']

    def __str__(self):
        return f"{self.stock.symbol} | {self.date} | {self.title or 'Note'}"

    @property
    def tag_list(self):
        if not self.tags:
            return []
        return [t.strip() for t in self.tags.split(',') if t.strip()]
