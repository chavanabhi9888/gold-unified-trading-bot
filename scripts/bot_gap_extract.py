"""Read-only: extract outage windows from each forward bot's own log for one day and write a coverage-gap CSV.
A gap starts at the first 'not connected / reconnect failed' line of a run and ends at the next log line
that is not part of the failure run. Times are local (IST) as written by the bots."""
import csv
import re
from datetime import datetime

DAY = "2026-11-24"
BOTS = {
    "forward_h4b": r"C:\scalp\scalp_system\reports\forward_h4b\bot.log",
    "forward_h4b_news": r"C:\scalp_news\runs\forward_h4b_news\bot.log",
    "forward_h4pb": r"C:\scalp\research_v2\results\forward\bot.log",
}
FAIL = re.compile(r"not connected|reconnect failed|Authorization failed|IPC|MT5 connect failed", re.I)
TS = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})")
rows = []
for bot, path in BOTS.items():
    lines = [l for l in open(path, encoding="utf-8", errors="replace") if l.startswith(DAY)]
    start = last = None
    for l in lines + [DAY + " 23:59:59 <end>"]:
        t = datetime.strptime(TS.match(l).group(1), "%Y-%m-%d %H:%M:%S")
        if FAIL.search(l):
            start = start or t
            last = t
        elif start is not None:
            rows.append((bot, start, t, round((t - start).total_seconds() / 60, 1), "mt5_connection_lost", "bot.log"))
            start = last = None
    print(bot, "log lines today:", len(lines))
rows.sort(key=lambda r: (r[0], r[1]))
algo_off = [("18:00:02", "18:08:18"), ("18:14:02", "18:22:43"), ("18:25:38", "18:26:02"), ("18:27:33", "18:30:46"), ("18:32:52", "19:25:45")]
out = r"C:\GOLD_UNIFIED\reports\coverage_gaps_2026-11-24.csv"
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["bot", "gap_start_ist", "gap_end_ist", "minutes", "cause", "source"])
    for r in rows:
        w.writerow([r[0], r[1], r[2], r[3], r[4], r[5]])
    for bot in BOTS:
        for s, e in algo_off:
            a, b = datetime.strptime(f"{DAY} {s}", "%Y-%m-%d %H:%M:%S"), datetime.strptime(f"{DAY} {e}", "%Y-%m-%d %H:%M:%S")
            cause = "terminal_down_restart" if s == "18:25:38" else "terminal_algo_trading_off_after_account_change"
            w.writerow([bot, a, b, round((b - a).total_seconds() / 60, 1), cause, "terminal log 20261124.log"])
print(open(out, encoding="utf-8").read())
