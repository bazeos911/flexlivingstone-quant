import json
import logging
import requests
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from trading_bot.config import AI_URL, AI_MODEL

log = logging.getLogger("ai_client")

AI_SYSTEM_PROMPT = (
    "You are a news sentiment classifier for a trading bot. "
    "Read the headline and classify the likely short-term price impact for the specific market. "
    "Return ONLY a JSON object with a single key 'action' whose value is 'BUY', 'SELL', or 'HOLD'. "
    "HOLD = neutral, ambiguous, speculation, or insufficient information. Do not output prose."
)

def ask_ai(headline: str, epic: str, timeout: float = 15.0) -> str:
    """FAIL-SAFE: Returns HOLD if AI fails to respond or times out."""
    payload = {
        "model": AI_MODEL,
        "messages": [
            {"role": "system", "content": AI_SYSTEM_PROMPT},
            {"role": "user",   "content": f"Market: {epic}\nHeadline: {headline}"},
        ],
        "temperature": 0.0,
        "response_format": {"type": "json_object"},
    }
    
    try:
        try:
            r = requests.post(AI_URL, json=payload, timeout=timeout)
            r.raise_for_status()
        except requests.HTTPError:
            # Retry without response_format if the gateway rejects it
            payload.pop("response_format", None)
            r = requests.post(AI_URL, json=payload, timeout=timeout)
            r.raise_for_status()
            
        content = r.json()["choices"][0]["message"]["content"]
    except Exception as e:
        log.error(f"❌ AI GATEWAY ERROR: {e}. Blocking trade.")
        return "HOLD"

    try:
        action = str(json.loads(content).get("action", "HOLD")).upper()
    except json.JSONDecodeError:
        s, e = content.find("{"), content.rfind("}")
        if s == -1 or e <= s: 
            log.error(f"❌ AI returned invalid JSON.")
            return "HOLD"
        try: 
            action = str(json.loads(content[s:e + 1]).get("action", "HOLD")).upper()
        except Exception: 
            return "HOLD"

    if action not in {"BUY", "SELL", "HOLD"}:
        return "HOLD"
        
    return action
