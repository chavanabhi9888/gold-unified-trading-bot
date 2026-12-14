# forward_h4pb: one open trade or several? (plan written on 27 Nov 2026, BEFORE any result of this comparison)

**Why now.** Three overlapping demo sells were stopped out on 27 Nov. That event prompted the question; it is not part of the data used and does not enter the decision.

Research only: no order, no change to any bot, configuration or frozen file.

## Arms (only these two; none will be added after seeing results)
- **Several** (current demo and forward rule, Amendment 1 of 24 Nov): every signal is taken.
- **One** (the original research rule): a signal is skipped while an earlier h4pb trade is open.

## Method
- Signals: frozen code through `adapters/h4pb_adapter.py history` (hash-checked), every signal of the research H4 / D1 files.
- Outcomes: `gold_unified.native_shadow.replay` (RR 3, 30-bar limit, stop first). Check: results must equal `tests/data/h4pb_frozen_outcomes.csv`.
- Costs: primary = recorded spread of each candle; stress = fixed $0.55. No slippage, commission or swap.
- R = result divided by the trade's own stop distance. Dollars at 0.01 lot are shown for information only: they are dominated by recent years, when gold and the stops were larger.
- Drawdown is measured on open plus closed results at every H4 close (not only when trades close). Moves inside a candle are not seen.
- Uncertainty: bootstrap that resamples whole calendar months (trades close together are related), 10,000 times.

## Measures
Trades, win %, average R, total R, largest drawdown in R, total R per R of drawdown, longest losing streak, most trades open at once, worst 24 hours and worst 7 days; also by period (2014-2017, 2018-2022, 2023-2026).
The "extra trades" are those taken by Several and skipped by One.

## Decision rule (primary costs, full history)
1. **Several adds value** only if the extra trades average above zero with the lower 95% bound above zero, AND Several has at least as much total R per R of drawdown as One.
2. Otherwise, **One is preferred** if it has at least as much total R per R of drawdown as Several.
3. Otherwise **no clear winner**: Several earns more per unit of drawdown, but its extra trades are not shown to be profitable. The choice is then mainly about how much risk to carry.

## Limits known in advance
- The h4pb settings were picked from a search that used 2018-2026, so neither arm is an out-of-sample test. This compares the two rules; it does not show that either makes money.
- The demo closes at 120 hours instead of 30 candles (differs across weekends). The forward bot's daily-loss limit and kill switch are not simulated. Other strategies are not included.
