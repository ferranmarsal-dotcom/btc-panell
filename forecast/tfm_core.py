"""Nucli compartit: càrrega de TimesFM 2.5, previsió i càlcul del senyal.

Es pot importar des del sistema de trading:

    from tfm_core import Forecaster
    fc = Forecaster(horizon=5, context=512)
    res = fc.forecast_one(closes)          # llista/array de preus de tancament
    res = fc.forecast_many({"AAPL": a, "MSFT": m})

model="naive" no carrega cap model (preu constant): serveix per provar el codi
i com a línia base al backtest.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict

import numpy as np

# Índexs de la sortida de quantils de TimesFM 2.5: [mitjana, q10, q20, ..., q90]
Q_IDX = {"mean": 0, "q10": 1, "q20": 2, "q30": 3, "q40": 4, "q50": 5,
         "q60": 6, "q70": 7, "q80": 8, "q90": 9}

CHECKPOINT = "google/timesfm-2.5-200m-pytorch"


@dataclass
class SignalRules:
    min_expected_return: float = 0.005   # 0,5 % sobre l'horitzó
    min_agreement: float = 0.6            # fracció de quantils al mateix costat
    max_band_width: float = 0.15          # amplada q10–q90 relativa; si és més gran → FLAT


def _round(xs, n=4):
    return [round(float(x), n) for x in xs]


class Forecaster:
    def __init__(self, horizon: int = 5, context: int = 512, model: str = "timesfm",
                 rules: SignalRules | None = None, batch_size: int = 16):
        if horizon < 1:
            raise ValueError("horizon ha de ser >= 1")
        self.horizon = horizon
        self.context = context
        self.kind = model
        self.rules = rules or SignalRules()
        self.batch_size = batch_size
        self._model = None
        if model == "timesfm":
            self._load()
        elif model != "naive":
            raise ValueError("model ha de ser 'timesfm' o 'naive'")

    def _load(self):
        import torch
        import timesfm

        torch.set_float32_matmul_precision("high")
        m = timesfm.TimesFM_2p5_200M_torch.from_pretrained(CHECKPOINT)
        # max_horizon arrodonit a múltiple de 128 (mida de patch de sortida)
        max_h = max(128, int(math.ceil(self.horizon / 128) * 128))
        max_c = max(64, int(math.ceil(self.context / 32) * 32))
        m.compile(timesfm.ForecastConfig(
            max_context=max_c,
            max_horizon=max_h,
            normalize_inputs=True,
            use_continuous_quantile_head=True,
            force_flip_invariance=True,
            infer_is_positive=True,
            fix_quantile_crossing=True,
            per_core_batch_size=self.batch_size,
        ))
        self._model = m

    # --- previsió en brut -------------------------------------------------
    def raw(self, series_list: list[np.ndarray]):
        """Retorna (point[n,h], quantiles[n,h,10])."""
        series_list = [np.asarray(s, dtype=float)[-self.context:] for s in series_list]
        if self.kind == "naive":
            n, h = len(series_list), self.horizon
            last = np.array([s[-1] for s in series_list])
            point = np.repeat(last[:, None], h, axis=1)
            quant = np.repeat(point[:, :, None], 10, axis=2)
            return point, quant
        point, quant = self._model.forecast(horizon=self.horizon, inputs=list(series_list))
        return np.asarray(point), np.asarray(quant)

    # --- senyal -----------------------------------------------------------
    def _summarise(self, series: np.ndarray, point: np.ndarray, quant: np.ndarray) -> dict:
        last = float(series[-1])
        end_point = float(point[-1])
        end_q = quant[-1, 1:]                       # q10..q90 a l'últim pas
        exp_ret = end_point / last - 1.0
        up = float(np.mean(end_q > last))
        down = float(np.mean(end_q < last))
        band = float((quant[-1, Q_IDX["q90"]] - quant[-1, Q_IDX["q10"]]) / last)

        r = self.rules
        if band > r.max_band_width:
            signal, reason = "FLAT", "incertesa massa alta"
        elif exp_ret >= r.min_expected_return and up >= r.min_agreement:
            signal, reason = "LONG", "previsió alcista amb acord de quantils"
        elif exp_ret <= -r.min_expected_return and down >= r.min_agreement:
            signal, reason = "SHORT", "previsió baixista amb acord de quantils"
        else:
            signal, reason = "FLAT", "moviment previst petit o dubtós"

        return {
            "last_price": round(last, 4),
            "horizon": self.horizon,
            "expected_return_pct": round(exp_ret * 100, 3),
            "up_agreement": round(up, 2),
            "down_agreement": round(down, 2),
            "band_width_pct": round(band * 100, 3),
            "signal": signal,
            "reason": reason,
            "point": _round(point),
            "q10": _round(quant[:, Q_IDX["q10"]]),
            "q50": _round(quant[:, Q_IDX["q50"]]),
            "q90": _round(quant[:, Q_IDX["q90"]]),
            "model": self.kind,
        }

    def forecast_one(self, series) -> dict:
        s = np.asarray(series, dtype=float)
        p, q = self.raw([s])
        return self._summarise(s, p[0], q[0])

    def forecast_many(self, series_by_name: dict) -> dict:
        names = list(series_by_name)
        arrs = [np.asarray(series_by_name[k], dtype=float) for k in names]
        p, q = self.raw(arrs)
        return {k: self._summarise(arrs[i], p[i], q[i]) for i, k in enumerate(names)}


def rules_dict(rules: SignalRules) -> dict:
    return asdict(rules)
