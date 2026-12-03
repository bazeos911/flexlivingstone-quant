import logging
import pandas as pd

from engine.config import SIZE, DRY_RUN, POINT_VALUE, TICK_SIZE
from engine.execution.trade_manager import send_telegram_alert, log_trade_to_dashboard

log = logging.getLogger("scalper_strategy")

def calculate_vwap(df):
    """Calculates Volume Weighted Average Price safely."""
    # Fallback to 1.0 if volume is missing or zero
    v = df['lastTradedVolume'].fillna(1.0).replace(0, 1.0).astype(float)
    tp = (df['highPrice'] + df['lowPrice'] + df['closePrice']) / 3
    return (tp * v).cumsum() / v.cumsum()

def calculate_ema(series, period):
    """Calculates Exponential Moving Average."""
    return series.ewm(span=period, adjust=False).mean()

def points_to_price(epic: str, points: float) -> float:
    return points * POINT_VALUE.get(epic, 1.0)

def round_to_tick(epic: str, price: float) -> float:
    tick = TICK_SIZE.get(epic, 0.01)
    return round(price / tick) * tick

def run_scalper_cycle(client):
    """Runs one cycle of the Scalper Strategy. Focuses ONLY on BTCUSD."""
    EPIC = "BTCUSD"
    log.info(f"⚡ [SCALPER] Analyzing {EPIC} for micro-trends...")

    # 1. Fetch the last 50 candles
    try:
        data = client.get_prices(EPIC, resolution="MINUTE", max_n=50)
    except Exception as e:
        log.error(f"❌ [SCALPER] Failed to fetch prices: {e}")
        return

    prices = data.get("prices", [])
    if len(prices) < 20:
        log.warning("⚠️ [SCALPER] Not enough data for BTCUSD.")
        return

    df = pd.DataFrame(prices)
    
    # Extract dict values for prices and volume
    for col in ("highPrice", "lowPrice", "closePrice"):
        df[col] = df[col].apply(lambda x: x.get('bid') if isinstance(x, dict) else x)
        df[col] = pd.to_numeric(df[col], errors="coerce")
    
    # Handle lastTradedVolume separately
    if 'lastTradedVolume' in df.columns:
        df['lastTradedVolume'] = pd.to_numeric(df['lastTradedVolume'], errors="coerce")
    else:
        df['lastTradedVolume'] = 1.0

    df = df.dropna(subset=["highPrice", "lowPrice", "closePrice"]).reset_index(drop=True)
    if len(df) < 20: return

    # 2. Fast Indicators
    df['vwap'] = calculate_vwap(df)
    df['ema9'] = calculate_ema(df['closePrice'], 9)
    df['ema21'] = calculate_ema(df['closePrice'], 21)

    current_price = df['closePrice'].iloc[-1]
    current_vwap = df['vwap'].iloc[-1]
    current_ema9 = df['ema9'].iloc[-1]
    current_ema21 = df['ema21'].iloc[-1]

    log.info(f"⚡ [SCALPER] {EPIC} | Price={current_price:.2f} | VWAP={current_vwap:.2f} | EMA9={current_ema9:.2f} | EMA21={current_ema21:.2f}")

    # 3. Strategy Logic
    action = "HOLD"
    if current_ema9 > current_ema21 and current_price > current_vwap:
        action = "BUY"
    elif current_ema9 < current_ema21 and current_price < current_vwap:
        action = "SELL"

    if action == "HOLD":
        return

    # 4. Execution Defense (Already in trade?)
    try:
        open_positions = client.get_positions().get("positions", [])
        if any((p.get("market") or {}).get("epic") == EPIC for p in open_positions):
            log.info(f"⏭️ [SCALPER] Already in a {EPIC} position. Skipping.")
            return
    except Exception:
        return

    # 5. Execution
    # For scalping, we use tighter SL and TP (50 points SL, 100 points TP)
    SL_POINTS = 50
    TP_POINTS = 100

    sl_dist = points_to_price(EPIC, SL_POINTS)
    tp_dist = points_to_price(EPIC, TP_POINTS)
    stop_level = round_to_tick(EPIC, current_price - sl_dist) if action == "BUY" else round_to_tick(EPIC, current_price + sl_dist)
    profit_level = round_to_tick(EPIC, current_price + tp_dist) if action == "BUY" else round_to_tick(EPIC, current_price - tp_dist)

    log.info(f"🚀 [SCALPER] SIGNAL: {action} {EPIC} | SL={stop_level} TP={profit_level}")

    if DRY_RUN:
        log.info(f"   [SCALPER DRY_RUN] Would place {action} {EPIC}")
        return

    try:
        resp = client.place_position(EPIC, action, SIZE, stop_level, profit_level)
        log.info(f"   🚀 [SCALPER] ORDER PLACED: {EPIC} {action} | {resp.get('dealReference')}")
        
        send_telegram_alert(f"⚡ SCALP TRADE\nMarket: {EPIC}\nAction: {action}\nPrice: {current_price}")
        log_trade_to_dashboard(EPIC, action, current_price, stop_level, profit_level, "VWAP/EMA Scalp")
    except Exception as e:
        log.error(f"   ❌ [SCALPER] EXECUTION ERROR: {e}")
