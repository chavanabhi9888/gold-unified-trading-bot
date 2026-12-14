"""Shadow adapter for S4 and S4N. Runs the FROZEN code in legacy/s4 (byte-identical copy, hash-checked every run) in its own process.
S4 = strategy.candidates.DonchianTSMOM (N=80, trail 3.0, init stop 2.5 ATR, EMA50 slope 6); S4N = strategy.news_aware.NewsAwareS4 with its frozen NewsGuard,
fed timed US events from the extended calendar. Outcomes come from the frozen research.backtest.run_backtest on M1 bars (its own costs: real spread + 0.10 slippage).

  python s4_adapter.py seed|update|signals|settle  [--in x.json] --out y.json
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
LEGACY = ROOT / "legacy" / "s4"
STORE = ROOT / "data" / "s4store"
PARAMS = dict(N=80, trail_atr=3.0, init_sl_atr=2.5, ema_slope_bars=6)          # the frozen S4 configuration
import os
FORWARD_START = pd.Timestamp(os.environ.get("GOLD_S4_FORWARD_START", "2026-11-23 00:00"), tz="UTC")   # first untouched day (forward test); env override only for equivalence tests
CATCHUP_HOURS = 24                                                             # re-offer signals of the last 24 h after a missed run (ids dedupe)
STD_TERMINAL = "C:/Program Files/XMTrading MT5/terminal64.exe"


def verify_frozen():
    man = json.loads((LEGACY / "MANIFEST.json").read_text(encoding="utf-8"))["files"]
    for rel, h in man.items():
        if hashlib.sha256((LEGACY / rel).read_bytes()).hexdigest() != h:
            raise SystemExit(f"FROZEN CODE CHANGED: {rel} does not match its manifest hash - refusing to run")
    extra = {p.relative_to(LEGACY).as_posix() for p in LEGACY.rglob("*.py")} - set(man)
    if extra:
        raise SystemExit(f"unexpected files in legacy/s4: {sorted(extra)}")


def js(x):
    if isinstance(x, (pd.Timestamp, np.datetime64)):
        return str(pd.Timestamp(x))
    if isinstance(x, np.floating):
        return float(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, float) and x != x:
        return None
    return x


def load():
    verify_frozen()
    sys.path.insert(0, str(LEGACY))
    import strategy.candidates as cand        # noqa: F401  (registers S4)
    import strategy.news_aware as na          # noqa: F401  (registers S4N)
    from strategy.base_strategy import MarketData
    from strategy.calendar_providers import CalendarEvent, CalendarProvider, CalendarSnapshot
    import research.backtest as bt
    return dict(cand=cand, na=na, MarketData=MarketData, CalendarEvent=CalendarEvent, CalendarProvider=CalendarProvider, CalendarSnapshot=CalendarSnapshot, bt=bt)


def _atomic_parquet(df, path):
    """Write to a temporary file in the same folder, then swap it in: readers never see a half-written store and a killed task cannot leave a truncated one (self-contained: adapters run in isolation)."""
    import time
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        df.to_parquet(tmp)
        for i in range(40):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:                      # Windows can refuse for an instant while a reader has the file open
                if i == 39:
                    raise
                time.sleep(0.1)
    finally:
        tmp.unlink(missing_ok=True)


def _read_parquet(path):
    """pd.read_parquet that retries the instant in which a writer swaps the file."""
    import time
    for i in range(30):
        try:
            return pd.read_parquet(path)
        except Exception as e:
            if not (isinstance(e, OSError) or type(e).__name__ in ("ArrowInvalid", "ArrowIOError")) or i == 29:
                raise
            time.sleep(0.1)


def h4_frame():
    return _read_parquet(STORE / "GOLD_H4.parquet")


def cmd_seed():
    STORE.mkdir(parents=True, exist_ok=True)
    src = ROOT / "work" / "repro_s4" / "src" / "datastore"
    h4 = pd.read_parquet(src / "GOLD_H4.parquet")
    _atomic_parquet(h4, STORE / "GOLD_H4.parquet")
    m1 = pd.read_parquet(src / "GOLD_M1.parquet")
    m1 = m1[m1["time"] >= m1["time"].iloc[-1] - pd.Timedelta(days=60)].reset_index(drop=True)
    _atomic_parquet(m1, STORE / "GOLD_M1.parquet")
    return dict(h4=len(h4), m1=len(m1), h4_last=str(h4["time"].iloc[-1]), m1_last=str(m1["time"].iloc[-1]))


def cmd_update(mods):
    import MetaTrader5 as mt5
    from data.mt5_connector import MT5Connector
    if not mt5.initialize(path=STD_TERMINAL):
        raise RuntimeError(f"MT5 initialize failed: {mt5.last_error()}")
    mt5.symbol_select("GOLD", True)
    added = {}
    for name, tf, cnt, f in (("H4", mt5.TIMEFRAME_H4, 80, "GOLD_H4.parquet"), ("M1", mt5.TIMEFRAME_M1, 30000, "GOLD_M1.parquet")):
        raw = mt5.copy_rates_from_pos("GOLD", tf, 0, cnt)
        if raw is None or len(raw) == 0:
            raise RuntimeError(f"no GOLD {name} data: {mt5.last_error()}")
        new = MT5Connector.rates_to_frame(raw).iloc[:-1]                  # the frozen converter; forming bar dropped
        old = _read_parquet(STORE / f)
        add = new[new["time"] > old["time"].iloc[-1]]
        if len(add):
            out = pd.concat([old, add], ignore_index=True)
            if name == "M1":
                out = out[out["time"] >= out["time"].iloc[-1] - pd.Timedelta(days=60)].reset_index(drop=True)
            _atomic_parquet(out, STORE / f)
        added[name] = len(add)
    mt5.shutdown()
    return dict(added=added, h4_last=str(h4_frame()["time"].iloc[-1]))


def make_market_data(mods, h4):
    empty = pd.DataFrame({c: pd.Series(dtype="float64") for c in ("open", "high", "low", "close", "volume", "spread")})
    empty.insert(0, "time", pd.Series(dtype="datetime64[ns, UTC]"))
    return mods["MarketData"](m15=empty, h1=empty, h4=h4.reset_index(drop=True), d1=empty)


def make_provider(mods):
    """Timed US events from the extended calendar for the frozen NewsGuard. Whole-day (time unpublished) rows cannot be represented here;
    those are handled by the project's own NewsCalendar classification."""
    CalendarEvent, CalendarSnapshot, CalendarProvider = mods["CalendarEvent"], mods["CalendarSnapshot"], mods["CalendarProvider"]
    names = {"NFP": "Non-Farm Payrolls", "CPI": "CPI m/m", "FOMC_STATEMENT": "FOMC Statement", "FOMC_PRESS_CONFERENCE": "FOMC Press Conference",
             "ISM_MANUFACTURING": "ISM Manufacturing PMI", "ISM_SERVICES": "ISM Services PMI"}
    cal = ROOT / "data" / "calendar"
    rows = []
    for f in ("us_news_calendar_base.csv", "us_news_calendar_extension.csv"):
        d = pd.read_csv(cal / f)
        d = d[~d["verification_status"].astype(str).str.startswith("UNVERIFIED_INFERRED")]
        rows.append(d[d["datetime_utc"].notna() & d["event_type"].isin(names)])
    d = pd.concat(rows)
    now = pd.Timestamp.now(tz="UTC")
    events = [CalendarEvent(name=names[r.event_type], currency="USD", impact="High", time_utc=pd.Timestamp(r.datetime_utc).tz_convert("UTC"),
                            source="gold_unified calendar", last_update=now) for r in d.itertuples()]

    class Provider(CalendarProvider):
        name = "gold_unified"

        def fetch(self):
            return CalendarSnapshot(events=events, source=self.name, last_update=now, total_rows=len(events), invalid_rows=0)
    return Provider()


