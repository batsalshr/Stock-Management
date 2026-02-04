"""
NEPSE Historical Data Fetcher
Fetches complete historical price data from ShareSansar, Merolagani, and NepseAlpha.

Usage:
    python manage.py fetch_nepse_data --symbol NABIL
    python manage.py import_real_data --user demo
"""
import requests
from bs4 import BeautifulSoup
from decimal import Decimal, InvalidOperation
from datetime import datetime, date, timedelta
import time
import re
import json
import ssl
import certifi

# Disable SSL warnings
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Headers to mimic browser
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.9',
    'Accept-Encoding': 'gzip, deflate',
    'Connection': 'keep-alive',
}


def parse_number(value):
    """Parse number string to Decimal."""
    if not value:
        return None
    try:
        cleaned = re.sub(r'[,\s]', '', str(value).strip())
        if not cleaned or cleaned == '-' or cleaned == 'N/A' or cleaned == '':
            return None
        # Remove any non-numeric characters except . and -
        cleaned = re.sub(r'[^\d.\-]', '', cleaned)
        if not cleaned:
            return None
        return Decimal(cleaned)
    except (InvalidOperation, ValueError):
        return None


def parse_int(value):
    """Parse integer from string."""
    if not value:
        return 0
    try:
        cleaned = re.sub(r'[,\s]', '', str(value).strip())
        if not cleaned or cleaned == '-':
            return 0
        return int(float(cleaned))
    except (ValueError, TypeError):
        return 0


def parse_date(date_str):
    """Parse date from various formats."""
    if not date_str:
        return None
    
    date_str = str(date_str).strip()
    
    # Handle timestamp (milliseconds)
    if date_str.isdigit() and len(date_str) >= 10:
        try:
            ts = int(date_str)
            if ts > 1e12:  # milliseconds
                ts = ts / 1000
            return datetime.fromtimestamp(ts).date()
        except:
            pass
    
    formats = [
        '%Y-%m-%d',
        '%d %b, %Y',
        '%d %B, %Y', 
        '%b %d, %Y',
        '%d/%m/%Y',
        '%m/%d/%Y',
        '%Y/%m/%d',
        '%d %b %Y',
        '%Y-%m-%dT%H:%M:%S',
        '%Y-%m-%d %H:%M:%S',
    ]
    
    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue
    
    return None


def safe_get(url, timeout=30):
    """Make HTTP GET request with SSL error handling."""
    try:
        # First try with SSL verification
        response = requests.get(url, headers=HEADERS, timeout=timeout, verify=certifi.where())
        return response
    except requests.exceptions.SSLError:
        # If SSL fails, try without verification
        try:
            response = requests.get(url, headers=HEADERS, timeout=timeout, verify=False)
            return response
        except Exception as e:
            print(f"      Request failed: {e}")
            return None
    except requests.exceptions.RequestException as e:
        print(f"      Request error: {e}")
        return None


def fetch_nepsealpha_history(symbol):
    """
    Fetch from NepseAlpha TradingView-style API.
    This is often the most reliable source.
    """
    all_data = []
    print(f"  Trying NepseAlpha: {symbol}")
    
    try:
        # NepseAlpha trading API
        end_time = int(time.time())
        start_time = end_time - (365 * 10 * 24 * 60 * 60)  # 10 years back
        
        url = f"https://nepsealpha.com/trading/1/history?symbol={symbol}&resolution=1D&from={start_time}&to={end_time}"
        
        response = safe_get(url)
        
        if response and response.status_code == 200:
            try:
                data = response.json()
                
                if data.get('s') == 'ok' and 't' in data:
                    timestamps = data.get('t', [])
                    opens = data.get('o', [])
                    highs = data.get('h', [])
                    lows = data.get('l', [])
                    closes = data.get('c', [])
                    volumes = data.get('v', [])
                    
                    for i in range(len(timestamps)):
                        try:
                            date_val = datetime.fromtimestamp(timestamps[i]).date()
                            all_data.append({
                                'date': date_val,
                                'open': Decimal(str(opens[i])) if i < len(opens) and opens[i] else None,
                                'high': Decimal(str(highs[i])) if i < len(highs) and highs[i] else None,
                                'low': Decimal(str(lows[i])) if i < len(lows) and lows[i] else None,
                                'close': Decimal(str(closes[i])) if i < len(closes) and closes[i] else None,
                                'volume': int(volumes[i]) if i < len(volumes) and volumes[i] else 0,
                            })
                        except Exception:
                            continue
                    
                    print(f"    ✓ NepseAlpha: {len(all_data)} records")
            except json.JSONDecodeError:
                print(f"    NepseAlpha: Invalid JSON response")
        else:
            print(f"    NepseAlpha: No data or connection failed")
            
    except Exception as e:
        print(f"    NepseAlpha error: {e}")
    
    return all_data


