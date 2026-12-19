"""Avís per Telegram. Les credencials es llegeixen del .env; aquí no se'n desa cap."""
from __future__ import annotations

import json
import os
import urllib.request


def envia(text: str) -> bool:
    token, xat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not (token and xat):
        return False
    dades = json.dumps({"chat_id": xat, "text": text, "disable_web_page_preview": True}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=dades,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return bool(json.load(r).get("ok"))
    except Exception as e:  # no ha d'aturar l'execució diària
        print(f"Telegram: no s'ha pogut enviar ({type(e).__name__})")
        return False
