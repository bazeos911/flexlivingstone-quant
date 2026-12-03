import logging
import sys
import os
import time
import pandas as pd
import math

# Add root to path so imports work
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from trading_bot.config import (
    API_BASE, EPICS, SIZE, SL_POINTS, TP_POINTS, ADX_MIN, RSI_PERIOD, 
    ADX_PERIOD, CYCLE_S, DRY_RUN, POINT_VALUE, TICK_SIZE
)
from trading_bot.broker.capital_client import CapitalClient
from trading_bot.indicators.math_layer import compute_rsi, compute_adx
from trading_bot.external.yahoo_client import check_yahoo_trend
from trading_bot.external.ai_client import ask_ai
from trading_bot.external.news_client import fetch_latest_headline
from trading_bot.execution.trade_manager import send_telegram_alert, log_trade_to_dashboard

# Setup Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
log = logging.getLogger("main")

def points_to_price(epic: str, points: float) -> float:
    return points * POINT_VALUE.get(epic, 1.0)

def round_to_tick(epic: str, price: float) -> float:
    tick = TICK_SIZE.get(epic, 0.01)
    return round(price / tick) * tick

def run_cycle(client: CapitalClient):
    log.info(f"--- Starting cycle for markets: {', '.join(EPICS)} ---")
    
    # Gate 1: Fetch open positions
    try:
        open_positions = client.get_positions().get("positions", [])
        open_epics = [(p.get("market") or {}).get("epic") for p in open_positions]
    except Exception as e:
        log.error(f"❌ CAPITAL.COM ERROR: Failed to fetch positions: {e}")
        return

    trades_this_cycle = 0
    
    for current_epic in EPICS:
        time.sleep(2) # Sleep to prevent Yahoo/Broker rate limits
        log.info(f"🔍 Analyzing {current_epic}...")
        
        # Limit: Max 2 trades per cycle to prevent over-exposure
        if trades_this_cycle >= 2:
            log.info("🛑 Max trades per cycle (2) reached. Waiting for next cycle.")
            break

        # Gate 2: Execution Defense (Skip if position exists)
        if current_epic in open_epics:
            log.info(f"   ⏭️ Skipping {current_epic}: Already have an open position.")
            continue

        # Gate 3: Fetch Price Data
        try: 
            data = client.get_prices(current_epic, max_n=100)
        except Exception as e: 
            log.error(f"   ❌ CAPITAL.COM ERROR: get_prices failed: {e}")
            continue

        prices = data.get("prices", [])
        if len(prices) < 50: 
            log.warning(f"   {current_epic} market closed or thin.") 
            continue

        # Process Data
        df = pd.DataFrame(prices)
        for col in ("highPrice", "lowPrice", "closePrice"):
            df[col] = df[col].apply(lambda x: x.get('bid') if isinstance(x, dict) else None)
            df[col] = pd.to_numeric(df[col], errors="coerce")
        df = df.dropna(subset=["highPrice", "lowPrice", "closePrice"]).reset_index(drop=True)
        if len(df) < 60: continue

        # Gate 4: Math Layer (ADX)
        rsi = compute_rsi(df["closePrice"], RSI_PERIOD)
        adx, plus_di, minus_di = compute_adx(df, ADX_PERIOD)
        rsi_now, adx_now = float(rsi.iloc[-1]), float(adx.iloc[-1])
        bid_now = float(prices[-1].get("bid") or df["closePrice"].iloc[-1])
        
        log.info(f"   {current_epic} | RSI={rsi_now:.2f} ADX={adx_now:.2f} bid={bid_now:.5f}")

        if math.isnan(adx_now) or adx_now <= ADX_MIN:
            log.info(f"   ❌ MATH VETO: ADX {adx_now:.2f} <= {ADX_MIN} (choppy). No trade.")
            continue

        # Gate 5: News Layer
        headline = fetch_latest_headline(current_epic)
        if not headline: continue
        
        # Gate 6: AI Layer
        action = ask_ai(headline, current_epic)
        log.info(f"   AI: {current_epic} | '{headline[:60]}...' -> {action}")
        
        if action == "HOLD": continue

        # Gate 7: Math Layer (RSI Veto)
        if action == "BUY" and rsi_now > 75: 
            log.info(f"   ❌ MATH VETO: RSI > 75 blocks BUY.")
            continue
        if action == "SELL" and rsi_now < 25: 
            log.info(f"   ❌ MATH VETO: RSI < 25 blocks SELL.")
            continue

        # Gate 8: Yahoo Finance Confirmation
        if not check_yahoo_trend(current_epic, action):
            continue

        # --- EXECUTION BLOCK ---
        sl_dist = points_to_price(current_epic, SL_POINTS)
        tp_dist = points_to_price(current_epic, TP_POINTS)
        stop_level = round_to_tick(current_epic, bid_now - sl_dist) if action == "BUY" else round_to_tick(current_epic, bid_now + sl_dist)
        profit_level = round_to_tick(current_epic, bid_now + tp_dist) if action == "BUY" else round_to_tick(current_epic, bid_now - tp_dist)

        if DRY_RUN:
            log.info(f"   [DRY_RUN] All gates passed. Would place {action} {current_epic} size={SIZE} SL={stop_level} TP={profit_level}")
            continue

        try:
            resp = client.place_position(current_epic, action, SIZE, stop_level, profit_level)
            log.info(f"   🚀 ORDER PLACED: {current_epic} {action}")
            trades_this_cycle += 1
            
            # Send notifications
            alert_msg = f"🚀 TRADE OPENED\nMarket: {current_epic}\nAction: {action}\nPrice: {bid_now}\nNews: {headline[:50]}..."
            send_telegram_alert(alert_msg)
            log_trade_to_dashboard(current_epic, action, bid_now, stop_level, profit_level, headline)

        except Exception as e: 
            log.error(f"   ❌ CAPITAL.COM EXECUTION ERROR: {e}")

def main():
    log.info("🚀 Starting FlexLivingstone Quant Engine...")
    
    api_key  = os.getenv("CAP_API_KEY")
    email    = os.getenv("CAP_EMAIL")
    password = os.getenv("CAP_PASSWORD")
    
    if not all([api_key, email, password]):
        log.error("❌ Missing CAP_API_KEY / CAP_EMAIL / CAP_PASSWORD.")
        sys.exit(1)

    client = CapitalClient(API_BASE, api_key, email, password)
    
    try:
        client.login()
    except Exception as e:
        log.error(f"❌ Could not log in to Capital.com: {e}")
        sys.exit(1)

    log.info(f"Bot running: epics={EPICS} dry_run={DRY_RUN} cycle={CYCLE_S}s")

    while True:
        try:
            run_cycle(client)
        except KeyboardInterrupt:
            log.info("Interrupted by user")
            return
        except Exception as e:
            log.exception(f"Cycle crashed: {e}")
        time.sleep(CYCLE_S)

if __name__ == "__main__":
    main()
