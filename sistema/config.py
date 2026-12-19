"""Configuració: llegeix el fitxer .env de la carpeta del sistema (si existeix)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ARREL = Path(__file__).resolve().parent.parent
REGISTRE = ARREL / "registre"


def carrega_env(cami: Path | None = None) -> None:
    cami = cami or ARREL / ".env"
    if not cami.exists():
        return
    for linia in cami.read_text(encoding="utf-8").splitlines():
        linia = linia.strip()
        if not linia or linia.startswith("#") or "=" not in linia:
            continue
        clau, valor = linia.split("=", 1)
        os.environ.setdefault(clau.strip(), valor.strip().strip('"').strip("'"))


def _num(nom: str, per_defecte: float) -> float:
    try:
        return float(str(os.getenv(nom, "")).replace(",", ".") or per_defecte)
    except ValueError:
        return per_defecte


def _si(nom: str, per_defecte: bool = False) -> bool:
    v = os.getenv(nom)
    return per_defecte if v is None or v == "" else v.strip().lower() in ("1", "true", "si", "sí", "yes")


@dataclass
class Config:
    capital: float            # USD del compte (per calcular la mida de la posició)
    risc_pct: float           # % del capital que s'accepta perdre per operació
    comissio_pb: float        # comissió per operació, en punts bàsics (backtest)
    regla_operativa: str      # consens | tendencia | ruptura | rsi
    des_de: str               # data d'inici del backtest
    usa_timesfm_en_risc: bool
    paper_trading: bool


def carrega_config() -> Config:
    carrega_env()
    return Config(
        capital=_num("CAPITAL", 10000),
        risc_pct=_num("RISC_PCT", 1),
        comissio_pb=_num("COMISSIO_PB", 10),
        regla_operativa=os.getenv("REGLA_OPERATIVA", "ruptura").strip().lower() or "ruptura",
        des_de=os.getenv("BACKTEST_DES_DE", "2023-01-01"),
        usa_timesfm_en_risc=_si("USA_TIMESFM_EN_RISC", True),
        paper_trading=_si("PAPER_TRADING", False),
    )
