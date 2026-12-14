# MA 1m: exit a stalled trade at -2 / -3 instead of -6 (exploratory, read-only)

Plan (written before any result): `research/ma_early_loss_10d/PLAN.md`. Code: `research/ma_early_loss_10d/run.py`. Nothing in the bot, configuration, approval files or live folder was touched or generated.

**Exploratory only: 72 trades. No significance and no profit claim.**

## 1. Data check (72 closed trades, real ledger, real ticks)

- Ledger: 72 closed MA 1m trades, 30 Nov 05:11 to 07 Dec 03:19 UTC; 26 closed by the initial stop, 46 by other rules. The open trade (2400121302) is excluded.
- Tick history: 2,159,411 real bid/ask ticks for the whole period (broker clock = UTC + 2). Entry price matched a real tick within 0.35 on **71 of 72** trades.
- Ticks vs ledger: for the 26 initial-stop trades the worst price reached on ticks was -9.59 at worst (stop 6.00 plus gap/slip); ticks show the ledger's initial stops were hit on 24 of 26. Median gap between the ledger's close result and the last tick before the close: 0.24.
- Baseline result of the 72 trades (the real ledger): net **-4.65 $**, -0.065 per trade, win rate 40.3%, PF 0.97, max drawdown 38.68.
  - 26 initial-stop trades: net -129.23 (average -4.97).
  - 46 other trades: net +124.58 (average +2.71), win rate 63%.

How far the 26 initial-stop trades moved in our favour first (ticks): median best move 0.69; best 3.87. The 46 other trades: median best move 5.27; trades whose best move stayed under +1: 14, under +2: 15, under +3: 17.

## 2. Rule used (all models)

At entry + T minutes (+10 s bot delay): if the best profit so far (MFE, from earlier ticks only) is below M, the trade may only lose X. If it is already down X or more, it is closed at market at that tick (BUY at bid, SELL at ask, minus slippage 0.12); otherwise a stop at -X is set and the first tick through it closes the trade at that tick's real price (a gap is a gap) minus 0.12. The existing stop is never widened. If the existing rules closed the trade first, the real result stands. Spread = real ask - bid; commission 0.

## 3. Results: every model (baseline = real ledger)

Gain = model result minus baseline result, in $ at 0.01 lot, summed over 72 trades. 'Reduced' = initial-stop losses made smaller; 'cut' = trades that ended positive in the baseline but were closed early.

