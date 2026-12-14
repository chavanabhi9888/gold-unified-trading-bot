"""The dashboard's one action, closing a demo trade (owner, 4 Dec 2026): who may ask, what is accepted, and what the close does on a fake broker. No real terminal or ledger."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(r"C:\GOLD_UNIFIED\dashboard_web")))
import actions as A  # noqa: E402
import close_trade as C  # noqa: E402

from gold_unified.demo.ledger import DemoLedger  # noqa: E402

GOOD = {"Host": "127.0.0.1:8050", "X-Risk-Desk": "close-trade", "Origin": "http://127.0.0.1:8050"}


@pytest.mark.parametrize("ip,change", [("100.101.1.2", {}), ("192.168.1.5", {}), ("127.0.0.1", {"Host": "evil.example:8050"}), ("127.0.0.1", {"X-Risk-Desk": None}),
                                       ("127.0.0.1", {"Origin": "http://evil.example"})])
def test_only_this_pc_and_the_dashboard_itself_may_ask(ip, change, tmp_path):
    headers = {k: v for k, v in {**GOOD, **change}.items() if v is not None}
    called = []
    code, out = A.handle(ip, headers, 8050, b'{"id":"D5"}', data_dir=tmp_path, runner=lambda *a: called.append(a))
    assert code == 403 and not out["ok"] and not called


def test_only_an_open_trade_of_a_demo_ledger_is_closed(tmp_path):
    led = DemoLedger(tmp_path / "ma_demo_ledger.db")
    led.add_trade(ticket=5, signal_id="s", strategy="MA_M1", version="v", symbol="GOLD.i#", direction=1, lots=0.01, status="OPEN", open_time="2026-12-02T10:00:00+00:00", open_price=3600.0)
    called = []
    run = lambda body: A.handle("127.0.0.1", GOOD, 8050, body, data_dir=tmp_path, runner=lambda book, ticket: (called.append((book, ticket)), dict(ok=True, message="closed"))[1])
    for bad in (b"x", b'{"id":"S5"}', b'{"id":"D5; DROP"}', b"[]"):
        assert run(bad)[0] == 400
    assert run(b'{"id":"D6"}')[0] == 409 and not called
    assert run(b'{"id":"D5"}') == (200, dict(ok=True, message="closed")) and called == [("ma_demo", 5)]


def test_the_close_on_a_fake_broker_closes_that_position_only_and_records_it_as_manual(tmp_path):
    from tests.test_ma_demo import sig
    import ma_demo
    from gold_unified.demo.config import config_hash, load_config
    from gold_unified.demo.executor import process_signal
    from tests.fake_broker import FakeMT5
    from tests.test_ma_demo import NOW, ENTRY_BAR
    cfgp = tmp_path / "ma.toml"
    cfgp.write_text(ma_demo.CONFIG.read_text(encoding="utf-8").replace("C:/GOLD_UNIFIED/config/KILL_MA_DEMO", (tmp_path / "KILL").as_posix()).replace("stop_min_usd = 6.00", "stop_min_usd = 0.00").replace("stop_max_atr = 0.01", "stop_max_atr = 2.50").replace("min_reward_r = 10.00", "min_reward_r = 1.50").replace("max_reward_r = 10.00", "max_reward_r = 2.50")
                    , encoding="utf-8")
    appr = tmp_path / "A.txt"
    appr.write_text(f"I APPROVE DEMO ORDER TRADING\nCONFIG SHA256: {config_hash(cfgp)}\nACCOUNT: 100000001\nNO LIVE TRADING\n", encoding="utf-8")
    cfg, led, m = load_config(cfgp), DemoLedger(tmp_path / "ma.db"), FakeMT5()
    m.t = ENTRY_BAR + 10
    for name in ("one", "two"):
        assert process_signal(m, cfg, led, sig(name), now_utc=NOW, approval_path=appr)["order_ok"]
    first = m.positions_get()[0].ticket
    out = C.close("ma_demo", first, m, cfg, led)
    assert out["ok"] and len(m.positions_get()) == 1 and m.positions_get()[0].ticket != first
    row = led.rows("SELECT status, exit_type FROM trades WHERE ticket=?", (first,))[0]
    assert row["status"] == "CLOSED" and row["exit_type"] == "manual"
    assert not C.close("ma_demo", first, m, cfg, led)["ok"]                                  # a second click does nothing
