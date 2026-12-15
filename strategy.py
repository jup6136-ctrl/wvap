"""Lógica pura de la estrategia (sin red) para poder testearla."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import sqrt
from typing import List, Optional
from zoneinfo import ZoneInfo

import config


@dataclass
class Candle:
    open_time: int   # ms
    open: float
    high: float
    low: float
    close: float
    volume: float
    close_time: int  # ms


@dataclass
class Level:
    vwap: float
    sd: float

    def band(self, k: float) -> float:
        return self.vwap + k * self.sd


@dataclass
class Signal:
    symbol: str
    side: str            # "SHORT" | "LONG"
    entry: float
    take_profit: float
    stop_loss: float
    vwap: float
    sd: float
    candle_time: int     # ms
    rr: float


def anchor_start_utc(now_utc: datetime) -> datetime:
    """Último ancla (3:00 a.m. ET por defecto) en UTC."""
    tz = ZoneInfo(config.ANCHOR_TZ)
    now_local = now_utc.astimezone(tz)
    anchor = now_local.replace(
        hour=config.ANCHOR_HOUR, minute=config.ANCHOR_MINUTE, second=0, microsecond=0
    )
    if now_local < anchor:
        anchor -= timedelta(days=1)
    return anchor.astimezone(timezone.utc)


def in_window(now_utc: datetime) -> bool:
    if not config.USE_WINDOW:
        return True
    tz = ZoneInfo(config.WINDOW_TZ)
    t = now_utc.astimezone(tz).time()
    sh, sm = map(int, config.WINDOW_START.split(":"))
    eh, em = map(int, config.WINDOW_END.split(":"))
    start = t.replace(hour=sh, minute=sm, second=0, microsecond=0)
    end = t.replace(hour=eh, minute=em, second=0, microsecond=0)
    return start <= t <= end


def compute_levels(candles: List[Candle]) -> List[Level]:
    """VWAP acumulado + desviación estándar ponderada por volumen (como TradingView)."""
    levels: List[Level] = []
    cum_v = cum_pv = cum_pv2 = 0.0
    for c in candles:
        tp = (c.high + c.low + c.close) / 3.0
        cum_v += c.volume
        cum_pv += tp * c.volume
        cum_pv2 += tp * tp * c.volume
        if cum_v <= 0:
            levels.append(Level(tp, 0.0))
            continue
        vwap = cum_pv / cum_v
        var = max(cum_pv2 / cum_v - vwap * vwap, 0.0)
        levels.append(Level(vwap, sqrt(var)))
    return levels


def evaluate(symbol: str, candles: List[Candle]) -> Optional[Signal]:
    """Evalúa la última vela CERRADA. Señal solo si acaba de cruzar la banda (cruce fresco)."""
    if len(candles) < max(config.MIN_CANDLES, 3):
        return None

    levels = compute_levels(candles)
    last, prev = candles[-1], candles[-2]
    lv, lp = levels[-1], levels[-2]
    if lv.sd <= 0 or lp.sd <= 0:
        return None

    k = config.ENTRY_SIGMA
    upper_now, upper_prev = lv.band(k), lp.band(k)
    lower_now, lower_prev = lv.band(-k), lp.band(-k)

    if last.close > upper_now and prev.close <= upper_prev:
        side = "SHORT"
        sl = lv.band(config.SL_SIGMA)
    elif last.close < lower_now and prev.close >= lower_prev:
        side = "LONG"
        sl = lv.band(-config.SL_SIGMA)
    else:
        return None

    entry = last.close
    # Si el precio ya superó el stop, la señal no es operable
    if (side == "SHORT" and entry >= sl) or (side == "LONG" and entry <= sl):
        return None
    tp = lv.vwap
    risk = abs(sl - entry)
    reward = abs(entry - tp)
    rr = reward / risk if risk > 0 else 0.0
    return Signal(symbol, side, entry, tp, sl, lv.vwap, lv.sd, last.open_time, rr)