def cmd_signals(mods, end_utc=None):
    h4 = h4_frame()
    if end_utc is not None:
        h4 = h4[h4["time"] + pd.Timedelta(minutes=240) <= pd.Timestamp(end_utc)]
    md = make_market_data(mods, h4)
    reg = mods["cand"].REGISTRY
    s4 = reg["S4_TSMOM_H4"](**PARAMS).generate(md)
    s4n = reg["S4N_TSMOM_H4_NEWS"](calendar=make_provider(mods), **PARAMS).generate(md)
    last_close = h4["time"].iloc[-1] + pd.Timedelta(minutes=240)

    def recent(df):
        t = pd.to_datetime(df["time"], utc=True)
        return df[(t >= max(FORWARD_START, last_close - pd.Timedelta(hours=CATCHUP_HOURS))) & (t <= last_close)]
    r4, r4n = recent(s4), recent(s4n)
    keep = set(pd.to_datetime(r4n["time"], utc=True).astype(str))
    out = []
    for _, r in r4.iterrows():
        T = pd.Timestamp(r["time"]).tz_convert("UTC")
        sig = {k: js(v) for k, v in r.to_dict().items()}
        row = h4[h4["time"] + pd.Timedelta(minutes=240) == T]
        server_open = str(row["time_server"].iloc[0]) if len(row) else None
        out.append(dict(signal_time_utc=str(T), bar_open_server=server_open, sig=sig, s4n_passes_frozen_gate=str(T) in keep))
    return dict(last_close_utc=str(last_close), h4_last=str(h4["time"].iloc[-1]), candidates=out)


