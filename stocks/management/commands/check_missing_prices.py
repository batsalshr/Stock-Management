"""
Management command to check for stocks missing today's price data.
Usage: python manage.py check_missing_prices
Can be run via cron for automated reminders (future).
"""
from django.core.management.base import BaseCommand
from stocks.utils import get_missing_price_stocks


class Command(BaseCommand):
    help = "List stocks that are missing today's daily price entry."

    def handle(self, *args, **options):
        missing = get_missing_price_stocks()

        if not missing:
            self.stdout.write(self.style.SUCCESS('✅ All stocks have today\'s price data!'))
            return

        self.stdout.write(self.style.WARNING(
            f'⚠️  {len(missing)} stock(s) missing today\'s price:'
        ))
        for stock in missing:
            self.stdout.write(f'  • {stock.symbol} — {stock.name}')

        # Placeholder: future email notification hook
        # send_reminder_email(missing)
