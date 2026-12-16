"""Bot de señales VWAP anclado (3:00 a.m. ET) con bandas 0.8σ / 2σ -> Telegram.

Analiza los futuros perpetuos de BingX, una pasada por cada vela de 1m cerrada.
Las velas se piden primero a Binance y, si no responde o no tiene el par, a BingX.
"""
import html
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from math import floor, log10
from zoneinfo import ZoneInfo

import bingx_client
import config
import market
import strategy
import telegram_client

BATCH = 100          # pares por tanda; las señales se envían al terminar cada tanda
WARMUP_MIN = 3       # empieza a cargar velas unos minutos antes de abrir la ventana

last_candle_seen = {}   # symbol -> open_time de la última vela evaluada
last_signal_time = {}   # (symbol, side) -> timestamp de la última señal
paused_until = {}       # symbol -> no volver a pedirlo hasta este momento
last_error_time = 0.0


def fmt_price(p: float) -> str:
    if p >= 1000:
        return f"{p:,.2f}"
    if p >= 1:
        return f"{p:,.4f}"
    if p >= 0.01 or p <= 0:
        return f"{p:.6f}"
    return f"{p:.{5 - floor(log10(p))}f}"  # monedas de precio muy bajo: 6 cifras significativas


def build_message(s: strategy.Signal, source: str) -> str:
    ny = datetime.fromtimestamp(s.candle_time / 1000, tz=timezone.utc).astimezone(ZoneInfo("America/New_York"))
    emoji = "🔴" if s.side == "SHORT" else "🟢"
    dist = abs(s.entry - s.vwap) / s.vwap * 100
    return (
        f"{emoji} <b>{s.side} {s.symbol}</b>\n"
        f"Estrategia: VWAP anclado {config.ANCHOR_HOUR:02d}:{config.ANCHOR_MINUTE:02d} ET · "
        f"banda {config.ENTRY_SIGMA}σ\n\n"
        f"Entrada: <b>${fmt_price(s.entry)}</b>\n"
        f"🎯 TP (VWAP): <b>${fmt_price(s.take_profit)}</b>\n"
        f"🛑 SL ({config.SL_SIGMA}σ): <b>${fmt_price(s.stop_loss)}</b>\n"
        f"R:R ≈ <b>{s.rr:.2f}</b> · Distancia al VWAP: {dist:.2f}%\n\n"
        f"🕒 {ny.strftime('%Y-%m-%d %H:%M')} ET (vela 1m cerrada) · Datos: {source}\n"
        f"⚠️ <i>No es consejo financiero. Opera bajo tu propio riesgo.</i>"
    )


def alert(text: str):
    """Aviso de error por Telegram, máximo 1 por hora para no spamear."""
    global last_error_time
    print(text, flush=True)
    if time.time() - last_error_time > 3600:
        last_error_time = time.time()
        telegram_client.send(f"⚠️ {html.escape(text)}")


def process_symbol(symbol: str, anchor: datetime):
    """Se ejecuta en un hilo: devuelve (exchange usado, señal o None)."""
    source, candles = market.get_candles(symbol, int(anchor.timestamp() * 1000))
    # Solo evaluamos cuando hay una vela cerrada nueva
    if not candles or last_candle_seen.get(symbol) == candles[-1].open_time:
        return source, None
    last_candle_seen[symbol] = candles[-1].open_time
    if time.time() * 1000 - candles[-1].close_time > 180_000:
        return source, None  # datos viejos (mercado cerrado o parado)
    if sum(c.volume > 0 for c in candles) < config.MIN_CANDLES:
        return source, None  # casi sin operaciones: el VWAP no es fiable
    return source, strategy.evaluate(symbol, candles)


def accept(sig: strategy.Signal, now: datetime) -> bool:
    """Filtros de ventana horaria y cooldown."""
    if not strategy.in_window(now):
        return False
    key = (sig.symbol, sig.side)
    if time.time() - last_signal_time.get(key, 0) < config.COOLDOWN_MIN * 60:
        return False
    last_signal_time[key] = time.time()
    return True


