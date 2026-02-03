"""
Django ModelForms — all dropdown querysets filtered by user.
Forms accept user= kwarg to scope data.
"""
from django import forms
from django.core.exceptions import ValidationError
from .models import Stock, Transaction, DailyPrice, BrokerPayment, StockNote, Broker
from datetime import date

FORM_INPUT = 'form-control'
FORM_SELECT = 'form-select'
FORM_TEXTAREA = 'form-control'


class StockForm(forms.ModelForm):
    class Meta:
        model = Stock
        fields = ['name', 'symbol', 'stock_type', 'is_favorite', 'notes']
        widgets = {
            'name': forms.TextInput(attrs={'class': FORM_INPUT, 'placeholder': 'e.g., Nabil Bank Limited'}),
            'symbol': forms.TextInput(attrs={'class': FORM_INPUT, 'placeholder': 'e.g., NABIL'}),
            'stock_type': forms.Select(attrs={'class': FORM_SELECT}),
            'is_favorite': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'notes': forms.Textarea(attrs={'class': FORM_TEXTAREA, 'rows': 3, 'placeholder': 'Optional notes...'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)


class TransactionForm(forms.ModelForm):
    class Meta:
        model = Transaction
        fields = ['date', 'quantity', 'buy_price', 'broker_fee', 'broker', 'notes']
        widgets = {
            'date': forms.DateInput(attrs={'class': FORM_INPUT, 'type': 'date'}),
            'quantity': forms.NumberInput(attrs={'class': FORM_INPUT, 'min': '1', 'placeholder': '0'}),
            'buy_price': forms.NumberInput(attrs={'class': FORM_INPUT, 'min': '0.01', 'step': '0.01', 'placeholder': '0.00'}),
            'broker_fee': forms.NumberInput(attrs={'class': FORM_INPUT, 'min': '0', 'step': '0.01', 'placeholder': '0.00'}),
            'broker': forms.Select(attrs={'class': FORM_SELECT}),
            'notes': forms.Textarea(attrs={'class': FORM_TEXTAREA, 'rows': 2, 'placeholder': 'Transaction notes (optional)...'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.initial.get('date'):
            self.initial['date'] = date.today().isoformat()
        self.fields['broker'].required = False
        self.fields['broker'].empty_label = 'Select Broker (optional)'
        self.fields['notes'].required = False
        # Filter brokers to current user only
        if user:
            self.fields['broker'].queryset = Broker.objects.filter(user=user)
        else:
            self.fields['broker'].queryset = Broker.objects.none()


class DailyPriceForm(forms.ModelForm):
    class Meta:
        model = DailyPrice
        fields = ['stock', 'date', 'open', 'high', 'low', 'close', 'volume']
        widgets = {
            'stock': forms.Select(attrs={'class': FORM_SELECT}),
            'date': forms.DateInput(attrs={'class': FORM_INPUT, 'type': 'date'}),
            'open': forms.NumberInput(attrs={'class': FORM_INPUT, 'min': '0.01', 'step': '0.01', 'placeholder': '0.00'}),
            'high': forms.NumberInput(attrs={'class': FORM_INPUT, 'min': '0.01', 'step': '0.01', 'placeholder': '0.00'}),
            'low': forms.NumberInput(attrs={'class': FORM_INPUT, 'min': '0.01', 'step': '0.01', 'placeholder': '0.00'}),
            'close': forms.NumberInput(attrs={'class': FORM_INPUT, 'min': '0.01', 'step': '0.01', 'placeholder': '0.00'}),
            'volume': forms.NumberInput(attrs={'class': FORM_INPUT, 'min': '0', 'placeholder': '0'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.initial.get('date'):
            self.initial['date'] = date.today().isoformat()
        # Only show this user's non-watchlist stocks
        if user:
            self.fields['stock'].queryset = Stock.objects.filter(user=user).exclude(stock_type='WATCHLIST')
        else:
            self.fields['stock'].queryset = Stock.objects.none()

    def clean(self):
        cleaned = super().clean()
        low = cleaned.get('low')
        high = cleaned.get('high')
        open_price = cleaned.get('open')
        close = cleaned.get('close')
        if low and high and low > high:
            raise ValidationError({'low': 'Low cannot be greater than High.'})
        if open_price and high and open_price > high:
            raise ValidationError({'open': 'Open cannot be greater than High.'})
        if open_price and low and open_price < low:
            raise ValidationError({'open': 'Open cannot be less than Low.'})
        if close and high and close > high:
            raise ValidationError({'close': 'Close cannot be greater than High.'})
        if close and low and close < low:
            raise ValidationError({'close': 'Close cannot be less than Low.'})
        return cleaned


class BrokerPaymentForm(forms.ModelForm):
    class Meta:
        model = BrokerPayment
        fields = ['date', 'fee_type', 'amount', 'stock', 'broker', 'notes']
        widgets = {
            'date': forms.DateInput(attrs={'class': FORM_INPUT, 'type': 'date'}),
            'fee_type': forms.Select(attrs={'class': FORM_SELECT}),
            'amount': forms.NumberInput(attrs={'class': FORM_INPUT, 'min': '0.01', 'step': '0.01', 'placeholder': '0.00'}),
            'stock': forms.Select(attrs={'class': FORM_SELECT}),
            'broker': forms.Select(attrs={'class': FORM_SELECT}),
            'notes': forms.Textarea(attrs={'class': FORM_TEXTAREA, 'rows': 2, 'placeholder': 'Payment notes (optional)...'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.initial.get('date'):
            self.initial['date'] = date.today().isoformat()
        self.fields['stock'].required = False
        self.fields['stock'].empty_label = 'General (not stock-specific)'
        self.fields['broker'].required = False
        self.fields['broker'].empty_label = 'Select Broker (optional)'
        self.fields['notes'].required = False
        # Filter to current user's data only
        if user:
            self.fields['stock'].queryset = Stock.objects.filter(user=user)
            self.fields['broker'].queryset = Broker.objects.filter(user=user)
        else:
            self.fields['stock'].queryset = Stock.objects.none()
            self.fields['broker'].queryset = Broker.objects.none()


class StockNoteForm(forms.ModelForm):
    class Meta:
        model = StockNote
        fields = ['date', 'title', 'content', 'tags']
        widgets = {
            'date': forms.DateInput(attrs={'class': FORM_INPUT, 'type': 'date'}),
            'title': forms.TextInput(attrs={'class': FORM_INPUT, 'placeholder': 'Note title (optional)'}),
            'content': forms.Textarea(attrs={'class': FORM_TEXTAREA, 'rows': 4, 'placeholder': 'Write your note...'}),
            'tags': forms.TextInput(attrs={'class': FORM_INPUT, 'placeholder': 'e.g., earnings, dividend'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.initial.get('date'):
            self.initial['date'] = date.today().isoformat()
        self.fields['title'].required = False
        self.fields['tags'].required = False
