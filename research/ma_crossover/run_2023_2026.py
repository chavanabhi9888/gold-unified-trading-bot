"""The same MA crossover rules (backtest.py, unchanged) on 2023 to 24 Nov 2026, allowed by the owner on 29 Nov 2026 for this one test. See the amendment in PLAN.md."""
import pandas as pd

import backtest as bt

bt.START, bt.STOP_BEFORE = pd.Timestamp("2023-01-01"), pd.Timestamp("2026-11-25")
bt.OUT = bt.ROOT / "reports" / "ma_crossover" / "2023_2026"


def load():
    d = pd.read_parquet(bt.M1_FILE, columns=["time_server", "open", "high", "low", "close", "spread"]).rename(columns={"time_server": "time"})
    d = d[(d.time >= "2022-06-01") & (d.time < bt.STOP_BEFORE)].sort_values("time").drop_duplicates("time").reset_index(drop=True)
    d["spread"] = d.spread.astype(float).where(d.spread > 0).ffill().fillna(35) * 0.01
    return d


bt.load = load
bt.main()
res = pd.read_csv(bt.OUT / "results_all.csv")
m = res[res.cost == "main"]
ok = m[(m.net > 0) & (m.profit_factor >= 1.2) & (m.years_positive >= 3) & (m.net_without_10_best > 0)]
text = (bt.OUT / "REPORT.md").read_text(encoding="utf-8")
text = text.replace("XAUUSD 0.01 lot, 2015-2022", "XAUUSD 0.01 lot, 2023 to 24 Nov 2026").replace(
    "**No 2023-2026 data was used.**", "Run on the owner's permission for this one test (PLAN.md amendment; at least 3 of 4 years positive).").replace(
    "- 2015-2022 was used by earlier studies.", "- 2023-2026 was used by many earlier studies; this is not forward proof.")
start = text.index("## Versions meeting")
end = text.index("\n", start)
text = text[:start] + f"## Versions meeting the 'worth a further look' rule with main costs: {len(ok)} of {len(m)}" + text[end:]
(bt.OUT / "REPORT.md").write_text(text, encoding="utf-8")
print("\nRULE (3 of 4 years): versions meeting it:", len(ok))
if len(ok):
    print(ok[["timeframe", "average", "mode", "trades", "net", "profit_factor", "years_positive", "net_without_10_best", "avg_net", "avg_low", "avg_high", "max_fall"]].round(2).to_string(index=False))
