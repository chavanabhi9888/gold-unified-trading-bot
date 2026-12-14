# What happens when gold breaks yesterday's high or low? (written 11 Dec 2026, before any result)

Owner request: "run the test, don't compare with reel rules, use only your research rules."
Idea from research (Osler 2003, 2005, currency order books): stop-loss orders sit just beyond
obvious levels; when they are hit they push price further the same way (a "cascade").
So the expected answer is: after a break, price more often CONTINUES than comes back.

## Data
- 2015-2022: XM M1 (research/ma_learn_m1 learn.load()), turned into 5-minute candles.
- Recent: work/h4b_rt_m5.parquet (Standard GOLD M5, 16 Jul to 11 Dec 2026), first 3 days skipped.
- Server time (UTC+2/+3). Day = server day. Monday's "yesterday" = Friday.

## Levels
- PDH / PDL = previous server day's high / low.
- Daily ATR = 14-day Wilder ATR of daily candles, previous days only. k = 0.25 x daily ATR.

## Part 1: measurement (fact, not a trade)
- Break up: first 5m candle of the day (candle opening 01:00-21:55) whose high goes above PDH,
  only if the day's first candle opened below PDH. Break down: mirror with PDL. Each side at most once a day.
- Look at the next 12 candles (60 minutes) AFTER the break candle:
  - CONTINUE = price reaches PDH + k before PDH - k (mirror for PDL)
  - RETURN   = price reaches PDH - k first
  - UNCLEAR  = both in the same candle; NEITHER = none in 60 minutes
- Result: continue share = CONTINUE / (CONTINUE + RETURN), with a simple binomial test against 50%.
- Groups reported for information only (no rule is chosen from them):
  session of the break (Asia 01:00-08:59, London 09:00-14:59, New York 15:00-21:59 server),
  near a round number (level within 0.1 x daily ATR of a multiple of $50),
  news day (any CPI / NFP / FOMC / ISM event on that server day),
  break candle closed beyond the level vs closed back inside.

## Part 2: one trading rule, fixed now (no tuning after)
- Trigger: the first 5m candle of the day that CLOSES above PDH (opening 01:00-21:55,
  day opened below PDH). Mirror for PDL. Each side once a day; only one trade open at a time.
- Entry: open of the next candle.
- Stop: PDH - k (inside the range, NOT at the obvious level, so it is not where everyone's stop sits).
- Skip if entry-to-stop distance is more than 0.75 x daily ATR (break already ran too far).
- Target: entry + 1.5 x stop distance. Anything still open is closed at the day's last candle.
- Costs: 0.26 spread + 0.10 slippage each side (same engine as research/liquidity_sweep simulate()).
- 0.01 lot ($1 per $1 move).

## Pass rule (Part 2)
Net > 0 in 2015-2022, profit factor >= 1.15, at least 6 of 8 years positive, at least 200 trades,
and recent net > 0. All five needed. Part 1 groups are not used to change the rule.
