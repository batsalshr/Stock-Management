"""
Seed demo data — creates users with comprehensive, realistic NEPSE portfolio data.
Usage: python manage.py seed_demo_data
"""
import random
from datetime import date, timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from stocks.models import Broker, Stock, Transaction, DailyPrice, BrokerPayment, StockNote, UserProfile, PriceAlert


# Realistic NEPSE stocks data with actual typical price ranges (as of 2024)
NEPSE_STOCKS = {
    # Banking Sector - prices typically 200-1500
    'NABIL': {'name': 'Nabil Bank Limited', 'sector': 'Banking', 'base_price': 1150, 'volatility': 0.015},
    'NICA': {'name': 'NIC Asia Bank Limited', 'sector': 'Banking', 'base_price': 820, 'volatility': 0.018},
    'GBIME': {'name': 'Global IME Bank Limited', 'sector': 'Banking', 'base_price': 270, 'volatility': 0.02},
    'SBL': {'name': 'Siddhartha Bank Limited', 'sector': 'Banking', 'base_price': 315, 'volatility': 0.018},
    'PRVU': {'name': 'Prabhu Bank Limited', 'sector': 'Banking', 'base_price': 245, 'volatility': 0.02},
    'SANIMA': {'name': 'Sanima Bank Limited', 'sector': 'Banking', 'base_price': 340, 'volatility': 0.018},
    'NBL': {'name': 'Nepal Bank Limited', 'sector': 'Banking', 'base_price': 310, 'volatility': 0.015},
    'HBL': {'name': 'Himalayan Bank Limited', 'sector': 'Banking', 'base_price': 420, 'volatility': 0.015},
    'EBL': {'name': 'Everest Bank Limited', 'sector': 'Banking', 'base_price': 680, 'volatility': 0.012},
    'MBL': {'name': 'Machhapuchchhre Bank Limited', 'sector': 'Banking', 'base_price': 210, 'volatility': 0.02},
    
    # Finance Companies - typically 150-600
    'GUFL': {'name': 'Gurkhas Finance Limited', 'sector': 'Finance', 'base_price': 520, 'volatility': 0.022},
    'ICFC': {'name': 'ICFC Finance Limited', 'sector': 'Finance', 'base_price': 410, 'volatility': 0.025},
    'CFCL': {'name': 'Central Finance Company Limited', 'sector': 'Finance', 'base_price': 320, 'volatility': 0.025},
    
    # Insurance - typically 400-1500
    'NLIC': {'name': 'Nepal Life Insurance Company Limited', 'sector': 'Insurance', 'base_price': 750, 'volatility': 0.018},
    'PLIC': {'name': 'Prime Life Insurance Company Limited', 'sector': 'Insurance', 'base_price': 580, 'volatility': 0.02},
    'SICL': {'name': 'Shikhar Insurance Company Limited', 'sector': 'Insurance', 'base_price': 520, 'volatility': 0.022},
    
    # Hydropower - typically 150-800
    'NHPC': {'name': 'National Hydropower Company Limited', 'sector': 'Hydropower', 'base_price': 380, 'volatility': 0.025},
    'CHCL': {'name': 'Chilime Hydropower Company Limited', 'sector': 'Hydropower', 'base_price': 450, 'volatility': 0.022},
    'BPCL': {'name': 'Butwal Power Company Limited', 'sector': 'Hydropower', 'base_price': 360, 'volatility': 0.02},
    'AKPL': {'name': 'Arun Kabeli Power Limited', 'sector': 'Hydropower', 'base_price': 185, 'volatility': 0.028},
    'RURU': {'name': 'Ruru Jalbidhyut Pariyojana Limited', 'sector': 'Hydropower', 'base_price': 290, 'volatility': 0.025},
    
    # Manufacturing & Others
    'UNL': {'name': 'Unilever Nepal Limited', 'sector': 'Manufacturing', 'base_price': 17500, 'volatility': 0.01},
    'NTC': {'name': 'Nepal Doorsanchar Company Limited', 'sector': 'Telecom', 'base_price': 780, 'volatility': 0.015},
    'NRIC': {'name': 'Nepal Reinsurance Company Limited', 'sector': 'Insurance', 'base_price': 720, 'volatility': 0.018},
    
    # Microfinance - typically 600-2000
    'CBBL': {'name': 'Chhimek Bikas Bank Limited', 'sector': 'Microfinance', 'base_price': 1150, 'volatility': 0.02},
    'DDBL': {'name': 'Deprosc Bikas Bank Limited', 'sector': 'Microfinance', 'base_price': 480, 'volatility': 0.022},
    'SWBBL': {'name': 'Swabalamban Bikas Bank Limited', 'sector': 'Microfinance', 'base_price': 420, 'volatility': 0.022},
    
    # Hotels - typically 200-800
    'SHL': {'name': 'Soaltee Hotel Limited', 'sector': 'Hotels', 'base_price': 380, 'volatility': 0.018},
    'TRH': {'name': 'Taragaon Regency Hotel Limited', 'sector': 'Hotels', 'base_price': 260, 'volatility': 0.02},
}