| model | T min | MFE below | exit at | early exits | stop losses reduced | $ saved | winners cut | $ lost | net $ | per trade | win % | PF | max DD | **gain vs baseline** | gain on 26 | gain on 46 | gain 1st half | gain 2nd half | gain slip 0.30 | gain delay 40 s | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | - | - | -6 | 0 | 0 | 0 | 0 | 0 | -4.65 | -0.065 | 40.3 | 0.97 | 38.7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | - |
| A | 3 | +1 | -2 | 15 | 9 | +20.5 | 3 | -15.5 | +10.3 | +0.143 | 36.1 | 1.07 | 37.7 | **+15.0** | +20.5 | -5.6 | +7.9 | +7.0 | +12.3 | +13.6 | FAIL |
| A | 3 | +1 | -3 | 13 | 8 | +15.0 | 2 | -8.9 | +8.3 | +0.115 | 37.5 | 1.05 | 35.2 | **+12.9** | +15.0 | -2.1 | +2.9 | +10.1 | +10.6 | +12.9 | FAIL |
| A | 3 | +2 | -2 | 22 | 14 | +39.5 | 5 | -51.2 | -6.4 | -0.089 | 33.3 | 0.95 | 35.0 | **-1.8** | +39.5 | -41.2 | +16.6 | -18.3 | -5.7 | -7.5 | FAIL |
| A | 3 | +2 | -3 | 19 | 13 | +29.0 | 3 | -36.4 | -5.2 | -0.073 | 36.1 | 0.96 | 33.3 | **-0.6** | +29.0 | -29.6 | +9.7 | -10.3 | -4.0 | -2.9 | FAIL |
| A | 3 | +3 | -2 | 26 | 16 | +45.8 | 6 | -57.9 | +1.1 | +0.015 | 31.9 | 1.01 | 30.4 | **+5.7** | +45.8 | -40.0 | +16.6 | -10.8 | +1.1 | +3.6 | FAIL |
| A | 3 | +3 | -3 | 22 | 15 | +33.6 | 3 | -36.4 | +6.1 | +0.085 | 36.1 | 1.05 | 29.6 | **+10.8** | +33.6 | -22.8 | +9.7 | +1.1 | +6.8 | +10.3 | FAIL |
| A | 5 | +1 | -2 | 12 | 6 | +16.5 | 3 | -16.7 | +4.2 | +0.058 | 36.1 | 1.03 | 39.6 | **+8.8** | +16.5 | -7.7 | +7.0 | +1.8 | +6.7 | +14.3 | FAIL |
| A | 5 | +1 | -3 | 11 | 6 | +12.2 | 2 | -9.2 | +5.1 | +0.071 | 37.5 | 1.03 | 36.3 | **+9.7** | +12.2 | -2.4 | +2.8 | +6.9 | +7.8 | +6.8 | FAIL |
| A | 5 | +2 | -2 | 18 | 10 | +29.8 | 5 | -52.1 | -17.9 | -0.248 | 33.3 | 0.88 | 36.8 | **-13.2** | +29.8 | -43.1 | +15.6 | -28.9 | -16.5 | -6.8 | FAIL |
| A | 5 | +2 | -3 | 16 | 10 | +22.7 | 3 | -36.8 | -11.9 | -0.166 | 36.1 | 0.92 | 34.3 | **-7.3** | +22.7 | -30.0 | +9.7 | -17.0 | -10.2 | -9.3 | FAIL |
| A | 5 | +3 | -2 | 21 | 11 | +33.6 | 6 | -58.8 | -12.9 | -0.179 | 31.9 | 0.91 | 35.2 | **-8.3** | +33.6 | -41.9 | +15.6 | -23.9 | -12.0 | -1.9 | FAIL |
| A | 5 | +3 | -3 | 18 | 11 | +25.5 | 3 | -36.8 | -2.3 | -0.032 | 36.1 | 0.98 | 32.4 | **+2.4** | +25.5 | -23.1 | +9.7 | -7.3 | -0.9 | +0.4 | FAIL |
| A | 7 | +1 | -2 | 7 | 3 | +9.6 | 2 | -6.8 | +3.5 | +0.048 | 37.5 | 1.02 | 40.6 | **+8.1** | +9.6 | -1.5 | -1.9 | +10.0 | +6.9 | +8.5 | FAIL |
| A | 7 | +1 | -3 | 7 | 3 | +6.3 | 2 | -8.9 | -3.0 | -0.042 | 37.5 | 0.98 | 42.7 | **+1.6** | +6.3 | -4.7 | -4.0 | +5.6 | +0.4 | +2.5 | FAIL |
| A | 7 | +2 | -2 | 12 | 6 | +21.4 | 3 | -34.0 | -10.0 | -0.140 | 36.1 | 0.93 | 35.9 | **-5.4** | +21.4 | -26.8 | +7.8 | -13.2 | -7.6 | -6.7 | FAIL |
| A | 7 | +2 | -3 | 12 | 6 | +15.4 | 3 | -36.5 | -20.6 | -0.286 | 36.1 | 0.87 | 39.9 | **-15.9** | +15.4 | -31.4 | +3.5 | -19.5 | -18.1 | -16.8 | FAIL |
| A | 7 | +3 | -2 | 15 | 7 | +25.1 | 4 | -42.9 | -8.6 | -0.120 | 34.7 | 0.94 | 34.0 | **-4.0** | +25.1 | -29.1 | +7.8 | -11.8 | -6.7 | -5.3 | FAIL |
| A | 7 | +3 | -3 | 14 | 7 | +18.3 | 3 | -36.5 | -11.1 | -0.154 | 36.1 | 0.93 | 38.0 | **-6.5** | +18.3 | -24.8 | +3.5 | -10.0 | -9.0 | -7.5 | FAIL |
| A | 10 | +1 | -2 | 2 | 1 | +3.6 | 1 | -3.8 | -4.9 | -0.069 | 38.9 | 0.97 | 42.5 | **-0.3** | +3.6 | -3.8 | -3.8 | +3.6 | -0.7 | -0.2 | FAIL |
| A | 10 | +1 | -3 | 2 | 1 | +2.6 | 1 | -4.9 | -6.9 | -0.096 | 38.9 | 0.96 | 43.5 | **-2.2** | +2.6 | -4.9 | -4.9 | +2.6 | -2.6 | -2.2 | FAIL |
| A | 10 | +2 | -2 | 7 | 3 | +10.5 | 3 | -33.6 | -23.8 | -0.331 | 36.1 | 0.86 | 39.8 | **-19.2** | +10.5 | -29.6 | +3.1 | -22.2 | -20.4 | -19.7 | FAIL |
| A | 10 | +2 | -3 | 7 | 3 | +8.7 | 3 | -36.5 | -29.6 | -0.410 | 36.1 | 0.83 | 44.7 | **-24.9** | +8.7 | -33.6 | +1.2 | -26.1 | -26.2 | -25.5 | FAIL |
| A | 10 | +3 | -2 | 11 | 5 | +16.3 | 4 | -42.5 | -19.3 | -0.268 | 34.7 | 0.87 | 36.0 | **-14.6** | +16.3 | -30.9 | +4.9 | -19.6 | -16.6 | -15.5 | FAIL |
| A | 10 | +3 | -3 | 10 | 5 | +12.0 | 3 | -36.5 | -19.4 | -0.270 | 36.1 | 0.88 | 38.8 | **-14.8** | +12.0 | -26.8 | +2.1 | -16.9 | -16.6 | -15.4 | FAIL |
| B(SW>=2) | 3 | +1 | -2 | 12 | 8 | +18.4 | 3 | -15.5 | +0.1 | +0.002 | 36.1 | 1.00 | 39.9 | **+4.8** | +18.4 | -13.6 | +5.8 | -1.0 | +2.6 | +3.7 | FAIL |
| B(SW>=2) | 3 | +1 | -3 | 10 | 7 | +13.9 | 2 | -8.9 | +1.3 | +0.018 | 37.5 | 1.01 | 36.3 | **+5.9** | +13.9 | -8.0 | +1.8 | +4.1 | +4.1 | +5.9 | FAIL |
| B(SW>=2) | 3 | +2 | -2 | 19 | 13 | +37.3 | 5 | -51.2 | -16.6 | -0.231 | 33.3 | 0.89 | 37.1 | **-12.0** | +37.3 | -49.3 | +14.4 | -26.4 | -15.4 | -17.4 | FAIL |
| B(SW>=2) | 3 | +2 | -3 | 16 | 12 | +28.0 | 3 | -36.4 | -12.2 | -0.170 | 36.1 | 0.92 | 34.3 | **-7.6** | +28.0 | -35.6 | +8.7 | -16.3 | -10.5 | -9.9 | FAIL |
| B(SW>=2) | 3 | +3 | -2 | 23 | 15 | +43.6 | 6 | -57.9 | -9.1 | -0.126 | 31.9 | 0.93 | 33.2 | **-4.5** | +43.6 | -48.1 | +14.4 | -18.9 | -8.6 | -6.3 | FAIL |
| B(SW>=2) | 3 | +3 | -3 | 19 | 14 | +32.5 | 3 | -36.4 | -0.9 | -0.012 | 36.1 | 0.99 | 30.7 | **+3.8** | +32.5 | -28.7 | +8.7 | -4.9 | +0.4 | +3.3 | FAIL |
| B(SW>=2) | 5 | +1 | -2 | 9 | 5 | +14.4 | 3 | -16.7 | -5.1 | -0.071 | 36.1 | 0.97 | 41.7 | **-0.4** | +14.4 | -14.8 | +4.9 | -5.3 | -2.0 | +6.7 | FAIL |
| B(SW>=2) | 5 | +1 | -3 | 8 | 5 | +11.1 | 2 | -9.2 | -1.9 | -0.027 | 37.5 | 0.99 | 37.3 | **+2.7** | +11.1 | -8.4 | +1.8 | +1.0 | +1.3 | +1.4 | FAIL |
| B(SW>=2) | 5 | +2 | -2 | 15 | 9 | +27.7 | 5 | -52.1 | -27.2 | -0.377 | 33.3 | 0.83 | 45.4 | **-22.5** | +27.7 | -50.2 | +13.5 | -36.0 | -25.2 | -14.4 | FAIL |
| B(SW>=2) | 5 | +2 | -3 | 13 | 9 | +21.6 | 3 | -36.8 | -19.0 | -0.263 | 36.1 | 0.88 | 36.2 | **-14.3** | +21.6 | -35.9 | +8.6 | -22.9 | -16.7 | -14.7 | FAIL |
| B(SW>=2) | 5 | +3 | -2 | 18 | 10 | +31.5 | 6 | -58.8 | -22.2 | -0.308 | 31.9 | 0.85 | 41.3 | **-17.5** | +31.5 | -49.0 | +13.5 | -31.1 | -20.8 | -9.5 | FAIL |
| B(SW>=2) | 5 | +3 | -3 | 15 | 10 | +24.5 | 3 | -36.8 | -9.3 | -0.129 | 36.1 | 0.94 | 33.5 | **-4.7** | +24.5 | -29.1 | +8.6 | -13.3 | -7.4 | -5.0 | FAIL |
| B(SW>=2) | 7 | +1 | -2 | 5 | 3 | +9.6 | 2 | -6.8 | -1.9 | -0.026 | 37.5 | 0.99 | 40.6 | **+2.8** | +9.6 | -6.8 | -1.9 | +4.7 | +1.9 | +2.4 | FAIL |
| B(SW>=2) | 7 | +1 | -3 | 5 | 3 | +6.3 | 2 | -8.9 | -7.3 | -0.101 | 37.5 | 0.96 | 42.7 | **-2.6** | +6.3 | -8.9 | -4.0 | +1.4 | -3.5 | -2.5 | FAIL |
| B(SW>=2) | 7 | +2 | -2 | 10 | 6 | +21.4 | 3 | -34.0 | -15.4 | -0.214 | 36.1 | 0.90 | 35.9 | **-10.7** | +21.4 | -32.1 | +7.8 | -18.6 | -12.5 | -12.8 | FAIL |
| B(SW>=2) | 7 | +2 | -3 | 10 | 6 | +15.4 | 3 | -36.5 | -24.8 | -0.345 | 36.1 | 0.85 | 40.6 | **-20.2** | +15.4 | -35.6 | +3.5 | -23.7 | -22.0 | -21.8 | FAIL |
| B(SW>=2) | 7 | +3 | -2 | 13 | 7 | +25.1 | 4 | -42.9 | -14.0 | -0.194 | 34.7 | 0.91 | 34.0 | **-9.3** | +25.1 | -34.4 | +7.8 | -17.2 | -11.6 | -11.4 | FAIL |
| B(SW>=2) | 7 | +3 | -3 | 12 | 7 | +18.3 | 3 | -36.5 | -15.4 | -0.213 | 36.1 | 0.90 | 38.0 | **-10.7** | +18.3 | -29.0 | +3.5 | -14.3 | -12.9 | -12.5 | FAIL |
| B(SW>=2) | 10 | +1 | -2 | 2 | 1 | +3.6 | 1 | -3.8 | -4.9 | -0.069 | 38.9 | 0.97 | 42.5 | **-0.3** | +3.6 | -3.8 | -3.8 | +3.6 | -0.7 | -0.2 | FAIL |
| B(SW>=2) | 10 | +1 | -3 | 2 | 1 | +2.6 | 1 | -4.9 | -6.9 | -0.096 | 38.9 | 0.96 | 43.5 | **-2.2** | +2.6 | -4.9 | -4.9 | +2.6 | -2.6 | -2.2 | FAIL |
| B(SW>=2) | 10 | +2 | -2 | 6 | 3 | +10.5 | 3 | -33.6 | -27.7 | -0.385 | 36.1 | 0.84 | 42.9 | **-23.1** | +10.5 | -33.6 | +3.1 | -26.1 | -24.2 | -23.6 | FAIL |
| B(SW>=2) | 10 | +2 | -3 | 6 | 3 | +8.7 | 3 | -36.5 | -32.4 | -0.450 | 36.1 | 0.81 | 47.5 | **-27.7** | +8.7 | -36.5 | +1.2 | -28.9 | -28.8 | -28.3 | FAIL |
| B(SW>=2) | 10 | +3 | -2 | 10 | 5 | +16.3 | 4 | -42.5 | -23.2 | -0.323 | 34.7 | 0.85 | 38.4 | **-18.6** | +16.3 | -34.8 | +4.9 | -23.5 | -20.4 | -19.5 | FAIL |
| B(SW>=2) | 10 | +3 | -3 | 9 | 5 | +12.0 | 3 | -36.5 | -22.2 | -0.309 | 36.1 | 0.86 | 38.8 | **-17.6** | +12.0 | -29.6 | +2.1 | -19.7 | -19.2 | -18.2 | FAIL |
| B(SW>=3) | 3 | +1 | -2 | 6 | 4 | +9.3 | 2 | -12.4 | -7.7 | -0.106 | 37.5 | 0.95 | 43.5 | **-3.0** | +9.3 | -12.4 | +2.0 | -5.0 | -4.1 | -3.4 | FAIL |
| B(SW>=3) | 3 | +1 | -3 | 5 | 4 | +7.4 | 1 | -4.8 | -2.1 | -0.029 | 38.9 | 0.99 | 38.0 | **+2.5** | +7.4 | -4.8 | +0.1 | +2.4 | +1.6 | +3.1 | FAIL |
| B(SW>=3) | 3 | +2 | -2 | 10 | 7 | +20.6 | 3 | -39.1 | -23.1 | -0.321 | 36.1 | 0.85 | 40.8 | **-18.5** | +20.6 | -39.1 | +10.7 | -29.2 | -20.3 | -17.5 | FAIL |
| B(SW>=3) | 3 | +2 | -3 | 9 | 7 | +16.8 | 2 | -32.4 | -20.2 | -0.280 | 37.5 | 0.88 | 36.4 | **-15.5** | +16.8 | -32.4 | +7.0 | -22.5 | -17.1 | -14.7 | FAIL |
| B(SW>=3) | 3 | +3 | -2 | 14 | 9 | +26.9 | 4 | -45.8 | -15.6 | -0.217 | 34.7 | 0.89 | 36.1 | **-11.0** | +26.9 | -37.9 | +10.7 | -21.7 | -13.5 | -10.1 | FAIL |
| B(SW>=3) | 3 | +3 | -3 | 12 | 9 | +21.4 | 2 | -32.4 | -8.8 | -0.122 | 37.5 | 0.94 | 32.4 | **-4.2** | +21.4 | -25.5 | +7.0 | -11.1 | -6.3 | -3.3 | FAIL |
| B(SW>=3) | 5 | +1 | -2 | 4 | 2 | +6.8 | 2 | -12.3 | -10.1 | -0.141 | 37.5 | 0.94 | 45.5 | **-5.5** | +6.8 | -12.3 | +1.1 | -6.6 | -6.2 | -0.7 | FAIL |
| B(SW>=3) | 5 | +1 | -3 | 3 | 2 | +5.8 | 1 | -4.9 | -3.7 | -0.052 | 38.9 | 0.98 | 39.0 | **+0.9** | +5.8 | -4.9 | +0.0 | +0.9 | +0.4 | -1.8 | FAIL |
| B(SW>=3) | 5 | +2 | -2 | 8 | 5 | +19.4 | 3 | -38.8 | -24.1 | -0.334 | 36.1 | 0.85 | 42.7 | **-19.4** | +19.4 | -38.8 | +9.8 | -29.2 | -20.9 | -14.7 | FAIL |
| B(SW>=3) | 5 | +2 | -3 | 7 | 5 | +15.5 | 2 | -32.4 | -21.5 | -0.299 | 37.5 | 0.87 | 38.8 | **-16.9** | +15.5 | -32.4 | +6.9 | -23.8 | -18.2 | -19.6 | FAIL |
| B(SW>=3) | 5 | +3 | -2 | 11 | 6 | +23.1 | 4 | -45.5 | -19.1 | -0.265 | 34.7 | 0.87 | 40.8 | **-14.5** | +23.1 | -37.6 | +9.8 | -24.2 | -16.4 | -9.7 | FAIL |
| B(SW>=3) | 5 | +3 | -3 | 9 | 6 | +18.3 | 2 | -32.4 | -11.9 | -0.165 | 37.5 | 0.92 | 35.2 | **-7.2** | +18.3 | -25.6 | +6.9 | -14.1 | -8.9 | -9.9 | FAIL |
| B(SW>=3) | 7 | +1 | -2 | 1 | 0 | +0.0 | 1 | -3.8 | -8.4 | -0.117 | 38.9 | 0.95 | 42.5 | **-3.8** | +0.0 | -3.8 | -3.8 | +0.0 | -4.0 | -3.8 | FAIL |
| B(SW>=3) | 7 | +1 | -3 | 1 | 0 | +0.0 | 1 | -4.9 | -9.5 | -0.132 | 38.9 | 0.95 | 43.5 | **-4.9** | +0.0 | -4.9 | -4.9 | +0.0 | -5.0 | -4.9 | FAIL |
| B(SW>=3) | 7 | +2 | -2 | 5 | 3 | +11.7 | 2 | -30.9 | -23.8 | -0.331 | 37.5 | 0.86 | 40.0 | **-19.2** | +11.7 | -30.9 | +4.1 | -23.3 | -20.1 | -20.9 | FAIL |
| B(SW>=3) | 7 | +2 | -3 | 5 | 3 | +9.1 | 2 | -32.4 | -27.9 | -0.388 | 37.5 | 0.84 | 43.7 | **-23.3** | +9.1 | -32.4 | +1.8 | -25.1 | -24.2 | -25.0 | FAIL |
| B(SW>=3) | 7 | +3 | -2 | 7 | 4 | +15.5 | 2 | -30.9 | -13.5 | -0.187 | 37.5 | 0.91 | 37.8 | **-8.8** | +15.5 | -24.3 | +4.1 | -12.9 | -10.1 | -10.5 | FAIL |
| B(SW>=3) | 7 | +3 | -3 | 7 | 4 | +12.0 | 2 | -32.4 | -18.4 | -0.256 | 37.5 | 0.89 | 39.7 | **-13.8** | +12.0 | -25.8 | +1.8 | -15.6 | -15.1 | -15.6 | FAIL |
| B(SW>=3) | 10 | +1 | -2 | 1 | 0 | +0.0 | 1 | -3.8 | -8.5 | -0.118 | 38.9 | 0.95 | 42.5 | **-3.8** | +0.0 | -3.8 | -3.8 | +0.0 | -4.0 | -3.8 | FAIL |
| B(SW>=3) | 10 | +1 | -3 | 1 | 0 | +0.0 | 1 | -4.9 | -9.5 | -0.132 | 38.9 | 0.95 | 43.5 | **-4.9** | +0.0 | -4.9 | -4.9 | +0.0 | -5.0 | -4.9 | FAIL |
| B(SW>=3) | 10 | +2 | -2 | 4 | 2 | +6.9 | 2 | -30.5 | -28.2 | -0.392 | 37.5 | 0.83 | 43.4 | **-23.6** | +6.9 | -30.5 | +3.1 | -26.6 | -24.3 | -24.2 | FAIL |
| B(SW>=3) | 10 | +2 | -3 | 4 | 2 | +6.1 | 2 | -32.4 | -31.0 | -0.430 | 37.5 | 0.82 | 46.1 | **-26.3** | +6.1 | -32.4 | +1.2 | -27.5 | -27.0 | -26.9 | FAIL |
| B(SW>=3) | 10 | +3 | -2 | 6 | 3 | +10.8 | 2 | -30.5 | -16.7 | -0.232 | 37.5 | 0.89 | 37.9 | **-12.0** | +10.8 | -22.8 | +3.1 | -15.1 | -13.1 | -12.9 | FAIL |
| B(SW>=3) | 10 | +3 | -3 | 6 | 3 | +8.5 | 2 | -32.4 | -21.7 | -0.302 | 37.5 | 0.87 | 39.7 | **-17.1** | +8.5 | -25.6 | +1.2 | -18.3 | -18.1 | -17.7 | FAIL |

