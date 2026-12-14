# STRATEGY REGISTRY (as of 2026-11-24)

Tier B = demo-trade (needs the full evidence in the Phase 1 rules). Tier C = shadow only (signals and hypothetical results are logged, **no orders**). X = excluded.
**No strategy is Tier B today.** Every strategy below is shadow-only; the execution gateway refuses anything that is not Tier B (tested).

| id | tier | what it is | evidence (net of costs) | trades / week | capital need at minimum lot |
|---|---|---|---|---|---|
| P6 | C | gold M15 S/R + volume + H1 trend + daily-trend agreement | **in-sample** 2018-06 to 2026-11: 718 trades, +81.9 R, PF 1.18 (flat $0.55 spread); 716 trades, +107.8 R, PF 1.24 (recorded per-bar spread). **Untouched 2014-01 to 2018-06: 285 trades -44.4 R (flat) / 288 trades -31.0 R, PF 0.85 (per-bar), CI -0.26 to +0.06** | about 1.65 (0.33 per weekday, in-sample) | gold M15 stop about $10 to $15 (estimate from current ATR; the project caps it at $15): 0.01 lot risks $10 to $15. $500: not tradable (cap $2.50 to $5). $10,000: tradable at 0.5% with about 0.03 to 0.05 lot |
| P9b | C | P6 with a tighter close-position filter | in-sample 361 trades +91.1 R PF 1.43; untouched 2014-01 to 2018-06: 166 trades +0.5 R, PF 1.00 (zero) | about 0.85 (0.17 per weekday, in-sample) | same stop size as P6: $500 not tradable; $10,000 tradable at 0.5% |
| S4 | C | gold H4 Donchian N=80, trail 3 ATR | regenerated exactly (291 of 291 trades). dev +0.134 R, validation -0.003 R, OOS 2023-26 +0.233 R (93 trades, p about 0.10), long-biased (OOS long +0.57 R, short -0.26 R); about +0.06 R after swap over the full sample | about 0.5 (2 per month) | stop 2.5 ATR(H4) is about $116 at today's volatility: 0.01 lot risks $116. Not tradable at $500, and not within 1% even at $10,000 (needs about $23,000 at 0.5%) |
| S4N | C | S4 with the USD news gate | same as S4; the gate was inconclusive (blocked trades were net positive) | about 0.5 | same as S4 |
| forward_h4b | C | gold M5 session opening-range breakout, 15% cost filter | dev +0.045 R (76 trades), lockbox +0.058 R (182 trades), not significant; demo forward test running, 0 trades at last report | about 1.8 (lockbox) | depends on the opening-range stop; at today's volatility expect $20 to $60 per 0.01 lot: $500 not tradable, $10,000 tradable at 0.5% only when the stop is $50 or less |
| Rejected / excluded | X | Rev3 smart-money rules (0 entries), S1 to S3, S6 to S12, Fibonacci, ORB-G1, 23 research_v2 families, Phase 1 to 4 (M1 to M5 gold and US30), news-impulse, EDGE_RETAIL (116 tests), H3e, H3f, H4a, H4c, H4c-MID | negative on untouched data or no trades; see `docs/PROJECT_REVIEW.md` | n/a | n/a |
| Not available | n/a | XAUUSD Liquidity Bot (Liquidity v5, Operator v0 to v3, pattern bot, watchdog_v1, algo engine, mm_results.csv) | folder not on this machine; no ledger entry possible | n/a | n/a |

Notes
- "Trades per week" for P6, P9b and S4 is their in-sample or historical frequency, not a forecast. Capital estimates for gold use the volatility figures in the Ultra Low scan (GOLD.i# daily ATR gives $217 for a 2 ATR daily stop and $93 for a 2 ATR H4 stop at 0.01 lot).
- A strategy is promoted to Tier B only by the demo forward test: at least 100 closed trades (60 if low-frequency) and 6 months, average R above 0 net of real costs, 95% bootstrap lower bound above -0.05 R, and for module-B-type strategies the pass rules of its frozen plan.
- Magic numbers and versions live in `gold_unified/registry.py`; a rule change creates a new version and a new run id.
