"""Read-only web dashboard (dashboard_web/server.py): access control, path safety, ledger reading, HTTP behaviour."""
import importlib.util
import json
import sqlite3
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

SRC = Path(r"C:\GOLD_UNIFIED\dashboard_web\server.py")
spec = importlib.util.spec_from_file_location("dash_server", SRC)
D = importlib.util.module_from_spec(spec)
spec.loader.exec_module(D)


def test_only_this_pc_and_tailscale_are_allowed():
    for ip in ("127.0.0.1", "127.5.5.5", "::1", "::ffff:127.0.0.1", "100.64.0.1", "100.100.1.2", "100.127.255.255", "::ffff:100.101.102.103"):
        assert D.allowed(ip, True), ip
    for ip in ("100.63.255.255", "100.128.0.1", "10.50.70.222", "172.19.160.1", "192.168.1.5", "8.8.8.8", "169.254.1.1", "fe80::1", "", "not-an-ip"):
        assert not D.allowed(ip, True), ip
    assert D.allowed("127.0.0.1", False) and not D.allowed("100.64.0.1", False)               # switch off: this PC only


def test_png_serving_is_confined_to_the_bot_chart_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(D, "IMAGE_ROOT", tmp_path)
    (tmp_path / "S4").mkdir()
    (tmp_path / "S4" / "123_entry.png").write_bytes(b"\x89PNG")
    (tmp_path / "S4" / "secret.txt").write_text("x")
    (tmp_path / "other.png").write_bytes(b"\x89PNG")
    assert D.safe_png("S4", "123_entry.png") is not None
    for bot, name in (("S4", "secret.txt"), ("S4", "../other.png"), ("..", "other.png"), ("S4", "..\\other.png"), ("S4", "a/b.png"), ("S4/..", "other.png"), ("S4", "x.png.txt"), ("", "123_entry.png")):
        assert D.safe_png(bot, name) is None, (bot, name)


