"""Dades: barres diàries de BTC/USD (Alpaca, públiques) i previsió de TimesFM publicada."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

ALPACA_BARRES = "https://data.alpaca.markets/v1beta3/crypto/us/bars"
PREVISIO_URL = "https://raw.githubusercontent.com/ferranmarsal-dotcom/btc-panell/main/data/forecast.json"
COINBASE_TICKER = "https://api.exchange.coinbase.com/products/BTC-USD/ticker"


def get_json(url: str, params: dict | None = None, headers: dict | None = None, timeout: int = 30):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "SistemaTrading/1.0", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def barres_btc(inici: str = "2021-01-01") -> list[dict]:
    """Barres diàries tancades (UTC), de més antiga a més recent: {data, o, h, l, c}."""
    files, token = [], None
    while True:
        params = {"symbols": "BTC/USD", "timeframe": "1Day", "start": inici + "T00:00:00Z", "limit": 10000}
        if token:
            params["page_token"] = token
        j = get_json(ALPACA_BARRES, params)
        files += j.get("bars", {}).get("BTC/USD", [])
        token = j.get("next_page_token")
        if not token:
            break
    avui = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    barres = [{"data": x["t"][:10], "o": x["o"], "h": x["h"], "l": x["l"], "c": x["c"]} for x in files]
    barres = sorted({b["data"]: b for b in barres}.values(), key=lambda b: b["data"])
    barres = [b for b in barres if b["data"] < avui]      # el dia en curs encara no ha tancat
    if len(barres) < 250:
        raise RuntimeError("Alpaca ha retornat massa poques barres de BTC/USD")
    return barres


def previsio_timesfm(darrera_data: str | None = None) -> dict | None:
    """Previsió diària de TimesFM (la calcula la tasca de GitHub). None si no es pot llegir.

    Afegeix 'antiga': True quan no està feta amb el darrer tancament.
    """
    try:
        fitxer = os.getenv("PREVISIO_FITXER")       # a GitHub es llegeix el fitxer acabat de calcular
        if fitxer and os.path.exists(fitxer):
            with open(fitxer, encoding="utf-8") as fh:
                f = json.load(fh)
        else:
            f = get_json(PREVISIO_URL, timeout=20)
        if not (f.get("point") and f.get("q10") and f.get("q90")):
            return None
        f["antiga"] = bool(darrera_data and f.get("last_close_date") != darrera_data)
        return f
    except (urllib.error.URLError, ValueError, TimeoutError, OSError):
        return None


def preu_actual() -> float | None:
    try:
        return float(get_json(COINBASE_TICKER, timeout=15)["price"])
    except Exception:
        return None
