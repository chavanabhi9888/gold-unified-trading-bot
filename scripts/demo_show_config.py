"""Shows the FINAL demo execution configuration for your approval: every setting, the exact account/server verification (live, read-only), whether every approved symbol exists,
the configuration hash, the differences between backtest and demo execution, and the exact approval text. Places no order, modifies nothing. Usage: python demo_show_config.py"""
import sys
from pathlib import Path

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
from gold_unified.demo.config import check_approval, config_hash, load_config, verify_account  # noqa: E402

cfg = load_config()
h = config_hash(cfg.path)
ok_appr, why = check_approval(cfg)
r, p, sz = cfg.risk, cfg.protection, cfg.sizing
print("=" * 104)
print("FINAL DEMO EXECUTION CONFIGURATION  (config_id %s)" % cfg.raw["meta"]["config_id"])
print("=" * 104)
print(f"File    : {cfg.path}\nSHA-256 : {h}\nApproval: {'APPROVED' if ok_appr else 'NOT APPROVED (' + why + ')'}  ->  " + ("orders are allowed" if ok_appr else "NO ORDER CAN BE PLACED"))
print("\n1. ACCOUNT AND SERVER VERIFICATION (a mismatch on ANY line blocks trading, at startup and before EVERY order)")
print(f"   approved : account {cfg.account_number} | server {cfg.account_server} | broker account type DEMO | terminal {cfg.terminal_path}")
try:
    import MetaTrader5 as mt5
    if mt5.initialize(path=cfg.terminal_path, timeout=30000):
        a, ti = mt5.account_info(), mt5.terminal_info()
        ok, msg = verify_account(mt5, cfg)
        print(f"   LIVE     : login {a.login} | server {a.server} | company {a.company} | trade_mode {a.trade_mode} ({'DEMO' if a.trade_mode == mt5.ACCOUNT_TRADE_MODE_DEMO else 'NOT DEMO'}) | currency {a.currency} | leverage 1:{a.leverage}")
        print(f"              terminal connected {ti.connected} | algo trading {'ON' if ti.trade_allowed else 'OFF'} | balance ${a.balance:,.2f} | equity ${a.equity:,.2f} | open positions {len(mt5.positions_get() or [])} | pending orders {len(mt5.orders_get() or [])}")
        print(f"   RESULT   : {msg}   (login match {int(a.login) == cfg.account_number}, server match {a.server in cfg.allowed_servers}, demo flag {a.trade_mode == mt5.ACCOUNT_TRADE_MODE_DEMO})")
        print("\n   SYMBOLS on this account (read-only):")
        for name, s in cfg.strategies.items():
            for sym in sorted({s.resolve_symbol(m) for m in (list(s.symbol_map) + list(s.allowed_markets))}):
                si = mt5.symbol_info(sym)
                mt5.symbol_select(sym, True)
                t = mt5.symbol_info_tick(sym)
                print(f"     {name:<12} {sym:<9} " + (f"tradable={'yes' if si.trade_mode == 4 else 'NO'} min lot {si.volume_min} step {si.volume_step} spread {t.ask - t.bid:.5g}" if si and t else "NOT FOUND / NO QUOTE"))
        mt5.shutdown()
    else:
        print(f"   (the XM Global terminal is not reachable for the live check: {mt5.last_error()})")
except Exception as e:
    print(f"   (live check skipped: {type(e).__name__})")
