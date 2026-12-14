# Price-direction prediction study (written BEFORE any result)

Owner request 7 Dec 2026: "develop any algorithm for prediction of next price". Read-only research on saved data/gold/M15.parquet (2013-2026, XM GOLD). No bot, config, approval or live file is touched. Nothing is deployed.

Target: sign of the forward return over h bars, h = 1 (15 min), 4 (1 h), 16 (4 h). Features use only data up to the bar close: returns over 1,2,4,8,16,32,96 bars; volatility (std 16 / std 96); distance to EMA 20/50 in ATR units; RSI-14; position in the last-96-bar range; hour and weekday (sin/cos). All standardised on the TRAIN years only.
Models (numpy only, no extra packages): (1) logistic regression, (2) ridge regression on the return. Baselines: always-up, previous-bar momentum, random.
Validation: walk-forward by year. Train on all years before Y (at least 5 years), test on year Y, for Y = 2019..2026 (2026 up to today). Never tune on a test year.
Trading rule (also fixed now): go long if predicted P(up) > 0.5 + t, short if < 0.5 - t, t chosen on the train years only from {0, 0.01, 0.02, 0.03}; hold h bars; cost per trade 0.26 spread + 0.12 slippage = 0.38 price units. Result in price units per trade and per year.
Verdict (on the pooled test years): PASS = accuracy above 50% with bootstrap lower bound > 50%, AND net P&L after cost > 0 in at least 6 of 8 test years and in total, for the same h. INCONCLUSIVE = accuracy > 50% but net P&L not clearly positive. FAIL = otherwise.
Failing is a valid result and will be reported as such.
