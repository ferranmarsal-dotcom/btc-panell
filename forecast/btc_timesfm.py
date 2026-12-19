#!/usr/bin/env python3
"""Mòdul TimesFM per a Bitcoin (BTC/USD) del sistema de trading.

Fa tres coses:
  1. Descarrega les barres diàries de BTC/USD d'Alpaca (dades cripto públiques).
  2. Preveu els propers N dies amb TimesFM 2.5: corba central + bandes q10–q90.
  3. Desa un gràfic PNG i un JSON amb el senyal (LONG/SHORT/FLAT) per al motor
     de decisió de Claude. Opcionalment l'envia pel bot de Telegram.

Ús:
  python btc_timesfm.py                       # previsió a 7 dies
  python btc_timesfm.py --horizon 14 --telegram
  python btc_timesfm.py --backtest            # validació walk-forward amb BTC real

Des del sistema:
  from btc_timesfm import BTCForecaster
  btc = BTCForecaster(horizon=7)              # carrega el model un sol cop
  res = btc.run()                             # dict amb el senyal; res["chart"] = ruta PNG

Variables d'entorn opcionals: ALPACA_API_KEY, ALPACA_SECRET_KEY (no calen per a
cripto), TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tfm_core import Forecaster, SignalRules, Q_IDX  # noqa: E402

ALPACA_URL = "https://data.alpaca.markets/v1beta3/crypto/us/bars"
SYMBOL = "BTC/USD"

# BTC és molt més volàtil que una acció: llindars més amplis que els per defecte.
BTC_RULES = SignalRules(min_expected_return=0.02, min_agreement=0.7, max_band_width=0.35)


# --------------------------------------------------------------------------
# Dades
# --------------------------------------------------------------------------
def fetch_btc_daily(start: str = "2021-01-01", end: str | None = None) -> pd.DataFrame:
    """Barres diàries de BTC/USD (UTC). Exclou el dia en curs, que encara no ha tancat."""
    headers = {}
    if os.getenv("ALPACA_API_KEY"):
        headers = {"APCA-API-KEY-ID": os.environ["ALPACA_API_KEY"],
                   "APCA-API-SECRET-KEY": os.environ.get("ALPACA_SECRET_KEY", "")}
    params = {"symbols": SYMBOL, "timeframe": "1Day", "limit": 10000,
              "start": f"{start}T00:00:00Z"}
    if end:
        params["end"] = f"{end}T00:00:00Z"
    rows, token = [], None
    while True:
        if token:
            params["page_token"] = token
        r = requests.get(ALPACA_URL, params=params, headers=headers, timeout=30)
        r.raise_for_status()
        j = r.json()
        rows += j.get("bars", {}).get(SYMBOL, [])
        token = j.get("next_page_token")
        if not token:
            break
    if not rows:
        raise RuntimeError("Alpaca no ha retornat barres de BTC/USD")
    df = pd.DataFrame(rows).rename(columns={"t": "date", "o": "open", "h": "high",
                                            "l": "low", "c": "close", "v": "volume"})
    df["date"] = pd.to_datetime(df["date"], utc=True)
    df = df.sort_values("date").drop_duplicates("date").reset_index(drop=True)
    today = pd.Timestamp.now(tz="UTC").normalize()
    df = df[df["date"] < today]                      # només dies tancats
    return df[["date", "open", "high", "low", "close", "volume"]]


# --------------------------------------------------------------------------
# Previsió + gràfic
# --------------------------------------------------------------------------
class BTCForecaster:
    def __init__(self, horizon: int = 7, context: int = 1024, model: str = "timesfm",
                 rules: SignalRules = BTC_RULES, out_dir: str = "output"):
        self.horizon = horizon
        self.fc = Forecaster(horizon=horizon, context=context, model=model, rules=rules)
        self.out_dir = out_dir
        os.makedirs(out_dir, exist_ok=True)

    def run(self, df: pd.DataFrame | None = None, chart: bool = True) -> dict:
        df = df if df is not None else fetch_btc_daily()
        closes = df["close"].to_numpy(dtype=float)
        point, quant = self.fc.raw([closes])
        point, quant = point[0], quant[0]
        res = self.fc._summarise(closes, point, quant)

        last_date = df["date"].iloc[-1]
        fdates = [last_date + timedelta(days=i + 1) for i in range(self.horizon)]
        res.update({
            "symbol": SYMBOL,
            "last_close_date": last_date.strftime("%Y-%m-%d"),
            "forecast_dates": [d.strftime("%Y-%m-%d") for d in fdates],
            "q30": [round(float(x), 2) for x in quant[:, Q_IDX["q30"]]],
            "q70": [round(float(x), 2) for x in quant[:, Q_IDX["q70"]]],
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "note": "Senyal estadístic orientatiu per al motor de decisió; no és una ordre.",
        })
        stamp = last_date.strftime("%Y%m%d")
        if chart:
            res["chart"] = self._plot(df, fdates, point, quant, res, stamp)
        path = os.path.join(self.out_dir, f"btc_forecast_{stamp}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)
        res["json"] = path
        return res

    def _plot(self, df, fdates, point, quant, res, stamp, lookback=120) -> str:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import matplotlib.dates as mdates

        hist = df.tail(lookback)
        x_hist = hist["date"].dt.tz_localize(None)
        x_f = pd.to_datetime(fdates).tz_localize(None)
        # enllaça la previsió amb l'últim tancament perquè no quedi un buit
        x_link = [x_hist.iloc[-1], *x_f]
        last = float(hist["close"].iloc[-1])
        link = lambda arr: [last, *arr]  # noqa: E731

        fig, ax = plt.subplots(figsize=(11, 5.5), dpi=130)
        ax.plot(x_hist, hist["close"], color="#1f2937", lw=1.6, label="Tancament real")
        ax.fill_between(x_link, link(quant[:, Q_IDX["q10"]]), link(quant[:, Q_IDX["q90"]]),
                        color="#f59e0b", alpha=0.18, label="Banda 80 % (q10–q90)")
        ax.fill_between(x_link, link(quant[:, Q_IDX["q30"]]), link(quant[:, Q_IDX["q70"]]),
                        color="#f59e0b", alpha=0.35, label="Banda 40 % (q30–q70)")
        ax.plot(x_link, link(point), color="#d97706", lw=2, ls="--", label="Previsió TimesFM")
        ax.axvline(x_hist.iloc[-1], color="#9ca3af", lw=0.8, ls=":")

        colors = {"LONG": "#059669", "SHORT": "#dc2626", "FLAT": "#6b7280"}
        ax.set_title(
            f"BTC/USD · previsió a {self.horizon} dies · senyal {res['signal']} "
            f"({res['expected_return_pct']:+.2f} %, banda {res['band_width_pct']:.1f} %)",
            color=colors[res["signal"]], fontsize=12, loc="left")
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f} $"))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
        ax.grid(alpha=0.25)
        ax.legend(loc="best", fontsize=9, frameon=False)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        fig.text(0.99, 0.01, "TimesFM 2.5 · dades Alpaca · no és consell d'inversió",
                 ha="right", fontsize=7, color="#9ca3af")
        fig.tight_layout()
        path = os.path.join(self.out_dir, f"btc_forecast_{stamp}.png")
        fig.savefig(path)
        plt.close(fig)
        return path


# --------------------------------------------------------------------------
# Telegram (opcional)
# --------------------------------------------------------------------------
def send_telegram(res: dict) -> bool:
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not (token and chat):
        print("Telegram: falten TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID; no s'envia res.")
        return False
    caption = (f"BTC/USD · TimesFM · {res['horizon']} dies\n"
               f"Senyal: {res['signal']} ({res['reason']})\n"
               f"Últim tancament: {res['last_price']:,.0f} $\n"
               f"Previsió final: {res['point'][-1]:,.0f} $ ({res['expected_return_pct']:+.2f} %)\n"
               f"Banda 80 %: {res['q10'][-1]:,.0f} – {res['q90'][-1]:,.0f} $")
    with open(res["chart"], "rb") as f:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendPhoto",
                          data={"chat_id": chat, "caption": caption},
                          files={"photo": f}, timeout=30)
    return r.ok


# --------------------------------------------------------------------------
# Backtest walk-forward amb BTC real
# --------------------------------------------------------------------------
def backtest(df: pd.DataFrame, horizon: int, start: int = 730, step: int | None = None,
             cost_bps: float = 10.0, model: str = "timesfm", context: int = 1024,
             rules: SignalRules = BTC_RULES, fc: Forecaster | None = None) -> dict:
    prices = df["close"].to_numpy(dtype=float)
    step = step or horizon
    fc = fc or Forecaster(horizon=horizon, context=context, model=model, rules=rules)
    idx = list(range(start, len(prices) - horizon + 1, step))
    hits = cov = 0
    em, en, strat, bh = [], [], [], []
    counts = {"LONG": 0, "SHORT": 0, "FLAT": 0}
    for i in range(0, len(idx), 32):
        chunk = idx[i:i + 32]
        hist = [prices[:t] for t in chunk]
        P, Q = fc.raw(hist)
        for j, t in enumerate(chunk):
            last, real = prices[t - 1], prices[t + horizon - 1]
            s = fc._summarise(hist[j], P[j], Q[j])
            hits += int(np.sign(P[j][-1] - last) == np.sign(real - last))
            em.append(abs(P[j][-1] - real)); en.append(abs(last - real))
            cov += int(Q[j][-1, Q_IDX["q10"]] <= real <= Q[j][-1, Q_IDX["q90"]])
            pos = {"LONG": 1, "SHORT": -1, "FLAT": 0}[s["signal"]]
            counts[s["signal"]] += 1
            r = real / last - 1
            strat.append(pos * r - (2 * cost_bps / 1e4 if pos else 0)); bh.append(r)
    strat, bh = np.array(strat), np.array(bh)
    n = len(idx)
    return {
        "horizon": horizon, "test_points": n,
        "period": f"{df['date'].iloc[start].date()} → {df['date'].iloc[-1].date()}",
        "hit_rate": round(hits / n, 3),
        "mae_model": round(float(np.mean(em)), 1), "mae_naive": round(float(np.mean(en)), 1),
        "beats_naive": bool(np.mean(em) < np.mean(en)),
        "coverage_q10_q90": round(cov / n, 3),
        "signals": counts,
        "strategy_return_pct": round(float(np.prod(1 + strat) - 1) * 100, 1),
        "buy_hold_return_pct": round(float(np.prod(1 + bh) - 1) * 100, 1),
        "strategy_win_rate": round(float(np.mean(strat[strat != 0] > 0)), 3) if np.any(strat != 0) else None,
        "cost_bps": cost_bps,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--horizon", type=int, default=7)
    ap.add_argument("--context", type=int, default=1024)
    ap.add_argument("--model", choices=["timesfm", "naive"], default="timesfm")
    ap.add_argument("--out-dir", default="output")
    ap.add_argument("--telegram", action="store_true")
    ap.add_argument("--backtest", action="store_true")
    ap.add_argument("--cost-bps", type=float, default=10.0)
    a = ap.parse_args()

    df = fetch_btc_daily()
    if a.backtest:
        print(json.dumps(backtest(df, a.horizon, cost_bps=a.cost_bps, model=a.model,
                                  context=a.context), ensure_ascii=False, indent=2))
        return
    btc = BTCForecaster(horizon=a.horizon, context=a.context, model=a.model, out_dir=a.out_dir)
    res = btc.run(df)
    if a.telegram:
        send_telegram(res)
    print(json.dumps({k: v for k, v in res.items() if k not in ("q30", "q70")},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