Verdict count over 72 models: {'FAIL': 72}. Model A = 24 models, B(SW>=2) = 24, B(SW>=3) = 24.

- Model A: gain over baseline from -24.9 to +15.0 $ (median -2.0); positive in 9 of 24; verdicts {'FAIL': 24}.
- Model B (SW>=2): gain over baseline from -27.7 to +5.9 $ (median -8.4); positive in 5 of 24; verdicts {'FAIL': 24}.
- Model B (SW>=3): gain over baseline from -26.3 to +2.5 $ (median -11.5); positive in 2 of 24; verdicts {'FAIL': 24}.

## 4. Looking closer (examples, not selected for use)

- Model A, 5 min, MFE below +2, exit -3: 16 early exits; the baseline ended better for 3 of them and worse for 13; baseline winners among the early exits: 3; price came back to the entry level within 60 minutes after the exit in 12 cases.
- Model A, 3 min, MFE below +1, exit -2: 15 early exits; the baseline ended better for 3 of them and worse for 12; baseline winners among the early exits: 3; price came back to the entry level within 60 minutes after the exit in 13 cases.
- Model A, 10 min, MFE below +3, exit -3: 10 early exits; the baseline ended better for 3 of them and worse for 7; baseline winners among the early exits: 3; price came back to the entry level within 60 minutes after the exit in 8 cases.

