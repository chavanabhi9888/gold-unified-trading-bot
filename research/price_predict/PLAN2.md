# Volatility prediction and "will this MA cross work" (written BEFORE any result)

Owner request 7 Dec 2026. Read-only; data/gold/M15.parquet (2013-2026). Same walk-forward as PLAN.md: train on all years before Y (min 5 years), test Y = 2019..2026, never tune on a test year. Numpy models only. Nothing deployed or changed.

## Part 1: volatility prediction
Target: log of the sum of bar ranges (high-low) over the next 4 bars (1 hour). Features (closed bars only): log range of last 1, 4, 16, 96 bars; ATR14 / ATR96; hour and weekday (sin/cos); average log range of the same hour over the previous 60 days (known at that time).
Model: ridge regression. Baselines: (a) last 4 bars' range, (b) same-hour 60-day average. Metric: out-of-sample R-squared and correlation, and the hit rate of "top third predicted vs bottom third" (does the top-third group really have larger moves).
Verdict: PASS if the model beats the better baseline in R-squared in at least 6 of 8 years and pooled. This part is a forecasting-quality test only (no trading).

## Part 2: filter for MA crosses
Event: M15 EMA 9/21 cross on a closed bar. Trade: enter at that close, exit 8 bars later at the close, cost 0.38 per trade (spread 0.26 + slip 0.12). Win = net profit > 0.
Features: the part-1 features, signed returns multiplied by cross side, EMA gap in ATR, side. Model: logistic regression for P(win), trained on earlier years only. Filter: trade only if P(win) > 0.5 + t, t chosen on the train years only from {0, 0.02, 0.04, 0.06} (best net total on train).
Compare, on the test years: all crosses vs filtered crosses (net after cost, per year, per trade, weekly block bootstrap 95% range of mean net per trade).
Verdict: PASS = filtered net total > 0, positive in at least 6 of 8 years, mean-per-trade bootstrap lower bound > 0, and better than unfiltered. INCONCLUSIVE = filtered better than unfiltered but not clearly positive. FAIL = otherwise.
Note: M15 is used because 13 years of M1/M5 are not available; results only suggest what could hold for the M1/M5 bots.
