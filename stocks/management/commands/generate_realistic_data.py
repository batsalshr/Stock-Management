"""
Generate realistic NEPSE stock data based on actual market patterns.

This creates demo data that mimics real NEPSE behavior:
- Realistic price levels for each sector
- Market-wide trends (bull/bear phases)
- Circuit breaker limits (+/- 10%)
- Volume patterns
- Weekend gaps (market closed Fri-Sat)

Usage:
    python manage.py generate_realistic_data --user demo
"""
import random
from datetime import date, timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from stocks.models import Stock, DailyPrice, Transaction, Broker, PriceAlert
from stocks.nepse_data import NEPSE_STOCKS


# Realistic base prices as of late 2024 (approximate)
STOCK_PROFILES = {
    # Commercial Banks
    'NABIL': {'base': 1180, 'volatility': 0.012, 'sector': 'Banking'},
    'NICA': {'base': 845, 'volatility': 0.015, 'sector': 'Banking'},
    'GBIME': {'base': 268, 'volatility': 0.018, 'sector': 'Banking'},
    'SBL': {'base': 312, 'volatility': 0.016, 'sector': 'Banking'},
    'HBL': {'base': 1245, 'volatility': 0.012, 'sector': 'Banking'},
    'EBL': {'base': 890, 'volatility': 0.010, 'sector': 'Banking'},
    'PRVU': {'base': 238, 'volatility': 0.018, 'sector': 'Banking'},
    'SANIMA': {'base': 365, 'volatility': 0.016, 'sector': 'Banking'},
    'MBL': {'base': 198, 'volatility': 0.020, 'sector': 'Banking'},
    'NBL': {'base': 325, 'volatility': 0.014, 'sector': 'Banking'},
    'PCBL': {'base': 278, 'volatility': 0.016, 'sector': 'Banking'},
    'SCB': {'base': 485, 'volatility': 0.010, 'sector': 'Banking'},
    
    # Development Banks
    'MNBBL': {'base': 365, 'volatility': 0.018, 'sector': 'Development Bank'},
    'JBBL': {'base': 285, 'volatility': 0.020, 'sector': 'Development Bank'},
    'GBBL': {'base': 248, 'volatility': 0.022, 'sector': 'Development Bank'},
    'SHINE': {'base': 218, 'volatility': 0.024, 'sector': 'Development Bank'},
    
    # Finance Companies
    'GUFL': {'base': 545, 'volatility': 0.022, 'sector': 'Finance'},
    'ICFC': {'base': 425, 'volatility': 0.024, 'sector': 'Finance'},
    'CFCL': {'base': 312, 'volatility': 0.026, 'sector': 'Finance'},
    'SIFC': {'base': 278, 'volatility': 0.025, 'sector': 'Finance'},
    
    # Life Insurance
    'NLIC': {'base': 765, 'volatility': 0.018, 'sector': 'Life Insurance'},
    'PLIC': {'base': 620, 'volatility': 0.020, 'sector': 'Life Insurance'},
    'ALICL': {'base': 485, 'volatility': 0.022, 'sector': 'Life Insurance'},
    'LICN': {'base': 698, 'volatility': 0.018, 'sector': 'Life Insurance'},
    
    # Non-Life Insurance
    'SICL': {'base': 565, 'volatility': 0.022, 'sector': 'Non-Life Insurance'},
    'NRIC': {'base': 1450, 'volatility': 0.016, 'sector': 'Non-Life Insurance'},
    'PIC': {'base': 412, 'volatility': 0.024, 'sector': 'Non-Life Insurance'},
    'HGI': {'base': 378, 'volatility': 0.025, 'sector': 'Non-Life Insurance'},
    
    # Hydropower
    'NHPC': {'base': 365, 'volatility': 0.028, 'sector': 'Hydropower'},
    'CHCL': {'base': 485, 'volatility': 0.025, 'sector': 'Hydropower'},
    'BPCL': {'base': 378, 'volatility': 0.022, 'sector': 'Hydropower'},
    'API': {'base': 298, 'volatility': 0.030, 'sector': 'Hydropower'},
    'RURU': {'base': 312, 'volatility': 0.028, 'sector': 'Hydropower'},
    'UPPER': {'base': 445, 'volatility': 0.024, 'sector': 'Hydropower'},
    'AKPL': {'base': 178, 'volatility': 0.032, 'sector': 'Hydropower'},
    'KKHC': {'base': 158, 'volatility': 0.035, 'sector': 'Hydropower'},
    
    # Manufacturing & Trading
    'UNL': {'base': 17500, 'volatility': 0.008, 'sector': 'Manufacturing'},
    'NTC': {'base': 785, 'volatility': 0.012, 'sector': 'Telecom'},
    'SHIVM': {'base': 365, 'volatility': 0.020, 'sector': 'Manufacturing'},
    'HDL': {'base': 912, 'volatility': 0.018, 'sector': 'Manufacturing'},
    
    # Hotels
    'SHL': {'base': 398, 'volatility': 0.018, 'sector': 'Hotels'},
    'TRH': {'base': 278, 'volatility': 0.022, 'sector': 'Hotels'},
    'OHL': {'base': 485, 'volatility': 0.020, 'sector': 'Hotels'},
    
    # Microfinance
    'CBBL': {'base': 1125, 'volatility': 0.020, 'sector': 'Microfinance'},
    'DDBL': {'base': 485, 'volatility': 0.024, 'sector': 'Microfinance'},
    'SWBBL': {'base': 412, 'volatility': 0.025, 'sector': 'Microfinance'},
    'NUBL': {'base': 545, 'volatility': 0.022, 'sector': 'Microfinance'},
    'RMDC': {'base': 398, 'volatility': 0.026, 'sector': 'Microfinance'},
    
    # Investment
    'NIFRA': {'base': 178, 'volatility': 0.020, 'sector': 'Investment'},
    'HIDCL': {'base': 185, 'volatility': 0.018, 'sector': 'Investment'},
    'CIT': {'base': 1850, 'volatility': 0.016, 'sector': 'Investment'},
}


