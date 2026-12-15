"""Configuración del bot. Todo se puede cambiar con variables de entorno en Railway."""
import os


def _bool(name: str, default: str) -> bool:
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "si", "sí")


def _list(name: str, default: str) -> list:
    return [x.strip().upper() for x in os.getenv(name, default).split(",") if x.strip()]


# --- Telegram ---
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

# --- Mercado ---
SYMBOLS = _list("SYMBOLS", "BTCUSDT,ETHUSDT,SOLUSDT,XRPUSDT,ADAUSDT,DOGEUSDT")
INTERVAL = "1m"  # La estrategia original usa velas de 1 minuto

# Binance bloquea algunas IPs de datacenter (error 451) en api.binance.com.
# data-api.binance.vision es el endpoint público de datos de mercado y suele funcionar.
BINANCE_URLS = [
    u.strip().rstrip("/")
    for u in os.getenv(
        "BINANCE_URLS",
        "https://data-api.binance.vision,https://api.binance.com,https://api1.binance.com",
    ).split(",")
    if u.strip()
]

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
POLL_SECONDS = int(os.getenv("POLL_SECONDS", "20"))
MIN_CANDLES = int(os.getenv("MIN_CANDLES", "30"))          # mínimo de velas tras el ancla
COOLDOWN_MIN = int(os.getenv("COOLDOWN_MIN", "30"))        # minutos entre señales por par/lado
SEND_STARTUP_MSG = _bool("SEND_STARTUP_MSG", "true")
