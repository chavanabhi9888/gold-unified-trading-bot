# MA 9/21 crossover, XAUUSD 0.01 lot (written 29 Nov 2026, before any result)

Owner's rules: when the 9 and 21 moving averages cross, enter; 9 crossing above 21 = BUY, below = SELL; stop 1%, target 2% (or LuxAlgo levels). Timeframes M1, M5, M15, H1.

## Data
**2015-01-01 to 2022-12-31 only.** On 28 Nov 2026 the owner ruled out further scalping versions on the 2023-2026 gold data; no 2023-2026 candle is loaded. Earlier candles from 2014 only warm up the averages.
XM Standard GOLD M1 candles (`work/repro_s4/src/datastore/GOLD_M1.parquet`), server time, recorded spread per candle. M5, M15 and H1 are built from them. All exits are checked on M1 candles.
This period was used by many earlier studies (including an EMA-cross family in research_v2). It is not untouched.

## Choices the rules leave open: all are run and reported, none is picked as "the" result after seeing them
- **Average type:** SMA (MT5's default "Moving Average") and EMA.
- **Opposite cross while in a trade:**
  - **Hold:** only the stop or target closes; one trade at a time; crosses during a trade are ignored.
  - **Reverse:** the opposite cross closes the trade and opens the other side (stop and target still apply).
- **1% and 2%** are read as a price move from the entry fill (at $1,800 gold: $18 stop, $36 target; at 0.01 lot the same in dollars).
- **LuxAlgo is not tested:** it is a third-party indicator whose exact stop and target values are not available here.

## Execution
Cross judged on completed candles (9 average above 21 now, at or below on the previous candle, and the mirror). Entry at the next M1 open after the signal candle closes.
BUY at Ask (Bid + spread), exits on Bid. SELL at Bid, exits on Ask. Stop first if one M1 candle holds both. A gap past the stop fills at the open. Target is a limit order. 0.01 lot = 1 ounce.
Trades still open at the end of 2022 are left out. No news, session or spread filter (the rules have none). **Swap is not included**, although many trades last days.

## Costs, three views
1. **Main:** recorded spread + $0.10 slippage on entry, stop and cross exit. Commission $0.
2. **Cheaper:** fixed $0.26 spread (the owner's Ultra Low demo level today, not its history), no slippage.
3. **No costs:** to show what the signals give before costs.

## How to read it
A version is worth a further look only if, with main costs, it has net above $0, profit factor at least 1.20, at least 6 of 8 years positive, and net still above $0 without its 10 best trades.
Sixteen versions are tried, so one can look good by luck.

## Amendment, 29 Nov 2026, written before any 2023-2026 result of these rules
The owner wrote: "Allowed for MA crossover test on 2023-2026 with the same rules." This one test only; the earlier stop on other scalping versions on this data stays.
- Same code (`backtest.py`), same 16 versions, same three cost views. Signals 1 Jan 2023 to the end of the data (24 Nov 2026); candles from June 2022 only warm up the averages.
- Pass rule with the only change forced by the shorter span: 4 calendar years (2026 partial), so "at least 6 of 8 years positive" becomes "at least 3 of 4". Net above $0, profit factor at least 1.20 and net above $0 without the 10 best trades are unchanged.
- It is another historical check on data that many earlier studies have used. It is not new forward proof. Results go to `reports/ma_crossover/2023_2026/`; the 2015-2022 files are not changed.
