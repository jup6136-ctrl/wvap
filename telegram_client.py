import requests

import config


def send(message: str) -> bool:
    if not config.TELEGRAM_TOKEN or not config.TELEGRAM_CHAT_ID:
        print("❌ Faltan TELEGRAM_TOKEN o TELEGRAM_CHAT_ID", flush=True)
        return False
    url = f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/sendMessage"
    try:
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
        if not r.ok:
            print(f"Error Telegram {r.status_code}: {r.text}", flush=True)
        return r.ok
    except Exception as e:  # noqa: BLE001
        print(f"Error Telegram: {e}", flush=True)
        return False
