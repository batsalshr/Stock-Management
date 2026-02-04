"""
Import NEPSE data from CSV files.

You can download CSV data from:
1. NepseAlpha.com - Export button on stock pages
2. ShareSansar.com - Download historical data
3. Merolagani.com - Export feature

CSV Format expected:
Date,Open,High,Low,Close,Volume

Usage:
    python manage.py import_csv --file nabil.csv --symbol NABIL --user demo
    python manage.py import_csv --dir ./data --user demo  # Import all CSVs in directory
"""
import csv
import os
from datetime import datetime
from decimal import Decimal, InvalidOperation
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User
from stocks.models import Stock, DailyPrice, Transaction, Broker
from stocks.nepse_data import NEPSE_STOCKS, get_stock_name
import re


def parse_decimal(value):
    """Parse decimal from various formats."""
    if not value:
        return None
    try:
        cleaned = re.sub(r'[,\s]', '', str(value).strip())
        if not cleaned or cleaned == '-':
            return None
        return Decimal(cleaned)
    except (InvalidOperation, ValueError):
        return None


def parse_date(value):
    """Parse date from various formats."""
    if not value:
        return None
    
    value = str(value).strip()
    
    formats = [
        '%Y-%m-%d',
        '%d/%m/%Y',
        '%m/%d/%Y',
        '%Y/%m/%d',
        '%d-%m-%Y',
        '%m-%d-%Y',
        '%d %b %Y',
        '%d %b, %Y',
        '%b %d, %Y',
        '%Y-%m-%d %H:%M:%S',
    ]
    
    for fmt in formats:
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    
    return None


