"""forward_h4b with LONGER breakout hours (owner's request, 3 Dec 2026). NOT the tested strategy: in the 2015-2022 comparison the added hours lost (reports/h4b_hours/REPORT.md).

  London range 07:00-08:00 UTC   : breakouts until the New York range starts (13:30 UTC)      instead of 11:00 UTC
  New York range 13:30-14:30 UTC : breakouts until the New York session ends (16:00 New York)  instead of 17:30 UTC

Everything else is the frozen strategy. The frozen files (adapters/h4b_adapter.py, legacy/h4b) are not changed: only the strategy module's two hour settings are replaced in memory while it runs.
Read-only: candles from the Standard terminal, no order. Same command line and JSON as h4b_live_adapter.py, plus "extra_hours" on a candidate outside the original 3 hours.

  python h4b_long_live_adapter.py signals [--lookback N] --out y.json"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import h4b_adapter as A  # noqa: E402  (frozen glue: verify_frozen, load, live_frames, candidates, js)
import h4b_live_adapter as L  # noqa: E402

HOURS = {"london": 5.5, "new_york": 9}            # New York is cut earlier by the strategy's own session window (16:00 New York)
OLD_END_UTC = {"london": 11 * 60, "new_york": 17 * 60 + 30}
SERVER_TZ = ZoneInfo("Europe/Athens")


def longer(SessionBreakout):
    """The frozen strategy class, run once per session with that session's longer breakout window."""

    class LongerHours(SessionBreakout):
        def generate(self, d):
            mod = sys.modules[SessionBreakout.__module__]
            ranges, hours = dict(mod.RANGES_UTC), mod.BREAKOUT_HOURS
            out = []
            try:
                for name, h in HOURS.items():
                    mod.RANGES_UTC, mod.BREAKOUT_HOURS = {name: ranges[name]}, h
                    out += SessionBreakout.generate(self, d)
            finally:
                mod.RANGES_UTC, mod.BREAKOUT_HOURS = ranges, hours
            return sorted(out, key=lambda x: x.idx)

    return LongerHours


def mark_extra(cands: list) -> list:
    for c in cands:
        utc = datetime.fromisoformat(c["bar_time"]).replace(tzinfo=SERVER_TZ).astimezone(timezone.utc)
        c["extra_hours"] = bool(c.get("session") in OLD_END_UTC and utc.hour * 60 + utc.minute >= OLD_END_UTC[c["session"]])
    return cands


def main():
    a = sys.argv[1:]
    arg = lambda k, dflt=None: a[a.index(k) + 1] if k in a else dflt
    if a[0] != "signals":
        raise SystemExit("unknown mode")
    S, MarketData, SessionBreakout = A.load()
    frames, now = A.live_frames()
    cands, d = L.live_signals(S, MarketData, longer(SessionBreakout), frames["M5"], frames["H1"], int(arg("--lookback", 1)))
    res = dict(mode="signals", server_now=now, last_closed_bar=str(frames["M5"]["time"].iloc[-1]), bars=int(d.n - 1), candidates=mark_extra(cands))
    Path(arg("--out")).write_text(json.dumps(res, default=A.js), encoding="utf-8")


if __name__ == "__main__":
    main()
