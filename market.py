"""De dónde salen las velas: primero Binance y, si no responde (o no tiene el par), BingX."""
import threading
import time

import binance_client
import bingx_client
import config

CLIENTS = {"Binance": binance_client, "BingX": bingx_client}
MAX_PRICE_GAP = 0.03   # si el precio difiere más de un 3 %, probablemente es otra moneda
MAX_FAILURES = 10      # fallos seguidos de Binance antes de dejar de insistir
RETRY_AFTER = 600      # segundos solo con BingX antes de volver a probar Binance

binance_pairs = set()  # pares (formato BingX) que se pueden pedir a Binance
_cache = {}            # symbol -> (exchange, velas cerradas desde el ancla)
_next_check = 0.0
_failures = 0
_binance_down_until = 0.0
_lock = threading.Lock()


def update(symbols: list):
    """Cada hora (cada 10 min si falla) revisa qué pares puede servir Binance."""
    global binance_pairs, _next_check
    if not config.USE_BINANCE or time.time() < _next_check:
        return
    try:
        binance = binance_client.get_prices()
        bingx = bingx_client.get_prices()
    except Exception as e:  # noqa: BLE001
        _next_check = time.time() + RETRY_AFTER
        print(f"No pude consultar precios ({e}). Sigo con BingX donde haga falta.", flush=True)
        return
    pairs = set()
    for s in symbols:
        price, reference = binance.get(s.replace("-", "")), bingx.get(s)
        if price and reference and abs(price - reference) / reference <= MAX_PRICE_GAP:
            pairs.add(s)
    binance_pairs = pairs
    _next_check = time.time() + 3600
    print(f"Datos: {len(pairs)} pares con Binance, {len(symbols) - len(pairs)} con BingX", flush=True)


def _load(exchange: str, symbol: str, anchor_ms: int):
    """Velas desde el ancla. La primera vez baja todo; después solo lo nuevo."""
    cached_from, candles = _cache.get(symbol, (None, []))
    if cached_from != exchange:
        candles = []  # no se mezclan exchanges: el volumen de cada uno es distinto
    candles = [c for c in candles if c.open_time >= anchor_ms]
    since_ms = candles[-2].open_time if len(candles) > 1 else anchor_ms  # repasa las 2 últimas
    merged = {c.open_time: c for c in candles}
    for c in CLIENTS[exchange].get_candles(symbol, since_ms):
        if c.open_time >= anchor_ms:
            merged[c.open_time] = c
    candles = [merged[t] for t in sorted(merged)]
    _cache[symbol] = (exchange, candles)
    return candles


def _binance_failed(symbol: str, error: Exception):
    global _failures, _binance_down_until
    status = getattr(error, "status", None)
    with _lock:
        if status == 400:  # Binance no reconoce este par
            binance_pairs.discard(symbol)
            return
        if time.time() < _binance_down_until:
            return
        _failures += 1
        if _failures >= MAX_FAILURES or status in (418, 429, 451):
            _binance_down_until = time.time() + RETRY_AFTER
            _failures = 0
            print(f"{error}. Uso BingX durante {RETRY_AFTER // 60} min.", flush=True)


def get_candles(symbol: str, anchor_ms: int):
    """Devuelve (exchange, velas)."""
    global _failures
    if symbol in binance_pairs and time.time() >= _binance_down_until:
        try:
            candles = _load("Binance", symbol, anchor_ms)
            _failures = 0
            last = candles[-1].close_time if candles else anchor_ms
            if time.time() * 1000 - last <= 180_000:
                return "Binance", candles
            binance_pairs.discard(symbol)  # par parado en Binance
        except Exception as e:  # noqa: BLE001
            _binance_failed(symbol, e)
    return "BingX", _load("BingX", symbol, anchor_ms)