class Command(BaseCommand):
    help = 'Generate realistic NEPSE demo data'

    def add_arguments(self, parser):
        parser.add_argument(
            '--user', '-u',
            type=str,
            default='demo',
            help='Username (default: demo)'
        )
        parser.add_argument(
            '--days',
            type=int,
            default=365,
            help='Days of history to generate (default: 365)'
        )
        parser.add_argument(
            '--clear',
            action='store_true',
            help='Clear existing data first'
        )

    def handle(self, *args, **options):
        try:
            user = User.objects.get(username=options['user'])
        except User.DoesNotExist:
            self.stdout.write(self.style.ERROR(f'User not found: {options["user"]}'))
            return
        
        self.stdout.write('')
        self.stdout.write(self.style.WARNING('=' * 60))
        self.stdout.write(self.style.WARNING('  Generating Realistic NEPSE Data'))
        self.stdout.write(self.style.WARNING('=' * 60))
        self.stdout.write('')
        
        if options['clear']:
            self.clear_data(user)
        
        # Create broker
        broker, _ = Broker.objects.get_or_create(
            user=user,
            name='Nepal Stock Exchange',
            defaults={'is_default': True, 'contact_info': 'Singha Durbar, Kathmandu'}
        )
        
        # Portfolio allocation
        portfolio = [
            ('NABIL', 'BOUGHT', 100),
            ('NICA', 'BOUGHT', 150),
            ('GBIME', 'BOUGHT', 200),
            ('SBL', 'IPO', 100),
            ('NHPC', 'BOUGHT', 250),
            ('CHCL', 'BOUGHT', 150),
            ('NLIC', 'IPO', 50),
            ('PRVU', 'BOUGHT', 200),
            ('UNL', 'BOUGHT', 10),
            ('NTC', 'BOUGHT', 100),
            ('UPPER', 'BOUGHT', 200),
            ('CBBL', 'BOUGHT', 50),
            # Watchlist
            ('HBL', 'WATCHLIST', 0),
            ('EBL', 'WATCHLIST', 0),
            ('SANIMA', 'WATCHLIST', 0),
            ('HIDCL', 'WATCHLIST', 0),
        ]
        
        days = options['days']
        
        # Generate market trend (overall market direction)
        market_trend = self.generate_market_trend(days)
        
        for symbol, stock_type, qty in portfolio:
            self.create_stock_with_data(
                user, broker, symbol, stock_type, qty, days, market_trend
            )
        
        self.print_summary(user)

    def clear_data(self, user):
        """Clear existing data."""
        self.stdout.write('Clearing existing data...')
        DailyPrice.objects.filter(stock__user=user).delete()
        Transaction.objects.filter(stock__user=user).delete()
        PriceAlert.objects.filter(user=user).delete()
        Stock.objects.filter(user=user).delete()
        Broker.objects.filter(user=user).delete()
        self.stdout.write('  ✓ Data cleared')
        self.stdout.write('')

    def generate_market_trend(self, days):
        """Generate overall market trend factor for each day."""
        trends = []
        trend = 0
        
        for i in range(days):
            # Random walk with mean reversion
            trend += random.gauss(0, 0.002)
            trend = max(-0.15, min(0.15, trend))  # Cap at ±15%
            
            # Add some cyclical behavior (quarterly patterns)
            cycle = 0.02 * random.uniform(-1, 1)
            
            trends.append(1 + trend + cycle)
        
        return trends

    def create_stock_with_data(self, user, broker, symbol, stock_type, qty, days, market_trend):
        """Create a stock with realistic price history."""
        profile = STOCK_PROFILES.get(symbol, {
            'base': 300,
            'volatility': 0.02,
            'sector': 'Other'
        })
        
        # Get name from NEPSE_STOCKS or use symbol
        name = NEPSE_STOCKS.get(symbol, f'{symbol} Company Limited')
        
        self.stdout.write(f'📈 {symbol} ({profile["sector"]})...')
        
        # Create stock
        stock, _ = Stock.objects.get_or_create(
            user=user,
            symbol=symbol,
            defaults={
                'name': name,
                'stock_type': stock_type,
                'is_favorite': qty > 100,
            }
        )
        
        # Generate price history
        base_price = profile['base']
        volatility = profile['volatility']
        
        price = base_price * random.uniform(0.85, 1.15)  # Start with some variance
        prices = []
        
        today = date.today()
        
        for i in range(days, 0, -1):
            d = today - timedelta(days=i)
            
            # Skip weekends (Friday=4, Saturday=5 in Nepal)
            if d.weekday() in [4, 5]:
                continue
            
            # Daily change
            market_factor = market_trend[days - i] if (days - i) < len(market_trend) else 1
            
            # Random daily return with market correlation
            daily_return = random.gauss(0, volatility)
            
            # Apply market trend (70% market correlation, 30% stock-specific)
            daily_return = 0.7 * (market_factor - 1) + 0.3 * daily_return
            
            # Apply circuit breaker limit (±10% in NEPSE)
            daily_return = max(-0.10, min(0.10, daily_return))
            
            price = price * (1 + daily_return)
            
            # Keep within reasonable bounds of base price
            price = max(base_price * 0.4, min(base_price * 2.5, price))
            
            # Generate OHLC
            intraday_vol = volatility * random.uniform(0.3, 0.8)
            open_price = price * (1 + random.uniform(-intraday_vol, intraday_vol))
            high = max(open_price, price) * (1 + random.uniform(0, intraday_vol))
            low = min(open_price, price) * (1 - random.uniform(0, intraday_vol))
            close = price
            
            # Volume (higher on big moves)
            base_volume = random.randint(10000, 100000)
            move_multiplier = 1 + abs(daily_return) * 20
            volume = int(base_volume * move_multiplier)
            
            prices.append({
                'date': d,
                'open': round(open_price, 2),
                'high': round(max(high, open_price, close), 2),
                'low': round(min(low, open_price, close), 2),
                'close': round(close, 2),
                'volume': volume,
            })
        
        # Save prices
        for p in prices:
            DailyPrice.objects.update_or_create(
                stock=stock,
                date=p['date'],
                defaults={
                    'open': Decimal(str(p['open'])),
                    'high': Decimal(str(p['high'])),
                    'low': Decimal(str(p['low'])),
                    'close': Decimal(str(p['close'])),
                    'volume': p['volume'],
                }
            )
        
        self.stdout.write(f'   ✓ {len(prices)} price records')
        
        # Create transaction
        if stock_type != 'WATCHLIST' and qty > 0 and prices:
            # Buy somewhere in the middle of history
            buy_index = len(prices) // 3
            buy_record = prices[buy_index]
            
            Transaction.objects.get_or_create(
                stock=stock,
                date=buy_record['date'],
                defaults={
                    'quantity': qty,
                    'buy_price': Decimal(str(buy_record['close'])),
                    'broker_fee': Decimal(str(buy_record['close'] * qty * 0.004)),
                    'broker': broker,
                    'notes': 'Initial purchase'
                }
            )
            
            # Maybe add a second transaction
            if random.random() > 0.5 and len(prices) > 100:
                add_index = len(prices) * 2 // 3
                add_record = prices[add_index]
                add_qty = qty // 2
                
                Transaction.objects.get_or_create(
                    stock=stock,
                    date=add_record['date'],
                    defaults={
                        'quantity': add_qty,
                        'buy_price': Decimal(str(add_record['close'])),
                        'broker_fee': Decimal(str(add_record['close'] * add_qty * 0.004)),
                        'broker': broker,
                        'notes': 'Added to position'
                    }
                )
            
            self.stdout.write(f'   ✓ Transaction: {qty} units')
        
        if prices:
            self.stdout.write(f'   Price: Rs.{prices[0]["close"]} → Rs.{prices[-1]["close"]}')

    def print_summary(self, user):
        """Print summary."""
        stocks = Stock.objects.filter(user=user)
        prices = DailyPrice.objects.filter(stock__user=user)
        txns = Transaction.objects.filter(stock__user=user)
        
        portfolio = stocks.exclude(stock_type='WATCHLIST')
        total_value = sum(s.market_value for s in portfolio)
        total_cost = sum(s.total_cost for s in portfolio)
        
        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS('=' * 60))
        self.stdout.write(self.style.SUCCESS('  Data Generated Successfully!'))
        self.stdout.write(self.style.SUCCESS('=' * 60))
        self.stdout.write('')
        self.stdout.write(f'  📊 Stocks:        {stocks.count()}')
        self.stdout.write(f'  📈 Price Records: {prices.count():,}')
        self.stdout.write(f'  💰 Transactions:  {txns.count()}')
        self.stdout.write('')
        self.stdout.write(f'  Portfolio Value:  Rs.{total_value:,.2f}')
        self.stdout.write(f'  Total Cost:       Rs.{total_cost:,.2f}')
        self.stdout.write(f'  P/L:              Rs.{total_value - total_cost:,.2f}')
        self.stdout.write('')
        self.stdout.write('  Run: python manage.py runserver')
        self.stdout.write('')
