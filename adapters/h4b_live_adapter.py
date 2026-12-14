"""Live wrapper for forward_h4b: sees the breakout on the candle that JUST closed (the frozen adapters/h4b_adapter.py and the frozen strategy are not modified).

Why. The frozen strategy skips the newest candle (`j + 1 >= n`, because a backtest enters on the NEXT candle), so on live data it only reports a breakout one candle later. The old bot therefore never traded
(its test `signal.idx == n - 1` can never be true), and the first native port entered one candle (5 minutes) after the backtest does; in the history that cost about 0.1R per trade.

How. One placeholder candle (open = high = low = close = the last close, tick volume 0, same spread) is appended after the last closed candle, standing for the candle that is about to open. The placeholder is the only
thing that changes: every indicator and condition at the real last candle uses candles up to and including it only, and the placeholder itself can never signal (volume 0 is not above 1.5 x the mean). So the signals
for the real candles are exactly the ones the full history gives (tests/test_h4b_live_wrapper.py checks this against the frozen strategy on history). The signal can be acted on at that candle's close, the backtest's entry.

  python h4b_live_adapter.py signals [--lookback N] --out y.json     candidates of the last N closed M5 candles (default 1), same JSON as h4b_adapter.py signals
"""
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import h4b_adapter as A  # noqa: E402  (frozen glue: verify_frozen, load, live_frames, candidates, js)


def extend(m5: pd.DataFrame) -> pd.DataFrame:
    """Closed M5 candles + one placeholder for the candle that is about to open."""
    last = m5.iloc[-1]
    ph = {c: last[c] for c in m5.columns}
    ph.update(time=last["time"] + pd.Timedelta(minutes=5), open=last["close"], high=last["close"], low=last["close"], close=last["close"], tick_volume=0)
    return pd.concat([m5, pd.DataFrame([ph])], ignore_index=True)


def live_signals(S, MarketData, SessionBreakout, m5: pd.DataFrame, h1: pd.DataFrame, lookback: int = 1) -> tuple[list, object]:
    """Signals of the last `lookback` closed candles of m5 (the placeholder is excluded). Returns (candidate dicts, market data of the extended frame)."""
    d = MarketData(extend(m5), h1, S)
    sigs = [g for g in SessionBreakout(S).generate(d) if g.idx != d.n - 1]
    return A.candidates(sigs, d, lookback + 1), d


def main():
    a = sys.argv[1:]
    arg = lambda k, dflt=None: a[a.index(k) + 1] if k in a else dflt
    if a[0] != "signals":
        raise SystemExit("unknown mode")
    S, MarketData, SessionBreakout = A.load()
    frames, now = A.live_frames()
    cands, d = live_signals(S, MarketData, SessionBreakout, frames["M5"], frames["H1"], int(arg("--lookback", 1)))
    res = dict(mode="signals", server_now=now, last_closed_bar=str(frames["M5"]["time"].iloc[-1]), bars=int(d.n - 1), candidates=cands)
    Path(arg("--out")).write_text(json.dumps(res, default=A.js), encoding="utf-8")


if __name__ == "__main__":
    main()
