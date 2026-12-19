#!/usr/bin/env python3
"""Historial de les regles i prova de robustesa. Desa el resultat a registre/backtest.md.

  python3 backtest.py

La prova de robustesa repeteix cada regla amb paràmetres propers i en dos períodes.
Si una regla només va bé amb uns números concrets o en un sol període, no és fiable.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

from sistema import regles  # noqa: E402
from sistema.config import REGISTRE, carrega_config  # noqa: E402
from sistema.dades import barres_btc  # noqa: E402


def pct(v, d=0):
    return "—" if v is None else f"{v * 100:+.{d}f} %".replace(".", ",")


def fila(nom, r):
    enc = "—" if r["encerts"] is None else f"{r['encerts'] * 100:.0f} %"
    return f"| {nom} | {pct(r['rendiment'])} | {pct(r['caiguda_max'])} | {r['operacions']} | {enc} | {r['temps_dins'] * 100:.0f} % |"


def main() -> int:
    cfg = carrega_config()
    b = barres_btc()
    pos = regles.posicions(b)
    darrera = b[-1]["data"]
    out = [f"# Backtest BTC/USD ({cfg.des_de} → {darrera})", "",
           f"Barres diàries tancades, comissió de {cfg.comissio_pb:g} pb per operació. No és consell d'inversió.", "",
           "| Regla | Rendiment | Caiguda màx. | Operacions | Encerts | Temps dins |", "|---|---|---|---|---|---|"]
    for k in ("tendencia", "ruptura", "rsi", "consens"):
        out.append(fila(regles.NOMS[k], regles.backtest(b, pos[k], cfg.des_de, comissio_pb=cfg.comissio_pb)))
    bh = regles.backtest(b, [1] * len(b), cfg.des_de, comissio_pb=0)
    out.append(f"| Comprar i mantenir | {pct(bh['comprar_mantenir'])} | {pct(bh['caiguda_max'])} | — | — | 100 % |")

    tall = "2023-01-01"
    periodes = [("2021-08-01", "2022-12-31"), (tall, "9999")]
    variants = {
        "Tendència": [(f"{c}/{l}", regles.pos_tendencia(b, c, l)) for c, l in ((40, 160), (50, 200), (60, 240))],
        "Ruptura": [(f"{e}/{s}", regles.pos_ruptura(b, e, s)) for e, s in ((15, 8), (20, 10), (30, 15), (55, 20))],
        "RSI": [(f"{c}/{v}", regles.pos_rsi(b, c, v)) for c, v in ((25, 50), (30, 55), (35, 60))],
    }
    out += ["", "## Robustesa", "",
            f"Rendiment de cada variant en dos períodes (comprar i mantenir: "
            f"{pct(regles.backtest(b, [1]*len(b), *periodes[0], comissio_pb=0)['comprar_mantenir'])} i "
            f"{pct(regles.backtest(b, [1]*len(b), *periodes[1], comissio_pb=0)['comprar_mantenir'])}).", "",
            f"| Regla | Paràmetres | 2021-08 → 2022-12 | {tall[:7]} → {darrera[:7]} | Caiguda màx. (2n període) |", "|---|---|---|---|---|"]
    for nom, vs in variants.items():
        for etiqueta, p in vs:
            r1 = regles.backtest(b, p, *periodes[0], comissio_pb=cfg.comissio_pb)
            r2 = regles.backtest(b, p, *periodes[1], comissio_pb=cfg.comissio_pb)
            out.append(f"| {nom} | {etiqueta} | {pct(r1['rendiment'])} | {pct(r2['rendiment'])} | {pct(r2['caiguda_max'])} |")
    text = "\n".join(out) + "\n"
    print(text)
    REGISTRE.mkdir(exist_ok=True)
    (REGISTRE / "backtest.md").write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
