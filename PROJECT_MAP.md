# Stock Portfolio Tracker — Project File Map

> Django project: `core` | App: `stocks` | DB: SQLite
> 66 files total | All files are empty placeholders — code will be added incrementally.

---

## 📁 Root Structure

```
stock_portfolio/
├── core/                  # Django project config
├── stocks/                # Main app (models, views, forms, logic)
├── templates/             # All HTML templates
├── static/                # CSS, JS, images
├── media/                 # User uploads (future)
├── manage.py              # Django CLI entry point
├── requirements.txt       # Python dependencies
├── README.md              # Project documentation
└── .gitignore             # Git ignore rules
```

---

## 🔧 core/ — Django Project Configuration

| File | Purpose |
|------|---------|
| `__init__.py` | Makes `core` a Python package |
| `settings.py` | Database, installed apps, static/media config, auth settings |
| `urls.py` | Root URL router — includes `stocks.urls` + auth URLs |
| `wsgi.py` | WSGI entry point (production deployment) |
| `asgi.py` | ASGI entry point (async support, future) |

---

## 📦 stocks/ — Main Application

### Core Files

| File | Purpose |
|------|---------|
| `__init__.py` | Makes `stocks` a Python package |
| `apps.py` | App config (name = "stocks") |
| `models.py` | **All data models** (see model map below) |
| `views.py` | **All view functions/classes** (see view map below) |
| `urls.py` | App-level URL patterns |
| `forms.py` | Django ModelForms for Stock, Transaction, DailyPrice, BrokerPayment |
| `admin.py` | Django admin registration for all models |
| `tests.py` | Unit tests |

### Logic & Helpers

| File | Purpose |
|------|---------|
| `utils.py` | **Business logic**: WACC calculation, P/L computation, portfolio summary stats, market value helpers |
| `context_processors.py` | Injects global data into every template (e.g., missing price alerts count for badge on sidebar) |
| `decorators.py` | Custom view decorators (if needed later) |

### Template Tags

| File | Purpose |
|------|---------|
| `templatetags/__init__.py` | Package init |
| `templatetags/stock_filters.py` | Custom filters: `|currency`, `|percent`, `|gain_loss_color`, `|format_number` |

### Management Commands

| File | Purpose |
|------|---------|
| `management/commands/seed_demo_data.py` | Populates DB with sample stocks, transactions, prices for testing |
| `management/commands/check_missing_prices.py` | Finds stocks missing today's price entry (used by reminder system) |

---

## 📐 Data Models (in `stocks/models.py`)

```
Broker
├── name, contact_info, is_default
│
Stock
├── name, symbol, stock_type (IPO/Bought/Watchlist), created_at, notes
│
├── Transaction (FK → Stock)
│   ├── date, quantity, buy_price, broker_fee, notes
│   └── Computed: total_cost, effective_price_per_share
│
├── DailyPrice (FK → Stock)
│   ├── date, open, high, low, close, volume
│   └── Unique together: (stock, date)
│
├── BrokerPayment (FK → Stock [optional], FK → Broker [optional])
│   ├── date, fee_type (Brokerage/DP Charge/Tax/Other)
│   ├── amount, notes
│   └── Links to stock if fee is stock-specific
│
└── StockNote (FK → Stock)
    ├── date, title, content, tags
    └── For journal / per-stock notes
```

---

## 🌐 Views Map (in `stocks/views.py`)

| View | URL Pattern | Template | Description |
|------|-------------|----------|-------------|
| `dashboard` | `/` | `dashboard.html` | KPI cards, allocation chart, top movers, portfolio table |
| `stock_detail` | `/stock/<id>/` | `stock_detail.html` | Chart, position summary, tabbed content |
| `stock_add` | `/stock/add/` | `stock_add.html` | Add new stock + first transaction |
| `stock_edit` | `/stock/<id>/edit/` | `stock_edit.html` | Edit stock info |
| `stock_delete` | `/stock/<id>/delete/` | `stock_confirm_delete.html` | Delete confirmation |
| `daily_price_add` | `/daily-price/add/` | `daily_price_form.html` | Log OHLCV entry |
| `broker_payment_list` | `/broker-payments/` | `broker_payment.html` | Payment history + insights |
| `broker_payment_add` | `/broker-payments/add/` | `broker_payment_form.html` | Add/edit payment |
| `alerts` | `/alerts/` | `alerts.html` | Missing prices, reminder settings |
| `watchlist` | `/watchlist/` | `watchlist.html` | Watchlist stocks |
| `stock_chart_data` | `/api/stock/<id>/chart/` | JSON response | Candlestick data for JS chart |
| `portfolio_summary_api` | `/api/portfolio/summary/` | JSON response | Allocation data for donut chart |

---

## 🎨 Templates Map

### Layout (project-level `templates/`)

| File | Purpose |
|------|---------|
| `base.html` | **Master layout**: HTML head (CDN links), sidebar, topbar, mobile nav, toast container, content block, JS block |

### Auth (`templates/registration/`)

| File | Purpose |
|------|---------|
| `login.html` | Login page (extends base, centered card form) |
| `logged_out.html` | Post-logout redirect page |

### Pages (`templates/stocks/`)

