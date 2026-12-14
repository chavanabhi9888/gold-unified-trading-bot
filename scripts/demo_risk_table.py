"""Risk table for the FIXED 0.01-lot demo configuration: the exact dollar risk of one 0.01-lot trade for every ENABLED instrument, from the live contract specification
(read-only) and the strategy's own stop-distance rule, compared with the approved per-trade and portfolio limits. Places no order. Usage: python demo_risk_table.py"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
from gold_unified.demo.config import config_hash, load_config  # noqa: E402

cfg = load_config()
r, lot, ref = cfg.risk, cfg.fixed_lot, cfg.reference_equity
out = []


def P(s=""):
    print(s)
    out.append(s)


def atr_series(df, n):
    pc = df["close"].shift(1)
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.rolling(n).mean()


import MetaTrader5 as mt5  # noqa: E402

if not mt5.initialize(path=cfg.terminal_path, timeout=30000):
    raise SystemExit(f"terminal not reachable: {mt5.last_error()}")
a = mt5.account_info()
equity = float(a.equity)
limit_usd = equity * r["per_trade_risk_limit_pct"] / 100
P(f"# FIXED-LOT RISK TABLE ({cfg.raw['meta']['config_id']}, SHA-256 {config_hash(cfg.path)})")
P(f"Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC from the live contract specifications of demo account {a.login} ({a.server}); read-only, no order placed.")
P(f"Lot: **{lot} for every order** (never resized). Real equity now ${equity:,.2f}. Reporting reference equity ${ref:,.0f} (reporting only).")
P(f"Per-trade rejection limit: all-in risk <= {r['per_trade_risk_limit_pct']}% of real equity = **${limit_usd:,.2f}** (= {100 * limit_usd / ref:.2f}% of the reference). "
  f"Exit-slippage allowance: {r['exit_slippage_allowance_spreads']} spread. Commission: ${float(cfg.raw.get('costs', {}).get('commission_per_lot_round_trip_usd', 0.0)):.2f}/lot (0 verified on gold; unverified on FX, see note).")
P(f"Portfolio limits (real equity): daily loss {r['daily_loss_limit_pct']}%, weekly loss {r['weekly_loss_limit_pct']}%, max open positions {r['max_open_positions']}, group open-risk cap {r['group_open_risk_cap_pct']}%, total open-risk cap {r['total_open_risk_cap_pct']}%, kill at -{r['kill_on_drawdown_pct']}%.")
P()

rows, specs = [], []
now = datetime.now(timezone.utc)
for name, s in cfg.strategies.items():
    if not s.enabled:
        continue
    markets = list(s.allowed_markets) if s.allowed_markets else list(s.symbol_map)
    for m in markets:
        sym = s.resolve_symbol(m)
        si = mt5.symbol_info(sym)
        mt5.symbol_select(sym, True)
        tk = mt5.symbol_info_tick(sym)
        if si is None or tk is None:
            rows.append(dict(strategy=name, symbol=sym, error="symbol or quote not available"))
            continue
        upu = si.trade_tick_value / si.trade_tick_size                         # USD per 1.0 of price movement per lot
        conv = upu / si.trade_contract_size
        spread = tk.ask - tk.bid
        rt = mt5.copy_rates_range(sym, mt5.TIMEFRAME_M5, now - timedelta(days=45), now)
        m5 = pd.DataFrame(rt)
        dist_all = 1.5 * atr_series(m5, 14)
        dist = dist_all.dropna()
        rule, last = "at most 1.5 x ATR(14) on M5 (frozen: smaller of that and the opening-range stop), last 45 days", float(dist.iloc[-1])
        q = np.percentile(dist, [5, 50, 95]).tolist() + [float(dist.max())]
        cells = {}
        for lab, d in zip(("p5", "median", "p95", "max"), q):
            allin = (d * upu + spread * r["exit_slippage_allowance_spreads"] * upu) * lot
            cells[lab] = (d, allin)
        cur = (last * upu + spread * r["exit_slippage_allowance_spreads"] * upu) * lot
        rows.append(dict(strategy=name, symbol=sym, market=m, rule=rule, contract=si.trade_contract_size, tick_size=si.trade_tick_size, tick_value=si.trade_tick_value, upu=upu, conv=conv,
                         vmin=si.volume_min, vstep=si.volume_step, spread=spread, last=last, cur=cur, cells=cells, swap_l=si.swap_long, swap_s=si.swap_short, swap_mode=si.swap_mode,
                         point=si.point, group=("METALS" if "GOLD" in sym else "FX_USD_MAJOR")))

P("## 1. Contract specification and conversion (live, read-only)")
P("| strategy | symbol | contract size | tick size | tick value (USD) | USD per 1.0 price move at 0.01 lot | conversion rate (USD per quote unit) | min lot / step | live spread |")
P("|---|---|---|---|---|---|---|---|---|")
for x in rows:
    if "error" in x:
        P(f"| {x['strategy']} | {x['symbol']} | {x['error']} |")
        continue
    P(f"| {x['strategy']} | {x['symbol']} | {x['contract']:g} | {x['tick_size']:g} | {x['tick_value']:.5f} | ${x['upu'] * lot:,.4f} | {x['conv']:.6g} | {x['vmin']} / {x['vstep']} | {x['spread']:.5g} |")
P()
P("## 2. Dollar risk of ONE 0.01-lot trade (stop distance x USD per price unit x 0.01, plus 1 live spread of exit slippage, plus commission)")
P(f"Per-trade limit **${limit_usd:,.2f}**. Verdict columns: PASS = within the limit, REJECT = the trade would be rejected (the lot is not forced).")
P("| strategy | symbol | stop rule | stop now | RISK NOW | stop p5 / median / p95 / max | risk p5 | risk median | risk p95 | risk MAX | % of real equity at max | % of $10,000 ref at max | verdict at p95 / max |")
P("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
fmt = lambda v: f"{v:.5g}"
for x in rows:
    if "error" in x:
        continue
    c = x["cells"]
    v95 = "PASS" if c["p95"][1] <= limit_usd else "REJECT"
    vmx = "PASS" if c["max"][1] <= limit_usd else "REJECT"
    P(f"| {x['strategy']} | {x['symbol']} | {x['rule']} | {fmt(x['last'])} | **${x['cur']:,.2f}** | {fmt(c['p5'][0])} / {fmt(c['median'][0])} / {fmt(c['p95'][0])} / {fmt(c['max'][0])} | ${c['p5'][1]:,.2f} | ${c['median'][1]:,.2f} | ${c['p95'][1]:,.2f} | "
      f"**${c['max'][1]:,.2f}** | {100 * c['max'][1] / equity:.3f}% | {100 * c['max'][1] / ref:.3f}% | {v95} / {vmx} |")
P()
P("## 3. Overnight swap (information only; not part of the entry-risk limit; recorded on close)")
P("| symbol | swap long (broker units) | swap short | mode | approx. USD per night at 0.01 lot, long / short |")
P("|---|---|---|---|---|")
for x in rows:
    if "error" in x:
        continue
    f = lambda sw: sw * x["point"] * x["upu"] * lot if x["swap_mode"] in (0, 1) else sw * lot
    P(f"| {x['symbol']} | {x['swap_l']:g} | {x['swap_s']:g} | {x['swap_mode']} | {f(x['swap_l']):+.3f} / {f(x['swap_s']):+.3f} |")
P()
P("## 4. Portfolio exposure if everything enabled is open at once")
au = [x for x in rows if "error" not in x and x["group"] == "METALS"]
for lab, key in (("typical (median stops)", "median"), ("worst case (p95 stops)", "p95"), ("extreme (max stops)", "max")):
    aus = sum(x["cells"][key][1] for x in au)
    P(f"- {lab}: gold ${aus:,.2f} = {100 * aus / equity:.2f}% of real equity (cap {r['group_open_risk_cap_pct']}%; total cap {r['total_open_risk_cap_pct']}%). Positions: {len(au)} vs limit {r['max_open_positions']} (forward_h4b may open several).")
P(f"- Daily loss limit {r['daily_loss_limit_pct']}% = ${equity * r['daily_loss_limit_pct'] / 100:,.2f}; weekly {r['weekly_loss_limit_pct']}% = ${equity * r['weekly_loss_limit_pct'] / 100:,.2f}; kill switch at -{r['kill_on_drawdown_pct']}% = ${equity * r['kill_on_drawdown_pct'] / 100:,.2f} of drawdown.")
P("- A trade is checked at order time against the live numbers (not these historical ones): if its own stop makes the all-in risk exceed the limit, or would push the group/total cap over, it is rejected and the reason is recorded.")
P()
P("## 5. Disabled for demo orders (not in the table)")
for name, s in cfg.strategies.items():
    if not s.enabled:
        P(f"- {name}: demo disabled (shadow-only / off). {s.note}")
mt5.shutdown()
(ROOT / "reports" / "demo").mkdir(parents=True, exist_ok=True)
(ROOT / "reports" / "demo" / "RISK_TABLE.md").write_text("\n".join(out) + "\n", encoding="utf-8")
