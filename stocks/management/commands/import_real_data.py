"""
Import real NEPSE data - clears fake demo data and imports actual historical prices.

Usage:
    python manage.py import_real_data                    # Import for demo user
    python manage.py import_real_data --user admin       # Import for specific user
    python manage.py import_real_data --clear-only       # Just clear, don't import
"""
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User
from stocks.models import Stock, DailyPrice, Transaction, BrokerPayment, StockNote, Broker, PriceAlert
from stocks.nepse_data import (
    fetch_historical_data,
    fetch_today_all_prices,
    get_stock_name,
    NEPSE_STOCKS
)
from decimal import Decimal
from datetime import date, timedelta
import time


# Stocks to import with realistic portfolio data
DEFAULT_PORTFOLIO = [
    # Symbol, Type, Quantity, Buy Price (approximate historical), Buy Date offset (days ago)
    ('NABIL', 'BOUGHT', 100, None, 180),
    ('NICA', 'BOUGHT', 150, None, 150),
    ('GBIME', 'BOUGHT', 200, None, 120),
    ('SBL', 'IPO', 100, None, 200),
    ('NHPC', 'BOUGHT', 300, None, 90),
    ('CHCL', 'BOUGHT', 150, None, 100),
    ('NLIC', 'IPO', 50, None, 160),
    ('PRVU', 'BOUGHT', 200, None, 80),
    ('UNL', 'BOUGHT', 10, None, 140),
    ('NTC', 'BOUGHT', 100, None, 110),
    # Watchlist
    ('HBL', 'WATCHLIST', 0, None, 0),
    ('EBL', 'WATCHLIST', 0, None, 0),
    ('SANIMA', 'WATCHLIST', 0, None, 0),
]


