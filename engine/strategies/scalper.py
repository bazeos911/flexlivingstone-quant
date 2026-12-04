import logging
import pandas as pd
import time
import numpy as np
import requests

from engine.config import SIZE, DRY_RUN, POINT_VALUE, TICK_SIZE
from engine.execution.trade_manager import send_telegram_alert, log_trade_to_dashboard
from engine.ml_model.predictor import get_ml_probability

log = logging.getLogger("scalper_strategy")

LAST_TRADE_TIME = 0
COOLDOWN_SECONDS = 900 # 15 minutes (aligns with candle timeframe)

def calculate_vwap(df):
    v = df['lastTradedVolume'].fillna(1.0).replace(0, 1.0).astype(float)
    tp = (df['highPrice'] + df['lowPrice'] + df['closePrice']) / 3
    return (tp * v).cumsum() / v.cumsum()

def calculate_ema(series, period):
    return series.ewm(span=period, adjust=False).mean()

def calculate_rsi(series, period=14):
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def calculate_atr(df, period=14):
    high_low = df['highPrice'] - df['lowPrice']
    high_close = np.abs(df['highPrice'] - df['closePrice'].shift())
    low_close = np.abs(df['lowPrice'] - df['closePrice'].shift())
    ranges = pd.concat([high_low, high_close, low_close], axis=1)
    true_range = np.max(ranges, axis=1)
    return true_range.rolling(window=period).mean()

def points_to_price(epic: str, points: float) -> float:
    return points * POINT_VALUE.get(epic, 1.0)

def round_to_tick(epic: str, price: float) -> float:
    tick = TICK_SIZE.get(epic, 0.01)
    return round(price / tick) * tick

def run_scalper_cycle(client):
    global LAST_TRADE_TIME
    EPIC = "BTCUSD"
    log.info(f"⚡ [SCALPER] Analyzing {EPIC} for micro-trends...")

    if time.time() - LAST_TRADE_TIME < COOLDOWN_SECONDS:
        return

    try:
        # SWITCHED TO 15-MINUTE CANDLES
        data = client.get_prices(EPIC, resolution="MINUTE_15", max_n=50)
    except Exception as e:
        log.error(f"❌ [SCALPER] Failed to fetch prices: {e}")
        return

    prices = data.get("prices", [])
    if len(prices) < 30: return

    df = pd.DataFrame(prices)
    
    for col in ("highPrice", "lowPrice", "closePrice"):
        df[col] = df[col].apply(lambda x: x.get('bid') if isinstance(x, dict) else x)
        df[col] = pd.to_numeric(df[col], errors="coerce")
    
    if 'lastTradedVolume' in df.columns:
        df['lastTradedVolume'] = pd.to_numeric(df['lastTradedVolume'], errors="coerce")
    else:
        df['lastTradedVolume'] = 1.0

    df = df.dropna(subset=["highPrice", "lowPrice", "closePrice"]).reset_index(drop=True)
    if len(df) < 30: return

    df['vwap'] = calculate_vwap(df)
    df['ema9'] = calculate_ema(df['closePrice'], 9)
    df['ema21'] = calculate_ema(df['closePrice'], 21)
    df['rsi'] = calculate_rsi(df['closePrice'])
    df['atr'] = calculate_atr(df)
    df['candle_size'] = df['highPrice'] - df['lowPrice']

    current_price = df['closePrice'].iloc[-1]
    current_vwap = df['vwap'].iloc[-1]
    current_ema9 = df['ema9'].iloc[-1]
    current_ema21 = df['ema21'].iloc[-1]

    log.info(f"⚡ [SCALPER 15M] {EPIC} | Price={current_price:.2f} | VWAP={current_vwap:.2f} | EMA9={current_ema9:.2f} | EMA21={current_ema21:.2f}")

    action = "HOLD"
    if current_ema9 > current_ema21 and current_price > current_vwap:
        action = "BUY"
    elif current_ema9 < current_ema21 and current_price < current_vwap:
        action = "SELL"

    if action == "HOLD": return

    prob_up = get_ml_probability(df)
    log.info(f"🧠 [ML MODEL] Probability of next 15m candle going UP: {prob_up*100:.1f}%")

    if action == "BUY" and prob_up < 0.52:
        log.info(f"❌ [ML VETO] Blocked BUY trade. Probability ({prob_up*100:.1f}%) is too low.")
        return
    if action == "SELL" and prob_up > 0.48:
        log.info(f"❌ [ML VETO] Blocked SELL trade. Probability ({prob_up*100:.1f}%) is too high.")
        return

    try:
        open_positions = client.get_positions().get("positions", [])
        if any((p.get("market") or {}).get("epic") == EPIC for p in open_positions):
            log.info(f"⏭️ [SCALPER] Already in a {EPIC} position. Skipping.")
            return
    except Exception: return

    # WIDENED STOPS FOR 15M TIMEFRAME
    SL_POINTS = 150
    TP_POINTS = 300

    sl_dist = points_to_price(EPIC, SL_POINTS)
    tp_dist = points_to_price(EPIC, TP_POINTS)
    stop_level = round_to_tick(EPIC, current_price - sl_dist) if action == "BUY" else round_to_tick(EPIC, current_price + sl_dist)
    profit_level = round_to_tick(EPIC, current_price + tp_dist) if action == "BUY" else round_to_tick(EPIC, current_price - tp_dist)

    log.info(f"🚀 [SCALPER] SIGNAL: {action} {EPIC} | SL={stop_level} TP={profit_level}")

    if DRY_RUN: return

    try:
        resp = client.place_position(EPIC, action, SIZE, stop_level, profit_level)
        log.info(f"   🚀 [SCALPER] ORDER PLACED: {EPIC} {action}")
        LAST_TRADE_TIME = time.time() 
        
        send_telegram_alert(f"⚡ 15M SCALP PLACED\nMarket: {EPIC}\nAction: {action}\nPrice: {current_price}\nML Conf: {prob_up*100:.1f}%")
        log_trade_to_dashboard(EPIC, action, current_price, stop_level, profit_level, f"15M ML Prob: {prob_up*100:.1f}%")
    except Exception as e:
        log.error(f"   ❌ [SCALPER] EXECUTION ERROR: {e}")
