import logging
import yfinance as yf
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from trading_bot.config import YAHOO_MAP

log = logging.getLogger("yahoo_client")

def check_yahoo_trend(epic: str, action: str) -> bool:
    """
    FAIL-SAFE: Returns False if Yahoo fails to confirm. 
    If action is BUY, price must be above 20 SMA. If SELL, below.
    """
    ticker = YAHOO_MAP.get(epic)
    if not ticker: 
        log.error(f"❌ No Yahoo ticker mapped for {epic}. Blocking trade.")
        return False
        
    try:
        df = yf.download(ticker, period="2d", interval="15m", progress=False)
        if df.empty: 
            log.error(f"❌ Yahoo returned no data for {ticker}. Blocking trade.")
            return False
            
        # The .squeeze() prevents the "ambiguous truth value" error
        close_prices = df['Close'].squeeze().dropna()
        if len(close_prices) < 20: 
            log.error(f"❌ Not enough data for {ticker} SMA. Blocking trade.")
            return False
            
        sma20 = close_prices.rolling(window=20).mean().iloc[-1]
        current_price = close_prices.iloc[-1]
        
        if action == "BUY" and current_price > sma20:
            log.info(f"✅ YAHOO CONFIRM: {ticker} Uptrend (Price > SMA20)")
            return True
        elif action == "SELL" and current_price < sma20:
            log.info(f"✅ YAHOO CONFIRM: {ticker} Downtrend (Price < SMA20)")
            return True
        else:
            log.info(f"❌ YAHOO VETO: {ticker} trend contradicts {action} signal.")
            return False
            
    except Exception as e:
        log.error(f"❌ YAHOO CRITICAL ERROR: {e}. Blocking trade for safety.")
        return False
