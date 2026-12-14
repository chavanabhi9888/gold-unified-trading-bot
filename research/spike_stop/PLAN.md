# Tighten the stop when a 5-minute spike goes against the trade? (plan written 27 Nov 2026, BEFORE any result of this test)

**Why now.** Three demo sells were stopped on 27 Nov after sharp 5-minute candles. Those trades prompted the question; they are shown for illustration only and do not enter the decision.
Research only. No order, no change to any bot, configuration or frozen file.

## Spike (owner's definition)
A closed M5 candle whose range (high - low) is at least **2.5 times** the average range of the **20 candles before it**.
It counts against a trade when the candle closes against it (up for a SELL, down for a BUY). 2.0x and 3.0x are shown for information only and cannot be used to pass.

## Rules compared (no others will be added after seeing results)
- **Keep** (today): the stop never moves.
- **A, behind the spike:** move the stop to the spike candle's extreme.
- **B, half the distance:** move the stop halfway between the spike candle's close and the current stop.
- **C, close:** close the trade.
A stop only ever moves closer. Each later spike against the trade applies the rule again. The action happens after the spike candle has closed: C closes at the next candle's open; for A and B, if the next open is already past the new stop, the trade closes at that open.

## Data and method
- Every forward_h4pb signal (frozen code, several trades allowed) in the research history, followed on **M5** candles: RR 3, time exit at the end of the 30th H4 candle, stop first when one candle touches both, a gap through the stop fills at the open (all arms alike).
- Spread of each candle as in the frozen replay (applied at entry). No slippage, commission or swap. Real fills during a spike would be worse, which hurts every arm and especially A, B and C.
- "Keep" on M5 differs a little from the earlier H4 replay; the arms are only compared with each other.
- R = result divided by the original stop distance. Uncertainty: bootstrap of whole calendar months, 10,000 times, on the per-trade difference from Keep.

## Decision rule (2.5x)
A rule is **supported** only if its average difference from Keep is above zero AND the lower end of the 95% range is above zero.
If none is supported, no automatic stop change is recommended. A rule that lowers drawdown but also lowers total profit is reported as a trade-off, not as an improvement.
