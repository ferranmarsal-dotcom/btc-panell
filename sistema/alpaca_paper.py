"""Ordres a Alpaca, NOMÉS al compte de paper (simulat).

L'adreça del compte de paper és fixa: aquest mòdul no pot operar amb diner real.
Només actua si al .env hi ha PAPER_TRADING=true i les claus del compte de paper.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

BASE = "https://paper-api.alpaca.markets"     # no canviar: compte simulat
SIMBOL, SIMBOL_POS = "BTC/USD", "BTCUSD"


def _crida(metode: str, cami: str, cos: dict | None = None):
    clau, secret = os.getenv("ALPACA_PAPER_KEY"), os.getenv("ALPACA_PAPER_SECRET")
    if not (clau and secret):
        raise RuntimeError("Falten ALPACA_PAPER_KEY / ALPACA_PAPER_SECRET al .env")
    req = urllib.request.Request(BASE + cami, method=metode,
                                 data=json.dumps(cos).encode() if cos else None,
                                 headers={"APCA-API-KEY-ID": clau, "APCA-API-SECRET-KEY": secret,
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        txt = r.read().decode()
        return json.loads(txt) if txt else {}


def posicio_btc() -> float:
    try:
        return float(_crida("GET", f"/v2/positions/{SIMBOL_POS}").get("qty", 0))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return 0.0
        raise


def ajusta(vol_dins: bool, import_usd: float, simula: bool = True) -> str:
    """Posa el compte de paper d'acord amb la regla: compra si toca ser dins i no hi ha posició,
    tanca la posició si toca ser fora. Amb simula=True només diu què faria."""
    if simula:
        return f"simulació: {'tindria' if vol_dins else 'no tindria'} posició (import {import_usd:,.0f} $)"
    qty = posicio_btc()
    if vol_dins and qty <= 0:
        if import_usd < 1:
            return "paper: import massa petit, no es compra"
        _crida("POST", "/v2/orders", {"symbol": SIMBOL, "notional": f"{import_usd:.2f}", "side": "buy",
                                      "type": "market", "time_in_force": "gtc"})
        return f"paper: compra de {import_usd:,.0f} $ de BTC"
    if not vol_dins and qty > 0:
        _crida("DELETE", f"/v2/positions/{SIMBOL_POS}")
        return f"paper: posició tancada ({qty:g} BTC)"
    return "paper: sense canvis"
