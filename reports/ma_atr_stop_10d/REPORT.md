# MA 1m: first stop sized by ATR, last 10 days (read-only test)

Plan: `research/ma_atr_stop_10d/PLAN.md` (written before the result). Data: MT5 demo M1 candles, 2026-11-27 to 2026-12-07 (server time), 362 crosses, median ATR 1.98. Real dollars at 0.01 lot after costs (spread 0.27, slip 0.03 / 0.12). Every cross judged alone; only the first stop differs; all other bot rules unchanged. One-time exception to the 2023-2026 rule, requested by the owner on 7 Dec 2026.

| first stop | avg stop $ | stopped by first stop % | win % | $ per trade (same lot) | gain vs baseline | 95% range | $ per trade at same risk (6.00) | gain at same risk | total $ (same lot) | max drawdown $ |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline 6.00 | 6.00 | 43 | 54.7 | +0.319 | +0.000 | +0.00 .. +0.00 | +0.319 | +0.000 | +115 | 83 |
| 1.5 x ATR | 3.70 | 60 | 39.8 | +0.141 | -0.177 | -0.39 .. +0.08 | +0.233 | -0.085 | +51 | 121 |
| 2 x ATR | 4.56 | 56 | 43.6 | -0.024 | -0.342 | -0.53 .. -0.13 | +0.066 | -0.252 | -9 | 151 |
| 2.5 x ATR | 5.60 | 46 | 51.4 | +0.346 | +0.027 | -0.19 .. +0.21 | +0.620 | +0.301 | +125 | 64 |
| 3 x ATR | 6.69 | 41 | 55.2 | +0.473 | +0.154 | -0.22 .. +0.46 | +0.782 | +0.463 | +171 | 87 |

## Verdicts (rules in PLAN.md)

| model | verdict |
|---|---|
| 1.5 x ATR | **FAIL** |
| 2 x ATR | **FAIL** |
| 2.5 x ATR | **INCONCLUSIVE** |
| 3 x ATR | **INCONCLUSIVE** |

## Limits

- About 10 days (one market mood, high volatility) cannot prove anything; the 95% ranges show it. A PASS would only be a hint and could not choose k.
- No tick data: stops are tested on candles (stop-first inside a candle, delayed execution). Bigger stops risk more money per trade: the 'same risk' column shows the result if the lot is reduced to keep 6.00 at risk.
- All crosses are judged alone; the live bot takes fewer trades (one side at a time, 40 a day, spread gate).
