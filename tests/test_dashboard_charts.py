"""Dashboard chart screenshots and live prices (dashboard_web/charts.py) and the server endpoint that serves them. No terminal, no real ledgers."""
import importlib.util
import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

HERE = Path(r"C:\GOLD_UNIFIED\dashboard_web")


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    import sys
    sys.path.insert(0, str(HERE))
    sys.path.insert(0, r"C:\GOLD_UNIFIED")
    spec.loader.exec_module(m)
    return m


C = load("charts")
S = C.S


def candles(n=120, tf=240, start="2026-11-01"):
    t = pd.date_range(start, periods=n, freq=f"{tf}min")
    rng = np.random.default_rng(1)
    close = 3600 + np.cumsum(rng.normal(0, 4, n))
    open_ = np.r_[close[0], close[:-1]]
    return pd.DataFrame(dict(t=t, open=open_, close=close, high=np.maximum(open_, close) + 2, low=np.minimum(open_, close) - 2))


def trade(**kw):
    base = dict(id="D1", src="demo", bot="H4PB", strategy="h4pb", strategy_raw="forward_h4pb_native", market="GOLD", side="SELL", lots=0.01, entry=3590.0, sl=3640.0, tp=3440.0, sl_now=None, exit=None,
                open="2026-11-10T20:00:00+05:30", close=None, status="open", pnl=None, r=None, extra=dict(ticket=1, protective=False))
    base.update(kw)
    return base


def test_window_covers_the_trade_and_is_capped():
    d = candles(400)
    t_in = pd.Timestamp("2026-11-20 08:00")
    w = C.window(d, t_in, pd.Timestamp("2026-11-22 08:00"), 240)
    assert w["t"].min() <= t_in and w["t"].max() >= pd.Timestamp("2026-11-22 08:00") and len(w) <= 170
    assert len(C.window(d, pd.Timestamp("2026-11-01"), pd.Timestamp("2026-12-30"), 240)) == 170
    assert C.window(d, t_in, None, 240)["t"].iloc[-1] == d["t"].iloc[-1]                       # an open trade is drawn up to the latest candle


@pytest.mark.parametrize("kw", [dict(), dict(side="BUY", entry=3580.0, sl=3530.0, tp=3730.0), dict(extra=dict(ticket=1, protective=True), tp=3100.0),
                                dict(status="closed", exit=3500.0, close="2026-11-12T08:00:00+05:30", pnl=0.9, r=1.8), dict(src="shadow", status="closed", exit=None, r=-0.72, pnl=-35.0, tp=None)])
def test_render_makes_a_png_for_every_kind_of_trade(kw):
    t = trade(**kw)
    t_in = C.utc_naive(t["open"])
    d = C.window(candles(300, start="2026-11-05"), t_in, C.utc_naive(t["close"]) if t["src"] == "demo" else None, 240)
    png = C.render(t, d, 240, live_price=3570.0)
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and len(png) > 8000


def test_needs_render_draws_closed_trades_once_and_open_trades_every_run(tmp_path):
    png = tmp_path / "x.png"
    assert C.needs_render(trade(), png, False)                                                  # missing file
    png.write_bytes(b"x")
    assert C.needs_render(trade(status="open"), png, False)                                     # open: refreshed each run
    done = trade(status="closed", close="2020-01-01T00:00:00+00:00")
    assert not C.needs_render(done, png, False) and C.needs_render(done, png, True)             # closed long ago: left alone unless forced
    later = trade(status="closed", close="2099-01-01T00:00:00+00:00")
    assert C.needs_render(later, png, False)                                                    # the picture was made while it was open: the final one is drawn once


def test_server_finds_the_screenshots_by_ticket_and_signal_id_and_serves_live_prices(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "IMAGE_ROOT", tmp_path)
    (tmp_path / "H4PB").mkdir()
    (tmp_path / "H4PB" / "2388983464.png").write_bytes(b"\x89PNG")
    (tmp_path / "H4PB" / "503924865fabd751fe4d246e.png").write_bytes(b"\x89PNG")
    assert S.images_for("H4PB", "2388983464") == ["/img/H4PB/2388983464.png"]
    assert S.images_for("H4PB", "503924865fabd751fe4d246e") == ["/img/H4PB/503924865fabd751fe4d246e.png"] and S.images_for("H4PB", "999") == []
    (tmp_path / "live.json").write_text(json.dumps(dict(updated="2026-11-26T11:00:00+00:00", prices=dict(GOLD=dict(bid=3567.5, ask=3568.1, source="terminal")))))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        live = json.loads(urllib.request.urlopen(base + "/api/live").read())
        assert live["prices"]["GOLD"]["bid"] == 3567.5
        assert urllib.request.urlopen(base + "/img/H4PB/2388983464.png").read() == b"\x89PNG"
        (tmp_path / "live.json").unlink()
        assert json.loads(urllib.request.urlopen(base + "/api/live").read()) == {"updated": None, "prices": {}}
    finally:
        srv.shutdown()
        srv.server_close()


def test_the_generator_never_sends_orders_or_writes_outside_its_folder():
    src = (HERE / "charts.py").read_text(encoding="utf-8").split('"""', 2)[2]
    for banned in ("order_send", "order_check", "positions_get", "history_deals", "INSERT INTO", "UPDATE ", "DELETE FROM", ".env"):
        assert banned not in src, banned
    assert "symbol_info_tick" in src and src.count("write_bytes") + src.count("write_text") == 2        # the chart PNG and live.json only


