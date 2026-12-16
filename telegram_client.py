import time

import requests

import config

MAX_LEN = 4000  # Telegram admite 4096 caracteres por mensaje


def send(message: str) -> bool:
    if not config.TELEGRAM_TOKEN or not config.TELEGRAM_CHAT_ID:
        print("❌ Faltan TELEGRAM_TOKEN o TELEGRAM_CHAT_ID", flush=True)
        return False
    url = f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/sendMessage"
    try:
        for _ in range(3):
            r = requests.post(
                url,
                json={
                    "chat_id": config.TELEGRAM_CHAT_ID,
                    "text": message,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True,
                },
                timeout=10,
            )
            if r.status_code != 429:
                break
            # Demasiados mensajes: Telegram dice cuánto hay que esperar
            wait = r.json().get("parameters", {}).get("retry_after", 5)
            time.sleep(min(wait, 60) + 1)
        if not r.ok:
            print(f"Error Telegram {r.status_code}: {r.text}", flush=True)
        return r.ok
    except Exception as e:  # noqa: BLE001
        print(f"Error Telegram: {e}", flush=True)
        return False


def send_many(messages: list):
    """Junta varias señales en el menor número posible de mensajes."""
    chunk = ""
    for m in messages:
        if chunk and len(chunk) + len(m) + 2 > MAX_LEN:
            send(chunk)
            chunk = ""
        chunk = f"{chunk}\n\n{m}" if chunk else m
    if chunk:
        send(chunk)
