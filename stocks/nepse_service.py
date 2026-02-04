"""
NEPSE Data Service — Fetch real-time stock data from Merolagani & ShareSansar.
Provides auto-update functionality for stock prices.
"""
import requests
from bs4 import BeautifulSoup
from decimal import Decimal, InvalidOperation
from datetime import date, datetime, timedelta
from django.utils import timezone
import logging
import re

logger = logging.getLogger(__name__)

# Request headers to mimic browser
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.5',
    'Connection': 'keep-alive',
}

# Cache for rate limiting
_cache = {
    'last_fetch': None,
    'data': {},
    'market_status': None,
}

CACHE_DURATION = timedelta(minutes=5)


def is_market_open():
    """Check if NEPSE market is currently open (Sun-Thu, 11 AM - 3 PM NPT)."""
    now = timezone.now()
    # Nepal is UTC+5:45
    npt_offset = timedelta(hours=5, minutes=45)
    npt_time = now + npt_offset
    
    # Market days: Sunday (6) to Thursday (3)
    # Note: Python weekday: Mon=0, Sun=6
    weekday = npt_time.weekday()
    is_market_day = weekday in [6, 0, 1, 2, 3]  # Sun, Mon, Tue, Wed, Thu
    
    # Market hours: 11:00 AM to 3:00 PM
    market_open = npt_time.replace(hour=11, minute=0, second=0, microsecond=0)
    market_close = npt_time.replace(hour=15, minute=0, second=0, microsecond=0)
    is_market_hours = market_open <= npt_time <= market_close
    
    return is_market_day and is_market_hours


def get_market_status():
    """Get current market status."""
    if is_market_open():
        return {'status': 'open', 'message': 'Market is OPEN', 'color': 'gain'}
    
    now = timezone.now()
    npt_offset = timedelta(hours=5, minutes=45)
    npt_time = now + npt_offset
    weekday = npt_time.weekday()
    
    if weekday in [4, 5]:  # Friday, Saturday
        return {'status': 'closed', 'message': 'Weekend — Market Closed', 'color': 'dim'}
    
    hour = npt_time.hour
    if hour < 11:
        return {'status': 'pre', 'message': 'Pre-Market', 'color': 'warn'}
    else:
        return {'status': 'closed', 'message': 'Market Closed', 'color': 'dim'}


def parse_price(price_str):
    """Parse price string to Decimal, handling commas and special chars."""
    if not price_str:
        return None
    try:
        # Remove commas, spaces, and currency symbols
        cleaned = re.sub(r'[,\s₹$Rs.]', '', str(price_str))
        cleaned = cleaned.strip()
        if not cleaned or cleaned == '-' or cleaned == 'N/A':
            return None
        return Decimal(cleaned)
    except (InvalidOperation, ValueError):
        return None


def parse_change(change_str):
    """Parse change percentage string."""
    if not change_str:
        return Decimal('0')
    try:
        cleaned = re.sub(r'[%\s()]', '', str(change_str))
        cleaned = cleaned.strip()
        if not cleaned or cleaned == '-':
            return Decimal('0')
        return Decimal(cleaned)
    except (InvalidOperation, ValueError):
        return Decimal('0')


