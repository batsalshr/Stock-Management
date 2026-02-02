"""
Seed demo data — creates users with their own isolated data.
Usage: python manage.py seed_demo_data
"""
import random
from datetime import date, timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from stocks.models import Broker, Stock, Transaction, DailyPrice


class Command(BaseCommand):
    help = 'Seed database with demo users and sample data (each user gets their own).'

    def seed_user_data(self, user):
        """Create stocks, transactions, and prices for a given user."""
        broker, _ = Broker.objects.get_or_create(
            user=user, name='ShareSansar Securities',
            defaults={'contact_info': 'Kathmandu', 'is_default': True}
        )

        stocks_data = [
            {'name': 'Nabil Bank Limited', 'symbol': 'NABIL', 'stock_type': 'BOUGHT'},
            {'name': 'Nepal Bank Limited', 'symbol': 'NBL', 'stock_type': 'IPO'},
            {'name': 'Unilever Nepal Limited', 'symbol': 'UNL', 'stock_type': 'BOUGHT'},
            {'name': 'Himalayan Bank Limited', 'symbol': 'HBL', 'stock_type': 'WATCHLIST'},
        ]

        for sd in stocks_data:
            stock, created = Stock.objects.get_or_create(
                user=user, symbol=sd['symbol'],
                defaults={'name': sd['name'], 'stock_type': sd['stock_type']}
            )
            if not created:
                self.stdout.write(f'    {sd["symbol"]} already exists for {user.username}, skipping.')
                continue

            if stock.stock_type != 'WATCHLIST':
                base_price = random.uniform(300, 1200)
                Transaction.objects.create(
                    stock=stock,
                    date=date.today() - timedelta(days=random.randint(60, 180)),
                    quantity=random.choice([100, 200, 300, 500]),
                    buy_price=Decimal(str(round(base_price, 2))),
                    broker_fee=Decimal(str(round(base_price * 0.004, 2))),
                    broker=broker,
                )
                if stock.stock_type == 'BOUGHT':
                    Transaction.objects.create(
                        stock=stock,
                        date=date.today() - timedelta(days=random.randint(10, 50)),
                        quantity=random.choice([50, 100, 150]),
                        buy_price=Decimal(str(round(base_price * random.uniform(0.9, 1.1), 2))),
                        broker_fee=Decimal(str(round(base_price * 0.003, 2))),
                        broker=broker,
                    )

                price = float(stock.transactions.first().buy_price) if stock.transactions.exists() else 500
                for i in range(60, 0, -1):
                    d = date.today() - timedelta(days=i)
                    change = random.uniform(-0.03, 0.035)
                    price = max(price * (1 + change), 10)
                    o = round(price * random.uniform(0.98, 1.02), 2)
                    h = round(max(o, price) * random.uniform(1.0, 1.03), 2)
                    l = round(min(o, price) * random.uniform(0.97, 1.0), 2)
                    c = round(price, 2)
                    DailyPrice.objects.get_or_create(
                        stock=stock, date=d,
                        defaults={
                            'open': Decimal(str(o)), 'high': Decimal(str(h)),
                            'low': Decimal(str(l)), 'close': Decimal(str(c)),
                            'volume': random.randint(1000, 50000),
                        }
                    )

    def handle(self, *args, **options):
        self.stdout.write('Seeding demo data...')

        # Create admin user
        if not User.objects.filter(username='admin').exists():
            User.objects.create_superuser('admin', 'admin@example.com', 'admin')
            self.stdout.write(self.style.SUCCESS('  ✅ Admin user created: admin / admin'))
        else:
            self.stdout.write('  admin user already exists.')

        # Create demo user
        if not User.objects.filter(username='demo').exists():
            User.objects.create_user('demo', 'demo@example.com', 'demo1234')
            self.stdout.write(self.style.SUCCESS('  ✅ Demo user created: demo / demo1234'))
        else:
            self.stdout.write('  demo user already exists.')

        # Seed data for both users (each gets their own isolated data)
        for username in ['admin', 'demo']:
            user = User.objects.get(username=username)
            self.stdout.write(f'  Seeding data for {username}...')
            self.seed_user_data(user)

        self.stdout.write(self.style.SUCCESS('✅ Demo data seeded successfully!'))
        self.stdout.write('  Users:')
        self.stdout.write('    admin / admin (superuser)')
        self.stdout.write('    demo  / demo1234')
