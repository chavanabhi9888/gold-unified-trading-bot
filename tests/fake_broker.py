"""A small in-memory MT5 for testing demo execution: accounts, quotes, positions, protection, modifications, deals and failure scenarios."""
from types import SimpleNamespace as NS


class FakeMT5:
    ACCOUNT_TRADE_MODE_DEMO, ACCOUNT_TRADE_MODE_REAL = 0, 2
    ORDER_TYPE_BUY, ORDER_TYPE_SELL = 0, 1
    POSITION_TYPE_BUY, POSITION_TYPE_SELL = 0, 1
    TRADE_ACTION_DEAL, TRADE_ACTION_SLTP = 1, 6
    ORDER_TIME_GTC, ORDER_FILLING_IOC, ORDER_FILLING_FOK, ORDER_FILLING_RETURN = 0, 1, 0, 2
    TRADE_RETCODE_DONE = 10009
    TIMEFRAME_M5, TIMEFRAME_M15, TIMEFRAME_H4, TIMEFRAME_D1 = 5, 15, 240, 1440
    TIMEFRAME_H1 = 60
    TIMEFRAME_M1 = 1
    DEAL_REASON_CLIENT, DEAL_REASON_MOBILE, DEAL_REASON_WEB, DEAL_REASON_EXPERT, DEAL_REASON_SL, DEAL_REASON_TP, DEAL_REASON_SO = 0, 1, 2, 3, 4, 5, 6

    def __init__(self, login=100000001, trade_mode=0, server="XMGlobal-MT5 2", balance=10000.0, connected=True, algo=True, symbols=None):
        self.login, self.trade_mode, self.server = login, trade_mode, server
        self.balance, self.equity_extra, self.connected, self.algo = balance, 0.0, connected, algo
        self.quotes = {"GOLD.i#": (3600.00, 3600.30)}
        self.symbols = symbols or {"GOLD.i#": dict(point=0.01, digits=2, tick_size=0.01, tick_value=1.0, vmin=0.01, vstep=0.01, vmax=50, stops=0, filling=2, trade_mode=4, contract=100.0, swap_long=-30.0, swap_short=10.0, swap_mode=1),
                                   "EURUSD#": dict(point=0.00001, digits=5, tick_size=0.00001, tick_value=1.0, vmin=0.01, vstep=0.01, vmax=50, stops=0, filling=2, trade_mode=4, contract=100000.0, swap_long=-6.0, swap_short=2.0, swap_mode=1),
                                   "USDJPY#": dict(point=0.001, digits=3, tick_size=0.001, tick_value=0.628, vmin=0.01, vstep=0.01, vmax=50, stops=0, filling=2, trade_mode=4, contract=100000.0, swap_long=5.0, swap_short=-9.0, swap_mode=1)}
        self.quotes["USDJPY#"] = (159.200, 159.208)
        self.quotes["EURUSD#"] = (1.10000, 1.10008)
        self.positions, self.deals, self.sent, self.checked = [], [], [], []
        self._next, self.t = 1000, 1_800_000_000
        self.drop_protection = False        # position opens without SL/TP
        self.refuse_modify = False
        self.fill_offset = 0.0              # adverse slippage added to the fill price
        self.fail_send = False
        self.check_retcode = 0
        self.bars = {}                      # (symbol, timeframe code) -> list of dict(time, close): the execution feed's last CLOSED bars (newest first)

    # ---- account / terminal
    def account_info(self):
        return NS(login=self.login, trade_mode=self.trade_mode, server=self.server, balance=self.balance, equity=self.balance + self.equity_extra, margin_free=self.balance * 0.9)

    def terminal_info(self):
        return NS(connected=self.connected, trade_allowed=self.algo)

    # ---- symbols
    def symbol_select(self, s, v=True):
        return s in self.symbols

    def symbol_info(self, s):
        d = self.symbols.get(s)
        if d is None:
            return None
        return NS(point=d["point"], digits=d["digits"], trade_tick_size=d["tick_size"], trade_tick_value=d["tick_value"], volume_min=d["vmin"], volume_step=d["vstep"],
                  volume_max=d["vmax"], trade_contract_size=d["contract"], swap_long=d["swap_long"], swap_short=d["swap_short"], swap_mode=d["swap_mode"], trade_stops_level=d["stops"], filling_mode=d["filling"], trade_mode=d["trade_mode"])

    def symbol_info_tick(self, s):
        if s not in self.quotes:
            return None
        b, a = self.quotes[s]
        return NS(bid=b, ask=a, time=self.t)

    def order_calc_margin(self, typ, s, lots, price):
        return lots * 100.0

    # ---- trading
    def order_check(self, req):
        self.checked.append(req)
        return NS(retcode=self.check_retcode, comment="ok" if self.check_retcode == 0 else "invalid")

    def order_send(self, req):
        self.sent.append(dict(req))
        if self.fail_send:
            return NS(retcode=10006, comment="rejected", order=0)
        if req["action"] == self.TRADE_ACTION_DEAL and "position" not in req:
            self._next += 1
            buy = req["type"] == self.ORDER_TYPE_BUY
            px = req["price"] + (self.fill_offset if buy else -self.fill_offset)
            self.positions.append(NS(ticket=self._next, symbol=req["symbol"], type=self.POSITION_TYPE_BUY if buy else self.POSITION_TYPE_SELL, volume=req["volume"], price_open=px,
                                     sl=0.0 if self.drop_protection else req.get("sl", 0.0), tp=0.0 if self.drop_protection else req.get("tp", 0.0), magic=req["magic"],
                                     comment=req["comment"], time=self.t, profit=0.0))
            self.deals.append(NS(ticket=self._next * 10, position_id=self._next, time=self.t, symbol=req["symbol"], type=0 if buy else 1, entry=0, volume=req["volume"], price=px,
                                 commission=-1.0, swap=0.0, profit=0.0, fee=0.0, reason=self.DEAL_REASON_EXPERT, comment=req["comment"]))
            return NS(retcode=self.TRADE_RETCODE_DONE, order=self._next, comment="done")
        if req["action"] == self.TRADE_ACTION_SLTP:
            if self.refuse_modify:
                return NS(retcode=10016, comment="invalid stops", order=0)
            for p in self.positions:
                if p.ticket == req["position"]:
                    p.sl, p.tp = req["sl"], req["tp"]
            return NS(retcode=self.TRADE_RETCODE_DONE, order=0, comment="done")
        if req["action"] == self.TRADE_ACTION_DEAL and "position" in req:
            p = [x for x in self.positions if x.ticket == req["position"]][0]
            self.close_position(p.ticket, req["price"], self.DEAL_REASON_EXPERT)
            return NS(retcode=self.TRADE_RETCODE_DONE, order=0, comment="done")
        return NS(retcode=10013, comment="bad request", order=0)

    def copy_rates_from_pos(self, symbol, tf, pos, count):
        b = self.bars.get((symbol, tf))
        return None if b is None else b[pos - 1:pos - 1 + count]

    # ---- helpers for tests
    def close_position(self, ticket, price, reason, swap=0.0, commission=-1.0):
        p = [x for x in self.positions if x.ticket == ticket][0]
        mult = 100.0 if p.symbol.startswith("GOLD") else 100000.0
        profit = (price - p.price_open) * (1 if p.type == self.POSITION_TYPE_BUY else -1) * p.volume * mult
        self.positions.remove(p)
        self.t += 3600
        self.deals.append(NS(ticket=p.ticket * 10 + 1, position_id=p.ticket, time=self.t, symbol=p.symbol, type=1 if p.type == self.POSITION_TYPE_BUY else 0, entry=1, volume=p.volume,
                             price=price, commission=commission, swap=swap, profit=profit, fee=0.0, reason=reason, comment=""))
        self.balance += profit + commission + swap + 0.0

    def positions_get(self, symbol=None, ticket=None):
        out = [p for p in self.positions if (symbol is None or p.symbol == symbol) and (ticket is None or p.ticket == ticket)]
        return tuple(out)

    def history_deals_get(self, *a, position=None, **k):
        return tuple(d for d in self.deals if position is not None and d.position_id == position)
