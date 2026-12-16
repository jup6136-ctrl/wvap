"""Configuración del bot. Todo se puede cambiar con variables de entorno en Railway."""
import os


def _bool(name: str, default: str) -> bool:
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "si", "sí")


def _list(name: str, default: str) -> list:
    return [x.strip().upper() for x in os.getenv(name, default).split(",") if x.strip()]


def _pair(symbol: str) -> str:
    """Admite el formato antiguo de Binance: BTCUSDT -> BTC-USDT (formato BingX)."""
    if "-" not in symbol:
        for quote in ("USDT", "USDC"):
            if symbol.endswith(quote) and len(symbol) > len(quote):
                return f"{symbol[:-len(quote)]}-{quote}"
    return symbol


# --- Telegram ---
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

# --- Mercado: futuros perpetuos de BingX ---
# ALL = todos los perpetuos activos. También acepta una lista: BTC-USDT,ETH-USDT
SYMBOLS = [_pair(s) for s in _list("SYMBOLS", "ALL")] or ["ALL"]
EXCLUDE = {_pair(s) for s in _list("EXCLUDE", "")}
QUOTE_ASSETS = _list("QUOTE_ASSETS", "USDT")
INCLUDE_TRADFI = _bool("INCLUDE_TRADFI", "true")   # acciones, forex, materias primas (NC...)
MIN_VOLUME_USDT = float(os.getenv("MIN_VOLUME_USDT", "0"))  # volumen 24h mínimo; 0 = sin filtro
SYMBOLS_REFRESH_MIN = int(os.getenv("SYMBOLS_REFRESH_MIN", "60"))  # recarga la lista de pares
INTERVAL = "1m"  # La estrategia original usa velas de 1 minuto

# Las velas se piden primero a Binance; si no responde o no tiene el par, a BingX.
USE_BINANCE = _bool("USE_BINANCE", "true")  # false = solo BingX
BINANCE_URLS = [
    u.strip().rstrip("/")
    for u in os.getenv(
        "BINANCE_URLS",
        "https://data-api.binance.vision,https://api.binance.com,https://api1.binance.com",
    ).split(",")
    if u.strip()
]

# .pro es el dominio de respaldo de BingX si falla la red con .com
BINGX_URLS = [
    u.strip().rstrip("/")
    for u in os.getenv("BINGX_URLS", "https://open-api.bingx.com,https://open-api.bingx.pro").split(",")
    if u.strip()
]
# BingX documenta 500 peticiones / 10 s por IP para datos de mercado. Usamos menos de la mitad.
REQUESTS_PER_SECOND = float(os.getenv("REQUESTS_PER_SECOND", "20"))
WORKERS = int(os.getenv("WORKERS", "20"))  # descargas en paralelo

# --- VWAP anclado ---
ANCHOR_TZ = os.getenv("ANCHOR_TZ", "America/New_York")
ANCHOR_HOUR = int(os.getenv("ANCHOR_HOUR", "3"))      # 3:00 a.m. ET
ANCHOR_MINUTE = int(os.getenv("ANCHOR_MINUTE", "0"))

# --- Bandas (desviaciones estándar) ---
SIGMA_INNER = float(os.getenv("SIGMA_INNER", "0.8"))
SIGMA_OUTER = float(os.getenv("SIGMA_OUTER", "2.0"))

# Banda que dispara la señal: 2.0 = banda exterior (menos señales, más extremas)
#                             0.8 = banda interior (más señales)
ENTRY_SIGMA = float(os.getenv("ENTRY_SIGMA", "2.0"))
# Stop loss en desviaciones estándar (debe ser > ENTRY_SIGMA)
SL_SIGMA = float(os.getenv("SL_SIGMA", "3.0"))
# Take profit: el VWAP (reversión a la media)

# --- Ventana horaria (hora de Nueva York) ---
USE_WINDOW = _bool("USE_WINDOW", "true")
WINDOW_START = os.getenv("WINDOW_START", "08:30")
WINDOW_END = os.getenv("WINDOW_END", "11:00")
WINDOW_TZ = os.getenv("WINDOW_TZ", "America/New_York")

# --- Control ---
MIN_CANDLES = int(os.getenv("MIN_CANDLES", "30"))          # mínimo de velas tras el ancla
COOLDOWN_MIN = int(os.getenv("COOLDOWN_MIN", "30"))        # minutos entre señales por par/lado
SEND_STARTUP_MSG = _bool("SEND_STARTUP_MSG", "true")
