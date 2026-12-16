# Bot de señales VWAP anclado → Telegram (Binance + BingX)

Implementa la estrategia del post de @EGarlandTrader sobre **todos los futuros perpetuos USDT de BingX**:

- **VWAP anclado a las 3:00 a.m. ET** (se reinicia cada día).
- **Bandas de desviación estándar** a 0.8σ y 2σ, velas de **1 minuto**.
- **Entrada de reversión a la media**: cuando una vela de 1m cierra *fuera* de la banda
  (cruce nuevo desde dentro), envía señal **SHORT** si salió por arriba o **LONG** si salió por abajo.
- **TP** = VWAP · **SL** = banda 3σ (configurable).
- Solo opera en la **ventana 8:30–11:00 ET** (configurable, se puede desactivar).
- La lista de pares se recarga sola cada hora. Las señales simultáneas llegan agrupadas.
- Las velas se piden primero a **Binance** (spot). Si Binance no responde, no tiene el par o su precio
  no coincide con el de BingX, se usan las de **BingX**. Cada señal indica de dónde salieron los datos.
- Usa datos públicos: no necesita API keys.

> ⚠️ La estrategia original es para futuros NQ. En cripto (24/7) el comportamiento es distinto.
> Haz backtesting y prueba en demo antes de usar dinero real. No es consejo financiero.

## Actualizar el bot que ya tienes en Railway

1. Descomprime el ZIP.
2. En GitHub, abre tu repo → **Add file → Upload files** → arrastra **los archivos** (no la carpeta)
   → **Commit changes**. Deben quedar en la raíz, junto al `bot.py` antiguo, que se sobrescribe.
3. Railway se redespliega solo. En Telegram debe llegar **"Bot VWAP anclado v2 iniciado"**.
   Si no llega, Railway sigue con los archivos antiguos: revisa la pestaña **Deployments**.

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
3. Railway usa el `Procfile` (`worker: python bot.py`). Al arrancar recibirás un mensaje en Telegram
   con el número de pares.

No necesita puerto ni dominio: es un *worker*.

## Variables opcionales

| Variable | Por defecto | Descripción |
|---|---|---|
| `SYMBOLS` | ALL | Todos los perpetuos de BingX, o una lista: `BTC-USDT,ETH-USDT` |
| `USE_BINANCE` | true | `false` = velas solo de BingX |
| `BINANCE_URLS` | data-api.binance.vision,... | Endpoints de Binance |
| `EXCLUDE` | (vacío) | Pares a ignorar |
| `MIN_VOLUME_USDT` | 0 | Volumen mínimo en 24h (ej. `5000000`). 0 = sin filtro |
| `INCLUDE_TRADFI` | true | Incluir acciones, forex, materias primas e índices |
| `QUOTE_ASSETS` | USDT | Añade `USDC` si también quieres esos pares |
| `ENTRY_SIGMA` | 2.0 | Banda que dispara la señal (usa 0.8 para más señales) |
| `SL_SIGMA` | 3.0 | Stop loss en σ (debe ser mayor que `ENTRY_SIGMA`) |
| `USE_WINDOW` | true | Limitar a la ventana horaria |
| `WINDOW_START` / `WINDOW_END` | 08:30 / 11:00 | Hora de Nueva York |
| `COOLDOWN_MIN` | 30 | Minutos entre señales del mismo par y lado |
| `MIN_CANDLES` | 30 | Velas con volumen necesarias tras el ancla |
| `ANCHOR_HOUR` / `ANCHOR_MINUTE` | 3 / 0 | Hora del ancla (ET) |
| `REQUESTS_PER_SECOND` | 20 | Velocidad de consulta a BingX |
| `WORKERS` | 20 | Descargas en paralelo |
| `SYMBOLS_REFRESH_MIN` | 60 | Cada cuánto se recarga la lista de pares |

En los logs verás `Escaneo: N pares, ... Xs`. Si pasa de 60 s se saltan velas: sube
`MIN_VOLUME_USDT` para analizar menos pares.

## Probar en local

```bash
pip install -r requirements.txt
export TELEGRAM_TOKEN=... TELEGRAM_CHAT_ID=...
python bot.py
```
