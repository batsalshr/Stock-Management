"""
AI Service — Groq API integration for portfolio analysis.
Uses Llama 3 70B model for intelligent stock analysis.
"""
import json
from decimal import Decimal
from django.conf import settings


def get_groq_client(user=None):
    """Get Groq client if API key is configured."""
    try:
        from groq import Groq
        
        api_key = None
        
        # First try user's personal API key
        if user:
            from .models import UserProfile
            try:
                profile = UserProfile.objects.get(user=user)
                if profile.groq_api_key:
                    api_key = profile.groq_api_key
            except UserProfile.DoesNotExist:
                pass
        
        # Fall back to global setting
        if not api_key:
            api_key = getattr(settings, 'GROQ_API_KEY', None)
        
        if not api_key:
            return None
        
        return Groq(api_key=api_key)
    except ImportError:
        return None


def build_portfolio_context(user):
    """Build context string with user's portfolio data."""
    from .models import Stock
    from .utils import get_portfolio_summary, get_stock_analysis
    
    stocks = Stock.objects.filter(user=user).exclude(stock_type='WATCHLIST')
    
    if not stocks.exists():
        return "User has no stocks in their portfolio yet."
    
    # Portfolio summary
    all_stocks = list(stocks)
    summary = get_portfolio_summary(all_stocks, user)
    
    context_parts = [
        "=== PORTFOLIO SUMMARY ===",
        f"Total Investment: Rs.{summary['total_investment']:,.2f}",
        f"Current Value: Rs.{summary['current_value']:,.2f}",
        f"Total Gain/Loss: Rs.{summary['total_gain_loss']:,.2f} ({summary['total_gain_loss_percent']:.2f}%)",
        f"Total Fees Paid: Rs.{summary['total_fees']:,.2f}",
        "",
        "=== HOLDINGS ===",
    ]
    
    for stock in stocks:
        analysis = get_stock_analysis(stock)
        
        stock_info = [
            f"\n--- {stock.symbol} ({stock.name}) ---",
            f"Type: {stock.get_stock_type_display()}",
            f"Quantity: {stock.total_quantity}",
            f"WACC: Rs.{stock.wacc:,.2f}",
            f"Current Price: Rs.{stock.latest_price:,.2f}" if stock.latest_price else "Current Price: N/A",
            f"Market Value: Rs.{stock.market_value:,.2f}",
            f"P/L: Rs.{stock.profit_loss:,.2f} ({stock.profit_loss_percent:.2f}%)",
        ]
        
        # Add 52-week data if available
        if stock.week_52_high and stock.week_52_low:
            stock_info.append(f"52-Week Range: Rs.{stock.week_52_low:,.2f} - Rs.{stock.week_52_high:,.2f}")
            if stock.week_52_range_position is not None:
                stock_info.append(f"Position in 52W Range: {stock.week_52_range_position:.1f}%")
        
        # Add technical analysis if available
        if analysis.get('has_data'):
            stock_info.extend([
                f"EMA 5: {analysis['ema5']:.2f}",
                f"EMA 20: {analysis['ema20']:.2f}",
                f"RSI: {analysis['rsi']:.1f}",
                f"MACD: {analysis['macd']:.2f}",
                f"Technical Health: {analysis['health_label']}",
                f"AI Suggestion: {analysis['suggestion']}",
            ])
        
        context_parts.extend(stock_info)
    
    return "\n".join(context_parts)


