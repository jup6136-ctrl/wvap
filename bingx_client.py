"""Datos públicos de futuros perpetuos de BingX (no necesita API key)."""
import re
import threading
import time
from typing import List

import requests

import config
from strategy import Candle

# Contratos que no son cripto: acciones, forex, materias primas e índices
TRADFI_PREFIXES = ("NCSK", "NCFX", "NCCO", "NCSI")
RATE_LIMIT_CODES = {100410, 109429}
# Par pausado, offline o no disponible por API: no tiene sentido insistir
UNAVAILABLE_CODES = {109415, 109418, 109419, 109425}

_local = threading.local()
_lock = threading.Lock()
_next_slot = 0.0


class BingXError(RuntimeError):
    def __init__(self, code, msg):
        super().__init__(f"BingX {code}: {msg}")
        self.code = code


def _session() -> requests.Session:
    """Una sesión por hilo."""
    if not hasattr(_local, "session"):
        _local.session = requests.Session()
    return _local.session


def _throttle():
    """Reparte las peticiones de todos los hilos para no pasar de REQUESTS_PER_SECOND."""
    global _next_slot
    while True:
        with _lock:
            now = time.monotonic()
            if now >= _next_slot:
                _next_slot = now + 1.0 / config.REQUESTS_PER_SECOND
                return
            wait = _next_slot - now
        time.sleep(wait)


def _pause(seconds: float):
    """Frena a todos los hilos (BingX avisó de que vamos demasiado rápido)."""
    global _next_slot
    with _lock:
        _next_slot = max(_next_slot, time.monotonic() + seconds)


def _cooldown_from(msg: str) -> float:
    """BingX a veces indica en el mensaje hasta cuándo dura el bloqueo (timestamp en ms)."""
    m = re.search(r"\b1\d{12}\b", msg or "")
    if not m:
        return 10.0
    return min(max(int(m.group()) / 1000 - time.time(), 1.0), 300.0)


def _get(path: str, params: dict = None):
    """GET público con reintentos ante límite de peticiones o fallos de red."""
    last_err = None
    for _ in range(3):
        for base in config.BINGX_URLS:
            _throttle()
            status = None
            try:
                r = _session().get(base + path, params=params, timeout=10)
                status = r.status_code
                if status in (418, 429):
                    _pause(60 if status == 418 else 10)
                    last_err = f"HTTP {status}"
                    break
                body = r.json()
                code = body.get("code")
            except (requests.RequestException, ValueError, AttributeError) as e:
                last_err = f"HTTP {status}" if status else e
                continue  # prueba el dominio de respaldo
            if code == 0:
                return body.get("data")
            msg = body.get("msg", "")
            if code in RATE_LIMIT_CODES:
                _pause(_cooldown_from(msg))
                last_err = f"{code}: {msg}"
                break
            raise BingXError(code, msg)
    raise RuntimeError(f"BingX no responde: {last_err}")


def get_symbols() -> List[str]:
    """Pares a analizar: todos los perpetuos activos (o la lista manual de SYMBOLS)."""
    if config.SYMBOLS != ["ALL"]:
        return [s for s in config.SYMBOLS if s not in config.EXCLUDE]

    contracts = _get("/openApi/swap/v2/quote/contracts") or []
    symbols = [
        c["symbol"]
        for c in contracts
        if int(c.get("status", 0)) == 1
        and c["symbol"].rsplit("-", 1)[-1] in config.QUOTE_ASSETS
    ]
    if not config.INCLUDE_TRADFI:
        symbols = [s for s in symbols if not s.startswith(TRADFI_PREFIXES)]
    if config.MIN_VOLUME_USDT > 0:
        tickers = _get("/openApi/swap/v2/quote/ticker") or []
        volume = {t["symbol"]: float(t.get("quoteVolume") or 0) for t in tickers}
        symbols = [s for s in symbols if volume.get(s, 0) >= config.MIN_VOLUME_USDT]
    return sorted(s for s in symbols if s not in config.EXCLUDE)


def get_prices() -> dict:
    """Último precio de cada perpetuo: {"BTC-USDT": 67000.0, ...}."""
    tickers = _get("/openApi/swap/v2/quote/ticker") or []
    return {t["symbol"]: float(t.get("lastPrice") or 0) for t in tickers}


def get_candles(symbol: str, since_ms: int) -> List[Candle]:
    """Velas de 1m CERRADAS desde since_ms, de la más antigua a la más nueva (máx. 1440)."""
    now_ms = int(time.time() * 1000)
    limit = int((now_ms - since_ms) // 60_000) + 2
    rows = _get(
        "/openApi/swap/v3/quote/klines",
        {"symbol": symbol, "interval": config.INTERVAL, "limit": max(1, min(limit, 1440))},
    ) or []
    out = []
    for r in rows:
        open_ms = int(r["time"])
        close_ms = open_ms + 59_999
        if open_ms < since_ms or close_ms >= now_ms:  # anterior o aún abierta
            continue
        out.append(
            Candle(open_ms, float(r["open"]), float(r["high"]), float(r["low"]),
                   float(r["close"]), float(r["volume"]), close_ms)
        )
    out.sort(key=lambda c: c.open_time)
    return out