Best model A by gain (shown only to describe the range, not a recommendation): T=3, M<1, X=2: gain +15.0 $, 3 winners cut costing -15.5 $.

## 5. Sideways detection (model B inputs)

- sideways score 1: 5 trades, net -7.5 $, win rate 40%, initial-stop losers 1.
- sideways score 2: 24 trades, net -21.0 $, win rate 33%, initial-stop losers 10.
- sideways score 3: 31 trades, net +68.9 $, win rate 52%, initial-stop losers 10.
- sideways score 4: 12 trades, net -45.1 $, win rate 25%, initial-stop losers 5.

## 6. Final decision

- **No model is classified as a proven improvement.** Verdict counts: {'FAIL': 72}. A PASS here would only mean 'positive in this sample under every pre-set test'; it would not mean significant or profitable.
- Read the table by the columns **gain on 26** (what the early exit saves on initial-stop trades) against **gain on 46** (what it costs on the other trades): a rule that saves on the 26 but cuts winners in the 46 gives the money back.

## 7. Limits and what more data is needed

- 72 trades over 7 trading days: one market mood (high volatility). The same grid on 2015-2022 candles would give 100,000+ trades, but candles hide the order of prices inside a minute, so tick data of past years would be needed for a trustworthy -2/-3 test (candles cannot say whether a -2 touch came before the +2 move).
- The grid has 72 models on 72 trades: some will look good by luck. No parameter is chosen here.
- The early exit is applied to each trade alone. In the live bot an earlier exit also changes what the bot can enter next (one side at a time, 40 a day); that effect is not simulated.
- Baseline results are the real fills; early-exit fills are modelled from real ticks with an assumed slippage 0.12 (sensitivity 0.30) and a 10 s (40 s) delay. A real stop order can fill differently inside fast ticks.
- The ledger's own stop levels differ a little in the first days (an earlier stop size); the rule never widens the existing stop.
