# Development measurements (no price after any signal was read)

```json
{
 "measured_on": "Standard ticks 2023-11 to 2025-07",
 "box_minutes": 10,
 "box_ratio_cut_atr_h1": 0.2622,
 "speed_ratio_cut": 1.562,
 "imbalance_cut": 0.314,
 "min_quotes_10s": 10,
 "news_buffers": {
  "NFP, CPI, FOMC": {
   "events": 68,
   "before_min": 30,
   "after_min": 116,
   "measured_after_min": 116
  },
  "ISM": {
   "events": 40,
   "before_min": 30,
   "after_min": 30,
   "measured_after_min": 6
  }
 }
}
```

## News: 1-minute range against quiet days (5-minute smoothed median)

| group          |   minutes_from_event |   range_vs_quiet_days |
|:---------------|---------------------:|----------------------:|
| NFP, CPI, FOMC |                  -30 |                  1.12 |
| NFP, CPI, FOMC |                  -15 |                  1.17 |
| NFP, CPI, FOMC |                   -5 |                  1.22 |
| NFP, CPI, FOMC |                    0 |                  3.4  |
| NFP, CPI, FOMC |                    5 |                  3.03 |
| NFP, CPI, FOMC |                   15 |                  2.52 |
| NFP, CPI, FOMC |                   30 |                  2.16 |
| NFP, CPI, FOMC |                   45 |                  2.4  |
| NFP, CPI, FOMC |                   60 |                  1.92 |
| NFP, CPI, FOMC |                   90 |                  1.58 |
| NFP, CPI, FOMC |                  120 |                  1.47 |
| ISM            |                  -30 |                  1.05 |
| ISM            |                  -15 |                  1    |
| ISM            |                   -5 |                  1.08 |
| ISM            |                    0 |                  1.52 |
| ISM            |                    5 |                  1.6  |
| ISM            |                   15 |                  1.29 |
| ISM            |                   30 |                  1.38 |
| ISM            |                   45 |                  1.15 |
| ISM            |                   60 |                  1.14 |
| ISM            |                   90 |                  1.14 |
| ISM            |                  120 |                  1.21 |

## How often the proposed setup would signal in development

- Session days: 439. Compression boxes armed: 6,980; boxes broken within 5 minutes: 6,100.
- Breaks that also passed speed, direction, session and news: 694.
- Of those, planned loss at or below $4.00 (model spread $0.26): 642 (BUY 304, SELL 338) = 1.46 per session day.
- Planned loss of those, dollars: median 1.96, 10th percentile 1.30, 90th 3.17.
- Round-trip friction (spread 0.26 + two slippages of 0.1) as a share of the median planned loss: 23%.
- Share of these entry quotes where the raw Standard spread was $0.35 or less: 31.6%.
- A simple scale-up to about 330 validation session days gives about 483 signals. Validation may differ: gold's larger moves there can make more boxes too wide for the $4 cap (not measured, on purpose).
