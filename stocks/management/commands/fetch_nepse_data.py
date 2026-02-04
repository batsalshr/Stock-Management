"""
Fetch historical NEPSE data and import into database.

Usage:
    python manage.py fetch_nepse_data                    # Fetch all user's stocks
    python manage.py fetch_nepse_data --symbol NABIL     # Fetch single stock
    python manage.py fetch_nepse_data --add NABIL        # Add new stock + fetch data
    python manage.py fetch_nepse_data --today            # Fetch today's prices only
    python manage.py fetch_nepse_data --list             # List available symbols
"""
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User
from stocks.models import Stock, DailyPrice
from stocks.nepse_data import (
    fetch_historical_data,
    fetch_today_all_prices,
    get_stock_name,
    get_all_nepse_symbols,
    NEPSE_STOCKS
)
from decimal import Decimal
from datetime import date
import time


class Command(BaseCommand):
    help = 'Fetch historical NEPSE stock data from ShareSansar and Merolagani'

    def add_arguments(self, parser):
        parser.add_argument(
            '--symbol', '-s',
            type=str,
            help='Stock symbol to fetch (e.g., NABIL)'
        )
        parser.add_argument(
            '--add', '-a',
            type=str,
            help='Add a new stock and fetch its data (e.g., --add NABIL)'
        )
        parser.add_argument(
            '--user', '-u',
            type=str,
            default='demo',
            help='Username to add stocks for (default: demo)'
        )
        parser.add_argument(
            '--today', '-t',
            action='store_true',
            help='Fetch today\'s prices only (faster)'
        )
        parser.add_argument(
            '--list', '-l',
            action='store_true',
            help='List all available NEPSE symbols'
        )
        parser.add_argument(
            '--all-stocks',
            action='store_true',
            help='Fetch historical data for ALL stocks in database'
        )

    def handle(self, *args, **options):
        if options['list']:
            self.list_symbols()
            return
        
        # Get user
        username = options['user']
        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            raise CommandError(f'User "{username}" does not exist')
        
        self.stdout.write(f'Operating as user: {username}')
        self.stdout.write('')
        
        # Handle --add option: create stock then fetch
        if options['add']:
            symbol = options['add'].upper()
            self.add_stock(user, symbol)
            self.fetch_stock_history(user, symbol)
            return
        
        # Handle --today option
        if options['today']:
            self.fetch_today_prices(user)
            return
        
        # Handle --symbol option
        if options['symbol']:
            symbol = options['symbol'].upper()
            self.fetch_stock_history(user, symbol)
            return
        
        # Handle --all-stocks option
        if options['all_stocks']:
            stocks = Stock.objects.filter(user=user).exclude(stock_type='WATCHLIST')
            self.stdout.write(f'Fetching historical data for {stocks.count()} stocks...')
            self.stdout.write('')
            
            for stock in stocks:
                self.fetch_stock_history(user, stock.symbol)
                self.stdout.write('')
                time.sleep(1)  # Be nice to servers
            
            self.stdout.write(self.style.SUCCESS('Done!'))
            return
        
        # Default: fetch today's prices for all user's stocks
        self.fetch_today_prices(user)

    def list_symbols(self):
        """List all available NEPSE symbols."""
        self.stdout.write('Available NEPSE Symbols:')
        self.stdout.write('=' * 60)
        
        # Group by first letter
        symbols = sorted(NEPSE_STOCKS.keys())
        current_letter = ''
        
        for symbol in symbols:
            if symbol[0] != current_letter:
                current_letter = symbol[0]
                self.stdout.write('')
                self.stdout.write(f'--- {current_letter} ---')
            
            name = NEPSE_STOCKS[symbol]
            self.stdout.write(f'  {symbol:10} {name}')
        
        self.stdout.write('')
        self.stdout.write(f'Total: {len(symbols)} stocks')

    def add_stock(self, user, symbol):
        """Add a new stock to user's portfolio."""
        stock, created = Stock.objects.get_or_create(
            user=user,
            symbol=symbol,
            defaults={
                'name': get_stock_name(symbol),
                'stock_type': 'WATCHLIST',
            }
        )
        
        if created:
            self.stdout.write(self.style.SUCCESS(f'Created stock: {symbol}'))
        else:
            self.stdout.write(f'Stock already exists: {symbol}')

    def fetch_stock_history(self, user, symbol):
        """Fetch historical data for a single stock."""
        # Check if stock exists for user
        try:
            stock = Stock.objects.get(user=user, symbol=symbol)
        except Stock.DoesNotExist:
            self.stdout.write(self.style.WARNING(
                f'Stock {symbol} not in your portfolio. Use --add {symbol} first.'
            ))
            return
        
        self.stdout.write(f'Fetching historical data for {symbol}...')
        
        # Fetch data
        data = fetch_historical_data(symbol)
        
        if not data:
            self.stdout.write(self.style.WARNING(f'  No data found for {symbol}'))
            return
        
        self.stdout.write(f'  Found {len(data)} price records')
        self.stdout.write(f'  Date range: {data[0]["date"]} to {data[-1]["date"]}')
        
        # Import to database
        created_count = 0
        updated_count = 0
        
        for record in data:
            try:
                obj, created = DailyPrice.objects.update_or_create(
                    stock=stock,
                    date=record['date'],
                    defaults={
                        'open': record['open'],
                        'high': record['high'],
                        'low': record['low'],
                        'close': record['close'],
                        'volume': record['volume'] or 0,
                    }
                )
                if created:
                    created_count += 1
                else:
                    updated_count += 1
            except Exception as e:
                self.stdout.write(self.style.WARNING(f'  Error saving {record["date"]}: {e}'))
        
        self.stdout.write(self.style.SUCCESS(
            f'  Imported: {created_count} new, {updated_count} updated'
        ))

    def fetch_today_prices(self, user):
        """Fetch today's prices for all user's stocks."""
        self.stdout.write('Fetching today\'s market prices...')
        
        # Get all prices from market
        all_prices = fetch_today_all_prices()
        
        if not all_prices:
            self.stdout.write(self.style.WARNING('Could not fetch market prices'))
            return
        
        # Get user's stocks
        stocks = Stock.objects.filter(user=user).exclude(stock_type='WATCHLIST')
        
        updated_count = 0
        not_found = []
        
        for stock in stocks:
            symbol = stock.symbol.upper()
            
            if symbol in all_prices:
                price_data = all_prices[symbol]
                
                if price_data['close']:
                    obj, created = DailyPrice.objects.update_or_create(
                        stock=stock,
                        date=date.today(),
                        defaults={
                            'open': price_data['open'] or price_data['close'],
                            'high': price_data['high'] or price_data['close'],
                            'low': price_data['low'] or price_data['close'],
                            'close': price_data['close'],
                            'volume': price_data['volume'] or 0,
                        }
                    )
                    updated_count += 1
                    self.stdout.write(f'  {symbol}: Rs.{price_data["close"]}')
            else:
                not_found.append(symbol)
        
        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS(f'Updated {updated_count} stocks'))
        
        if not_found:
            self.stdout.write(self.style.WARNING(f'Not found in market: {", ".join(not_found)}'))
