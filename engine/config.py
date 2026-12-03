import os
from dotenv import load_dotenv

# Load variables from .env file
load_dotenv()

# ---------------------------------------------------------------------------
# 1. API ENDPOINTS & SECRETS
# ---------------------------------------------------------------------------
API_BASE         = "https://demo-api-capital.backend-capital.com/api/v1"
AI_URL           = os.getenv("AI_URL", "http://127.0.0.1:8000/v1/chat/completions")
AI_MODEL         = os.getenv("AI_MODEL", "deepseek-chat")
DASHBOARD_API    = "http://127.0.0.1:8080/api/trades/log"

TELEGRAM_TOKEN   = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

# ---------------------------------------------------------------------------
# 2. TRADING SETTINGS
# ---------------------------------------------------------------------------
# Parse comma-separated string into a list (e.g., "BTCUSD,EURUSD" -> ['BTCUSD', 'EURUSD'])
EPICS      = [e.strip() for e in os.getenv("CAP_EPIC", "BTCUSD").split(",") if e.strip()]
SIZE       = 0.01
SL_POINTS  = int(os.getenv("SL_POINTS", 200))
TP_POINTS  = int(os.getenv("TP_POINTS", 300))
ADX_MIN    = 15.0
RSI_PERIOD = 14
ADX_PERIOD = 14
CYCLE_S    = 300

# Default to True for safety. Must be explicitly set to 0 to trade real money.
DRY_RUN    = os.getenv("DRY_RUN", "1") == "1"

# ---------------------------------------------------------------------------
# 3. ASSET SPECIFICATIONS
# ---------------------------------------------------------------------------
# Verified point values for position sizing
POINT_VALUE = {
    "BTCUSD": 1.0, 
    "EURUSD": 0.0001, 
    "GBPJPY": 0.01, 
    "GOLD": 0.1, 
    "US100": 1.0
}
TICK_SIZE = {
    "BTCUSD": 0.5, 
    "EURUSD": 0.00001, 
    "GBPJPY": 0.001, 
    "GOLD": 0.01, 
    "US100": 0.1
}

# ---------------------------------------------------------------------------
# 4. EXTERNAL API MAPPINGS
# ---------------------------------------------------------------------------
# Yahoo Finance Tickers
YAHOO_MAP = {
    "BTCUSD": "BTC-USD",
    "EURUSD": "EURUSD=X",
    "GBPJPY": "GBPJPY=X",
    "GOLD": "GC=F",
    "US100": "NQ=F"
}

# Search queries for NewsAPI (prevents irrelevant articles)
NEWS_MAP = {
    "BTCUSD": "Bitcoin price",
    "EURUSD": "EUR USD",
    "GBPJPY": "GBP JPY",
    "GOLD": "Gold price",
    "US100": "Nasdaq 100"
}