@pytest.fixture()
def ledgers(tmp_path, monkeypatch):
    demo, shadow = tmp_path / "demo.db", tmp_path / "shadow.db"
    c = sqlite3.connect(demo)
    c.execute("""CREATE TABLE trades (ticket INTEGER, signal_id TEXT, strategy TEXT, version TEXT, market TEXT, symbol TEXT, direction INTEGER, lots REAL, open_time TEXT, open_price REAL, sl_initial REAL, tp_initial REAL,
                 sl_current REAL, tp_current REAL, entry_reason TEXT, spread_open REAL, slippage_open REAL, status TEXT, close_time TEXT, close_price REAL, exit_reason TEXT, net_pnl REAL, net_r REAL, exit_type TEXT, risk_usd REAL)""")
    c.execute("INSERT INTO trades VALUES (1,'a','forward_h4pb_native','v','GOLD','GOLD.i#',-1,0.01,'2026-11-26T06:06:55+00:00',3575.2,3614.33,3457.56,3614.33,3457.56,'why taken',0.3,0.1,'OPEN',NULL,NULL,NULL,NULL,NULL,NULL,39.1)")
    c.execute("INSERT INTO trades VALUES (2,'b','P6','v','GOLD','GOLD.i#',1,0.01,'2026-11-25T10:00:00+00:00',3500,3480,3560,3480,3560,'bounce',0.3,0.1,'CLOSED','2026-11-25T20:30:00+00:00',3560,'take profit',60.0,3.0,'strategy_target',20)")
    c.commit()
    c.close()
    c = sqlite3.connect(shadow)
    c.executescript("""CREATE TABLE signals (signal_id TEXT, created_utc TEXT, strategy TEXT, version TEXT, tier TEXT, market TEXT, bar_time TEXT, direction INTEGER, entry REAL, stop REAL, lots REAL, risk_usd REAL,
                  status TEXT, reason TEXT, signal_class TEXT, portfolio_status TEXT, group_name TEXT, risk_pct REAL, payload TEXT, block_reason TEXT, news_detail TEXT, entry_instant TEXT);
                  CREATE TABLE shadow_results (signal_id TEXT, market TEXT, direction INTEGER, entry_time TEXT, exit_time TEXT, entry_fill REAL, exit_fill REAL, bars_held INTEGER, r_price REAL, r_swap REAL, r_net REAL, risk_usd REAL, pnl_usd REAL, recorded_utc TEXT);""")
    c.execute("INSERT INTO signals VALUES ('s1abcdefghij','2026-11-26T06:12:00+00:00','forward_h4pb_native','H4PB-native','C','GOLD','2026-11-26 04:00:00',-1,3580.0,3619.0,NULL,50,'shadow','','VALID','ACCEPTED','METALS',0.5,'{\"raw\":{}}',NULL,'','')")
    c.execute("INSERT INTO signals VALUES ('s2abcdefghij','2026-11-25T14:03:00+00:00','S4','v1.0','C','GOLD','2026-11-25 12:00:00',-1,3476.0,3587.0,NULL,50,'closed','TIME30','VALID','ACCEPTED','METALS',0.5,'{\"sig\":{\"setup\":\"H4 close beyond 80-bar low\"}}',NULL,'','')")
    c.execute("INSERT INTO shadow_results VALUES ('s2abcdefghij','GOLD',-1,'x','2026-11-25 19:10:00+00:00',3479,NULL,5,-0.7,0,-0.7,50,-35,'')")
    c.execute("INSERT INTO signals VALUES ('s3abcdefghij','2026-11-25T14:03:00+00:00','module_b','v','C','GOLD','2026-11-24 00:00:00',-1,1,1,NULL,50,'removed_module_b','','VALID','CAP_BLOCKED','M',0.5,'{}',NULL,'','')")
    c.commit()
    c.close()
    btc = tmp_path / "btc.db"
    c = sqlite3.connect(btc)
    c.execute("""CREATE TABLE trades (ticket INTEGER, signal_id TEXT, strategy TEXT, version TEXT, market TEXT, symbol TEXT, direction INTEGER, lots REAL, open_time TEXT, open_price REAL, sl_initial REAL, tp_initial REAL,
                 sl_current REAL, tp_current REAL, entry_reason TEXT, spread_open REAL, slippage_open REAL, status TEXT, close_time TEXT, close_price REAL, exit_reason TEXT, net_pnl REAL, net_r REAL, exit_type TEXT, risk_usd REAL)""")
    c.execute("INSERT INTO trades VALUES (9,'btc1','S4_BTC','v','BTCUSD','BTCUSD#',-1,0.01,'2026-11-27T10:00:00+00:00',60900.0,63000.0,54600.0,63000.0,54600.0,'H4 close beyond 80-bar low',15.0,0.0,'OPEN',NULL,NULL,NULL,NULL,NULL,NULL,21.0)")
    c.commit()
    c.close()
    monkeypatch.setattr(D, "BTC_DEMO_DB", btc)
    monkeypatch.setattr(D, "GB4_DEMO_DB", tmp_path / "no_gb4.db")
    monkeypatch.setattr(D, "MA_DEMO_DB", tmp_path / "no_ma.db")               # never the real MA ledger
    monkeypatch.setattr(D, "DEMO_DB", demo)
    monkeypatch.setattr(D, "SHADOW_DB", shadow)
    monkeypatch.setattr(D, "CARRY_DB", tmp_path / "no_carry.db")             # never the real recorded-only ledgers
    monkeypatch.setattr(D, "ONCE_DBS", {})
    return demo, shadow


def test_demo_trades_are_read_with_ist_times_and_capital_statuses(ledgers):
    rows = {t["id"]: t for t in D.demo_trades("ALL")}
    o, c = rows["D1"], rows["D2"]
    assert o["status"] == "open" and o["open"] == "2026-11-26T11:36:55+05:30" and o["day"] == "2026-11-26" and o["side"] == "SELL" and o["why_taken"] == "why taken" and o["sl_now"] == 3614.33
    assert c["status"] == "closed" and c["close"] == "2026-11-26T02:00:00+05:30" and c["day"] == "2026-11-26" and c["pnl"] == 60.0 and c["r"] == 3.0 and c["why_closed"] == "take profit"   # 20:30 UTC = 02:00 IST next day
    assert [t["id"] for t in D.demo_trades("P6")] == ["D2"] and [t["id"] for t in D.demo_trades("H4PB")] == ["D1"] and D.demo_trades("S4") == []


