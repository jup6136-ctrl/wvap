# Bot de señales VWAP anclado → Telegram

Implementa la estrategia del post de @EGarlandTrader sobre cripto (Binance):

- **VWAP anclado a las 3:00 a.m. ET** (se reinicia cada día).
- **Bandas de desviación estándar** a 0.8σ y 2σ, velas de **1 minuto**.
- **Entrada de reversión a la media**: cuando una vela de 1m cierra *fuera* de la banda
  (cruce nuevo desde dentro), envía señal **SHORT** si salió por arriba o **LONG** si salió por abajo.
- **TP** = VWAP · **SL** = banda 3σ (configurable).
- Solo opera en la **ventana 8:30–11:00 ET** (configurable, se puede desactivar).

> ⚠️ La estrategia original es para futuros NQ. En cripto (24/7) el comportamiento es distinto.
> Haz backtesting y prueba en demo antes de usar dinero real. No es consejo financiero.

## 1. Crear el bot de Telegram

1. En Telegram habla con **@BotFather** → `/newbot` → copia el **token**.
2. Escríbele cualquier mensaje a tu bot (o añádelo a un grupo).
3. Abre `https://api.telegram.org/bot<TU_TOKEN>/getUpdates` y copia el `chat.id`.

## 2. Subir a GitHub

```bash
git init
git add .
git commit -m "VWAP bot"
git branch -M main
git remote add origin https://github.com/TU_USUARIO/vwap-bot.git
git push -u origin main
```

## 3. Desplegar en Railway

1. Railway → **New Project → Deploy from GitHub repo** → elige el repo.
2. Pestaña **Variables** y añade:
   - `TELEGRAM_TOKEN`
   - `TELEGRAM_CHAT_ID`
3. Railway usa el `Procfile` (`worker: python bot.py`). Al arrancar recibirás un mensaje en Telegram.

No necesita puerto ni dominio: es un *worker*.

## Variables opcionales

| Variable | Por defecto | Descripción |
|---|---|---|
| `SYMBOLS` | BTCUSDT,ETHUSDT,SOLUSDT,XRPUSDT,ADAUSDT,DOGEUSDT | Pares de Binance |
| `ENTRY_SIGMA` | 2.0 | Banda que dispara la señal (usa 0.8 para más señales) |
| `SL_SIGMA` | 3.0 | Stop loss en σ (debe ser mayor que `ENTRY_SIGMA`) |
| `USE_WINDOW` | true | Limitar a la ventana horaria |
| `WINDOW_START` / `WINDOW_END` | 08:30 / 11:00 | Hora de Nueva York |
| `COOLDOWN_MIN` | 30 | Minutos entre señales del mismo par y lado |
| `POLL_SECONDS` | 20 | Frecuencia de consulta |
| `ANCHOR_HOUR` / `ANCHOR_MINUTE` | 3 / 0 | Hora del ancla (ET) |
| `BINANCE_URLS` | data-api.binance.vision,... | Endpoints (si uno está bloqueado prueba el siguiente) |

## Probar en local

```bash
pip install -r requirements.txt
export TELEGRAM_TOKEN=... TELEGRAM_CHAT_ID=...
python bot.py
python tests/test_strategy.py   # tests de la lógica
```
