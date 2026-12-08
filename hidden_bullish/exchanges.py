"""Public market-data clients for Binance and MEXC spot (no API key needed)."""
from __future__ import annotations

import time

import requests

# api.binance.com is geo-blocked in some regions; data-api.binance.vision serves the same public data.
BINANCE_HOSTS = ["https://api.binance.com", "https://data-api.binance.vision"]
MEXC_HOSTS = ["https://api.mexc.com"]


class Exchange:
    name = ""
    hosts: list[str] = []
    interval = "1h"

    def __init__(self) -> None:
        self.http = requests.Session()
        self.host: str | None = None

    def _get(self, path: str, params: dict | None = None):
        hosts = [self.host] if self.host else self.hosts
        err: Exception | None = None
        for host in hosts:
            for attempt in range(3):
                try:
                    r = self.http.get(host + path, params=params, timeout=15)
                    if r.status_code in (429, 418):
                        time.sleep(1.5 * (attempt + 1))
                        continue
                    r.raise_for_status()
                    self.host = host
                    return r.json()
                except (requests.RequestException, ValueError) as e:
                    err = e
                    time.sleep(0.5)
        raise RuntimeError(f"{self.name}: {path} failed: {err}")

    def symbols(self, quote: str, min_quote_volume: float) -> list[str]:
        raise NotImplementedError

    def candles(self, symbol: str, limit: int, include_open: bool) -> tuple[list[float], list[float]]:
        """Return (lows, closes), oldest first. The still-forming candle is dropped unless include_open."""
        rows = self._get("/api/v3/klines", {"symbol": symbol, "interval": self.interval, "limit": limit + 1})
        if not include_open and rows:
            rows = rows[:-1]
        return [float(r[3]) for r in rows], [float(r[4]) for r in rows]


class Binance(Exchange):
    name = "Binance"
    hosts = BINANCE_HOSTS
    interval = "1h"

    def symbols(self, quote: str, min_quote_volume: float) -> list[str]:
        info = self._get("/api/v3/exchangeInfo")
        ok = {s["symbol"] for s in info["symbols"]
              if s["status"] == "TRADING" and s["quoteAsset"] == quote and s.get("isSpotTradingAllowed", True)}
        out = []
        for t in self._get("/api/v3/ticker/24hr"):
            if t["symbol"] in ok and float(t["quoteVolume"]) >= min_quote_volume:
                out.append(t["symbol"])
        return sorted(out)


class Mexc(Exchange):
    name = "MEXC"
    hosts = MEXC_HOSTS
    interval = "60m"

    def symbols(self, quote: str, min_quote_volume: float) -> list[str]:
        info = self._get("/api/v3/exchangeInfo")
        ok = {s["symbol"] for s in info["symbols"]
              if str(s.get("status")) in ("1", "ENABLED") and s["quoteAsset"] == quote
              and s.get("isSpotTradingAllowed", True)}
        out = []
        for t in self._get("/api/v3/ticker/24hr"):
            if t["symbol"] in ok and float(t.get("quoteVolume") or 0) >= min_quote_volume:
                out.append(t["symbol"])
        return sorted(out)


ALL = {"binance": Binance, "mexc": Mexc}
