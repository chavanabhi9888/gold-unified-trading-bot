"""Connection diagnostic. Prints only error codes, never credentials."""
from pathlib import Path
import MetaTrader5 as mt5

env = {}
for ln in Path(r"C:\GOLD_UNIFIED\.env").read_text(encoding="utf-8-sig").splitlines():
    if "=" in ln and not ln.lstrip().startswith("#"):
        k, v = ln.split("=", 1)
        env[k.strip()] = v.strip()
login, pw, srv = int(env["MT5_MICRO_LOGIN"]), env["MT5_MICRO_PASSWORD"], env["MT5_MICRO_SERVER"]
path = r"C:\Program Files\XMTrading MT5\terminal64.exe"
print("A init(path) :", mt5.initialize(path=path), mt5.last_error())
mt5.shutdown()
print("B init(path,login,pw,server):", mt5.initialize(path=path, login=login, password=pw, server=srv), mt5.last_error())
if mt5.terminal_info():
    a = mt5.account_info()
    print("account:", a.server if a else None, a.trade_mode if a else None, a.balance if a else None)
    print("login() ->", mt5.login(login, password=pw, server=srv), mt5.last_error())
mt5.shutdown()
