import logging
import requests
import time
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from trading_bot.config import TELEGRAM_TOKEN, TELEGRAM_CHAT_ID, DASHBOARD_API

log = logging.getLogger("trade_manager")

def send_telegram_alert(message: str):
    """Sends a message to the configured Telegram chat."""
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        log.warning("⚠️ Telegram token or chat ID missing. Skipping alert.")
        return
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": message}, timeout=5)
    except Exception as e:
        log.error(f"❌ Telegram alert failed: {e}")

def log_trade_to_dashboard(epic: str, action: str, bid_now: float, 
                           stop_level: float, profit_level: float, headline: str):
    """Saves the trade to the FastAPI Dashboard Database."""
    memory_data = {
        "bot_name": "Multi_Asset_Bot",
        "epic": epic,
        "direction": action,
        "price": bid_now,
        "stop_level": stop_level,
        "profit_level": profit_level,
        "headline": headline,
        "ai_action": action,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
    }
    try:
        requests.post(DASHBOARD_API, json=memory_data, timeout=5)
    except Exception as e:
        log.error(f"❌ Failed to save to dashboard DB: {e}")
