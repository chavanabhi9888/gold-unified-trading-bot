# P6 as run in the demo, with and without the 1.5 minimum reward (owner's question, 4 Dec 2026). Written before running.
Frozen P6 code (legacy/p6, unchanged; settings replaced in memory), GOLD M15 2015-2022 only, flat $0.55 spread, no minimum ATR stop (as in the demo).
Fixed stop and target (the demo's trailing is not included). One trade at a time; stop first when both are inside a candle.
A: MIN_RR 0 (demo now). B: MIN_RR 1.5. C: MIN_RR 0, skip when a confirmed M15 swing low (SELL) / high (BUY), 2 candles each side, of the last 48 candles lies between entry and target.
Report win %, average and total R, both periods, years positive.

## Addendum: volume of a rejection (owner's question, 4 Dec 2026), written before running
Same data and settings (no minimum reward). REJECTION signals found with the volume limit removed, each simulated alone, grouped by the signal candle's volume / 20-candle average:
under 1.0 (the rule), 1.0 to 1.2, 1.2 or more. Report count, win %, average R, both periods. SELL and BUY-side mirrors: P6 has the rejection only as SELL.

## Addendum 2: rules that would have refused the 4 Dec trade, alone and together (written before running)
Same data and settings. R10: MIN_RR 1.0. LATE: no entry when the entry is more than half the stop distance from the level. SR: the addendum-0 support/resistance skip.
Report R10, LATE, R10+SR, R15+SR, R10+SR+LATE, R15+SR+LATE.

## Addendum 3: the owner's new P6 demo rules, as coded (written before running)
Same data, $0.55 spread, fixed stop and target. 1.5 minimum reward, no minimum ATR stop, support/resistance block, bounce on weak volume: the code of adapters/p6_simple_adapter.py.
Compare: R15 (1.5 only), R15 + block, R15 + block + weak bounce (the demo now).