def test_shadow_signals_are_dated_by_signal_close_and_module_b_is_hidden(ledgers):
    rows = {t["id"]: t for t in D.shadow_trades("ALL")}
    assert len(rows) == 2                                                            # module_b never appears
    a = rows["Ss1abcdefgh"]
    assert a["status"] == "open" and a["open"] == "2026-11-26T11:30:00+05:30" and a["why_taken"] == "H4 EMA20/50 pullback with the D1 trend"     # 04:00 Athens = 02:00 UTC, + 4h bar = 06:00 UTC = 11:30 IST
    b = rows["Ss2abcdefgh"]
    assert b["status"] == "closed" and b["r"] == -0.7 and b["pnl"] == -35 and b["why_taken"] == "H4 close beyond 80-bar low" and b["why_closed"] == "TIME30" and b["day"] == "2026-11-25"
    assert [t["strategy"] for t in D.shadow_trades("S4")] == ["S4"]


def test_the_ledgers_are_opened_read_only(ledgers):
    c = D._ro(ledgers[0])
    with pytest.raises(sqlite3.OperationalError):
        c.execute("INSERT INTO trades (ticket) VALUES (99)")
    c.close()
    assert not D.allowed("10.0.0.1")
    src = SRC.read_text(encoding="utf-8").split('"""', 2)[2]                              # the code without its docstring
    for banned in (".env", "MetaTrader5", "order_send", "INSERT INTO", "UPDATE ", "DELETE FROM", "subprocess", "open(", "write_"):
        assert banned not in src, banned                                                 # reads ledgers only: no credentials, no broker, no writes


def test_http_get_only_and_bad_requests(ledgers):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), D.Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{port}"
        assert b"RISK DESK" in urllib.request.urlopen(base + "/").read()
        bots = json.loads(urllib.request.urlopen(base + "/api/bots").read())
        assert [b["id"] for b in bots][:2] == ["ALL", "P6"]
        d = json.loads(urllib.request.urlopen(base + "/api/trades?bot=H4PB&src=demo").read())
        assert d["tz"] == "Asia/Kolkata" and len(d["trades"]) == 1
        for url, code in (("/api/trades?bot=x&src=demo", 400), ("/api/trades?bot=ALL&src=evil", 400), ("/img/S4/..%2f..%2fserver.py", 404), ("/nope", 404), ("/index.html/../server.py", 404)):
            with pytest.raises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(base + url)
            assert e.value.code == code, url
        for method in ("POST", "PUT", "DELETE"):
            with pytest.raises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(urllib.request.Request(base + "/api/trades", data=b"x", method=method))
            assert e.value.code == 405
        with pytest.raises(urllib.error.HTTPError) as e:                          # the one action needs the dashboard's own header
            urllib.request.urlopen(urllib.request.Request(base + "/api/close", data=b'{"id":"D1"}', method="POST"))
        assert e.value.code == 403
    finally:
        srv.shutdown()
        srv.server_close()


def test_btc_has_its_own_tab_and_is_never_summed_into_the_gold_all_tab(ledgers):
    assert "BTC" in [b["id"] for b in D.BOTS]
    btc = D.demo_trades("BTC")
    assert [x["id"] for x in btc] == ["D9"] and btc[0]["strategy"] == "S4 BTC" and btc[0]["market"] == "BTCUSD" and btc[0]["status"] == "open" and btc[0]["open"] == "2026-11-27T15:30:00+05:30"
    assert {x["id"] for x in D.demo_trades("ALL")} == {"D1", "D2"}                                      # gold only
    assert D.demo_trades("H4PB")[0]["id"] == "D1" and D.shadow_trades("BTC") == []                          # BTC has no shadow ledger
    d = json.loads(__import__("json").dumps(D.payload("BTC", "demo")))
    assert d["bot"] == "BTC" and len(d["trades"]) == 1


