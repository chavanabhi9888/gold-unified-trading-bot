# News surprise record (record only, no orders)

**Idea being tested (owner's):** a red USD release that is bad for the dollar pushes gold up (BUY); one that is good for the dollar pushes gold down (SELL).

**Rules fixed on 27 Nov 2026, 04:15 UTC.** Releases before that time are marked `before_rules` and never counted. Changing any rule below starts a new count from the date of the change.

This is not a trading strategy. It sends no orders, is not in the strategy registry and does not touch the demo or shadow systems. It is a different idea from the rejected S10_NEWS_IMPULSE, which took its direction from price.

## Which releases
- USD, ForexFactory impact **High** (red), with a fixed time and a published forecast. Speeches and other items without a forecast are skipped.
- All such figures with the same release time form **one release**. It is counted once.
- Only the ForexFactory calendar page is used (the backup export has no actual values).

## Direction
ForexFactory marks each actual as better or worse for the currency. That mark is used as is (so, for example, higher unemployment counts as worse).

| Red figures in the release | Verdict | Gold direction |
|---|---|---|
| At least one better, none worse | `USD_BETTER` | SELL |
| At least one worse, none better | `USD_WORSE` | BUY |
| At least one better and one worse | `MIXED` | no trade |
| Every actual equals its forecast | `IN_LINE` | no trade |
| An actual differs from forecast and has no mark | `UNCLEAR` | no trade |
| An actual is still missing 3 hours after release | `INCOMPLETE` | no trade |

Figures in line with forecast do not cancel a marked figure. Orange (Medium) figures are saved for context and do not affect the verdict.

The verdict is saved the first time all actuals are seen and is **never changed afterwards**, even if ForexFactory revises a number. `delay` records how long after the release that happened.

## Prices
Bid/ask ticks of `GOLD` from the Standard terminal (read only), fetched from tick history about an hour after the release. Its spread may differ from the Ultra Low demo account.

- Buy at the ask, sell at the bid, and the reverse to close. The spread is therefore included. Slippage and swap are not.
- A price is the first tick at or after the stated minute, within 60 seconds. If there is none, that figure is left empty.
- 0.01 lot of gold is 1 ounce, so a $1.00 price move is $1.00.
- Entries 1, 5 and 15 minutes after the release; exits at 30 and 60 minutes. No stop and no target. The worst and best price during each trade are saved.

## How it will be judged
- **Primary result: entry at +5 minutes, exit at +60 minutes.** The other five combinations are for information only and cannot be used to claim success.
- Only `forward` releases with a BUY or SELL verdict count.
- No conclusion before **40** such releases.
- At 40, the idea is supported for further testing only if **all** are true: the average is above zero; the 95% bootstrap range of the average is above zero; the average stays above zero after removing the two best releases.
- Otherwise it is not supported. A pass would allow a proposal for a demo test, not an automatic one.
- The report also states how often the verdict was available within 5 minutes. If it often was not, the +5 entry could not really have been taken.

## Files
- `data/news_surprise/records.db`: one row per release.
- `data/news_surprise/ticks/*.csv.gz`: raw ticks, from 5 minutes before to 61 minutes after.
- `reports/news_surprise/LOG.md`: readable table, rewritten after each change.
