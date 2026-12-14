# MA 1m scalp: can it be made positive? (tune on first 4 days, test on last 3)

Train days: [datetime.date(2026, 11, 27), datetime.date(2026, 11, 30), datetime.date(2026, 12, 1), datetime.date(2026, 12, 2)]. Test days: [datetime.date(2026, 12, 3), datetime.date(2026, 12, 4), datetime.date(2026, 12, 7)]. 56 rule sets tried (7 stop/target pairs, trail on/off, 4 entry filters). Same tick replay, slip 0.12. Trail on = starts at 1.5 x stop, trails stop-size behind.

## Top 8 on the train days, and what they did on the unseen test days

| Stop | Target | Trail | Filter | Train trades | Train $ | Test trades | Test $ | Test win % |
|---|---|---|---|---|---|---|---|---|
| 6 | 12 | no | ATR>=median(1.88) | 70 | 228.7 | 61 | 63.5 | 41 |
| 6 | 12 | yes | ATR>=median(1.88) | 70 | 202.2 | 63 | 43.5 | 44 |
| 6 | 12 | no | ATR>=median and 08-20 | 40 | 145.8 | 32 | 59.3 | 47 |
| 6 | 12 | yes | ATR>=median and 08-20 | 40 | 119.1 | 32 | 28.5 | 47 |
| 4 | 8 | yes | none | 151 | 117.5 | 97 | -89.0 | 32 |
| 6 | 12 | yes | none | 134 | 95.7 | 84 | 75.2 | 49 |
| 4 | 6 | yes | none | 151 | 85.7 | 97 | -86.4 | 32 |
| 4 | 6 | no | none | 151 | 85.7 | 97 | -86.4 | 32 |

Rule sets positive on the train days: 38 of 56. Of those, positive on the test days too: 21.
Average test result of the 8 best-on-train: $1.0. Average test result of all rule sets: $-7.2.

## Best on the test days (information only; choosing by this would be cheating)

| Stop | Target | Trail | Filter | Train $ | Test $ |
|---|---|---|---|---|---|
| 6 | 12 | no | 08-20 server hours | 0.5 | 77.7 |
| 6 | 12 | yes | none | 95.7 | 75.2 |
| 6 | 12 | no | ATR>=median(1.88) | 228.7 | 63.5 |
| 6 | 12 | no | none | 69.4 | 61.9 |
| 6 | 12 | no | ATR>=median and 08-20 | 145.8 | 59.3 |