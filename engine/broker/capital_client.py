import logging
import time
import requests
from typing import Optional

log = logging.getLogger("capital_client")

class CapitalClient:
    """Isolated client for interacting with the Capital.com API."""
    
    def __init__(self, base_url: str, api_key: str, email: str, password: str):
        self.base_url = base_url.rstrip("/")
        self.api_key  = api_key
        self.email    = email
        self.password = password
        self.http     = requests.Session()
        self.cst: Optional[str] = None
        self.token: Optional[str] = None

    def login(self) -> None:
        """Authenticate and store session tokens."""
        r = self.http.post(
            f"{self.base_url}/session",
            headers={"X-CAP-API-KEY": self.api_key, "Content-Type": "application/json"},
            json={"identifier": self.email, "password": self.password},
            timeout=15,
        )
        r.raise_for_status()
        self.cst   = r.headers.get("CST")
        self.token = r.headers.get("X-SECURITY-TOKEN")
        if not self.cst or not self.token:
            raise RuntimeError("Login succeeded but CST / X-SECURITY-TOKEN missing")
        log.info("✅ Logged in to Capital.com")

    def _h(self) -> dict:
        """Return the required headers for authenticated requests."""
        return {
            "X-CAP-API-KEY": self.api_key,
            "CST": self.cst,
            "X-SECURITY-TOKEN": self.token,
            "Content-Type": "application/json",
        }

    def _req(self, method: str, path: str, **kw) -> requests.Response:
        """Centralized request handler with 401 re-login and 429 rate-limit handling."""
        url = f"{self.base_url}{path}"
        r = self.http.request(method, url, headers=self._h(), timeout=20, **kw)
        
        # Session expired
        if r.status_code == 401:
            log.warning("⚠️ Session expired. Re-authenticating...")
            self.login()
            r = self.http.request(method, url, headers=self._h(), timeout=20, **kw)
            
        # Rate limit
        if r.status_code == 429:
            log.warning("⚠️ Rate limited. Sleeping for 10 seconds...")
            time.sleep(10)
            return self._req(method, path, **kw)
            
        r.raise_for_status()
        return r

    def get_prices(self, epic: str, resolution: str = "MINUTE_15", max_n: int = 100) -> dict:
        """Fetch recent candles for an asset."""
        return self._req(
            "GET", f"/prices/{epic}",
            params={"resolution": resolution, "max": max_n},
        ).json()

    def get_positions(self) -> dict:
        """Fetch all currently open positions."""
        return self._req("GET", "/positions").json()

    def place_position(self, epic: str, direction: str, size: float,
                       stop_level: float, profit_level: float) -> dict:
        """Place a market order with SL and TP."""
        body = {
            "epic": epic,
            "direction": direction,
            "size": size,
            "guaranteedStop": False,
            "forceOpen": False,
            "stopLevel": stop_level,
            "profitLevel": profit_level,
        }
        try:
            return self._req("POST", "/positions", json=body).json()
        except requests.HTTPError as e:
            log.error(f"CAPITAL.COM REJECTED ORDER: {e.response.text}")
            raise e
