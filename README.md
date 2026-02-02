# Stock Portfolio Tracker

A Django-based single-user stock portfolio management system with candlestick charting, WACC calculations, and broker fee tracking.

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run migrations
python manage.py migrate

# 3. Create admin user
python manage.py createsuperuser

# 4. (Optional) Seed demo data
python manage.py seed_demo_data

# 5. Run development server
python manage.py runserver
```

Then visit `http://127.0.0.1:8000/` and log in.

## Features

- **Dashboard**: KPI cards, allocation chart, top movers, portfolio table
- **Stock Detail**: TradingView-style candlestick chart with EMA 5/20, position summary, buy history
- **Daily Price Entry**: Fast OHLCV logging with "Save & Add Another"
- **Broker Payments**: Fee tracking with monthly/YTD insights
- **Watchlist**: Track stocks you're interested in
- **Alerts**: Missing price reminders with popup notifications

## Tech Stack

- **Backend**: Django 4.2, SQLite
- **Frontend**: Bootstrap 5.3, Font Awesome 6.5, Chart.js, Lightweight Charts
- **Charts**: TradingView Lightweight Charts (candlestick + EMA overlays)
