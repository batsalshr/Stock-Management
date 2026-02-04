"""
Import NEPSE data using the nepal-stock-price package.

First install: pip install nepal-stock-price

Usage:
    python manage.py import_nepse --symbol NABIL --user demo
    python manage.py import_nepse --all --user demo
"""
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User
from stocks.models import Stock, DailyPrice, Transaction, Broker
from stocks.nepse_data import NEPSE_STOCKS, get_stock_name
from decimal import Decimal
from datetime import date, timedelta
import time


# Default portfolio to import
DEFAULT_SYMBOLS = [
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
    ('HBL', 'WATCHLIST', 0),
    ('EBL', 'WATCHLIST', 0),
    ('SANIMA', 'WATCHLIST', 0),
]


class Command(BaseCommand):
    help = 'Import NEPSE data using nepal-stock-price package'

    def add_arguments(self, parser):
        parser.add_argument(
            '--symbol', '-s',
            type=str,
            help='Single symbol to import'
        )
        parser.add_argument(
            '--all', '-a',
            action='store_true',
            help='Import default portfolio'
        )
        parser.add_argument(
            '--user', '-u',
            type=str,
            default='demo',
            help='Username (default: demo)'
        )
        parser.add_argument(
            '--clear',
            action='store_true',
            help='Clear existing data first'
        )
        parser.add_argument(
            '--quantity', '-q',
            type=int,
            default=100,
            help='Quantity for transaction (default: 100)'
        )

    def handle(self, *args, **options):
        # Check if package is installed
        try:
            from nepse_data import NepseData
        except ImportError:
            self.stdout.write(self.style.ERROR(
                'nepal-stock-price package not installed!\n\n'
                'Install it with:\n'
                '  pip install nepal-stock-price\n'
            ))
            return
        
        # Get user
        try:
            user = User.objects.get(username=options['user'])
        except User.DoesNotExist:
            raise CommandError(f'User "{options["user"]}" not found')
        
        self.stdout.write('')
        self.stdout.write(self.style.WARNING('=' * 60))
        self.stdout.write(self.style.WARNING('  NEPSE Data Import (via nepal-stock-price)'))
        self.stdout.write(self.style.WARNING('=' * 60))
        self.stdout.write('')
        
        # Clear if requested
        if options['clear']:
            self.clear_data(user)
        
        # Create broker
        broker, _ = Broker.objects.get_or_create(
            user=user,
            name='TMS Broker',
            defaults={'is_default': True}
        )
        
        # Determine symbols to import
        if options['symbol']:
            symbols = [(options['symbol'].upper(), 'BOUGHT', options['quantity'])]
        elif options['all']:
            symbols = DEFAULT_SYMBOLS
        else:
            self.stdout.write('Please specify --symbol NABIL or --all')
            return
        
        # Import each symbol
        for symbol, stock_type, qty in symbols:
            self.import_symbol(user, broker, symbol, stock_type, qty)
            time.sleep(0.5)  # Be nice
        
        self.print_summary(user)

    def clear_data(self, user):
        """Clear existing data."""
        from stocks.models import PriceAlert
        
        self.stdout.write('Clearing existing data...')
        DailyPrice.objects.filter(stock__user=user).delete()
        Transaction.objects.filter(stock__user=user).delete()
        PriceAlert.objects.filter(user=user).delete()
        Stock.objects.filter(user=user).delete()
        self.stdout.write('  ✓ Cleared')
        self.stdout.write('')

    def import_symbol(self, user, broker, symbol, stock_type, qty):
        """Import a single symbol."""
        from nepse_data import NepseData
        
        self.stdout.write(f'📈 {symbol}...')
        
        try:
            # Fetch data using the package
            nepse = NepseData(symbol.lower())
            df = nepse.price_history()
            
            if df is None or df.empty:
                self.stdout.write(self.style.WARNING(f'   ⚠ No data returned'))
                return
            
            self.stdout.write(f'   Fetched {len(df)} records')
            
            # Create stock
            stock, created = Stock.objects.get_or_create(
                user=user,
                symbol=symbol,
                defaults={
                    'name': get_stock_name(symbol),
                    'stock_type': stock_type,
                    'is_favorite': qty > 100,
                }
            )
            
            # Import prices
            imported = 0
            for _, row in df.iterrows():
                try:
                    # Column names may vary
                    date_val = None
                    close_val = None
                    
                    # Try to get date
                    for col in ['Date', 'date', 'Business Date', 'business_date']:
                        if col in row:
                            try:
                                date_val = row[col]
                                if hasattr(date_val, 'date'):
                                    date_val = date_val.date()
                                elif isinstance(date_val, str):
                                    from datetime import datetime
                                    for fmt in ['%Y-%m-%d', '%d/%m/%Y', '%m/%d/%Y']:
                                        try:
                                            date_val = datetime.strptime(date_val, fmt).date()
                                            break
                                        except:
                                            continue
                                break
                            except:
                                continue
                    
                    if not date_val:
                        continue
                    
                    # Get OHLCV
                    def get_val(names):
                        for n in names:
                            if n in row and row[n]:
                                try:
                                    return Decimal(str(row[n]))
                                except:
                                    pass
                        return None
                    
                    close_val = get_val(['Close', 'close', 'LTP', 'ltp', 'Close Price'])
                    if not close_val:
                        continue
                    
                    open_val = get_val(['Open', 'open', 'Open Price']) or close_val
                    high_val = get_val(['High', 'high', 'Max', 'max', 'High Price']) or close_val
                    low_val = get_val(['Low', 'low', 'Min', 'min', 'Low Price']) or close_val
                    volume = get_val(['Volume', 'volume', 'Traded Qty', 'qty']) or 0
                    
                    DailyPrice.objects.update_or_create(
                        stock=stock,
                        date=date_val,
                        defaults={
                            'open': open_val,
                            'high': high_val,
                            'low': low_val,
                            'close': close_val,
                            'volume': int(volume),
                        }
                    )
                    imported += 1
                    
                except Exception as e:
                    continue
            
            self.stdout.write(f'   ✓ Imported {imported} price records')
            
            # Create transaction
            if stock_type != 'WATCHLIST' and qty > 0:
                prices = DailyPrice.objects.filter(stock=stock).order_by('date')
                if prices.exists():
                    # Buy about 1/3 into history
                    buy_index = prices.count() // 3
                    buy_price = prices[buy_index] if buy_index < prices.count() else prices.first()
                    
                    if not Transaction.objects.filter(stock=stock).exists():
                        Transaction.objects.create(
                            stock=stock,
                            date=buy_price.date,
                            quantity=qty,
                            buy_price=buy_price.close,
                            broker_fee=Decimal(str(float(buy_price.close) * qty * 0.004)),
                            broker=broker,
                        )
                        self.stdout.write(f'   ✓ Transaction: {qty} @ Rs.{buy_price.close}')
            
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'   Error: {e}'))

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
        self.stdout.write(self.style.SUCCESS('  Import Complete!'))
        self.stdout.write(self.style.SUCCESS('=' * 60))
        self.stdout.write('')
        self.stdout.write(f'  📊 Stocks:        {stocks.count()}')
        self.stdout.write(f'  📈 Price Records: {prices.count():,}')
        self.stdout.write(f'  💰 Transactions:  {txns.count()}')
        self.stdout.write('')
        if total_value:
            self.stdout.write(f'  Portfolio Value:  Rs.{total_value:,.2f}')
            self.stdout.write(f'  Total Cost:       Rs.{total_cost:,.2f}')
            self.stdout.write(f'  P/L:              Rs.{total_value - total_cost:,.2f}')
        self.stdout.write('')
