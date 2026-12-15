import time
from datetime import datetime
from typing import List

import requests

import config
from strategy import Candle

_session = requests.Session()
_working_url = None


def _get(path: str, params: dict):
    """Prueba cada URL de Binance hasta que una responda (evita bloqueos 451)."""
    global _working_url
    urls = [_working_url] if _working_url else []
    urls += [u for u in config.BINANCE_URLS if u != _working_url]
    last_err = None
    for base in urls:
        try:
            r = _session.get(base + path, params=params, timeout=15)
            if r.status_code in (418, 429):
                time.sleep(5)
            r.raise_for_status()
            _working_url = base
            return r.json()
        except Exception as e:  # noqa: BLE001
            last_err = e
            continue
    raise RuntimeError(f"Binance no responde: {last_err}")


def get_candles_since(symbol: str, start_utc: datetime) -> List[Candle]:
    """Velas de 1m cerradas desde el ancla hasta ahora (pagina de 1000 en 1000)."""
    start_ms = int(start_utc.timestamp() * 1000)
    now_ms = int(time.time() * 1000)
    out: List[Candle] = []

    while True:
        rows = _get(
            "/api/v3/klines",
            {"symbol": symbol, "interval": config.INTERVAL, "startTime": start_ms, "limit": 1000},
        )
        if not rows:
            break
        for r in rows:
            if int(r[6]) > now_ms:  # vela aún abierta -> se ignora
                continue
            out.append(
                Candle(int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[5]), int(r[6]))
            )
        if len(rows) < 1000:
            break
        start_ms = int(rows[-1][0]) + 1
    return out
