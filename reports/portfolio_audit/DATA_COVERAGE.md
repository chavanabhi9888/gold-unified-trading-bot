# Data coverage and limitations

| Strategy | Trade records | Dates | Dollars at 0.01 lot | Shadow trades | Actual demo trades | Main gap |
|---|---|---|---|---|---|---|
| P6 | 718 (+285 untouched; per-bar variants) | 2014-05 to 2026-11-14 | yes | 0 | 0 | BUY entry spread not charged |
| P9b | 361 (+166 untouched) | 2014-05 to 2026-08-20 | yes | 0 | 0 | same as P6; 245 copies of P6 trades |
| S4 | 291 | 2014-06 to 2026-11-23 | yes | 1 | 0 | no swap |
| S4N | **none** (period summaries only) | 2014-2026 | no | 1 | 0 | no trade list; proxy calendar |
| H4B | 258 (R only) | 2014-12 to 2026-11-16 | no | 0 | 0 | no prices |
| H4PB | 978 (several open) | 2014-04 to 2026-11-18 | yes | 6 | 3 | no slippage or swap; in-sample |

Combined window: 2018-06-18 to 2026-11-19. Trades outside it (not in combined figures): {'P6': 1, 'P9b': 0, 'S4': 98, 'H4B': 4, 'H4PB': 318}.
Demo equity record: 2026-11-24T20:49:54+00:00 to 2026-11-27T19:02:01+00:00, balance 9,982.34 to 9,864.15.

See REPORT.md section 11 for limits and metrics that could not be calculated.