def test_fetch_prices_falls_back_to_the_last_candle_when_the_terminal_is_unavailable(monkeypatch):
    monkeypatch.setattr(C, "candles", lambda store, tf: candles(20, 15))
    monkeypatch.setitem(__import__("sys").modules, "MetaTrader5", None)                           # importing it now fails
    p = C.fetch_prices({"GOLD"})
    assert p["GOLD"]["source"] == "last candle close" and p["GOLD"]["bid"] > 0
    assert C.fetch_prices(set()) == {}


def test_live_prices_only_touch_the_terminal_when_a_trade_is_open_and_write_only_live_json(tmp_path, monkeypatch):
    LP = load("live_prices")
    monkeypatch.setattr(LP.S, "IMAGE_ROOT", tmp_path)
    monkeypatch.setattr(LP.S, "demo_trades", lambda bot: [])
    boom = type("M", (), {"initialize": lambda *a, **k: (_ for _ in ()).throw(AssertionError("terminal must not be used"))})
    monkeypatch.setitem(__import__("sys").modules, "MetaTrader5", boom)
    assert LP.main() == {"open_markets": []} and not (tmp_path / "live.json").exists()                  # nothing open: no terminal access, no file

    from types import SimpleNamespace as NS

    class Term:
        calls = []

        def initialize(self, *a, **k):
            return True

        def shutdown(self):
            return True

        def symbol_select(self, s, v):
            return True

        def symbol_info_tick(self, s):
            self.calls.append(s)
            return NS(bid=3567.5, ask=3568.1)

    class NoLock:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    term = Term()
    monkeypatch.setitem(__import__("sys").modules, "MetaTrader5", term)
    monkeypatch.setattr("gold_unified.lock.FileLock", NoLock)
    monkeypatch.setattr(LP.S, "demo_trades", lambda bot: [dict(market="GOLD", status="open")] if bot == "ALL" else [])
    (tmp_path / "live.json").write_text(json.dumps(dict(updated="x", prices=dict(BTCUSD=dict(bid=1.0, ask=2.0)), excursions=dict(D1=dict(best=1.0)), watch=dict(price=1.0), news_panel=dict(rule="r"))))
    r = LP.main()
    assert r == {"open_markets": ["GOLD"], "updated": ["GOLD"]} and term.calls == ["GOLD"]                # only the market of the open trade
    j = json.loads((tmp_path / "live.json").read_text())
    assert j["prices"]["GOLD"]["bid"] == 3567.5 and j["prices"]["BTCUSD"]["bid"] == 1.0                    # the other market's last price is kept
    assert j["excursions"] == {"D1": {"best": 1.0}}                                                           # the minute task keeps what the chart task saved
    assert j["watch"] == {"price": 1.0} and j["news_panel"] == {"rule": "r"}


def test_excursions_use_only_candles_inside_the_trade_and_follow_the_side(monkeypatch):
    t = pd.date_range("2026-11-26 10:00", periods=6, freq="15min")
    d = pd.DataFrame(dict(t=t, open=100.0, close=100.0, high=[150.0, 103, 104, 101, 101, 160], low=[50.0, 99, 96, 98, 99, 40]))
    monkeypatch.setattr(C, "candles", lambda store, tf: d)
    base = dict(src="demo", status="closed", market="GOLD", entry=100.0, exit=105.0, open="2026-11-26T10:05:00+00:00", close="2026-11-26T11:16:00+00:00")
    got = C.excursions([dict(base, id="S", side="SELL"), dict(base, id="B", side="BUY", exit=95.0), dict(base, id="X", side="BUY", status="open"), dict(base, id="Y", side="BUY", close="2026-11-27T11:16:00+00:00")])
    assert got["S"] == dict(best=4.0, worst=-5.0, tf=15, candles=4) and got["B"] == dict(best=4.0, worst=-5.0, tf=15, candles=4)      # the 10:00 and 11:15 part-candles are left out
    assert set(got) == {"S", "B"}                                                                             # open trades and trades the candles do not cover are skipped


def test_the_page_shows_live_pl_in_the_orders_table_and_headline():
    html = (HERE / "index.html").read_text(encoding="utf-8")
    assert "Open P/L" in html and "Net P/L · live" in html and "live-dot" in html and "now ${fmt(c.px)}" in html and "setInterval(loadLive, 15000)" in html


def test_the_slow_chart_run_never_overwrites_a_newer_terminal_price(tmp_path):
    f = tmp_path / "live.json"
    f.write_text(json.dumps(dict(updated="x", prices=dict(GOLD=dict(bid=3567.4, ask=3568.0, time="2026-11-26T12:15:40+00:00", source="terminal")))))
    fallback = dict(GOLD=dict(bid=3560.0, ask=3560.0, time="2026-11-26 11:45:00Z", source="last candle close"), BTCUSD=dict(bid=60000.0, ask=60000.0, time="2026-11-26 08:00:00Z", source="last candle close"))
    m = C.merge_prices(f, fallback)
    assert m["GOLD"]["source"] == "terminal" and m["GOLD"]["bid"] == 3567.4 and m["BTCUSD"]["bid"] == 60000.0         # newer wins per market, new markets are added
    newer = C.merge_prices(f, dict(GOLD=dict(bid=3570.0, ask=3570.5, time="2026-11-26T12:20:00+00:00", source="terminal")))
    assert newer["GOLD"]["bid"] == 3570.0