class Command(BaseCommand):
    help = 'Import NEPSE stock data from CSV files'

    def add_arguments(self, parser):
        parser.add_argument(
            '--file', '-f',
            type=str,
            help='Path to CSV file'
        )
        parser.add_argument(
            '--dir', '-d',
            type=str,
            help='Directory containing CSV files (filename = symbol.csv)'
        )
        parser.add_argument(
            '--symbol', '-s',
            type=str,
            help='Stock symbol (required with --file)'
        )
        parser.add_argument(
            '--user', '-u',
            type=str,
            default='demo',
            help='Username (default: demo)'
        )
        parser.add_argument(
            '--stock-type',
            type=str,
            default='BOUGHT',
            choices=['BOUGHT', 'IPO', 'WATCHLIST'],
            help='Stock type (default: BOUGHT)'
        )
        parser.add_argument(
            '--quantity',
            type=int,
            default=100,
            help='Quantity to create transaction for (default: 100)'
        )

    def handle(self, *args, **options):
        # Get user
        try:
            user = User.objects.get(username=options['user'])
        except User.DoesNotExist:
            raise CommandError(f'User "{options["user"]}" not found')
        
        # Get or create broker
        broker, _ = Broker.objects.get_or_create(
            user=user,
            name='TMS Broker',
            defaults={'is_default': True}
        )
        
        if options['file']:
            if not options['symbol']:
                raise CommandError('--symbol is required when using --file')
            
            self.import_csv(
                options['file'],
                options['symbol'].upper(),
                user,
                broker,
                options['stock_type'],
                options['quantity']
            )
        
        elif options['dir']:
            self.import_directory(
                options['dir'],
                user,
                broker,
                options['stock_type'],
                options['quantity']
            )
        
        else:
            self.stdout.write(self.style.ERROR('Please specify --file or --dir'))
            self.stdout.write('')
            self.stdout.write('Example usage:')
            self.stdout.write('  python manage.py import_csv --file nabil.csv --symbol NABIL')
            self.stdout.write('  python manage.py import_csv --dir ./stock_data/')

    def import_directory(self, dir_path, user, broker, stock_type, quantity):
        """Import all CSV files from directory."""
        if not os.path.isdir(dir_path):
            raise CommandError(f'Directory not found: {dir_path}')
        
        csv_files = [f for f in os.listdir(dir_path) if f.lower().endswith('.csv')]
        
        if not csv_files:
            raise CommandError(f'No CSV files found in {dir_path}')
        
        self.stdout.write(f'Found {len(csv_files)} CSV files')
        self.stdout.write('')
        
        for filename in csv_files:
            symbol = os.path.splitext(filename)[0].upper()
            filepath = os.path.join(dir_path, filename)
            
            self.import_csv(filepath, symbol, user, broker, stock_type, quantity)
            self.stdout.write('')

    def import_csv(self, filepath, symbol, user, broker, stock_type, quantity):
        """Import a single CSV file."""
        if not os.path.isfile(filepath):
            self.stdout.write(self.style.ERROR(f'File not found: {filepath}'))
            return
        
        self.stdout.write(f'📈 Importing {symbol} from {filepath}...')
        
        # Create or get stock
        stock, created = Stock.objects.get_or_create(
            user=user,
            symbol=symbol,
            defaults={
                'name': get_stock_name(symbol),
                'stock_type': stock_type,
            }
        )
        
        if created:
            self.stdout.write(f'   Created stock: {symbol}')
        
        # Read CSV
        records = []
        
        with open(filepath, 'r', encoding='utf-8-sig') as f:
            # Try to detect delimiter
            sample = f.read(1024)
            f.seek(0)
            
            if '\t' in sample:
                delimiter = '\t'
            elif ';' in sample:
                delimiter = ';'
            else:
                delimiter = ','
            
            reader = csv.DictReader(f, delimiter=delimiter)
            
            # Normalize column names
            if reader.fieldnames:
                fieldnames = {fn.lower().strip(): fn for fn in reader.fieldnames}
            else:
                self.stdout.write(self.style.ERROR('   No headers found in CSV'))
                return
            
            # Map columns
            date_col = None
            for key in ['date', 'tradedate', 'trade_date', 'business_date']:
                if key in fieldnames:
                    date_col = fieldnames[key]
                    break
            
            open_col = fieldnames.get('open', fieldnames.get('open_price'))
            high_col = fieldnames.get('high', fieldnames.get('high_price', fieldnames.get('max')))
            low_col = fieldnames.get('low', fieldnames.get('low_price', fieldnames.get('min')))
            close_col = fieldnames.get('close', fieldnames.get('close_price', fieldnames.get('ltp')))
            volume_col = fieldnames.get('volume', fieldnames.get('qty', fieldnames.get('traded_qty')))
            
            if not date_col or not close_col:
                self.stdout.write(self.style.ERROR(f'   Required columns not found. Found: {list(fieldnames.keys())}'))
                return
            
            for row in reader:
                date_val = parse_date(row.get(date_col))
                close_val = parse_decimal(row.get(close_col))
                
                if not date_val or not close_val:
                    continue
                
                records.append({
                    'date': date_val,
                    'open': parse_decimal(row.get(open_col)) or close_val,
                    'high': parse_decimal(row.get(high_col)) or close_val,
                    'low': parse_decimal(row.get(low_col)) or close_val,
                    'close': close_val,
                    'volume': int(parse_decimal(row.get(volume_col)) or 0),
                })
        
        if not records:
            self.stdout.write(self.style.WARNING('   No valid records found'))
            return
        
        # Sort by date
        records.sort(key=lambda x: x['date'])
        
        # Import to database
        created_count = 0
        updated_count = 0
        
        for record in records:
            obj, created = DailyPrice.objects.update_or_create(
                stock=stock,
                date=record['date'],
                defaults={
                    'open': record['open'],
                    'high': record['high'],
                    'low': record['low'],
                    'close': record['close'],
                    'volume': record['volume'],
                }
            )
            if created:
                created_count += 1
            else:
                updated_count += 1
        
        self.stdout.write(f'   ✓ {created_count} new, {updated_count} updated prices')
        self.stdout.write(f'   Date range: {records[0]["date"]} to {records[-1]["date"]}')
        
        # Create transaction if stock type is not watchlist
        if stock_type != 'WATCHLIST' and quantity > 0:
            # Find a price from ~90 days ago
            from datetime import timedelta, date as dt_date
            target_date = dt_date.today() - timedelta(days=90)
            
            buy_record = None
            for record in records:
                if record['date'] <= target_date:
                    buy_record = record
            
            if not buy_record:
                buy_record = records[0]  # Use oldest
            
            # Check if transaction exists
            if not Transaction.objects.filter(stock=stock).exists():
                Transaction.objects.create(
                    stock=stock,
                    date=buy_record['date'],
                    quantity=quantity,
                    buy_price=buy_record['close'],
                    broker_fee=Decimal(str(float(buy_record['close']) * quantity * 0.004)),
                    broker=broker,
                    notes='Imported from CSV'
                )
                self.stdout.write(f'   ✓ Transaction: {quantity} @ Rs.{buy_record["close"]} on {buy_record["date"]}')
