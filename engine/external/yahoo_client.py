import logging
import yfinance as yf

from engine.config import YAHOO_MAP

log = logging.getLogger("yahoo_client")

def check_yahoo_trend(epic: str, action: str) -> bool:
    ticker = YAHOO_MAP.get(epic)
    if not ticker: return False
    try:
        df = yf.download(ticker, period="2d", interval="15m", progress=False)
        if df.empty: return False
        close_prices = df['Close'].squeeze().dropna()
        if len(close_prices) < 20: return False
        sma20 = close_prices.rolling(window=20).mean().iloc[-1]
        current_price = close_prices.iloc[-1]
        if action == "BUY" and current_price > sma20: return True
        if action == "SELL" and current_price < sma20: return True
        return False
    except Exception as e:
        log.error(f"YAHOO CRITICAL ERROR: {e}")
        return False
