#!/usr/bin/env python3
"""Previsió diària de BTC/USD amb TimesFM 2.5.

Escriu data/forecast.json (el llegeixen el panell i el sistema de trading) i
afegeix una fila a data/forecast_log.csv. Amb el registre es comprova, dia a
dia, si les previsions anteriors s'han complert (camp "track").
"""
import csv
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
sys.path.insert(0, HERE)
from btc_timesfm import BTCForecaster, fetch_btc_daily  # noqa: E402

LOG = os.path.join(DATA, "forecast_log.csv")
FIELDS = ["last_close_date", "last_price", "horizon", "target_date", "point_end",
          "q10_end", "q90_end", "expected_return_pct", "band_width_pct", "signal"]


def read_log():
    if not os.path.exists(LOG):
        return []
    with open(LOG, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def track(rows, closes):
    """Compara les previsions ja vençudes amb el preu real."""
    n = inside = hits = 0
    for r in rows:
        real = closes.get(r["target_date"])
        if real is None:
            continue
        last, point = float(r["last_price"]), float(r["point_end"])
        n += 1
        inside += float(r["q10_end"]) <= real <= float(r["q90_end"])
        hits += (point - last) * (real - last) > 0
    return {"evaluated": n, "inside_band": inside, "direction_hits": hits}


def main():
    os.makedirs(DATA, exist_ok=True)
    horizon = int(os.getenv("HORIZON", "7"))
    df = fetch_btc_daily()
    with tempfile.TemporaryDirectory() as tmp:
        res = BTCForecaster(horizon=horizon, out_dir=tmp).run(df, chart=False)
    res.pop("json", None)
    res.pop("chart", None)

    rows = read_log()
    if not any(r["last_close_date"] == res["last_close_date"] and int(r["horizon"]) == horizon for r in rows):
        rows.append({
            "last_close_date": res["last_close_date"], "last_price": res["last_price"],
            "horizon": horizon, "target_date": res["forecast_dates"][-1],
            "point_end": res["point"][-1], "q10_end": res["q10"][-1], "q90_end": res["q90"][-1],
            "expected_return_pct": res["expected_return_pct"],
            "band_width_pct": res["band_width_pct"], "signal": res["signal"],
        })
        with open(LOG, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(rows)

    closes = {d.strftime("%Y-%m-%d"): float(c) for d, c in zip(df["date"], df["close"])}
    res["track"] = track(rows, closes)
    with open(os.path.join(DATA, "forecast.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: res[k] for k in ("last_close_date", "last_price", "signal",
                                           "expected_return_pct", "band_width_pct", "track")}))


if __name__ == "__main__":
    main()
