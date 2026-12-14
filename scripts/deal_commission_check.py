"""Read-only: commission/fee/swap fields from real deal history of the account the terminal is logged in to."""
import sys, datetime as dt
from pathlib import Path
import MetaTrader5 as mt5
import pandas as pd
label = sys.argv[1]
env = {}
for ln in Path(r"C:\GOLD_UNIFIED\.env").read_text(encoding="utf-8-sig").splitlines():
    if "=" in ln and not ln.lstrip().startswith("#"):
        k, v = ln.split("=", 1); env[k.strip()] = v.strip()
kw = {"path": env["MT5_MICRO_PATH"]} if label == "micro" else {"path": "C:/Program Files/XMTrading MT5/terminal64.exe"}
assert mt5.initialize(**kw), mt5.last_error()
ti = mt5.terminal_info(); print("algo trading allowed in terminal:", ti.trade_allowed, "| connected:", ti.connected)
a = mt5.account_info(); print("account", str(a.login)[-3:], a.server, "demo" if a.trade_mode == 0 else "REAL")
d = mt5.history_deals_get(dt.datetime(2026, 1, 1), dt.datetime.now() + dt.timedelta(days=2))
df = pd.DataFrame([x._asdict() for x in d]) if d else pd.DataFrame()
print("deals:", len(df))
if len(df):
    t = df[df.type.isin([0, 1])]
    print("trade deals:", len(t), "| symbols:", t.symbol.value_counts().head(5).to_dict())
    print("commission sum", t.commission.sum(), "| fee sum", t.fee.sum(), "| nonzero commission deals", int((t.commission != 0).sum()))
    print("entries (0=in,1=out):", t.entry.value_counts().to_dict(), "| comments sample:", t.comment.unique()[:5].tolist())
    print("swap sum", t.swap.sum(), "| magic values:", t.magic.unique()[:6].tolist())
mt5.shutdown()
