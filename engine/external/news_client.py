import logging
import requests
import os
import sys
import xml.etree.ElementTree as ET
import urllib.parse

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from trading_bot.config import NEWS_MAP

log = logging.getLogger("news_client")

NEWS_CACHE = {}

def fetch_rss_headline(epic: str) -> str | None:
    """Fetches free news from Google News RSS (No API key needed, no rate limits)."""
    try:
        query_map = {
            "BTCUSD": "Bitcoin",
            "EURUSD": "EUR/USD",
            "GBPJPY": "GBP/JPY",
            "GOLD": "Gold price",
            "US100": "Nasdaq 100"
        }
        query = query_map.get(epic, epic)
        encoded_query = urllib.parse.quote(query)
        
        url = f"https://news.google.com/rss/search?q={encoded_query}&hl=en-US&gl=US&ceid=US:en"
        
        res = requests.get(url, timeout=10)
        res.raise_for_status()
        
        # Parse the XML
        root = ET.fromstring(res.content)
        items = root.findall(".//item")
        if items:
            return items[0].find("title").text
    except Exception as e:
        log.warning(f"⚠️ Google News RSS failed for {epic}: {e}")
    return None

def fetch_latest_headline(epic: str) -> str | None:
    """FAIL-SAFE: Returns None if all news APIs fail."""
    if os.getenv("HEADLINE_OVERRIDE"): 
        return os.getenv("HEADLINE_OVERRIDE")
    
    if epic in NEWS_CACHE:
        return NEWS_CACHE[epic]

    # 1. Try CryptoPanic (If key exists)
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

    # 2. Try NewsAPI (If key exists)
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

    # 3. Try Yahoo Finance RSS (Free, No limits)
    rss_headline = fetch_rss_headline(epic)
    if rss_headline:
        log.info(f"✅ Using Yahoo Finance RSS for {epic}")
        NEWS_CACHE[epic] = rss_headline
        return rss_headline

    # 4. Fail-Safe
    if epic in NEWS_CACHE:
        return NEWS_CACHE[epic]
        
    log.error(f"❌ NEWS ERROR: All news sources failed for {epic}.")
    return None
