import logging
import requests
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from trading_bot.config import NEWS_MAP

log = logging.getLogger("news_client")

# Cache to save API calls
NEWS_CACHE = {}

def fetch_latest_headline(epic: str) -> str | None:
    """FAIL-SAFE: Returns None if all news APIs fail."""
    if os.getenv("HEADLINE_OVERRIDE"): 
        return os.getenv("HEADLINE_OVERRIDE")
    
    # Check cache first
    if epic in NEWS_CACHE:
        return NEWS_CACHE[epic]

    # 1. Try CryptoPanic (Best for Crypto)
    cryptopanic_key = os.getenv("CRYPTOPANIC_KEY")
    if cryptopanic_key and ("BTC" in epic or "ETH" in epic):
        try:
            currency = epic.replace("USD", "")
            url = f"https://cryptopanic.com/api/developer/v2/posts/?auth_token={cryptopanic_key}&currencies={currency}&public=true"
            res = requests.get(url, timeout=10)
            res.raise_for_status()
            data = res.json()
            if data.get("results"): 
                headline = data["results"][0]["title"]
                NEWS_CACHE[epic] = headline
                return headline
        except Exception as e:
            log.warning(f"⚠️ CryptoPanic API failed: {e}")

    # 2. Try NewsAPI (Best for Forex/Indices/Commodities)
    newsapi_key = os.getenv("NEWSAPI_KEY")
    if newsapi_key:
        try:
            query = NEWS_MAP.get(epic, epic.replace("USD", ""))
            url = f"https://newsapi.org/v2/everything?q={query}&sortBy=publishedAt&language=en&searchIn=title&apiKey={newsapi_key}"
            res = requests.get(url, timeout=10)
            res.raise_for_status()
            data = res.json()
            if data.get("articles"): 
                headline = data["articles"][0]["title"]
                NEWS_CACHE[epic] = headline
                return headline
        except Exception as e:
            log.warning(f"⚠️ NewsAPI failed: {e}")

    # 3. Fail-Safe Fallback
    if epic in NEWS_CACHE:
        log.warning(f"⚠️ NEWS API LIMIT: Using cached headline for {epic}.")
        return NEWS_CACHE[epic]
        
    log.error(f"❌ NEWS ERROR: All news APIs failed for {epic}. Blocking trade.")
    return None
