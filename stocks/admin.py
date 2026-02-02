from django.contrib import admin
from .models import Broker, Stock, Transaction, DailyPrice, BrokerPayment, StockNote


class TransactionInline(admin.TabularInline):
    model = Transaction
    extra = 0


class DailyPriceInline(admin.TabularInline):
    model = DailyPrice
    extra = 0
    ordering = ['-date']


@admin.register(Broker)
class BrokerAdmin(admin.ModelAdmin):
    list_display = ['name', 'user', 'is_default', 'contact_info']
    list_filter = ['user', 'is_default']
    search_fields = ['name']


@admin.register(Stock)
class StockAdmin(admin.ModelAdmin):
    list_display = ['symbol', 'name', 'user', 'stock_type', 'total_quantity', 'updated_at']
    list_filter = ['user', 'stock_type']
    search_fields = ['name', 'symbol']
    inlines = [TransactionInline, DailyPriceInline]


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ['stock', 'date', 'quantity', 'buy_price', 'broker_fee', 'broker']
    list_filter = ['stock__user', 'stock', 'date']
    search_fields = ['stock__name', 'stock__symbol']
    date_hierarchy = 'date'


@admin.register(DailyPrice)
class DailyPriceAdmin(admin.ModelAdmin):
    list_display = ['stock', 'date', 'open', 'high', 'low', 'close', 'volume']
    list_filter = ['stock__user', 'stock']
    date_hierarchy = 'date'


@admin.register(BrokerPayment)
class BrokerPaymentAdmin(admin.ModelAdmin):
    list_display = ['date', 'user', 'fee_type', 'amount', 'stock', 'broker']
    list_filter = ['user', 'fee_type']
    date_hierarchy = 'date'


@admin.register(StockNote)
class StockNoteAdmin(admin.ModelAdmin):
    list_display = ['stock', 'date', 'title', 'tags']
    list_filter = ['stock__user', 'stock']
    date_hierarchy = 'date'