def fetch_sharesansar_history(symbol, max_pages=50):
    """
    Fetch historical price data from ShareSansar.
    """
    all_data = []
    symbol_lower = symbol.lower()
    
    print(f"  Trying ShareSansar: {symbol}")
    
    for page in range(1, max_pages + 1):
        try:
            url = f"https://www.sharesansar.com/company/{symbol_lower}?page={page}"
            response = safe_get(url)
            
            if not response or response.status_code != 200:
                break
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Find price history table
            tables = soup.find_all('table')
            page_records = []
            
            for table in tables:
                rows = table.find_all('tr')
                
                for row in rows:
                    cells = row.find_all('td')
                    if len(cells) >= 5:
                        texts = [c.get_text(strip=True) for c in cells]
                        
                        # Try to find a date
                        date_val = None
                        for text in texts:
                            d = parse_date(text)
                            if d:
                                date_val = d
                                break
                        
                        if not date_val:
                            continue
                        
                        # Extract numbers
                        numbers = []
                        for text in texts:
                            n = parse_number(text)
                            if n and n > 0:
                                numbers.append(n)
                        
                        if len(numbers) >= 4:
                            page_records.append({
                                'date': date_val,
                                'open': numbers[0],
                                'high': numbers[1],
                                'low': numbers[2],
                                'close': numbers[3],
                                'volume': int(numbers[4]) if len(numbers) > 4 else 0,
                            })
            
            if not page_records:
                break
            
            all_data.extend(page_records)
            
            if page % 10 == 0:
                print(f"    Page {page}: {len(all_data)} total records")
            
            time.sleep(0.2)
            
        except Exception as e:
            if page == 1:
                print(f"    ShareSansar error: {e}")
            break
    
    if all_data:
        print(f"    ✓ ShareSansar: {len(all_data)} records")
    
    return all_data


def fetch_merolagani_history(symbol):
    """
    Fetch historical price data from Merolagani.
    """
    all_data = []
    print(f"  Trying Merolagani: {symbol}")
    
    try:
        url = f"https://merolagani.com/CompanyDetail.aspx?symbol={symbol}"
        response = safe_get(url)
        
        if not response or response.status_code != 200:
            print(f"    Merolagani: Connection failed")
            return all_data
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Look for any tables with price data
        tables = soup.find_all('table')
        
        for table in tables:
            rows = table.find_all('tr')
            
            for row in rows:
                cells = row.find_all('td')
                if len(cells) >= 5:
                    texts = [c.get_text(strip=True) for c in cells]
                    
                    date_val = None
                    for text in texts:
                        d = parse_date(text)
                        if d:
                            date_val = d
                            break
                    
                    if not date_val:
                        continue
                    
                    numbers = []
                    for text in texts:
                        n = parse_number(text)
                        if n and n > 0:
                            numbers.append(n)
                    
                    if len(numbers) >= 4:
                        all_data.append({
                            'date': date_val,
                            'open': numbers[0],
                            'high': numbers[1],
                            'low': numbers[2],
                            'close': numbers[3],
                            'volume': int(numbers[4]) if len(numbers) > 4 else 0,
                        })
        
        if all_data:
            print(f"    ✓ Merolagani: {len(all_data)} records")
            
    except Exception as e:
        print(f"    Merolagani error: {e}")
    
    return all_data