| File | Purpose |
|------|---------|
| `dashboard.html` | KPI cards → allocation row → portfolio table |
| `stock_detail.html` | Chart panel + position summary + tabbed content |
| `stock_add.html` | 3-section form: identity, purchase details, computed preview |
| `stock_edit.html` | Edit stock form (reuses form structure) |
| `stock_confirm_delete.html` | "Are you sure?" confirmation |
| `daily_price_form.html` | Fast entry: stock select, date, OHLC grid, volume |
| `broker_payment.html` | Fee history table + insights card |
| `broker_payment_form.html` | Fee entry form |
| `alerts.html` | Missing prices list + reminder rule cards |
| `watchlist.html` | Simplified portfolio view for watched stocks |

### Partials (`templates/stocks/partials/`) — Reusable fragments

| File | Used In | Purpose |
|------|---------|---------|
| `_kpi_cards.html` | Dashboard | 4 stat cards (Total Investment, Current Value, Gain/Loss, Fees) |
| `_portfolio_table.html` | Dashboard | Holdings table with sort/filter |
| `_allocation_chart.html` | Dashboard | Donut chart container (JS renders) |
| `_top_movers.html` | Dashboard | Today's biggest % movers |
| `_position_summary.html` | Stock Detail | Right column stats card |
| `_buy_history_tab.html` | Stock Detail | Transactions table with running WACC |
| `_daily_prices_tab.html` | Stock Detail | OHLCV history table |
| `_fees_tab.html` | Stock Detail | Fees linked to this stock |
| `_notes_tab.html` | Stock Detail | Notes/journal entries |
| `_toast.html` | Base | Toast notification template |

### Includes (`templates/stocks/includes/`) — Layout components

| File | Used In | Purpose |
|------|---------|---------|
| `_sidebar.html` | Base | Desktop sidebar: Dashboard, Portfolio, Broker Payments, Alerts, Watchlist |
| `_topbar.html` | Base | Search bar + quick action buttons |
| `_mobile_nav.html` | Base | Bottom nav (4 items: Dashboard, Portfolio, Add+, Alerts) |
| `_alerts_popup.html` | Base | Reminder popup modal (missing prices) |
| `_messages.html` | Base | Django messages → toast display |

---

## 🎨 Static Files

### CSS (`static/css/`)

| File | Purpose |
|------|---------|
| `main.css` | CSS variables (colors from design system), reset, global typography, utility classes |
| `sidebar.css` | Sidebar layout, active states, collapse behavior |
| `dashboard.css` | KPI cards grid, allocation/movers layout |
| `stock_detail.css` | Chart container, position card, tab styling |
| `forms.css` | Form groups, validation states, computed preview card |
| `responsive.css` | Breakpoints: mobile (<768), tablet (768-1024), desktop (>1024) |

### JS (`static/js/`)

| File | Purpose |
|------|---------|
| `main.js` | Sidebar toggle, toast system, global utilities |
| `dashboard.js` | Allocation donut chart (Chart.js), top movers, table sort/filter |
| `candlestick.js` | Lightweight Charts: init chart, load data, render EMA 5 & 20, buy markers |
| `forms.js` | Auto-calc total cost, WACC preview, "copy yesterday close", validation |
| `alerts.js` | Fetch missing prices, show popup on page load, dismiss logic |

---

## 🔗 CDN Dependencies (loaded in `base.html`)

| Library | Version | Purpose |
|---------|---------|---------|
| Bootstrap | 5.3.x | Grid, components, utilities |
| Font Awesome | 6.5.x | Sidebar icons, action icons, status icons |
| Lightweight Charts | 4.x | TradingView-style candlestick charts |
| Chart.js | 4.x | Donut/pie chart for allocation |
| Inter font | latest | Typography (Google Fonts) |

---

## 🎨 Design System Reference

```css
/* Colors */
--bg:          #F8FAFC;
--surface:     #FFFFFF;
--border:      #E2E8F0;
--text:        #0F172A;
--text-sec:    #475569;
--primary:     #2563EB;
--success:     #16A34A;
--danger:      #DC2626;
--warning:     #F59E0B;

/* Spacing: 8pt system */
--sp-1: 8px;  --sp-2: 16px;  --sp-3: 24px;  --sp-4: 32px;

/* Typography */
Font: "Inter", system-ui, sans-serif
H1: 24px/28px  |  H2: 18px/24px  |  Body: 14px/20px  |  Caption: 12px/16px
```

---

## 🚀 Build Order (Recommended)

| Phase | Files | What We Build |
|-------|-------|---------------|
| **1** | `settings.py`, `models.py`, `admin.py`, `manage.py` | Project boots, DB migrates, admin works |
| **2** | `base.html`, `_sidebar.html`, `_topbar.html`, `main.css`, `sidebar.css` | Shell layout renders |
| **3** | `views.py` (dashboard), `dashboard.html`, `_kpi_cards.html`, `dashboard.css` | Dashboard page live |
| **4** | `forms.py`, `stock_add.html`, `forms.css`, `forms.js` | Can add stocks |
| **5** | `daily_price_form.html`, `forms.js` additions | Can log prices |
| **6** | `stock_detail.html`, `candlestick.js`, `stock_detail.css` | Chart page works |
| **7** | `broker_payment.html`, `broker_payment_form.html` | Fee tracking works |
| **8** | `alerts.html`, `alerts.js`, `_alerts_popup.html` | Reminders work |
| **9** | `watchlist.html` | Watchlist page |
| **10** | `utils.py`, `context_processors.py`, polish | Full calculations, polish |