def fetch_from_merolagani(symbol):
    """
    Fetch stock data from Merolagani.
    Returns dict with open, high, low, close, volume, change, change_pct
    """
    url = f"https://merolagani.com/CompanyDetail.aspx?symbol={symbol}"
    
    try:
        response = requests.get(url, headers=HEADERS, timeout=15)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'lxml')
        
        data = {
            'symbol': symbol,
            'source': 'merolagani',
            'fetched_at': timezone.now(),
        }
        
        # Find the price table
        table = soup.find('table', {'class': 'table'})
        if not table:
            # Try alternate selector
            table = soup.select_one('#ctl00_ContentPlaceHolder1_CompanyDetail1_divDataPane table')
        
        if table:
            rows = table.find_all('tr')
            for row in rows:
                cells = row.find_all(['td', 'th'])
                if len(cells) >= 2:
                    label = cells[0].get_text(strip=True).lower()
                    value = cells[1].get_text(strip=True)
                    
                    if 'open' in label:
                        data['open'] = parse_price(value)
                    elif 'high' in label:
                        data['high'] = parse_price(value)
                    elif 'low' in label:
                        data['low'] = parse_price(value)
                    elif 'ltp' in label or 'close' in label or 'last' in label:
                        data['close'] = parse_price(value)
                    elif 'volume' in label or 'qty' in label:
                        vol = parse_price(value)
                        data['volume'] = int(vol) if vol else 0
                    elif 'change' in label and '%' not in label:
                        data['change'] = parse_price(value)
                    elif '%' in label or 'percent' in label:
                        data['change_pct'] = parse_change(value)
        
        # Also try to get LTP from the main display
        ltp_elem = soup.select_one('.stock-price, .ltp, #ctl00_ContentPlaceHolder1_CompanyDetail1_lblMarketPrice')
        if ltp_elem and not data.get('close'):
            data['close'] = parse_price(ltp_elem.get_text())
        
        # Validate we got at least close price
        if data.get('close'):
            return data
        
        return None
        
    except Exception as e:
        logger.error(f"Merolagani fetch error for {symbol}: {e}")
        return None


def fetch_from_sharesansar(symbol):
    """
    Fetch stock data from ShareSansar.
    Returns dict with open, high, low, close, volume, change, change_pct
    """
    url = f"https://www.sharesansar.com/company/{symbol.lower()}"
    
    try:
        response = requests.get(url, headers=HEADERS, timeout=15)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'lxml')
        
        data = {
            'symbol': symbol,
            'source': 'sharesansar',
            'fetched_at': timezone.now(),
        }
        
        # ShareSansar uses a specific table structure
        price_table = soup.select_one('.company-info table, .table-bordered')
        
        if price_table:
            rows = price_table.find_all('tr')
            for row in rows:
                cells = row.find_all(['td', 'th'])
                if len(cells) >= 2:
                    label = cells[0].get_text(strip=True).lower()
                    value = cells[1].get_text(strip=True)
                    
                    if 'open' in label:
                        data['open'] = parse_price(value)
                    elif 'high' in label:
                        data['high'] = parse_price(value)
                    elif 'low' in label:
                        data['low'] = parse_price(value)
                    elif 'close' in label or 'ltp' in label:
                        data['close'] = parse_price(value)
                    elif 'volume' in label or 'quantity' in label:
                        vol = parse_price(value)
                        data['volume'] = int(vol) if vol else 0
        
        # Try getting price from header area
        ltp_elem = soup.select_one('.company-price .price, .current-price')
        if ltp_elem and not data.get('close'):
            data['close'] = parse_price(ltp_elem.get_text())
        
        if data.get('close'):
            return data
            
        return None
        
    except Exception as e:
        logger.error(f"ShareSansar fetch error for {symbol}: {e}")
        return None


def fetch_stock_price(symbol):
    """
    Fetch stock price from multiple sources with fallback.
    Returns dict with price data or None if all sources fail.
    """
    # Try Merolagani first
    data = fetch_from_merolagani(symbol)
    if data and data.get('close'):
        return data
    
    # Fallback to ShareSansar
    data = fetch_from_sharesansar(symbol)
    if data and data.get('close'):
        return data
    
    return None


def fetch_all_prices_merolagani():
    """
    Fetch all stock prices from Merolagani's live trading page.
    More efficient than fetching individual stocks.
    """
    url = "https://merolagani.com/LatestMarket.aspx"
    
    try:
        response = requests.get(url, headers=HEADERS, timeout=20)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'lxml')
        
        all_data = {}
        
        # Find the market table
        table = soup.select_one('#ctl00_ContentPlaceHolder1_LiveTrading1_tblLiveTrading, table.table')
        
        if table:
            rows = table.find_all('tr')[1:]  # Skip header
            for row in rows:
                cells = row.find_all('td')
                if len(cells) >= 7:
                    symbol = cells[0].get_text(strip=True).upper()
                    
                    # Skip if symbol looks invalid
                    if not symbol or len(symbol) > 10:
                        continue
                    
                    all_data[symbol] = {
                        'symbol': symbol,
                        'close': parse_price(cells[1].get_text()),  # LTP
                        'change': parse_price(cells[2].get_text()),
                        'change_pct': parse_change(cells[3].get_text()),
                        'high': parse_price(cells[4].get_text()),
                        'low': parse_price(cells[5].get_text()),
                        'open': parse_price(cells[6].get_text()) if len(cells) > 6 else None,
                        'volume': int(parse_price(cells[7].get_text()) or 0) if len(cells) > 7 else 0,
                        'source': 'merolagani_bulk',
                        'fetched_at': timezone.now(),
                    }
        
        return all_data
        
    except Exception as e:
        logger.error(f"Merolagani bulk fetch error: {e}")
        return {}


