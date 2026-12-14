"""h4b TRAILING BREAKOUT (owner's request, 3 Dec 2026, demo learning). NOT proven: it lost in every year 2015-2022 (reports/h4b_hours/TRAILING_BREAKOUT.md).

Simple rules: range = London 07:00-08:00 and New York 13:30-14:30 UTC. A signal is the FIRST M5 close outside the range, once per session and direction; London until 13:30 UTC, New York until
16:00 New York time. No volume, range-size or cost filter. Stop distance 2 x ATR(14) of M5. The stop and target are trailed by the demo bot.
Read-only: candles from the Standard terminal, no order. Same command line and JSON shape as h4b_live_adapter.py.

  python h4b_trail_live_adapter.py signals [--lookback N] --out y.json"""
import json
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import h4b_adapter as A  # noqa: E402  (only its live candle reader and JSON helper)

SERVER_TZ, NY = ZoneInfo("Europe/Athens"), ZoneInfo("America/New_York")
ATR_MULT = 2.0


def candidates(m5: pd.DataFrame, lookback: int = 1) -> list:
    """Closed M5 candles (time = candle open, server time) -> the breakouts whose candle is among the last `lookback`."""
    d = m5.reset_index(drop=True)
    pc = d.close.shift(1)
    atr = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean()
    utc = d.time.dt.tz_localize(SERVER_TZ, ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC")
    ny = utc.dt.tz_convert(NY)
    mins, ny_min, date = utc.dt.hour * 60 + utc.dt.minute, ny.dt.hour * 60 + ny.dt.minute, utc.dt.date
    out = []
    for day in sorted(set(date.iloc[-lookback:].dropna())):
        today = date == day
        for session, a, b in (("london", 420, 480), ("new_york", 810, 870)):
            rng = d[today & (mins >= a) & (mins < b)]
            if not len(rng):
                continue
            hi, lo = float(rng.high.max()), float(rng.low.min())
            window = today & (mins >= b) & ((mins < 810) if session == "london" else ((ny_min < 16 * 60) & (ny_min >= 9 * 60)))
            for side, beyond in ((1, d.close > hi), (-1, d.close < lo)):
                hits = d.index[window & beyond]
                if len(hits) and hits[0] >= len(d) - lookback and atr.iat[hits[0]] > 0:
                    i = int(hits[0])
                    out.append(dict(variant="trail", bar_time=str(d.time.iat[i]), bar_close=str(d.time.iat[i] + pd.Timedelta(minutes=5)), side=side, open=float(d.open.iat[i]), close=float(d.close.iat[i]),
                                    atr=float(atr.iat[i]), sl_dist=ATR_MULT * float(atr.iat[i]), session=session, range_low=lo, range_high=hi, idx=i))
    return sorted(out, key=lambda c: c["idx"])


def main():
    a = sys.argv[1:]
    arg = lambda k, dflt=None: a[a.index(k) + 1] if k in a else dflt
    if a[0] != "signals":
        raise SystemExit("unknown mode")
    frames, now = A.live_frames()
    res = dict(mode="signals", server_now=now, last_closed_bar=str(frames["M5"]["time"].iloc[-1]), bars=len(frames["M5"]), candidates=candidates(frames["M5"], int(arg("--lookback", 1))))
    Path(arg("--out")).write_text(json.dumps(res, default=A.js), encoding="utf-8")


if __name__ == "__main__":
    main()
