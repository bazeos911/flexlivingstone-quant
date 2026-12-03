import logging
import requests
import os
import xml.etree.ElementTree as ET
import urllib.parse

from engine.config import NEWS_MAP

log = logging.getLogger("news_client")
NEWS_CACHE = {}

def fetch_rss_headline(epic: str) -> str | None:
    try:
        query = NEWS_MAP.get(epic, epic)
        encoded_query = urllib.parse.quote(query)
        url = f"https://news.google.com/rss/search?q={encoded_query}&hl=en-US&gl=US&ceid=US:en"
        res = requests.get(url, timeout=10)
        res.raise_for_status()
        root = ET.fromstring(res.content)
        items = root.findall(".//item")
        if items: return items[0].find("title").text
    except Exception: pass
    return None

def fetch_latest_headline(epic: str) -> str | None:
    if os.getenv("HEADLINE_OVERRIDE"): return os.getenv("HEADLINE_OVERRIDE")
    if epic in NEWS_CACHE: return NEWS_CACHE[epic]

    cryptopanic_key = os.getenv("CRYPTOPANIC_KEY")
    if cryptopanic_key and ("BTC" in epic or "ETH" in epic):
        try:
            currency = epic.replace("USD", "")
            url = f"https://cryptopanic.com/api/developer/v2/posts/?auth_token={cryptopanic_key}&currencies={currency}&public=true"
            res = requests.get(url, timeout=10)
            data = res.json()
            if data.get("results"):
                NEWS_CACHE[epic] = data["results"][0]["title"]
                return NEWS_CACHE[epic]
        except Exception: pass

    newsapi_key = os.getenv("NEWSAPI_KEY")
    if newsapi_key:
        try:
            query = NEWS_MAP.get(epic, epic.replace("USD", ""))
            url = f"https://newsapi.org/v2/everything?q={query}&sortBy=publishedAt&language=en&searchIn=title&apiKey={newsapi_key}"
            res = requests.get(url, timeout=10)
            data = res.json()
            if data.get("articles"):
                NEWS_CACHE[epic] = data["articles"][0]["title"]
                return NEWS_CACHE[epic]
        except Exception: pass

    rss_headline = fetch_rss_headline(epic)
    if rss_headline:
        NEWS_CACHE[epic] = rss_headline
        return rss_headline

    if epic in NEWS_CACHE: return NEWS_CACHE[epic]
    return None
