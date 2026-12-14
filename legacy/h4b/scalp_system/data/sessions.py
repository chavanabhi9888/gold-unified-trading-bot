"""Session masks. Broker server time (naive) -> tz-aware via the configured server_tz -> each session's local clock (DST-safe)."""
import numpy as np
import pandas as pd


def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def to_local(times, server_tz: str, tz: str) -> pd.DatetimeIndex:
    """Ambiguous (DST fall-back hour) -> NaT; non-existent (spring-forward) shifted. NaT rows are treated as 'outside'."""
    t = pd.DatetimeIndex(times).tz_localize(server_tz, ambiguous="NaT", nonexistent="shift_forward")
    return t.tz_convert(tz)


def session_mask(times, server_tz: str, sess) -> np.ndarray:
    loc = to_local(times, server_tz, sess.tz)
    mins = np.asarray(loc.hour * 60 + loc.minute, dtype=float)       # NaN where NaT
    s, e = _minutes(sess.start), _minutes(sess.end)
    ok = ~np.isnan(mins)
    return ok & (mins >= s) & (mins < e)


def all_masks(times, settings) -> dict:
    return {name: session_mask(times, settings.instrument.server_tz, s) for name, s in settings.sessions.items()}


def trade_window(times, settings) -> np.ndarray:
    m = all_masks(times, settings)
    w = np.zeros(len(times), bool)
    for name in settings.trade_windows:
        w |= m[name]
    return w


def label_sessions(times, settings) -> np.ndarray:
    """Per bar label for reporting: london / new_york / overlap / asian / other."""
    m = all_masks(times, settings)
    lon, ny = m.get("london", np.zeros(len(times), bool)), m.get("new_york", np.zeros(len(times), bool))
    out = np.full(len(times), "other", dtype=object)
    out[m.get("asian", np.zeros(len(times), bool))] = "asian"
    out[lon] = "london"; out[ny] = "new_york"; out[lon & ny] = "overlap"
    return out
