# btc-panell

Panell de senyals BTC/USD en temps real (regles tècniques sobre barres diàries, preu en directe de Coinbase, historial d'Alpaca).

No és consell d'inversió.

## Previsió TimesFM

Cada dia a les 00:20 UTC, una tasca de GitHub Actions executa `forecast/run_daily.py`
(TimesFM 2.5) i desa el resultat a `data/forecast.json`. El panell el llegeix sol.

Des d'un altre programa:

```python
import requests
f = requests.get("https://raw.githubusercontent.com/ferranmarsal-dotcom/btc-panell/main/data/forecast.json", timeout=20).json()
# f["q10"], f["q90"], f["band_width_pct"], f["signal"], f["track"]
```

`data/forecast_log.csv` guarda cada previsió per comparar-la després amb el preu real.

## Sistema diari

La mateixa tasca executa després `executa_diari.py`: calcula les tres regles, l'stop i la mida de la
posició (amb la banda de TimesFM), desa una fila a `registre/diari.csv` i envia un avís per Telegram.

L'avís necessita dos secrets del repositori (Settings → Secrets and variables → Actions):
`TELEGRAM_BOT_TOKEN` i `TELEGRAM_CHAT_ID`. Opcionalment, les variables `CAPITAL`, `RISC_PCT` i
`REGLA_OPERATIVA` (`ruptura`, `tendencia`, `rsi` o `consens`).
