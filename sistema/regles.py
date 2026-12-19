"""Indicadors, regles i backtest. Mateixos càlculs que el panell web."""
from __future__ import annotations

NOMS = {"tendencia": "Tendència 50/200", "ruptura": "Ruptura 20/10", "rsi": "Rebot RSI 30/55",
        "consens": "Consens (2 de 3)"}


def sma(v: list[float], n: int) -> list[float | None]:
    out, s = [], 0.0
    for i, x in enumerate(v):
        s += x
        if i >= n:
            s -= v[i - n]
        out.append(s / n if i >= n - 1 else None)
    return out


def rsi(c: list[float], n: int = 14) -> list[float | None]:
    out: list[float | None] = [None] * len(c)
    g = p = 0.0
    for i in range(1, len(c)):
        d = c[i] - c[i - 1]
        puja, baixa = max(d, 0.0), max(-d, 0.0)
        if i <= n:
            g += puja
            p += baixa
            if i == n:
                g /= n
                p /= n
                out[i] = 100 - 100 / (1 + g / (p or 1e-9))
        else:
            g = (g * (n - 1) + puja) / n
            p = (p * (n - 1) + baixa) / n
            out[i] = 100 - 100 / (1 + g / (p or 1e-9))
    return out


def atr(b: list[dict], n: int = 14) -> list[float | None]:
    out: list[float | None] = [None] * len(b)
    a = 0.0
    for i in range(1, len(b)):
        tr = max(b[i]["h"] - b[i]["l"], abs(b[i]["h"] - b[i - 1]["c"]), abs(b[i]["l"] - b[i - 1]["c"]))
        if i <= n:
            a += tr
            if i == n:
                a /= n
                out[i] = a
        else:
            a = (a * (n - 1) + tr) / n
            out[i] = a
    return out


# --- posició (1 dins / 0 fora) al tancament de cada barra ---------------------
def pos_tendencia(b: list[dict], curta: int = 50, llarga: int = 200) -> list[int]:
    c = [x["c"] for x in b]
    mc, ml = sma(c, curta), sma(c, llarga)
    return [1 if ml[i] is not None and c[i] > ml[i] and mc[i] > ml[i] else 0 for i in range(len(c))]


def pos_ruptura(b: list[dict], entrada: int = 20, sortida: int = 10) -> list[int]:
    out, p = [], 0
    for i, x in enumerate(b):
        if i < entrada:
            out.append(0)
            continue
        maxim = max(y["h"] for y in b[i - entrada:i])
        minim = min(y["l"] for y in b[i - sortida:i])
        if not p and x["c"] > maxim:
            p = 1
        elif p and x["c"] < minim:
            p = 0
        out.append(p)
    return out


def pos_rsi(b: list[dict], compra: float = 30, venda: float = 55, n: int = 14) -> list[int]:
    out, p = [], 0
    for v in rsi([x["c"] for x in b], n):
        if v is None:
            out.append(0)
            continue
        if not p and v < compra:
            p = 1
        elif p and v > venda:
            p = 0
        out.append(p)
    return out


def posicions(b: list[dict]) -> dict[str, list[int]]:
    p = {"tendencia": pos_tendencia(b), "ruptura": pos_ruptura(b), "rsi": pos_rsi(b)}
    p["consens"] = [1 if p["tendencia"][i] + p["ruptura"][i] + p["rsi"][i] >= 2 else 0 for i in range(len(b))]
    return p


def accio(pos: list[int]) -> str:
    ara, abans = pos[-1], pos[-2]
    if ara and not abans:
        return "COMPRA"
    if abans and not ara:
        return "VENDA"
    return "MANTENIR" if ara else "FORA"


def backtest(b: list[dict], pos: list[int], des_de: str = "2023-01-01", fins: str = "9999",
             comissio_pb: float = 10) -> dict:
    """Simula la regla sobre tancaments: la posició del dia i s'aplica al moviment del dia i+1."""
    fee = comissio_pb / 1e4
    eq = cim = bh = 1.0
    dd = 0.0
    ops = guanys = dies = n = 0
    entrada = None
    for i in range(1, len(b)):
        if b[i]["data"] < des_de or b[i]["data"] > fins:
            continue
        r = b[i]["c"] / b[i - 1]["c"] - 1
        if n == 0 and pos[i - 1]:
            entrada = b[i - 1]["c"]
            eq *= 1 - fee
        n += 1
        bh *= 1 + r
        if pos[i - 1]:
            eq *= 1 + r
            dies += 1
        if pos[i] != pos[i - 1]:
            eq *= 1 - fee
            if pos[i]:
                entrada = b[i]["c"]
            elif entrada:
                ops += 1
                guanys += b[i]["c"] > entrada
                entrada = None
        cim = max(cim, eq)
        dd = min(dd, eq / cim - 1)
    return {"rendiment": eq - 1, "comprar_mantenir": bh - 1, "caiguda_max": dd, "operacions": ops,
            "encerts": guanys / ops if ops else None, "temps_dins": dies / n if n else 0.0, "dies": n}
