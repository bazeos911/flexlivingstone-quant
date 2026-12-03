import logging
import pandas as pd
import math
import time

from engine.config import (
    EPICS, SIZE, SL_POINTS, TP_POINTS, ADX_MIN, RSI_PERIOD, ADX_PERIOD, 
    DRY_RUN, POINT_VALUE, TICK_SIZE
)
from engine.indicators.math_layer import compute_rsi, compute_adx
from engine.external.yahoo_client import check_yahoo_trend
from engine.external.ai_client import ask_ai
from engine.external.news_client import fetch_latest_headline
from engine.execution.trade_manager import send_telegram_alert, log_trade_to_dashboard

log = logging.getLogger("swing_strategy")

def points_to_price(epic: str, points: float) -> float:
    return points * POINT_VALUE.get(epic, 1.0)

def round_to_tick(epic: str, price: float) -> float:
    tick = TICK_SIZE.get(epic, 0.01)
    return round(price / tick) * tick

def run_swing_cycle(client):
    """Runs one cycle of the Swing Trading Strategy (Non-BTC markets)."""
    log.info(f"--- [SWING] Starting cycle for markets: {', '.join(EPICS)} ---")
    
    try:
        open_positions = client.get_positions().get("positions", [])
        open_epics = [(p.get("market") or {}).get("epic") for p in open_positions]
    except Exception as e:
        log.error(f"❌ CAPITAL.COM ERROR: Failed to fetch positions: {e}")
        return

    trades_this_cycle = 0
    
    for current_epic in EPICS:
        log.info(f"🔍 [SWING] Analyzing {current_epic}...")
        
        if trades_this_cycle >= 2:
            log.info("🛑 Max trades per cycle (2) reached.")
            break

        if current_epic in open_epics:
            log.info(f"   ⏭️ Skipping {current_epic}: Already have an open position.")
            continue

        try: 
            data = client.get_prices(current_epic, max_n=100)
        except Exception as e: 
            log.error(f"   ❌ CAPITAL.COM ERROR: get_prices failed: {e}")
            continue

        prices = data.get("prices", [])
        if len(prices) < 50: 
            log.warning(f"   {current_epic} market closed or thin.") 
            continue

        df = pd.DataFrame(prices)
        for col in ("highPrice", "lowPrice", "closePrice"):
            df[col] = df[col].apply(lambda x: x.get('bid') if isinstance(x, dict) else None)
            df[col] = pd.to_numeric(df[col], errors="coerce")
        df = df.dropna(subset=["highPrice", "lowPrice", "closePrice"]).reset_index(drop=True)
        if len(df) < 60: continue

        rsi = compute_rsi(df["closePrice"], RSI_PERIOD)
        adx, plus_di, minus_di = compute_adx(df, ADX_PERIOD)
        rsi_now, adx_now = float(rsi.iloc[-1]), float(adx.iloc[-1])
        bid_now = float(prices[-1].get("bid") or df["closePrice"].iloc[-1])
        
        log.info(f"   {current_epic} | RSI={rsi_now:.2f} ADX={adx_now:.2f} bid={bid_now:.5f}")

        if math.isnan(adx_now) or adx_now <= ADX_MIN:
            log.info(f"   ❌ MATH VETO: ADX {adx_now:.2f} <= {ADX_MIN} (choppy).")
            continue

        headline = fetch_latest_headline(current_epic)
        if not headline: continue
        
        action = ask_ai(headline, current_epic)
        log.info(f"   AI: {current_epic} | '{headline[:60]}...' -> {action}")
        
        if action == "HOLD": continue

        if action == "BUY" and rsi_now > 75: 
            log.info(f"   ❌ MATH VETO: RSI > 75 blocks BUY.")
            continue
        if action == "SELL" and rsi_now < 25: 
            log.info(f"   ❌ MATH VETO: RSI < 25 blocks SELL.")
            continue

        if not check_yahoo_trend(current_epic, action):
            continue

        sl_dist = points_to_price(current_epic, SL_POINTS)
        tp_dist = points_to_price(current_epic, TP_POINTS)
        stop_level = round_to_tick(current_epic, bid_now - sl_dist) if action == "BUY" else round_to_tick(current_epic, bid_now + sl_dist)
        profit_level = round_to_tick(current_epic, bid_now + tp_dist) if action == "BUY" else round_to_tick(current_epic, bid_now - tp_dist)

        if DRY_RUN:
            log.info(f"   [SWING DRY_RUN] Would place {action} {current_epic} SL={stop_level} TP={profit_level}")
            continue

        try:
            resp = client.place_position(current_epic, action, SIZE, stop_level, profit_level)
            log.info(f"   🚀 [SWING] ORDER PLACED: {current_epic} {action}")
            trades_this_cycle += 1
            
            send_telegram_alert(f"🚀 SWING TRADE\nMarket: {current_epic}\nAction: {action}\nPrice: {bid_now}")
            log_trade_to_dashboard(current_epic, action, bid_now, stop_level, profit_level, headline)

        except Exception as e: 
            log.error(f"   ❌ EXECUTION ERROR: {e}")