def fetch_historical_data(symbol):
    """
    Fetch historical data from multiple sources.
    Returns sorted list of price records (oldest first).
    """
    all_data = {}
    
    # Try NepseAlpha first (most reliable)
    na_data = fetch_nepsealpha_history(symbol)
    for record in na_data:
        if record.get('date') and record.get('close'):
            all_data[record['date']] = record
    
    # If not enough data, try ShareSansar
    if len(all_data) < 50:
        ss_data = fetch_sharesansar_history(symbol)
        for record in ss_data:
            if record.get('date') and record.get('close'):
                if record['date'] not in all_data:
                    all_data[record['date']] = record
    
    # Try Merolagani as last resort
    if len(all_data) < 50:
        ml_data = fetch_merolagani_history(symbol)
        for record in ml_data:
            if record.get('date') and record.get('close'):
                if record['date'] not in all_data:
                    all_data[record['date']] = record
    
    # Sort by date
    sorted_data = sorted(all_data.values(), key=lambda x: x['date'])
    
    # Fill missing OHLC
    for record in sorted_data:
        close = record['close']
        if not record.get('open'):
            record['open'] = close
        if not record.get('high'):
            record['high'] = max(record['open'], close)
        if not record.get('low'):
            record['low'] = min(record['open'], close)
        
        record['high'] = max(record['high'], record['open'], close)
        record['low'] = min(record['low'], record['open'], close)
    
    print(f"  Total: {len(sorted_data)} unique records")
    
    if sorted_data:
        print(f"  Date range: {sorted_data[0]['date']} to {sorted_data[-1]['date']}")
    
    return sorted_data


def fetch_today_all_prices():
    """Fetch today's prices for all stocks."""
    print("Fetching today's market data...")
    all_prices = {}
    
    try:
        url = "https://www.sharesansar.com/today-share-price"
        response = safe_get(url)
        
        if response and response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            table = soup.select_one('table')
            
            if table:
                rows = table.find_all('tr')
                for row in rows:
                    cells = row.find_all('td')
                    if len(cells) >= 6:
                        symbol = cells[1].get_text(strip=True).upper() if len(cells) > 1 else None
                        if symbol and len(symbol) <= 15:
                            all_prices[symbol] = {
                                'symbol': symbol,
                                'date': date.today(),
                                'open': parse_number(cells[2].get_text(strip=True)) if len(cells) > 2 else None,
                                'high': parse_number(cells[3].get_text(strip=True)) if len(cells) > 3 else None,
                                'low': parse_number(cells[4].get_text(strip=True)) if len(cells) > 4 else None,
                                'close': parse_number(cells[5].get_text(strip=True)) if len(cells) > 5 else None,
                                'volume': parse_int(cells[8].get_text(strip=True)) if len(cells) > 8 else 0,
                            }
                
                print(f"  Found {len(all_prices)} stocks")
    except Exception as e:
        print(f"  Error: {e}")
    
    return all_prices


def get_stock_name(symbol):
    """Get stock name from predefined list."""
    return NEPSE_STOCKS.get(symbol.upper(), symbol)


