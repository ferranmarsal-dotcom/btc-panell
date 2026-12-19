#!/usr/bin/env python3
"""Execució diària del sistema (un cop al dia, després de les 00:00 UTC).

  python3 executa_diari.py                 # calcula, desa al diari i avisa per Telegram
  python3 executa_diari.py --no-telegram   # només mostra el missatge
  python3 executa_diari.py --simula        # no envia cap ordre al compte de paper

No fa servir cap paquet extern: només Python 3.9 o superior.
"""
from __future__ import annotations

import argparse
import sys

sys.dont_write_bytecode = True

from sistema import alpaca_paper, diari, regles, telegram  # noqa: E402
from sistema.config import carrega_config  # noqa: E402
from sistema.dades import barres_btc, previsio_timesfm  # noqa: E402
from sistema.risc import pla_risc  # noqa: E402


def n(v: float, d: int = 0) -> str:
    return f"{v:,.{d}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def dm(data: str) -> str:
    return f"{data[8:10]}/{data[5:7]}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-telegram", action="store_true")
    ap.add_argument("--simula", action="store_true", help="no envia ordres al compte de paper")
    ap.add_argument("--no-diari", action="store_true", help="no escriu al diari")
    a = ap.parse_args()

    cfg = carrega_config()
    if cfg.regla_operativa not in regles.NOMS:
        print(f"REGLA_OPERATIVA no vàlida: {cfg.regla_operativa}. Opcions: {', '.join(regles.NOMS)}")
        return 2

    barres = barres_btc()
    ultima = barres[-1]
    pos = regles.posicions(barres)
    acc = {k: regles.accio(v) for k, v in pos.items()}
    dins = sum(pos[k][-1] for k in ("tendencia", "ruptura", "rsi"))
    prev = previsio_timesfm(ultima["data"])
    pla = pla_risc(barres, cfg.capital, cfg.risc_pct, prev, cfg.usa_timesfm_en_risc)

    op = cfg.regla_operativa
    vol_dins = bool(pos[op][-1])
    canvis = [f"{regles.NOMS[k]}: {acc[k]}" for k in ("tendencia", "ruptura", "rsi") if acc[k] in ("COMPRA", "VENDA")]

    linies = [
        f"BTC/USD · tancament del {dm(ultima['data'])}: {n(ultima['c'])} $",
        f"Regles: Tendència {acc['tendencia']} · Ruptura {acc['ruptura']} · RSI {acc['rsi']} ({dins} de 3 dins)",
        "Canvis d'avui: " + ("; ".join(canvis) if canvis else "cap"),
        f"Regla operativa ({regles.NOMS[op]}): {acc[op]}",
    ]
    if prev:
        avis = " [previsió antiga]" if prev.get("antiga") else ""
        linies.append(f"TimesFM a {prev['horizon']} dies: {n(prev['point'][-1])} $ ({'+' if prev['expected_return_pct'] >= 0 else '−'}{n(abs(prev['expected_return_pct']), 2)} %), "
                      f"banda 80 % {n(prev['q10'][-1])}–{n(prev['q90'][-1])} $ ({n(prev['band_width_pct'], 1)} %){avis}")
    else:
        linies.append("TimesFM: previsió no disponible avui")
    linies.append(f"Risc ({n(cfg.capital)} $, {n(cfg.risc_pct, 1)} %): stop {n(pla['stop'])} $ ({pla['origen_stop']}), "
                  f"mida {n(pla['unitats'], 4)} BTC = {n(pla['import'])} $, pèrdua màxima {n(pla['perdua_max'])} $")

    paper = ""
    if cfg.paper_trading or a.simula:
        try:
            paper = alpaca_paper.ajusta(vol_dins, pla["import"], simula=a.simula or not cfg.paper_trading)
        except Exception as e:
            paper = f"paper: error ({type(e).__name__}: {e})"
        linies.append("Alpaca " + paper)
    linies.append("Senyals de regles tècniques; no és consell d'inversió.")
    missatge = "\n".join(linies)
    print(missatge)

    if not a.no_diari:
        escrit = diari.desa({
            "data": ultima["data"], "tancament": ultima["c"], "tendencia": acc["tendencia"], "ruptura": acc["ruptura"],
            "rsi": acc["rsi"], "consens": acc["consens"], "regles_dins": dins, "regla_operativa": op,
            "accio_operativa": acc[op], "timesfm_data": prev.get("last_close_date") if prev else "",
            "timesfm_previst": prev["point"][-1] if prev else "", "timesfm_q10": prev["q10"][-1] if prev else "",
            "timesfm_q90": prev["q90"][-1] if prev else "", "timesfm_banda_pct": prev["band_width_pct"] if prev else "",
            "stop": round(pla["stop"], 2), "origen_stop": pla["origen_stop"], "unitats": round(pla["unitats"], 6),
            "import": round(pla["import"], 2), "paper": paper,
        })
        print("\nDiari: " + ("fila afegida" if escrit else "aquest tancament ja hi era"))
    if not a.no_telegram:
        print("Telegram: " + ("enviat" if telegram.envia(missatge) else "no enviat (falten credencials al .env o ha fallat)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
