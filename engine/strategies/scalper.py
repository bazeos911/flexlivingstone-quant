import logging
import pandas as pd
import time

log = logging.getLogger("scalper_strategy")

def calculate_vwap(df):
    """Calculates Volume Weighted Average Price."""
    v = df['volume'].astype(float)
    tp = (df['highPrice'] + df['lowPrice'] + df['closePrice']) / 3
    return (tp * v).cumsum() / v.cumsum()

def calculate_ema(series, period):
    """Calculates Exponential Moving Average."""
    return series.ewm(span=period, adjust=False).mean()

def run_scalper_cycle(client):
    """
    Runs one cycle of the Scalper Strategy.
    Focuses ONLY on BTCUSD.
    """
    EPIC = "BTCUSD"
    log.info(f"⚡ [SCALPER] Analyzing {EPIC} for micro-trends...")

    # 1. Fetch the last 50 candles (fast timeframe)
    try:
        # We use MINUTE_1 for scalping (1-minute candles)
        data = client.get_prices(EPIC, resolution="MINUTE_1", max_n=50)
    except Exception as e:
        log.error(f"❌ [SCALPER] Failed to fetch prices: {e}")
        return

    prices = data.get("prices", [])
    if len(prices) < 20:
        log.warning("⚠️ [SCALPER] Not enough data for BTCUSD.")
        return

    df = pd.DataFrame(prices)
    
    # Safely extract bid prices
    for col in ("highPrice", "lowPrice", "closePrice", "volume"):
        if col in df.columns:
            df[col] = df[col].apply(lambda x: x.get('bid') if isinstance(x, dict) else x)
            df[col] = pd.to_numeric(df[col], errors="coerce")
    
    df = df.dropna(subset=["highPrice", "lowPrice", "closePrice"]).reset_index(drop=True)
    
    if len(df) < 20: return

    # 2. Calculate Fast Indicators
    df['vwap'] = calculate_vwap(df)
    df['ema9'] = calculate_ema(df['closePrice'], 9)
    df['ema21'] = calculate_ema(df['closePrice'], 21)

    # 3. Get the latest values
    current_price = df['closePrice'].iloc[-1]
    current_vwap = df['vwap'].iloc[-1]
    current_ema9 = df['ema9'].iloc[-1]
    current_ema21 = df['ema21'].iloc[-1]

    log.info(f"⚡ [SCALPER] {EPIC} | Price={current_price:.2f} | VWAP={current_vwap:.2f} | EMA9={current_ema9:.2f} | EMA21={current_ema21:.2f}")

    # 4. The Scalping Logic (EMA Crossover + VWAP confirmation)
    action = "HOLD"
    
    # BUY Signal: EMA9 crosses above EMA21 AND Price is above VWAP
    if current_ema9 > current_ema21 and current_price > current_vwap:
        action = "BUY"
    
    # SELL Signal: EMA9 crosses below EMA21 AND Price is below VWAP
    elif current_ema9 < current_ema21 and current_price < current_vwap:
        action = "SELL"

    if action == "HOLD":
        log.info("⚡ [SCALPER] No clear micro-trend. HOLD.")
        return

    # 5. Execution Defense (Are we already in a BTC trade?)
    try:
        open_positions = client.get_positions().get("positions", [])
        if any((p.get("market") or {}).get("epic") == EPIC for p in open_positions):
            log.info(f"⏭️ [SCALPER] Already in a {EPIC} position. Skipping.")
            return
    except Exception as e:
        log.error(f"❌ [SCALPER] Failed to check positions: {e}")
        return

    # 6. Execute the Trade
    log.info(f"🚀 [SCALPER] SIGNAL: {action} {EPIC}")
