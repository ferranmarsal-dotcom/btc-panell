"""Stop i mida de la posició. TimesFM hi entra com a mesura d'incertesa, no com a senyal."""
from __future__ import annotations

from .regles import atr


def pla_risc(barres: list[dict], capital: float, risc_pct: float, previsio: dict | None = None,
             usa_timesfm: bool = True, preu: float | None = None) -> dict:
    """Stop a 2 x ATR(14). Si TimesFM (previsió vigent) situa el q10 més avall, es fa servir
    aquesta distància més gran: la posició surt més petita quan el model veu més incertesa."""
    preu = preu or barres[-1]["c"]
    a = atr(barres)[-1]
    stop_atr = preu - 2 * a
    stop, origen, q10 = stop_atr, "2 x ATR(14)", None
    if previsio and not previsio.get("antiga"):
        q10 = min(previsio["q10"])
        if usa_timesfm and 0 < q10 < stop_atr:
            stop, origen = q10, "mínim de la banda de TimesFM (q10)"
    distancia = preu - stop
    unitats = capital * (risc_pct / 100) / distancia if distancia > 0 else 0.0
    unitats = min(unitats, capital / preu)
    return {"preu": preu, "atr": a, "stop_atr": stop_atr, "q10_timesfm": q10, "stop": stop,
            "origen_stop": origen, "distancia_pct": -distancia / preu * 100, "unitats": unitats,
            "import": unitats * preu, "perdua_max": unitats * distancia}
