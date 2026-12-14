# SCALP2-M1: 1-minute patterns, $2 within the entry candle and the next

Plan and pass rule (written first): `research/scalp2/PLAN_m1.md`.

GOLD M1, 21 Nov 2021 to 24 Nov 2026. 1,772,543 candles.

## How often gold moves far enough from an entry candle's open, within two candles

| Year | candle range, middle | up $2.50 | down $2.50 | up $3.00 | down $3.00 |
|---|---|---|---|---|---|
| 2021 | $0.35 | 0.4% | 0.4% | 0.2% | 0.2% |
| 2022 | $0.43 | 0.8% | 0.8% | 0.4% | 0.5% |
| 2023 | $0.38 | 0.5% | 0.6% | 0.3% | 0.3% |
| 2024 | $0.55 | 1.3% | 1.6% | 0.7% | 0.9% |
| 2025 | $1.03 | 8.0% | 8.5% | 5.3% | 5.8% |
| 2026 | $1.91 | 23.1% | 23.2% | 17.5% | 17.6% |

## Result

- Versions tried: 135; with at least 200 discovery trades: 135.
- Kept on discovery (average above $0 at spread $0.50): **0**.
- Confirmed on the holdout: **0**.

## Kept versions

None.

## The 12 best on discovery (at spread $0.50)

| version | disc. trades | disc. $2 reached | disc. avg $ | hold. trades | hold. $2 reached | hold. avg $ | hold. net $ | hold. avg $ at spread $1 |
|---|---|---|---|---|---|---|---|---|
| long wick, fade, size $3+, stop none | 244 | 24.6% | -0.227 | 1927 | 38.7% | -0.539 | -1038 | -1.034 |
| long wick, fade, size $3+, stop $3 | 244 | 23.8% | -0.260 | 1927 | 33.0% | -0.560 | -1080 | -1.033 |
| three in a row, fade, size $3+, stop none | 1175 | 24.9% | -0.283 | 10164 | 41.2% | -0.418 | -4244 | -0.898 |
| long wick, fade, size $3+, stop $2 | 244 | 21.7% | -0.306 | 1927 | 27.5% | -0.552 | -1063 | -1.002 |
| big body, fade, size $3+, stop none | 1693 | 23.4% | -0.313 | 6133 | 37.0% | -0.403 | -2470 | -0.881 |
| three in a row, fade, size $3+, stop $2 | 1175 | 22.2% | -0.313 | 10164 | 29.1% | -0.471 | -4786 | -0.923 |
| volume spike, fade, size $3+, stop none | 329 | 27.4% | -0.325 | 341 | 39.3% | -0.475 | -162 | -0.977 |
| three in a row, fade, size $3+, stop $3 | 1175 | 24.0% | -0.327 | 10164 | 34.3% | -0.487 | -4945 | -0.944 |
| big body, fade, size $3+, stop $3 | 1693 | 22.3% | -0.327 | 6133 | 30.1% | -0.478 | -2933 | -0.922 |
| computer search, top 0.05%, stop $3 | 567 | 42.9% | -0.332 | 21320 | 41.8% | -0.676 | -14413 | -1.087 |
| inside-bar break, fade, size $3+, stop $2 | 481 | 23.7% | -0.333 | 7883 | 27.9% | -0.503 | -3967 | -0.951 |
| inside-bar break, fade, size $3+, stop $3 | 481 | 26.2% | -0.341 | 7883 | 32.9% | -0.530 | -4181 | -0.985 |

## Computer search

Ability to rank candles (0.50 = coin toss, 1.00 = perfect): BUY 0.932 discovery / 0.801 holdout; SELL 0.931 / 0.797. (It can score high just by knowing WHEN gold moves a lot, without knowing which way.)

| version | disc. trades | disc. $2 reached | disc. avg $ | hold. trades | hold. $2 reached | hold. avg $ | hold. net $ | hold. avg $ at spread $1 |
|---|---|---|---|---|---|---|---|---|
| computer search, top 0.05%, stop $2 | 567 | 36.0% | -0.353 | 21320 | 32.6% | -0.623 | -13281 | -1.003 |
| computer search, top 0.05%, stop $3 | 567 | 42.9% | -0.332 | 21320 | 41.8% | -0.676 | -14413 | -1.087 |
| computer search, top 0.05%, stop none | 567 | 46.2% | -0.375 | 21320 | 56.1% | -0.612 | -13042 | -1.106 |
| computer search, top 0.2%, stop $2 | 1820 | 29.3% | -0.449 | 52593 | 31.2% | -0.569 | -29911 | -0.991 |
| computer search, top 0.2%, stop $3 | 1820 | 33.7% | -0.424 | 52593 | 38.1% | -0.604 | -31752 | -1.047 |
| computer search, top 0.2%, stop none | 1820 | 35.5% | -0.454 | 52593 | 46.4% | -0.575 | -30216 | -1.065 |
| computer search, top 1%, stop $2 | 7659 | 20.6% | -0.507 | 113507 | 26.4% | -0.524 | -59433 | -0.970 |
| computer search, top 1%, stop $3 | 7659 | 22.2% | -0.514 | 113507 | 30.5% | -0.547 | -62064 | -1.017 |
| computer search, top 1%, stop none | 7659 | 22.7% | -0.534 | 113507 | 34.6% | -0.554 | -62908 | -1.047 |
## Added after the result (information only, not part of the plan)
- **BUY and SELL opened together** after every candle, or only after candles with a range of $2+, $3+ or $5+ (each side a $2 target; stop $2, $3 or none; two candles): every combination lost per pair on both periods, between -$0.98 and -$1.60 at spread $0.50 and between -$1.90 and -$2.40 at spread $1.00.
- **No-spread check:** trading in the pattern's direction averaged between -$0.33 and -$0.01 per trade. This points to a small tendency to turn back after these candles, but smaller than a $0.50 spread: no fade version was profitable at that spread on discovery.

Verdict: **no 1-minute version tested here is profitable with a $0.50 spread, and none with $1.00 among those checked.**