def test_news_is_usd_only_from_forexfactory_with_the_project_calendar_only_as_a_fallback(tmp_path, monkeypatch):
    from datetime import datetime, timezone
    monkeypatch.setattr(D, "IMAGE_ROOT", tmp_path)
    monkeypatch.setattr(D, "CALENDAR_DIR", tmp_path)
    (tmp_path / "us_news_calendar_base.csv").write_text("event_type,date_et,datetime_utc,time_known,verification_status\nNFP,2026-12-04,2026-12-04T13:30:00+00:00,True,VERIFIED\n")
    now = datetime(2026, 11, 26, 12, tzinfo=timezone.utc)
    assert [e["source"] for e in D.news(now)["events"]] == ["project calendar"]                     # nothing downloaded yet
    row = lambda title, cur, date, **k: dict(dict(title=title, country=cur, date=date, impact="High", forecast="3.5%", previous="3.4%", actual="", better=0, timed=True, label=""), **k)
    (tmp_path / "ff_calendar.json").write_text(json.dumps(dict(updated="2026-11-26T10:00:00+00:00", events=[
        row("Prelim GDP q/q", "USD", "2026-11-25T13:30:00+00:00", actual="4.3%", better=1), row("ECB", "EUR", "2026-11-27T13:00:00+00:00"), row("Jobs", "USD", "2026-12-04T13:30:00+00:00")])))
    n = D.news(now)
    assert [e["title"] for e in n["events"]] == ["Jobs"] and n["ff_through"] == "2026-12-04"          # USD only, and the project calendar is no longer mixed in
    gdp = n["recent"][0]
    assert (gdp["actual"], gdp["forecast"], gdp["previous"], gdp["better"], gdp["at"]) == ("4.3%", "3.5%", "3.4%", 1, "2026-11-25T19:00:00+05:30")


def test_calendar_page_parsing_and_refresh_rules(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone
    spec2 = importlib.util.spec_from_file_location("ff_calendar", SRC.parent / "ff_calendar.py")
    F = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(F)
    ev = lambda i, cur: json.dumps(dict(id=i, ebaseId=1, name="Core PCE Price Index m/m", currency=cur, dateline=1795613400, impactName="high", actual="0.3%", forecast="0.3%",
                                        previous="0.3%", actualBetterWorse=0, timeMasked=False, timeLabel="7:00pm"), separators=(",", ":"))
    got = F.parse_page(f"<script>x = [{ev(1, 'USD')},{ev(2, 'EUR')}]</script>")
    assert len(got) == 1 and got[0]["date"] == "2026-11-25T13:30:00+00:00" and got[0]["impact"] == "High" and got[0]["actual"] == "0.3%"
    out, t0 = tmp_path / "ff.json", datetime(2026, 11, 26, 10, tzinfo=timezone.utc)
    row = dict(title="x", country="USD", date="2026-11-26T10:20:00+00:00", impact="High", forecast="1", previous="1", actual="")
    monkeypatch.setattr(F, "download_page", lambda: [row])
    assert F.refresh(out=out, now=t0) == "updated" and F.refresh(out=out, now=t0 + timedelta(minutes=10)) == "fresh"
    assert F.refresh(out=out, now=t0 + timedelta(minutes=26)) == "updated"                                # released, actual missing: checked again within minutes

    def boom():
        raise OSError("refused")
    monkeypatch.setattr(F, "download_page", boom)
    monkeypatch.setattr(F, "download_export", boom)
    assert F.refresh(out=out, now=t0 + timedelta(hours=5)) == "failed" and json.loads(out.read_text())["events"] == [row]      # the last good copy is kept
    assert F.refresh(out=out, now=t0 + timedelta(hours=5, minutes=5)) == "fresh"                          # no retry every minute
