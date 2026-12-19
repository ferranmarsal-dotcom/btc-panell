"""Diari d'execucions: una fila per tancament diari a registre/diari.csv."""
from __future__ import annotations

import csv

from .config import REGISTRE

CAMPS = ["data", "tancament", "tendencia", "ruptura", "rsi", "consens", "regles_dins", "regla_operativa",
         "accio_operativa", "timesfm_data", "timesfm_previst", "timesfm_q10", "timesfm_q90",
         "timesfm_banda_pct", "stop", "origen_stop", "unitats", "import", "paper"]


def desa(fila: dict) -> bool:
    """Afegeix la fila si aquesta data encara no hi és. Retorna True si l'ha escrit."""
    REGISTRE.mkdir(exist_ok=True)
    cami = REGISTRE / "diari.csv"
    nou = not cami.exists()
    if not nou:
        with open(cami, newline="", encoding="utf-8") as f:
            if any(r.get("data") == fila["data"] for r in csv.DictReader(f)):
                return False
    with open(cami, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPS, extrasaction="ignore")
        if nou:
            w.writeheader()
        w.writerow(fila)
    return True