print("\n2. SIZING: FIXED 0.01 LOT (no dynamic sizing)")
print(f"   every demo order = {cfg.fixed_lot} lot, whatever the balance, equity or P&L; the lot is never increased. Reporting reference equity ${cfg.reference_equity:,.0f} is for REPORTING percentages only, never for sizing.")
print(f"   exact risk of every trade = stop distance x USD per price unit x lot (live contract specification and conversion rate) + {r['exit_slippage_allowance_spreads']} spread of exit slippage + commission; recorded on the trade.")
print(f"   REJECTED (not resized, not forced) when that all-in risk exceeds {r['per_trade_risk_limit_pct']}% of REAL equity, or would breach the group / total / daily / weekly limits. Dollar table: python scripts\\demo_risk_table.py")
print("\n3. RISK LIMITS (percentages of REAL account equity unless stated)")
print(f"   daily loss limit {r['daily_loss_limit_pct']}% | weekly loss limit {r['weekly_loss_limit_pct']}%  (no NEW entries when breached; open trades keep their stops)")
print(f"   maximum open positions {r['max_open_positions']} | group open-risk cap {r['group_open_risk_cap_pct']}% | total open-risk cap {r['total_open_risk_cap_pct']}%")
print(f"   skip if spread > {100 * r['max_spread_to_stop_ratio']:.0f}% of the stop | price drift > {100 * r['max_entry_drift_to_stop_ratio']:.0f}% of the stop | feed offset > {100 * r['max_feed_offset_to_stop_ratio']:.0f}% | stop distance changed > {100 * r['max_stop_distance_change_ratio']:.0f}%")
print(f"   signal freshness limit per strategy: " + ", ".join(f"{k} {v.max_signal_age_min} min" for k, v in cfg.strategies.items()))
print(f"   EMERGENCY KILL SWITCH: create {r['kill_switch_file']} or run scripts\\demo_kill.py --now -> all demo positions closed, new orders blocked; automatic at -{r['kill_on_drawdown_pct']}% from the starting balance")
print("\n4. FEED CHECK (Standard versus Ultra Low) BEFORE every order")
print("   the frozen strategies read the Standard feed; orders go to the Ultra Low feed. For each signal the close of the SAME bar on the execution feed is read and compared with the close the strategy saw;")
print("   a bar that cannot be found, an offset above the limit, a stale signal, or a live stop distance that no longer matches the signal's own, all REJECT the signal (recorded with the numbers).")
print("\n5. PROTECTION AND PROTECTIVE EXITS")
print("   every order: stop loss AND take profit, read back from the position after the fill; missing -> one modification, otherwise the position is closed at once")
print(f"   no profit target in the frozen rule (module B; S4/S4N are off): a safety-net TP at {p['protective_tp_r']} x the stop is added, flagged 'protective', and if hit recorded as exit_type protective_tp (NOT a strategy exit), reported separately")
print("   the original trailing-stop logic is preserved (module B: best close - 3.0 ATR(20) once per daily bar; stops only tighten)")
print("\n6. STRATEGIES (registry tiers are NOT changed; nothing is promoted to Tier B). They trade independently and simultaneously.")
for name, s in cfg.strategies.items():
    mk = ", ".join(s.allowed_markets) if s.allowed_markets else ", ".join(f"{k}->{v}" for k, v in s.symbol_map.items())
    print(f"   {name:<12} enabled={s.enabled!s:<5} {s.timeframe:<4} magic {s.magic} | markets: {mk}")
    print(f"                TP: {'strategy TP' if s.has_native_tp else 'none in frozen rule -> protective TP'} | trailing: {s.trailing}{(' ' + str(s.trail_value)) if s.trail_value else ''}"
          f"{' | time stop ' + str(int(s.max_hold_hours / 24)) + ' days' if s.max_hold_hours else ''} | concurrent trades {'ALLOWED' if s.allow_concurrent else 'one at a time (like its backtest)'} | source: {s.source}")
    print(f"                {'** EXPERIMENTAL DEMO-ONLY, HISTORICALLY REJECTED ** ' if s.experimental else ''}{s.note}")
print("\n7. SEPARATION")
print("   demo ledger C:\\GOLD_UNIFIED\\data\\demo_ledger.db | shadow ledger data\\ledger.db (unchanged; read-only for the comparison) | frozen strategy files and research results untouched")
print("\n8. UNAVOIDABLE DIFFERENCES BETWEEN BACKTEST AND DEMO EXECUTION")
print("   - protective TP exists on module B; the frozen simulation has none (it only matters if price reaches 10R; then the exit is recorded as protective, not as the strategy's own exit)")
print("   - trailing stops are applied by stop modifications at most every 5 minutes (M1 resolution in the frozen S4 simulation); module B moves once per daily bar exactly as frozen")
print("   - real fills: slippage, spread, commission and swap on the Ultra Low feed, versus the backtests' cost models; price levels come from the Standard feed (checked bar by bar before each order)")
print("   - signal latency: a trade is placed minutes after the bar closes (M15 strategies about 3 minutes after, because the frozen analysis takes about 2.5 minutes), not at the bar close")
print("   - fixed 0.01 lot, no lot scaling: backtest R-multiples (risk-% sized) are not comparable with demo dollar results; demo is tracked in dollars and in R of the exact per-trade risk")
print("   - forward_h4b is copied from the frozen bot's own order (entry price differs by the copy delay and by feed)")
print("\nTO APPROVE, create C:\\GOLD_UNIFIED\\config\\DEMO_APPROVAL.txt yourself with exactly these four lines (this code never creates it):")
print("   I APPROVE DEMO ORDER TRADING")
print(f"   CONFIG SHA256: {h}")
print(f"   ACCOUNT: {cfg.account_number}")
print("   NO LIVE TRADING")
print("=" * 104)