# Comprehensive NEPSE stock list
NEPSE_STOCKS = {
    # Commercial Banks
    'ADBL': 'Agriculture Development Bank Limited',
    'BOKL': 'Bank of Kathmandu Limited',
    'CCBL': 'Century Commercial Bank Limited',
    'CZBIL': 'Citizens Bank International Limited',
    'EBL': 'Everest Bank Limited',
    'GBIME': 'Global IME Bank Limited',
    'HBL': 'Himalayan Bank Limited',
    'KBL': 'Kumari Bank Limited',
    'LBL': 'Laxmi Bank Limited',
    'MBL': 'Machhapuchchhre Bank Limited',
    'MEGA': 'Mega Bank Nepal Limited',
    'NABIL': 'Nabil Bank Limited',
    'NBL': 'Nepal Bank Limited',
    'NCCB': 'Nepal Credit and Commerce Bank Limited',
    'NICA': 'NIC Asia Bank Limited',
    'NIMB': 'Nepal Investment Mega Bank Limited',
    'NMB': 'NMB Bank Limited',
    'PRVU': 'Prabhu Bank Limited',
    'PCBL': 'Prime Commercial Bank Limited',
    'SANIMA': 'Sanima Bank Limited',
    'SBI': 'Nepal SBI Bank Limited',
    'SBL': 'Siddhartha Bank Limited',
    'SCB': 'Standard Chartered Bank Nepal Limited',
    'SRBL': 'Sunrise Bank Limited',
    
    # Development Banks  
    'CORBL': 'Corporate Development Bank Limited',
    'EDBL': 'Excel Development Bank Limited',
    'GBBL': 'Garima Bikas Bank Limited',
    'GRDBL': 'Green Development Bank Limited',
    'JBBL': 'Jyoti Bikas Bank Limited',
    'KSBBL': 'Kamana Sewa Bikas Bank Limited',
    'KRBL': 'Karnali Development Bank Limited',
    'LBBL': 'Lumbini Bikas Bank Limited',
    'MLBL': 'Mahalaxmi Bikas Bank Limited',
    'MNBBL': 'Muktinath Bikas Bank Limited',
    'SADBL': 'Shangrila Development Bank Limited',
    'SHINE': 'Shine Resunga Development Bank Limited',
    'SINDU': 'Sindhu Bikash Bank Limited',
    
    # Finance
    'BFC': 'Best Finance Company Limited',
    'CFCL': 'Central Finance Company Limited',
    'GFCL': 'Goodwill Finance Company Limited',
    'GMFIL': 'Guheshwori Merchant Banking and Finance Limited',
    'GUFL': 'Gurkhas Finance Limited',
    'ICFC': 'ICFC Finance Limited',
    'JFL': 'Janaki Finance Limited',
    'MFIL': 'Manjushree Finance Limited',
    'MPFL': 'Multipurpose Finance Company Limited',
    'PFL': 'Pokhara Finance Limited',
    'PROFL': 'Progressive Finance Limited',
    'RLFL': 'Reliance Finance Limited',
    'SFCL': 'Shree Investment Finance Company Limited',
    'SIFC': 'Samriddhi Finance Company Limited',
    
    # Life Insurance
    'ALICL': 'Asian Life Insurance Company Limited',
    'GLICL': 'Gurans Life Insurance Company Limited',
    'JLI': 'Jyoti Life Insurance Company Limited',
    'LICN': 'Life Insurance Corporation Nepal Limited',
    'NLIC': 'Nepal Life Insurance Company Limited',
    'NLICL': 'National Life Insurance Company Limited',
    'PLIC': 'Prime Life Insurance Company Limited',
    'RLICL': 'Reliable Nepal Life Insurance Limited',
    'SLICL': 'Surya Life Insurance Company Limited',
    'SLI': 'Sun Nepal Life Insurance Company Limited',
    'ULI': 'Union Life Insurance Company Limited',
    
    # Non-Life Insurance
    'AIL': 'Ajod Insurance Limited',
    'EIC': 'Everest Insurance Company Limited',
    'GIC': 'General Insurance Company Nepal Limited',
    'HGI': 'Himalayan General Insurance Company Limited',
    'IGI': 'IME General Insurance Limited',
    'LGIL': 'Lumbini General Insurance Company Limited',
    'NIL': 'Neco Insurance Limited',
    'NLG': 'NLG Insurance Company Limited',
    'PICL': 'Premier Insurance Company Nepal Limited',
    'PRIN': 'Prudential Insurance Company Limited',
    'PIC': 'Prabhu Insurance Limited',
    'RBCL': 'Rastriya Beema Company Limited',
    'SIL': 'Sagarmatha Insurance Company Limited',
    'SICL': 'Shikhar Insurance Company Limited',
    'SGI': 'Sanima GIC Limited',
    'SIC': 'Siddhartha Insurance Company Limited',
    'UIC': 'United Insurance Company Nepal Limited',
    'NRIC': 'Nepal Reinsurance Company Limited',
    
    # Hydropower
    'AHPC': 'Arun Kabeli Power Limited',
    'AKJCL': 'Ankhu Khola Jal Vidhyut Company Limited',
    'AKPL': 'Arun Kabeli Power Limited',
    'API': 'API Power Company Limited',
    'BARUN': 'Barun Hydropower Company Limited',
    'BPCL': 'Butwal Power Company Limited',
    'CHL': 'Chilime Hydropower Company Limited',
    'CHCL': 'Chilime Hydropower Company Limited',
    'DHPL': 'Dibyashwori Hydropower Limited',
    'GHL': 'Ghalemdi Hydro Limited',
    'GLH': 'Galaxy Hydropower Limited',
    'HDHPC': 'Himal Dolakha Hydropower Company Limited',
    'HURJA': 'Himalayan Urja Bikas Company Limited',
    'KPCL': 'Kutheli Bukhari Small Hydropower Limited',
    'LEC': 'Liberty Energy Company Limited',
    'MANDU': 'Mandu Hydropower Limited',
    'MEN': 'Mountain Energy Nepal Limited',
    'MHNL': 'Mountain Hydro Nepal Limited',
    'MKJC': 'Mailung Khola Jal Vidhyut Company Limited',
    'NHPC': 'National Hydropower Company Limited',
    'NHDL': 'Nepal Hydro Developers Limited',
    'NYADI': 'Nyadi Hydropower Limited',
    'PPCL': 'Peoples Power Limited',
    'RADHI': 'Radhi Bidyut Company Limited',
    'RHPL': 'Rairang Hydropower Development Company Limited',
    'RURU': 'Ruru Jalvidhyut Pariyojana Limited',
    'SAHAS': 'Sahas Urja Limited',
    'SHPC': 'Sanjen Jalavidhyut Company Limited',
    'SHEL': 'Singati Hydro Energy Limited',
    'SJCL': 'Sanjen Jalavidhyut Company Limited',
    'SPDL': 'Synergy Power Development Limited',
    'SSHL': 'Samling Power Company Limited',
    'UNHPL': 'Union Hydropower Limited',
    'UMRH': 'Upper Mai Hydropower Limited',
    'UMHL': 'United Modi Hydropower Limited',
    'UPCL': 'Universal Power Company Limited',
    'UPPER': 'Upper Tamakoshi Hydropower Limited',
    'KKHC': 'Khani Khola Hydropower Company Limited',
    
    # Hotels
    'CGH': 'Civil Gorkhali Hotel',
    'OHL': 'Oriental Hotels Limited',
    'SHL': 'Soaltee Hotel Limited',
    'TRH': 'Taragaon Regency Hotel Limited',
    
    # Manufacturing
    'BNT': 'Bottlers Nepal Terai Limited',
    'HDL': 'Himalayan Distillery Limited',
    'NLO': 'Nepal Lube Oil Limited',
    'SHIVM': 'Shivam Cements Limited',
    'UNL': 'Unilever Nepal Limited',
    
    # Microfinance
    'CBBL': 'Chhimek Bikas Bank Limited',
    'CLBSL': 'Civil Laghubitta Bittiya Sanstha Limited',
    'DDBL': 'Deprosc Bikas Bank Limited',
    'FMDBL': 'First Microfinance Development Bank Limited',
    'FOWAD': 'Forward Community Microfinance Bittiya Sanstha Limited',
    'GILB': 'Global IME Laghubitta Bittiya Sanstha Limited',
    'GBLBS': 'Grameen Bikas Laghubitta Bittiya Sanstha Limited',
    'JSLBB': 'Janautthan Samudayic Laghubitta Bittiya Sanstha Limited',
    'LLBS': 'Laxmi Laghubitta Bittiya Sanstha Limited',
    'MERO': 'Mero Microfinance Bittiya Sanstha Limited',
    'MLBSL': 'Mahuli Laghubitta Bittiya Sanstha Limited',
    'NUBL': 'Nirdhan Utthan Laghubitta Bittiya Sanstha Limited',
    'RMDC': 'RMDC Laghubitta Bittiya Sanstha Limited',
    'SMATA': 'Samata Microfinance Bittiya Sanstha Limited',
    'SWBBL': 'Swabalamban Bikas Bank Limited',
    'VLBS': 'Vijaya Laghubitta Bittiya Sanstha Limited',
    'WOMI': 'Womi Microfinance Bittiya Sanstha Limited',
    
    # Others
    'CIT': 'Citizens Investment Trust',
    'ENL': 'Emerging Nepal Limited',
    'HIDCL': 'Hydroelectricity Investment and Development Company Limited',
    'NIFRA': 'Nepal Infrastructure Bank Limited',
    'NTC': 'Nepal Doorsanchar Company Limited',
    'NRN': 'NRN Infrastructure and Development Limited',
}