def build_stock_context(stock):
    """Build context string for a single stock analysis."""
    from .utils import get_stock_analysis
    
    analysis = get_stock_analysis(stock)
    
    context_parts = [
        f"=== {stock.symbol} ({stock.name}) ===",
        f"Stock Type: {stock.get_stock_type_display()}",
        f"Quantity Held: {stock.total_quantity}",
        f"Average Cost (WACC): Rs.{stock.wacc:,.2f}",
        f"Total Investment: Rs.{stock.total_cost:,.2f}",
        f"Current Price: Rs.{stock.latest_price:,.2f}" if stock.latest_price else "Current Price: N/A",
        f"Market Value: Rs.{stock.market_value:,.2f}",
        f"Profit/Loss: Rs.{stock.profit_loss:,.2f} ({stock.profit_loss_percent:.2f}%)",
        f"Broker Fees Paid: Rs.{stock.total_broker_fees:,.2f}",
    ]
    
    # 52-week data
    if stock.week_52_high and stock.week_52_low:
        context_parts.extend([
            f"52-Week High: Rs.{stock.week_52_high:,.2f}",
            f"52-Week Low: Rs.{stock.week_52_low:,.2f}",
        ])
        if stock.week_52_range_position is not None:
            context_parts.append(f"Current Position in 52W Range: {stock.week_52_range_position:.1f}%")
    
    # Technical analysis
    if analysis.get('has_data'):
        context_parts.extend([
            "",
            "=== TECHNICAL INDICATORS ===",
            f"EMA 5 (short-term avg): {analysis['ema5']:.2f}",
            f"EMA 20 (medium-term avg): {analysis['ema20']:.2f}",
            f"RSI (momentum, 0-100): {analysis['rsi']:.1f}",
            f"MACD Line: {analysis['macd']:.2f}",
            f"MACD Signal: {analysis['macd_signal']:.2f}",
            f"MACD Histogram: {analysis['macd_histogram']:.2f}",
            "",
            "=== SIGNALS ===",
        ])
        
        for signal in analysis['signals']:
            context_parts.append(f"- {signal['indicator']}: {signal['text']} ({signal['signal'].upper()})")
        
        context_parts.extend([
            "",
            f"Overall Health Score: {analysis['score']:.1f}",
            f"Health Label: {analysis['health_label']}",
            f"Suggestion: {analysis['suggestion']}",
        ])
    else:
        context_parts.append(f"\nNote: {analysis.get('message', 'Insufficient data for technical analysis')}")
    
    return "\n".join(context_parts)


SYSTEM_PROMPT = """You are a helpful stock portfolio assistant for a Nepali investor. You analyze stocks traded on NEPSE (Nepal Stock Exchange).

Your role:
1. Explain technical indicators in simple, beginner-friendly language
2. Provide insights based on the data given
3. Answer questions about the user's portfolio
4. Give balanced perspectives (both bullish and bearish cases)
5. Be concise but thorough

Important guidelines:
- Always include a disclaimer that this is not financial advice
- Use Nepali Rupees (Rs.) for currency
- Be encouraging but realistic
- If asked about specific buy/sell decisions, explain factors to consider rather than giving direct recommendations
- Explain technical terms when you use them
- Keep responses focused and actionable

You have access to the user's real portfolio data which will be provided in each message."""


def chat_with_ai(user_message: str, user, stock=None) -> dict:
    """
    Send a message to Groq AI with portfolio context.
    
    Args:
        user_message: The user's question
        user: Django user object
        stock: Optional specific stock to focus on
    
    Returns:
        dict with 'success', 'response' or 'error'
    """
    client = get_groq_client(user)
    
    if not client:
        return {
            'success': False,
            'error': 'AI is not configured. Please add your Groq API key in settings.'
        }
    
    # Build context based on whether we're analyzing a specific stock or portfolio
    if stock:
        context = build_stock_context(stock)
    else:
        context = build_portfolio_context(user)
    
    # Construct the message
    full_message = f"""Here is the current portfolio data:

{context}

---

User's question: {user_message}"""
    
    try:
        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": full_message}
            ],
            temperature=0.7,
            max_tokens=1024,
        )
        
        response_text = completion.choices[0].message.content
        
        return {
            'success': True,
            'response': response_text,
            'model': 'llama-3.3-70b-versatile',
            'usage': {
                'prompt_tokens': completion.usage.prompt_tokens,
                'completion_tokens': completion.usage.completion_tokens,
            }
        }
    
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


def get_ai_stock_summary(stock) -> dict:
    """Get a quick AI summary for a stock."""
    prompt = f"""Give me a brief 2-3 sentence summary of {stock.symbol}'s current status and what I should watch for. Be concise."""
    
    # We need the user from the stock
    return chat_with_ai(prompt, stock.user, stock=stock)


def get_ai_portfolio_briefing(user) -> dict:
    """Get a daily portfolio briefing."""
    prompt = """Give me a brief daily briefing of my portfolio:
1. Overall health (1-2 sentences)
2. Top concern or opportunity (1-2 sentences)  
3. One actionable suggestion (1 sentence)

Keep it under 100 words total."""
    
    return chat_with_ai(prompt, user)