def fetch_nepse_index():
    """Fetch current NEPSE index value."""
    url = "https://merolagani.com/LatestMarket.aspx"
    
    try:
        response = requests.get(url, headers=HEADERS, timeout=15)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'lxml')
        
        # Look for NEPSE index display
        index_elem = soup.select_one('.index-value, #nepse-index, .nepse-value')
        if index_elem:
            return {
                'value': parse_price(index_elem.get_text()),
                'fetched_at': timezone.now(),
            }
        
        # Try alternate selector
        for elem in soup.find_all(['span', 'div']):
            text = elem.get_text(strip=True)
            if 'NEPSE' in text and any(c.isdigit() for c in text):
                # Extract number from text
                match = re.search(r'[\d,]+\.?\d*', text)
                if match:
                    return {
                        'value': parse_price(match.group()),
                        'fetched_at': timezone.now(),
                    }
        
        return None
        
    except Exception as e:
        logger.error(f"NEPSE index fetch error: {e}")
        return None


def update_stock_prices(user, symbols=None):
    """
    Update prices for user's stocks from online sources.
    
    Args:
        user: Django user object
        symbols: Optional list of symbols to update (default: all user's stocks)
    
    Returns:
        dict with success count, failed symbols, and any errors
    """
    from .models import Stock, DailyPrice
    
    if symbols:
        stocks = Stock.objects.filter(user=user, symbol__in=symbols)
    else:
        stocks = Stock.objects.filter(user=user).exclude(stock_type='WATCHLIST')
    
    today = date.today()
    results = {
        'success': 0,
        'failed': [],
        'skipped': [],
        'errors': [],
    }
    
    # Try bulk fetch first for efficiency
    bulk_data = fetch_all_prices_merolagani()
    
    for stock in stocks:
        try:
            # Check if we already have today's price
            existing = DailyPrice.objects.filter(stock=stock, date=today).first()
            
            # Get price data
            price_data = bulk_data.get(stock.symbol.upper())
            
            # If not in bulk data, try individual fetch
            if not price_data or not price_data.get('close'):
                price_data = fetch_stock_price(stock.symbol)
            
            if not price_data or not price_data.get('close'):
                results['failed'].append(stock.symbol)
                continue
            
            # Prepare price record
            close = price_data['close']
            open_price = price_data.get('open') or close
            high = price_data.get('high') or close
            low = price_data.get('low') or close
            volume = price_data.get('volume', 0)
            
            # Validate OHLC
            high = max(high, close, open_price)
            low = min(low, close, open_price)
            
            if existing:
                # Update existing record
                existing.open = open_price
                existing.high = high
                existing.low = low
                existing.close = close
                existing.volume = volume
                existing.save()
            else:
                # Create new record
                DailyPrice.objects.create(
                    stock=stock,
                    date=today,
                    open=open_price,
                    high=high,
                    low=low,
                    close=close,
                    volume=volume,
                )
            
            results['success'] += 1
            
        except Exception as e:
            results['errors'].append(f"{stock.symbol}: {str(e)}")
            results['failed'].append(stock.symbol)
    
    return results


def get_cached_or_fetch(symbol, force_refresh=False):
    """
    Get stock price from cache or fetch if stale.
    Uses rate limiting to avoid too many requests.
    """
    global _cache
    
    now = timezone.now()
    
    # Check cache
    if not force_refresh and _cache['last_fetch']:
        if now - _cache['last_fetch'] < CACHE_DURATION:
            if symbol in _cache['data']:
                return _cache['data'][symbol]
    
    # Fetch fresh data
    data = fetch_stock_price(symbol)
    
    if data:
        _cache['data'][symbol] = data
        _cache['last_fetch'] = now
    
    return data