def cmd_settle(mods, items):
    bt = mods["bt"]
    m1 = _read_parquet(STORE / "GOLD_M1.parquet")
    md1 = bt.M1Data(m1)
    spec = mods["cand"].DonchianTSMOM(**PARAMS).exit_spec()
    cm = bt.CostModel()
    results = []
    for it in items:
        sig = dict(it["sig"])
        sig["time"] = pd.Timestamp(sig["time"])
        df = pd.DataFrame([sig])
        tr = bt.run_backtest(df, md1, spec, cm, bt.RiskRules(max_trades_per_day=99, max_daily_loss_r=99, max_consecutive_losses=99))
        if len(tr) == 0:
            results.append(dict(signal_id=it["signal_id"], state="no_fill_or_open"))
            continue
        t = tr.iloc[0]
        limit = pd.Timestamp(t["entry_time"]) + pd.Timedelta(minutes=spec.max_hold_min)
        still_open = str(t["exit_reason"]).endswith("timeout") and m1["time"].iloc[-1] < limit
        if still_open:
            results.append(dict(signal_id=it["signal_id"], state="open", unrealised_r=float(t["r"]), entry_time=str(t["entry_time"])))
        else:
            results.append(dict(signal_id=it["signal_id"], state="closed", r_net=float(t["r"]), exit_reason=str(t["exit_reason"]), entry_time=str(t["entry_time"]),
                                exit_time=str(t["exit_time"]), entry_fill=float(t["entry"]), exit_fill=None, hold_min=float(t["hold_min"])))
    return dict(results=results, m1_last=str(m1["time"].iloc[-1]))


def main():
    a = sys.argv[1:]
    mode = a[0]
    arg = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    if mode == "seed":
        res = cmd_seed()
    else:
        mods = load()
        if mode == "update":
            res = cmd_update(mods)
        elif mode == "signals":
            res = cmd_signals(mods, arg("--end"))
        elif mode == "settle":
            res = cmd_settle(mods, json.loads(Path(arg("--in")).read_text(encoding="utf-8")))
        else:
            raise SystemExit("unknown mode")
    Path(arg("--out")).write_text(json.dumps(res, default=js), encoding="utf-8")


if __name__ == "__main__":
    main()
