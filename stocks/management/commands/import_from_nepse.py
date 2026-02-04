"""
Import NEPSE data using NepseUnofficialApi package.

First install:
    pip install git+https://github.com/basic-bgnr/NepseUnofficialApi

Usage:
    python manage.py import_from_nepse --symbol NABIL --user demo
    python manage.py import_from_nepse --all --user demo --clear
"""
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User
from stocks.models import Stock, DailyPrice, Transaction, Broker
from stocks.nepse_data import NEPSE_STOCKS, get_stock_name
from decimal import Decimal
from datetime import date, timedelta, datetime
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
    help = 'Import NEPSE data using NepseUnofficialApi (interfaces with nepalstock.com)'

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
        parser.add_argument(
            '--days',
            type=int,
            default=365,
            help='Days of history to fetch (default: 365)'
        )

    def handle(self, *args, **options):
        # Check if package is installed
        try:
            from nepse import Nepse
        except ImportError:
            self.stdout.write(self.style.ERROR(
                'NepseUnofficialApi package not installed!\n\n'
                'Install it with:\n'
                '  pip install git+https://github.com/basic-bgnr/NepseUnofficialApi\n'
            ))
            return
        
        # Get user
        try:
            user = User.objects.get(username=options['user'])
        except User.DoesNotExist:
            raise CommandError(f'User "{options["user"]}" not found')
        
        self.stdout.write('')
        self.stdout.write(self.style.WARNING('=' * 60))
        self.stdout.write(self.style.WARNING('  NEPSE Official Data Import'))
        self.stdout.write(self.style.WARNING('  (via NepseUnofficialApi → nepalstock.com)'))
        self.stdout.write(self.style.WARNING('=' * 60))
        self.stdout.write('')
        
        # Initialize Nepse API
        try:
            nepse = Nepse()
            nepse.setTLSVerification(False)  # Required due to NEPSE SSL issues
            self.stdout.write('✓ Connected to NEPSE API')
            self.stdout.write('')
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Failed to connect to NEPSE: {e}'))
            return
        
        # Clear if requested
        if options['clear']:
            self.clear_data(user)
        
        # Create broker
        broker, _ = Broker.objects.get_or_create(
            user=user,
            name='NEPSE TMS',
            defaults={'is_default': True}
        )
        
        # Determine symbols to import
        if options['symbol']:
            symbols = [(options['symbol'].upper(), 'BOUGHT', options['quantity'])]
        elif options['all']:
            symbols = DEFAULT_SYMBOLS
        else:
            self.stdout.write('Please specify --symbol NABIL or --all')
            self.stdout.write('')
            self.stdout.write('Examples:')
            self.stdout.write('  python manage.py import_from_nepse --symbol NABIL --user demo')
            self.stdout.write('  python manage.py import_from_nepse --all --user demo --clear')
            return
        
        # Get company list to map symbols to IDs
        try:
            companies = nepse.getCompanyList()
            company_map = {c['symbol']: c for c in companies}
            self.stdout.write(f'✓ Loaded {len(companies)} companies from NEPSE')
            self.stdout.write('')
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Failed to get company list: {e}'))
            return
        
        # Import each symbol
        for symbol, stock_type, qty in symbols:
            self.import_symbol(nepse, company_map, user, broker, symbol, stock_type, qty, options['days'])
            time.sleep(0.5)  # Be nice to the API
        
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

    def import_symbol(self, nepse, company_map, user, broker, symbol, stock_type, qty, days):
        """Import a single symbol."""
        self.stdout.write(f'📈 {symbol}...')
        
        if symbol not in company_map:
            self.stdout.write(self.style.WARNING(f'   ⚠ Symbol not found in NEPSE'))
            return
        
        company = company_map[symbol]
        company_id = company.get('id')
        company_name = company.get('companyName', company.get('securityName', symbol))
        
        # Create stock
        stock, created = Stock.objects.get_or_create(
            user=user,
            symbol=symbol,
            defaults={
                'name': company_name,
                'stock_type': stock_type,
                'is_favorite': qty > 100,
            }
        )
        
        if created:
            self.stdout.write(f'   Created: {company_name}')
        
        # Fetch price history
        try:
            # Try to get price history
            price_history = nepse.getPriceHistory(company_id)
            
            if not price_history:
                self.stdout.write(self.style.WARNING(f'   ⚠ No price history available'))
                return
            
            self.stdout.write(f'   Fetched {len(price_history)} records')
            
            # Import prices
            imported = 0
            for record in price_history:
                try:
                    # Parse date
                    date_str = record.get('businessDate', record.get('date'))
                    if not date_str:
                        continue
                    
                    if isinstance(date_str, str):
                        try:
                            date_val = datetime.strptime(date_str, '%Y-%m-%d').date()
                        except:
                            try:
                                date_val = datetime.strptime(date_str, '%Y-%m-%dT%H:%M:%S').date()
                            except:
                                continue
                    elif isinstance(date_str, (int, float)):
                        # Timestamp
                        date_val = datetime.fromtimestamp(date_str / 1000 if date_str > 1e10 else date_str).date()
                    else:
                        continue
                    
                    # Get prices
                    close = record.get('closePrice', record.get('close', record.get('lastTradedPrice')))
                    if not close:
                        continue
                    
                    open_price = record.get('openPrice', record.get('open')) or close
                    high = record.get('highPrice', record.get('high', record.get('maxPrice'))) or close
                    low = record.get('lowPrice', record.get('low', record.get('minPrice'))) or close
                    volume = record.get('totalTradedQuantity', record.get('volume', record.get('qty'))) or 0
                    
                    DailyPrice.objects.update_or_create(
                        stock=stock,
                        date=date_val,
                        defaults={
                            'open': Decimal(str(open_price)),
                            'high': Decimal(str(high)),
                            'low': Decimal(str(low)),
                            'close': Decimal(str(close)),
                            'volume': int(volume),
                        }
                    )
                    imported += 1
                    
                except Exception as e:
                    continue
            
            self.stdout.write(f'   ✓ Imported {imported} price records')
            
        except Exception as e:
            self.stdout.write(self.style.WARNING(f'   ⚠ Error fetching prices: {e}'))
            # Try alternate method
            try:
                # Get company details which might have recent prices
                details = nepse.getCompanyDetails(company_id)
                if details:
                    latest_price = details.get('lastTradedPrice', details.get('closePrice'))
                    if latest_price:
                        DailyPrice.objects.update_or_create(
                            stock=stock,
                            date=date.today(),
                            defaults={
                                'open': Decimal(str(latest_price)),
                                'high': Decimal(str(latest_price)),
                                'low': Decimal(str(latest_price)),
                                'close': Decimal(str(latest_price)),
                                'volume': 0,
                            }
                        )
                        self.stdout.write(f'   ✓ Got latest price: Rs.{latest_price}')
            except:
                pass
        
        # Create transaction
        if stock_type != 'WATCHLIST' and qty > 0:
            prices = DailyPrice.objects.filter(stock=stock).order_by('date')
            if prices.exists():
                # Buy about 1/3 into history
                count = prices.count()
                buy_index = count // 3
                buy_price = list(prices)[buy_index] if buy_index < count else prices.first()
                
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
        self.stdout.write('  Run: python manage.py runserver')
        self.stdout.write('')
