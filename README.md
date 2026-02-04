# 📈 StockTracker

A modern, dark-themed stock portfolio management system built with Django. Track your NEPSE investments, analyze technical indicators, and get AI-powered insights.

![Dashboard Preview](https://img.shields.io/badge/Django-4.2-green) ![Python](https://img.shields.io/badge/Python-3.10+-blue) ![License](https://img.shields.io/badge/License-MIT-yellow)

---

## ✨ Features

### Portfolio Management
- **Multi-stock tracking** — Track IPO allotments and market purchases
- **Transaction history** — Record buy transactions with broker fees
- **WACC calculation** — Weighted Average Cost of Capital auto-calculated
- **Real-time P/L** — Profit/Loss tracking with percentage gains
- **52-week range** — Visual indicator showing price position in yearly range
- **Favorites** — Star your most important stocks for quick access

### Technical Analysis
- **Candlestick charts** — Interactive OHLC charts with TradingView
- **EMA indicators** — 5-day and 20-day Exponential Moving Averages
- **RSI** — Relative Strength Index (overbought/oversold detection)
- **MACD** — Moving Average Convergence Divergence with histogram
- **Auto-analysis** — Plain English explanations of technical signals
- **Health scores** — Strong Buy / Bullish / Neutral / Bearish / Weak ratings

### AI Assistant 🤖
- **Powered by Groq** — Uses Llama 3.3 70B model (free tier available)
- **Portfolio insights** — "How is my portfolio doing?"
- **Stock analysis** — "Should I be worried about NABIL?"
- **Learn indicators** — "What does RSI mean?"
- **Daily briefings** — One-click portfolio summary
- **Floating chat** — Always accessible from bottom-right corner

### User Experience
- **Dark theme** — Premium finance terminal aesthetic
- **Responsive design** — Works on desktop, tablet, and mobile
- **Quick Log** — Batch entry for daily prices (spreadsheet-style)
- **Notifications** — Missing price alerts with bell icon
- **User profiles** — Personal settings and preferences

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10 or higher
- pip (Python package manager)

### Installation

```bash
# Clone or extract the project
cd stock_portfolio

# Install dependencies
pip install -r requirements.txt

# For AI features (optional but recommended)
pip install groq

# Setup database
python manage.py makemigrations stocks
python manage.py migrate

# Create demo data (optional)
python manage.py seed_demo_data

# Run the server
python manage.py runserver
```

### Access the App
Open http://127.0.0.1:8000 in your browser.

**Demo Accounts:**
| Username | Password | Type |
|----------|----------|------|
| admin | admin | Superuser |
| demo | demo1234 | Regular user |

---

## 🔧 Configuration

### AI Assistant Setup (Groq)

1. Get a free API key from [console.groq.com](https://console.groq.com)
2. Add to `core/settings.py`:
   ```python
   GROQ_API_KEY = "gsk_your_key_here"
   ```
   Or set as environment variable:
   ```bash
   export GROQ_API_KEY="gsk_your_key_here"
   ```
3. Users can also add personal API keys in Settings page

### NEPSE Real Data Integration 📊

Fetch real stock data from ShareSansar and Merolagani:

```bash
# Fetch today's prices for all your stocks
python manage.py fetch_nepse_data --today

# Fetch complete historical data for a specific stock
python manage.py fetch_nepse_data --symbol NABIL

# Fetch historical data for ALL stocks in your portfolio
python manage.py fetch_nepse_data --all-stocks

# Add a new stock and fetch its data
python manage.py fetch_nepse_data --add NABIL --user demo

# List all available NEPSE symbols
python manage.py fetch_nepse_data --list
```

**Note:** Data fetching requires internet access to ShareSansar/Merolagani. Run these commands locally where network is available.

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `GROQ_API_KEY` | Groq API key for AI features | None |
| `DEBUG` | Django debug mode | True |
| `SECRET_KEY` | Django secret key | (set in settings.py) |

---

## 📱 Pages & Features

### Dashboard (`/`)
- Portfolio value and today's change
- Top gainer/loser cards
- Favorite stocks section
- Allocation pie chart
- Top movers table
- Full portfolio table with 52-week indicators

### Performance (`/performance/`)
- Total investment vs current value
- Historical portfolio value chart (60 days)
- Return percentage and fees summary

### Analysis (`/analysis/`)
- Technical analysis for each stock
- EMA, RSI, MACD signals
- Plain English explanations
- Health scores and recommendations

### Quick Log (`/quick-log/`)
- Enter prices for all stocks at once
- Spreadsheet-style interface
- Copy from yesterday feature

### Stock Detail (`/stock/<id>/`)
- Interactive candlestick chart
- Price history table
- Buy transaction history
- Notes and journal entries

### Profile (`/profile/`)
- Account information
- Change password
- Account statistics

### Settings (`/settings/`)
- Currency preference
- Date format
- Groq API key
- Delete account

---

## 🗂️ Project Structure

```
stock_portfolio/
├── core/                   # Django project settings
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── stocks/                 # Main application
│   ├── models.py          # Database models
│   ├── views.py           # View controllers
│   ├── forms.py           # Django forms
│   ├── utils.py           # Business logic & calculations
│   ├── ai_service.py      # Groq AI integration
│   ├── admin.py           # Admin panel config
│   ├── context_processors.py
│   └── templatetags/
│       └── stock_filters.py
├── templates/
│   ├── base.html          # Main layout
│   ├── registration/      # Auth templates
│   └── stocks/            # App templates
│       ├── dashboard.html
│       ├── analysis.html
│       ├── performance.html
│       ├── includes/      # Reusable components
│       └── partials/      # Page sections
├── static/
│   ├── css/
│   │   ├── main.css       # Design system
│   │   ├── sidebar.css
│   │   ├── forms.css
│   │   └── responsive.css
│   └── js/
│       ├── main.js
│       ├── dashboard.js
│       └── candlestick.js
├── manage.py
├── requirements.txt
└── README.md
```

---

## 📊 Data Models

### Stock
- Symbol, name, type (IPO/Bought/Watchlist)
- Favorite flag
- Calculated: WACC, market value, P/L, 52-week range

### Transaction
- Date, quantity, buy price, broker fee
- Links to stock and broker

### DailyPrice
- OHLCV data (Open, High, Low, Close, Volume)
- One entry per stock per day

### BrokerPayment
- Track fees: brokerage, DP charges, taxes

### UserProfile
- Currency and date format preferences
- Personal Groq API key

---

## 🎨 Design System

### Colors
| Variable | Hex | Usage |
|----------|-----|-------|
| `--bg` | #0B0F19 | Page background |
| `--surface` | #1A2035 | Cards, panels |
| `--accent` | #6C63FF | Primary actions |
| `--gain` | #10B981 | Positive values |
| `--loss` | #EF4444 | Negative values |
| `--warn` | #F59E0B | Warnings, fees |

### Typography
- **Display:** DM Sans (headings, labels)
- **Monospace:** JetBrains Mono (numbers, prices, code)

---

## 🛠️ Development

### Run Tests
```bash
python manage.py test
```

### Create Superuser
```bash
python manage.py createsuperuser
```

### Access Admin Panel
Visit http://127.0.0.1:8000/admin/

### Reset Database
```bash
rm db.sqlite3
rm stocks/migrations/0*.py
python manage.py makemigrations stocks
python manage.py migrate
python manage.py seed_demo_data
```

---

## 📝 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/stock/<id>/chart/` | GET | Chart data (candles, EMA, volume) |
| `/api/portfolio/summary/` | GET | Portfolio allocation & summary |
| `/api/ai/chat/` | POST | AI assistant chat |
| `/api/ai/briefing/` | GET | Daily portfolio briefing |

---

## 🔒 Security Notes

- Change `SECRET_KEY` in production
- Set `DEBUG = False` in production
- Use environment variables for API keys
- Consider adding HTTPS in production

---

## 📄 License

MIT License — feel free to use for personal or commercial projects.

---

## 🙏 Credits

- **Django** — Web framework
- **TradingView Lightweight Charts** — Candlestick charts
- **Chart.js** — Pie/donut charts
- **Bootstrap 5** — UI components
- **Font Awesome** — Icons
- **Groq** — AI inference API
- **Llama 3** — Language model

---

## 💡 Future Ideas

- [ ] Price alerts (notify when stock crosses threshold)
- [ ] Dividend tracking
- [ ] Export to CSV/PDF
- [ ] Multiple portfolios
- [ ] Dark/light theme toggle
- [ ] NEPSE index tracking
- [ ] Mobile app (React Native)

---

Made with ❤️ for Nepali investors
