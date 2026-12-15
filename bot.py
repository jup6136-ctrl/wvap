"""Bot de señales VWAP anclado (3:00 a.m. ET) con bandas 0.8σ / 2σ -> Telegram."""
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import binance_client
import config
import strategy
import telegram_client

last_candle_seen = {}   # symbol -> open_time de la última vela evaluada
last_signal_time = {}   # (symbol, side) -> timestamp de la última señal
last_error_time = 0.0


def fmt_price(p: float) -> str:
    if p >= 1000:
        return f"{p:,.2f}"
    if p >= 1:
        return f"{p:,.4f}"
    return f"{p:.6f}"


def build_message(s: strategy.Signal) -> str:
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
        f"🕒 {ny.strftime('%Y-%m-%d %H:%M')} ET (vela 1m cerrada)\n"
        f"⚠️ <i>No es consejo financiero. Opera bajo tu propio riesgo.</i>"
    )


def process_symbol(symbol: str, anchor: datetime, now: datetime):
    candles = binance_client.get_candles_since(symbol, anchor)
    if not candles:
        return
    # Solo evaluamos cuando hay una vela cerrada nueva
    if last_candle_seen.get(symbol) == candles[-1].open_time:
        return
    last_candle_seen[symbol] = candles[-1].open_time

    sig = strategy.evaluate(symbol, candles)
    if not sig:
        return
    if not strategy.in_window(now):
        print(f"[{symbol}] {sig.side} fuera de ventana horaria, ignorada", flush=True)
        return

    key = (symbol, sig.side)
    if time.time() - last_signal_time.get(key, 0) < config.COOLDOWN_MIN * 60:
        print(f"[{symbol}] {sig.side} en cooldown, ignorada", flush=True)
        return

    last_signal_time[key] = time.time()
    telegram_client.send(build_message(sig))
    print(f"[{symbol}] Señal {sig.side} enviada @ {sig.entry}", flush=True)


def main():
    print("Bot VWAP anclado iniciado...", flush=True)
    if config.SEND_STARTUP_MSG:
        window = (
            f"{config.WINDOW_START}-{config.WINDOW_END} ET" if config.USE_WINDOW else "24h"
        )
        telegram_client.send(
            "🤖 <b>Bot VWAP anclado iniciado</b>\n"
            f"Pares: {', '.join(config.SYMBOLS)}\n"
            f"Ancla: {config.ANCHOR_HOUR:02d}:{config.ANCHOR_MINUTE:02d} ET · "
            f"Bandas: {config.SIGMA_INNER}σ / {config.SIGMA_OUTER}σ\n"
            f"Entrada: banda {config.ENTRY_SIGMA}σ · Ventana: {window}"
        )

    global last_error_time
    while True:
        now = datetime.now(timezone.utc)
        anchor = strategy.anchor_start_utc(now)
        for symbol in config.SYMBOLS:
            try:
                process_symbol(symbol, anchor, now)
            except Exception as e:  # noqa: BLE001
                print(f"Error en {symbol}: {e}", flush=True)
                # Máximo 1 aviso de error por hora para no spamear
                if time.time() - last_error_time > 3600:
                    last_error_time = time.time()
                    telegram_client.send(f"⚠️ Error en el bot ({symbol}): {e}")
        time.sleep(config.POLL_SECONDS)


if __name__ == "__main__":
    main()
