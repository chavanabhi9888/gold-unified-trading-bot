import MetaTrader5 as mt5
print(mt5.initialize(path=r"C:/Program Files/XM Global MT5/terminal64.exe", timeout=60000), mt5.last_error())
a = mt5.account_info()
if a: print(str(a.login)[-3:], a.server, a.company, a.balance, a.trade_mode, a.leverage)
mt5.shutdown()