class Command(BaseCommand):
    help = 'Seed database with comprehensive demo data including realistic NEPSE stocks.'

    def generate_price_history(self, stock, start_price, days=120, volatility=0.025, trend=0.0005):
        """Generate realistic price history with trends and volatility."""
        price = float(start_price)
        prices = []
        
        # Reduce trend randomness to keep prices realistic
        actual_trend = trend * random.uniform(-0.5, 1.0)
        
        for i in range(days, 0, -1):
            d = date.today() - timedelta(days=i)
            
            # Skip weekends (Friday=4, Saturday=5 in Nepal)
            if d.weekday() in [4, 5]:
                continue
            
            # Random daily change with slight trend - limit extreme moves
            daily_return = random.gauss(actual_trend, volatility)
            # Cap daily change to ±5%
            daily_return = max(-0.05, min(0.05, daily_return))
            
            price = price * (1 + daily_return)
            
            # Keep price within 50%-150% of start price
            price = max(start_price * 0.5, min(start_price * 1.5, price))
            
            # Generate OHLC
            day_volatility = volatility * random.uniform(0.3, 1.0)
            open_price = price * random.uniform(1 - day_volatility, 1 + day_volatility)
            high = max(open_price, price) * random.uniform(1.0, 1 + day_volatility * 0.5)
            low = min(open_price, price) * random.uniform(1 - day_volatility * 0.5, 1.0)
            close = price
            
            # Ensure OHLC validity
            high = max(high, open_price, close)
            low = min(low, open_price, close)
            
            volume = int(random.uniform(5000, 100000) * (1 + abs(daily_return) * 10))
            
            prices.append({
                'date': d,
                'open': round(open_price, 2),
                'high': round(high, 2),
                'low': round(low, 2),
                'close': round(close, 2),
                'volume': volume,
            })
            
            price = close
        
        return prices

    def seed_user_data(self, user, portfolio_type='balanced'):
        """Create comprehensive portfolio data for a user."""
        
        # Create brokers
        brokers = []
        broker_data = [
            ('ShareSansar Securities', 'Kathmandu, Putalisadak', True),
            ('Merolagani Capital', 'Lalitpur, Jawalakhel', False),
            ('Nepal Stock House', 'Kathmandu, New Road', False),
        ]
        for name, contact, is_default in broker_data:
            broker, _ = Broker.objects.get_or_create(
                user=user, name=name,
                defaults={'contact_info': contact, 'is_default': is_default}
            )
            brokers.append(broker)
        
        # Select stocks based on portfolio type
        if portfolio_type == 'aggressive':
            # More hydropower and microfinance (higher volatility)
            selected_symbols = ['NABIL', 'NICA', 'NHPC', 'CHCL', 'AKPL', 'RURU', 'CBBL', 'DDBL', 'GUFL', 'PLIC']
            watchlist_symbols = ['BPCL', 'SWBBL', 'SBL']
        elif portfolio_type == 'conservative':
            # More banks and blue chips
            selected_symbols = ['NABIL', 'HBL', 'EBL', 'UNL', 'NTC', 'NLIC', 'NRIC', 'NBL']
            watchlist_symbols = ['NICA', 'GBIME', 'SICL']
        else:  # balanced
            selected_symbols = ['NABIL', 'NICA', 'GBIME', 'SBL', 'NHPC', 'CHCL', 'UNL', 'NLIC', 'CBBL', 'SHL', 'PRVU', 'GUFL']
            watchlist_symbols = ['HBL', 'AKPL', 'PLIC', 'MBL']
        
        created_stocks = []
        
        # Create portfolio stocks
        for symbol in selected_symbols:
            stock_info = NEPSE_STOCKS.get(symbol)
            if not stock_info:
                continue
            
            stock_type = 'IPO' if random.random() < 0.3 else 'BOUGHT'
            
            stock, created = Stock.objects.get_or_create(
                user=user, symbol=symbol,
                defaults={
                    'name': stock_info['name'],
                    'stock_type': stock_type,
                    'is_favorite': random.random() < 0.3,
                }
            )
            
            if not created:
                continue
            
            created_stocks.append(stock)
            
            # Generate price history
            trend = random.uniform(-0.001, 0.002)  # Slight random trend
            prices = self.generate_price_history(
                stock,
                stock_info['base_price'],
                days=120,
                volatility=stock_info['volatility'],
                trend=trend
            )
            
            for p in prices:
                DailyPrice.objects.get_or_create(
                    stock=stock, date=p['date'],
                    defaults={
                        'open': Decimal(str(p['open'])),
                        'high': Decimal(str(p['high'])),
                        'low': Decimal(str(p['low'])),
                        'close': Decimal(str(p['close'])),
                        'volume': p['volume'],
                    }
                )
            
            # Create transactions
            if prices:
                # First buy - 2-4 months ago
                first_price = prices[random.randint(0, min(30, len(prices)-1))]
                qty1 = random.choice([100, 150, 200, 250, 300, 400, 500, 550])
                Transaction.objects.create(
                    stock=stock,
                    date=first_price['date'],
                    quantity=qty1,
                    buy_price=Decimal(str(first_price['close'])),
                    broker_fee=Decimal(str(round(first_price['close'] * qty1 * 0.004, 2))),
                    broker=random.choice(brokers),
                    notes=f"Initial purchase of {symbol}"
                )
                
                # Additional buys for BOUGHT stocks
                if stock_type == 'BOUGHT' and len(prices) > 60:
                    # Second buy
                    second_idx = random.randint(40, min(70, len(prices)-1))
                    second_price = prices[second_idx]
                    qty2 = random.choice([50, 100, 150, 200])
                    Transaction.objects.create(
                        stock=stock,
                        date=second_price['date'],
                        quantity=qty2,
                        buy_price=Decimal(str(second_price['close'])),
                        broker_fee=Decimal(str(round(second_price['close'] * qty2 * 0.004, 2))),
                        broker=random.choice(brokers),
                        notes="Adding to position"
                    )
                    
                    # Maybe a third buy
                    if random.random() < 0.4 and len(prices) > 90:
                        third_idx = random.randint(80, len(prices)-1)
                        third_price = prices[third_idx]
                        qty3 = random.choice([50, 100])
                        Transaction.objects.create(
                            stock=stock,
                            date=third_price['date'],
                            quantity=qty3,
                            buy_price=Decimal(str(third_price['close'])),
                            broker_fee=Decimal(str(round(third_price['close'] * qty3 * 0.004, 2))),
                            broker=random.choice(brokers),
                        )
            
            # Add some notes
            if random.random() < 0.4:
                StockNote.objects.create(
                    stock=stock,
                    date=date.today() - timedelta(days=random.randint(1, 30)),
                    title=random.choice(['Earnings analysis', 'Technical review', 'News update', 'AGM notes']),
                    content=f"Analysis notes for {symbol}. {random.choice(['Looking bullish.', 'Volume increasing.', 'Watch support levels.', 'Dividend announcement pending.', 'Good quarterly results.'])}",
                    tags=random.choice(['analysis,technical', 'news', 'earnings', 'dividend'])
                )
        
        # Create watchlist stocks
        for symbol in watchlist_symbols:
            stock_info = NEPSE_STOCKS.get(symbol)
            if not stock_info:
                continue
            
            stock, created = Stock.objects.get_or_create(
                user=user, symbol=symbol,
                defaults={
                    'name': stock_info['name'],
                    'stock_type': 'WATCHLIST',
                }
            )
            
            if created:
                # Add price history for watchlist too
                prices = self.generate_price_history(
                    stock,
                    stock_info['base_price'],
                    days=60,
                    volatility=stock_info['volatility']
                )
                for p in prices:
                    DailyPrice.objects.get_or_create(
                        stock=stock, date=p['date'],
                        defaults={
                            'open': Decimal(str(p['open'])),
                            'high': Decimal(str(p['high'])),
                            'low': Decimal(str(p['low'])),
                            'close': Decimal(str(p['close'])),
                            'volume': p['volume'],
                        }
                    )
        
        # Create broker payments
        payment_types = ['BROKERAGE', 'DP_CHARGE', 'TAX']
        for _ in range(random.randint(3, 8)):
            stock = random.choice(created_stocks) if created_stocks and random.random() < 0.7 else None
            BrokerPayment.objects.create(
                user=user,
                date=date.today() - timedelta(days=random.randint(1, 90)),
                fee_type=random.choice(payment_types),
                amount=Decimal(str(round(random.uniform(50, 500), 2))),
                stock=stock,
                broker=random.choice(brokers),
                notes=f"Payment for {stock.symbol if stock else 'general charges'}"
            )
        
        # Create price alerts
        if created_stocks:
            alert_configs = [
                ('PRICE_ABOVE', lambda s: float(s.latest_price or 500) * 1.1),
                ('PRICE_BELOW', lambda s: float(s.latest_price or 500) * 0.9),
                ('RSI_ABOVE', lambda s: 70),
                ('RSI_BELOW', lambda s: 30),
                ('CHANGE_UP', lambda s: 5),
                ('CHANGE_DOWN', lambda s: 5),
            ]
            
            for stock in random.sample(created_stocks, min(4, len(created_stocks))):
                alert_type, threshold_fn = random.choice(alert_configs)
                threshold = threshold_fn(stock)
                
                PriceAlert.objects.get_or_create(
                    user=user,
                    stock=stock,
                    alert_type=alert_type,
                    defaults={
                        'threshold': Decimal(str(round(threshold, 2))),
                        'is_active': True,
                    }
                )
        
        # Create user profile
        UserProfile.objects.get_or_create(
            user=user,
            defaults={
                'currency': 'NPR',
                'date_format': 'Y-m-d',
            }
        )
        
        return len(created_stocks)

    def handle(self, *args, **options):
        self.stdout.write(self.style.WARNING('🌱 Seeding comprehensive demo data...'))
        self.stdout.write('')

        # Create admin user with aggressive portfolio
        if not User.objects.filter(username='admin').exists():
            user = User.objects.create_superuser('admin', 'admin@example.com', 'admin')
            user.first_name = 'Admin'
            user.last_name = 'User'
            user.save()
            self.stdout.write(self.style.SUCCESS('  ✅ Admin user created: admin / admin'))
        else:
            user = User.objects.get(username='admin')
            self.stdout.write('  ℹ️  admin user already exists')
        
        count = self.seed_user_data(user, 'aggressive')
        self.stdout.write(f'     → Created {count} stocks with transactions & price history')

        # Create demo user with balanced portfolio
        if not User.objects.filter(username='demo').exists():
            user = User.objects.create_user('demo', 'demo@example.com', 'demo1234')
            user.first_name = 'Demo'
            user.last_name = 'User'
            user.save()
            self.stdout.write(self.style.SUCCESS('  ✅ Demo user created: demo / demo1234'))
        else:
            user = User.objects.get(username='demo')
            self.stdout.write('  ℹ️  demo user already exists')
        
        count = self.seed_user_data(user, 'balanced')
        self.stdout.write(f'     → Created {count} stocks with transactions & price history')

        # Summary
        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS('=' * 50))
        self.stdout.write(self.style.SUCCESS('✅ Demo data seeded successfully!'))
        self.stdout.write(self.style.SUCCESS('=' * 50))
        self.stdout.write('')
        self.stdout.write('  📊 Demo Accounts:')
        self.stdout.write('     ┌─────────────┬──────────────┬─────────────┐')
        self.stdout.write('     │ Username    │ Password     │ Portfolio   │')
        self.stdout.write('     ├─────────────┼──────────────┼─────────────┤')
        self.stdout.write('     │ admin       │ admin        │ Aggressive  │')
        self.stdout.write('     │ demo        │ demo1234     │ Balanced    │')
        self.stdout.write('     └─────────────┴──────────────┴─────────────┘')
        self.stdout.write('')
        self.stdout.write('  📈 Data includes:')
        self.stdout.write('     • 10-15 stocks per user (realistic NEPSE stocks)')
        self.stdout.write('     • 120 days of price history with OHLCV')
        self.stdout.write('     • Multiple transactions per stock')
        self.stdout.write('     • Broker payments & fees')
        self.stdout.write('     • Stock notes')
        self.stdout.write('     • Price alerts')
        self.stdout.write('     • Watchlist stocks')
        self.stdout.write('')
