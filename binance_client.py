"""Datos públicos de Binance spot (no necesita API key)."""
import threading
import time
from typing import List

import requests

import config
from strategy import Candle

_local = threading.local()
_working_url = None


class BinanceError(RuntimeError):
    def __init__(self, status, msg):
        super().__init__(f"Binance: {msg}")
        self.status = status


def _get(path: str, params: dict = None):
    """Prueba cada URL de Binance hasta que una responda (evita bloqueos 451)."""
    global _working_url
    if not hasattr(_local, "session"):
        _local.session = requests.Session()
    urls = [_working_url] if _working_url else []
    urls += [u for u in config.BINANCE_URLS if u != _working_url]
    status, last_err = None, None
    for base in urls:
        status = None
        try:
            r = _local.session.get(base + path, params=params, timeout=5)
            status = r.status_code
            if status in (400, 418, 429):
                last_err = f"HTTP {status}"
                break  # otra URL no lo arregla (y en 418/429 empeora el bloqueo)
            r.raise_for_status()
            data = r.json()
            _working_url = base
            return data
        except (requests.RequestException, ValueError) as e:
            last_err = f"HTTP {status}" if status else e
    raise BinanceError(status, last_err)


def get_prices() -> dict:
    """Último precio de cada par: {"BTCUSDT": 67000.0, ...}."""
    return {t["symbol"]: float(t["price"]) for t in _get("/api/v3/ticker/price")}


def get_candles(symbol: str, since_ms: int) -> List[Candle]:
    """Velas de 1m CERRADAS desde since_ms. `symbol` en formato BingX (BTC-USDT)."""
    pair = symbol.replace("-", "")
    now_ms = int(time.time() * 1000)
    out: List[Candle] = []
    while True:
        rows = _get(
            "/api/v3/klines",
            {"symbol": pair, "interval": config.INTERVAL, "startTime": since_ms, "limit": 1000},
        )
        for r in rows:
            if int(r[6]) < now_ms:  # vela aún abierta -> se ignora
                out.append(Candle(int(r[0]), float(r[1]), float(r[2]), float(r[3]),
                                  float(r[4]), float(r[5]), int(r[6])))
        if len(rows) < 1000:
            return out
        since_ms = int(rows[-1][0]) + 1
