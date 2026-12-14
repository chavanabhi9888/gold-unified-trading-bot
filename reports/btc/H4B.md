# h4b (current demo rules) on BTCUSD

The demo's CURRENT h4b rules (trailing breakout, longer hours) on BTCUSD, 2018-2026 (owner's request, 4 Dec 2026). One run, nothing tuned. Research only: no order, no bot change.

Signals : the live adapter's own function (adapters/h4b_trail_live_adapter.candidates): first M5 close outside the London 07-08 / New York 13:30-14:30 UTC range, once per session and direction.
Entry   : next candle's open. Stop 2 x ATR(14) M5 from the fill (R). Target 3R.
Trail   : after a candle closes with the best price at +1R or more, stop = 1R behind the best (never back), target = at least 2R ahead of the best.
Exit    : stop, target, flat before server midnight, or after 96 candles. No new entry in the last 30 minutes before server midnight. Weekdays (as on gold); weekends shown separately.
Costs   : Base = recorded spread. Stress = recorded spread + 0.02% slippage on entry and stop. Gross = no cost. Stop is checked before the target inside a candle. 0.01 lot = 0.01 BTC.

Data 2018-01-01 to 2026-11-25.

## Weekdays

| | trades | win % | net $ | average R | total R | profit factor | worst fall $ |
|---|---|---|---|---|---|---|---|
| Base | 5990 | 24 | -4284 | -1.236 | -7404 | 0.50 | -4300 |
| Stress | 5990 | 22 | -5226 | -1.345 | -8057 | 0.43 | -5241 |
| Gross | 5990 | 48 | +40 | +0.002 | +11 | 1.01 | -291 |

## Weekdays by year (Base)

| | trades | win % | net $ | average R | total R | profit factor | worst fall $ |
|---|---|---|---|---|---|---|---|
| 2018 | 676 | 9 | -373 | -2.289 | -1547 | 0.14 | -381 |
| 2019 | 692 | 1 | -622 | -3.569 | -2470 | 0.02 | -622 |
| 2020 | 660 | 1 | -834 | -3.434 | -2266 | 0.03 | -834 |
| 2021 | 696 | 30 | -1039 | -0.433 | -302 | 0.40 | -1046 |
| 2022 | 656 | 32 | -291 | -0.348 | -228 | 0.58 | -291 |
| 2023 | 674 | 30 | -160 | -0.386 | -260 | 0.63 | -166 |
| 2024 | 675 | 35 | -449 | -0.263 | -178 | 0.66 | -501 |
| 2025 | 685 | 40 | -329 | -0.122 | -84 | 0.79 | -394 |
| 2026 | 576 | 42 | -187 | -0.120 | -69 | 0.80 | -200 |

## Split (Base, weekdays)

| | trades | win % | net $ | average R | total R | profit factor | worst fall $ |
|---|---|---|---|---|---|---|---|
| BUY | 3033 | 24 | -1974 | -1.242 | -3766 | 0.54 | -2041 |
| SELL | 2957 | 24 | -2310 | -1.230 | -3638 | 0.47 | -2316 |
| London | 3161 | 21 | -2334 | -1.393 | -4402 | 0.41 | -2339 |
| New York | 2829 | 27 | -1950 | -1.061 | -3002 | 0.58 | -1993 |

## Weekends (Base)

| | trades | win % | net $ | average R | total R | profit factor | worst fall $ |
|---|---|---|---|---|---|---|---|
| Saturday + Sunday | 1327 | 19 | -927 | -0.714 | -948 | 0.30 | -941 |

Trades per signal day: 2.6. Exits: stop 75%, trail 23%, target 1%, time 1%.
Spread as a share of the stop distance: middle value 40%; above the BTC bot's 15% safety limit on 88% of trades.
Middle stop distance in 2026: $256 (= $2.56 at 0.01 lot).
