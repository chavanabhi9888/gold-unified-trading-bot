# MA 1m scalp variant: stop 4, target 4, trail 2 behind best from +3

Read-only tick replay (same as the other scalp tests, slip 0.12). Train = first 4 days, test = last 3.

| Filter | Slip | Trades | Win % | Total $ | Train $ | Test $ | Stop hits (n / $) | Target hits (n / $) | Trail hits (n / $) |
|---|---|---|---|---|---|---|---|---|---|
| none | 0.12 | 255 | 51 | -129.5 | -20.2 | -109.3 | 124 / -511.9 | 80 / 320.0 | 49 / 64.3 |
| none | 0.3 | 255 | 51 | -160.7 | -38.1 | -122.6 | 124 / -534.2 | 80 / 320.0 | 49 / 55.5 |
| 08-20 server hours | 0.12 | 148 | 47 | -95.4 | -45.2 | -50.1 | 76 / -313.7 | 48 / 192.0 | 22 / 28.3 |
| 08-20 server hours | 0.3 | 148 | 47 | -113.0 | -57.1 | -55.9 | 76 / -327.4 | 48 / 192.0 | 22 / 24.3 |