def scan(pool: ThreadPoolExecutor, symbols: list, now: datetime):
    """Una pasada por todos los pares."""
    started = time.time()
    anchor = strategy.anchor_start_utc(now)
    todo = [s for s in symbols if paused_until.get(s, 0) <= started]
    sent, errors, last_err, from_binance = 0, 0, "", 0

    for i in range(0, len(todo), BATCH):
        futures = [(s, pool.submit(process_symbol, s, anchor)) for s in todo[i:i + BATCH]]
        signals = []
        for symbol, future in futures:
            try:
                source, sig = future.result()
            except Exception as e:  # noqa: BLE001
                if getattr(e, "code", None) in bingx_client.UNAVAILABLE_CODES:
                    paused_until[symbol] = time.time() + 900  # se reintenta en 15 min
                else:
                    errors, last_err = errors + 1, f"{symbol}: {e}"
                continue
            from_binance += source == "Binance"
            if sig and accept(sig, now):
                signals.append((sig, source))
        if signals:
            telegram_client.send_many([build_message(s, source) for s, source in signals])
            sent += len(signals)
            for s, source in signals:
                print(f"[{s.symbol}] Señal {s.side} @ {s.entry} ({source})", flush=True)

    elapsed = time.time() - started
    print(f"Escaneo: {len(todo)} pares ({from_binance} con Binance), {sent} señales, "
          f"{errors} errores, {elapsed:.0f}s", flush=True)
    if errors:
        print(f"Último error: {last_err}", flush=True)
    if errors > len(todo) * 0.2:
        alert(f"Error en {errors} de {len(todo)} pares. Último: {last_err}")


def is_active(now: datetime) -> bool:
    """¿Estamos en la ventana horaria (o a punto de entrar)?"""
    return strategy.in_window(now) or strategy.in_window(now + timedelta(minutes=WARMUP_MIN))


def startup_message(total: int) -> str:
    window = f"{config.WINDOW_START}-{config.WINDOW_END} ET" if config.USE_WINDOW else "24h"
    scope = "todos los perpetuos" if config.SYMBOLS == ["ALL"] else "lista manual"
    volume = f"\nVolumen 24h mínimo: {config.MIN_VOLUME_USDT:,.0f} USDT" if config.MIN_VOLUME_USDT > 0 else ""
    data = f"Binance ({len(market.binance_pairs)} pares), resto BingX" if market.binance_pairs else "BingX"
    return (
        "🤖 <b>Bot VWAP anclado v2 iniciado</b>\n"
        f"Datos: {data}\n"
        f"Pares: {total} ({scope}){volume}\n"
        f"Ancla: {config.ANCHOR_HOUR:02d}:{config.ANCHOR_MINUTE:02d} ET · "
        f"Bandas: {config.SIGMA_INNER}σ / {config.SIGMA_OUTER}σ\n"
        f"Entrada: banda {config.ENTRY_SIGMA}σ · Ventana: {window}"
    )


def main():
    print("Bot VWAP anclado v2 iniciado...", flush=True)
    symbols, loaded_at, announced = [], 0.0, False
    with ThreadPoolExecutor(max_workers=config.WORKERS) as pool:
        while True:
            started = time.time()

            if not symbols or started - loaded_at > config.SYMBOLS_REFRESH_MIN * 60:
                try:
                    symbols = bingx_client.get_symbols()
                    loaded_at = started
                    print(f"{len(symbols)} pares a analizar", flush=True)
                    market.update(symbols)
                    if config.SEND_STARTUP_MSG and not announced:
                        telegram_client.send(startup_message(len(symbols)))
                        announced = True
                except Exception as e:  # noqa: BLE001  (se sigue con la lista anterior)
                    alert(f"No pude cargar la lista de pares: {e}")

            now = datetime.now(timezone.utc)
            if symbols and is_active(now):
                try:
                    market.update(symbols)
                    scan(pool, symbols, now)
                except Exception as e:  # noqa: BLE001
                    alert(f"Error en el bot: {e}")

            # Siguiente pasada 3 s después de que cierre la próxima vela de 1m
            next_run = (started // 60 + 1) * 60 + 3
            time.sleep(max(0.0, next_run - time.time()))


if __name__ == "__main__":
    main()