class Command(BaseCommand):
    help = 'Clear demo data and import real NEPSE historical data'

    def add_arguments(self, parser):
        parser.add_argument(
            '--user', '-u',
            type=str,
            default='demo',
            help='Username to import data for (default: demo)'
        )
        parser.add_argument(
            '--clear-only',
            action='store_true',
            help='Only clear existing data, do not import new data'
        )
        parser.add_argument(
            '--keep-users',
            action='store_true',
            default=True,
            help='Keep user accounts (default: True)'
        )
        parser.add_argument(
            '--symbols',
            type=str,
            help='Comma-separated list of symbols to import (e.g., NABIL,NICA,GBIME)'
        )

    def handle(self, *args, **options):
        username = options['user']
        
        # Get user
        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            raise CommandError(f'User "{username}" does not exist. Create user first.')
        
        self.stdout.write('')
        self.stdout.write(self.style.WARNING('=' * 60))
        self.stdout.write(self.style.WARNING('  NEPSE Real Data Importer'))
        self.stdout.write(self.style.WARNING('=' * 60))
        self.stdout.write('')
        
        # Step 1: Clear existing data
        self.clear_user_data(user)
        
        if options['clear_only']:
            self.stdout.write(self.style.SUCCESS('Data cleared. Use without --clear-only to import new data.'))
            return
        
        # Step 2: Create broker
        broker = self.create_broker(user)
        
        # Step 3: Determine which symbols to import
        if options['symbols']:
            symbols = [s.strip().upper() for s in options['symbols'].split(',')]
            portfolio = [(sym, 'BOUGHT', 100, None, 90) for sym in symbols]
        else:
            portfolio = DEFAULT_PORTFOLIO
        
        # Step 4: Import each stock
        self.stdout.write('')
        self.stdout.write('Importing stocks with real historical data...')
        self.stdout.write('')
        
        for symbol, stock_type, qty, buy_price, days_ago in portfolio:
            self.import_stock(user, broker, symbol, stock_type, qty, buy_price, days_ago)
            time.sleep(1)  # Be nice to servers
        
        # Step 5: Summary
        self.print_summary(user)

    def clear_user_data(self, user):
        """Clear all stock-related data for user."""
        self.stdout.write(f'Clearing existing data for {user.username}...')
        
        # Delete in correct order (dependencies first)
        deleted_prices = DailyPrice.objects.filter(stock__user=user).delete()[0]
        deleted_notes = StockNote.objects.filter(stock__user=user).delete()[0]
        deleted_txns = Transaction.objects.filter(stock__user=user).delete()[0]
        deleted_alerts = PriceAlert.objects.filter(user=user).delete()[0]
        deleted_payments = BrokerPayment.objects.filter(user=user).delete()[0]
        deleted_stocks = Stock.objects.filter(user=user).delete()[0]
        deleted_brokers = Broker.objects.filter(user=user).delete()[0]
        
        self.stdout.write(f'  Deleted: {deleted_stocks} stocks, {deleted_prices} prices, {deleted_txns} transactions')
        self.stdout.write(self.style.SUCCESS('  ✓ Data cleared'))

    def create_broker(self, user):
        """Create default broker."""
        broker, created = Broker.objects.get_or_create(
            user=user,
            name='TMS Broker',
            defaults={
                'contact_info': 'Kathmandu',
                'is_default': True,
            }
        )
        return broker

    def import_stock(self, user, broker, symbol, stock_type, qty, buy_price, days_ago):
        """Import a single stock with its historical data."""
        self.stdout.write(f'📈 {symbol}...')
        
        # Get stock name
        name = NEPSE_STOCKS.get(symbol, {}).get('name') if isinstance(NEPSE_STOCKS.get(symbol), dict) else None
        if not name:
            from stocks.nepse_data import get_stock_name as fetch_name
            name = fetch_name(symbol)
        
        # Create stock
        stock = Stock.objects.create(
            user=user,
            symbol=symbol,
            name=name or symbol,
            stock_type=stock_type,
            is_favorite=(stock_type != 'WATCHLIST' and qty > 100),
        )
        
        # Fetch historical data
        from stocks.nepse_data import fetch_historical_data
        historical_data = fetch_historical_data(symbol)
        
        if not historical_data:
            self.stdout.write(self.style.WARNING(f'   ⚠ No historical data found'))
            return
        
        # Import price history
        imported = 0
        for record in historical_data:
            if record['close']:
                DailyPrice.objects.create(
                    stock=stock,
                    date=record['date'],
                    open=record['open'] or record['close'],
                    high=record['high'] or record['close'],
                    low=record['low'] or record['close'],
                    close=record['close'],
                    volume=record['volume'] or 0,
                )
                imported += 1
        
        self.stdout.write(f'   ✓ {imported} price records ({historical_data[0]["date"]} to {historical_data[-1]["date"]})')
        
        # Create transaction for non-watchlist stocks
        if stock_type != 'WATCHLIST' and qty > 0 and historical_data:
            # Find price from days_ago
            target_date = date.today() - timedelta(days=days_ago)
            
            # Find closest price record
            closest_record = None
            for record in historical_data:
                if record['date'] <= target_date:
                    closest_record = record
                else:
                    break
            
            if closest_record:
                actual_buy_price = buy_price or closest_record['close']
                Transaction.objects.create(
                    stock=stock,
                    date=closest_record['date'],
                    quantity=qty,
                    buy_price=actual_buy_price,
                    broker_fee=Decimal(str(float(actual_buy_price) * qty * 0.004)),
                    broker=broker,
                    notes=f'Imported from NEPSE data'
                )
                self.stdout.write(f'   ✓ Transaction: {qty} units @ Rs.{actual_buy_price} on {closest_record["date"]}')

    def print_summary(self, user):
        """Print import summary."""
        stocks = Stock.objects.filter(user=user)
        prices = DailyPrice.objects.filter(stock__user=user)
        transactions = Transaction.objects.filter(stock__user=user)
        
        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS('=' * 60))
        self.stdout.write(self.style.SUCCESS('  Import Complete!'))
        self.stdout.write(self.style.SUCCESS('=' * 60))
        self.stdout.write('')
        self.stdout.write(f'  📊 Stocks:       {stocks.count()}')
        self.stdout.write(f'  📈 Price Records: {prices.count()}')
        self.stdout.write(f'  💰 Transactions:  {transactions.count()}')
        self.stdout.write('')
        
        # Portfolio summary
        portfolio_stocks = stocks.exclude(stock_type='WATCHLIST')
        if portfolio_stocks.exists():
            total_value = sum(s.market_value for s in portfolio_stocks)
            total_cost = sum(s.total_cost for s in portfolio_stocks)
            total_pl = total_value - total_cost
            
            self.stdout.write(f'  Portfolio Value:  Rs.{total_value:,.2f}')
            self.stdout.write(f'  Total Cost:       Rs.{total_cost:,.2f}')
            self.stdout.write(f'  P/L:              Rs.{total_pl:,.2f}')
        
        self.stdout.write('')
        self.stdout.write('  Run the server with: python manage.py runserver')
        self.stdout.write('')
