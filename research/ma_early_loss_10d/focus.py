"""Owner question (7 Dec 2026): if a trade has not moved +1..+3 in 3-4 minutes, close it at -2. Same data and execution as run.py (72 closed trades, real ticks). READ-ONLY."""
from pathlib import Path
src = (Path(__file__).parent / "run.py").read_text(encoding="utf-8")
exec(compile(src[: src.index("GRID = [")], "run_head", "exec"))        # data, ticks, early(), run(), metrics()

hdr = "| wait | not moved more than | early exits | stop-losses cut to -2 | $ saved | winners cut | $ lost on them | trades closed at -2 that would have made profit later (within 60 min of entry)| net gain over 72 trades | gain 1st / 2nd half | gain if slip 0.30 | gain if bot 40 s late |"
rows = ["| wait | not moved more than | early exits | stop-losses cut | $ saved | winners cut | $ lost on them | net gain, 72 trades | per trade | gain 1st / 2nd half | gain slip 0.30 | gain bot 40 s late |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
lists = {}
for Tm in (3, 4):
    for M in (1, 2, 3):
        g = (0, Tm, M, 2)
        res, flag, when = run(g)
        m26, m46 = metrics(res, flag, base, init), metrics(res, flag, base, ~init)
        mt = metrics(res, flag, base)
        h1, h2 = (res - base)[half1].sum(), (res - base)[~half1].sum()
        g30, g40 = (run(g, slip=0.30)[0] - base).sum(), (run(g, delay=40)[0] - base).sum()
        rows.append(f"| {Tm} min | +${M} | {mt['early']} | {m26['losses_reduced']} | {m26['saved']:+.1f} | {mt['winners_cut']} | {mt['lost']:+.1f} | **{mt['gain']:+.1f}** | {mt['gain'] / 72:+.3f} | {h1:+.1f} / {h2:+.1f} | {g30:+.1f} | {g40:+.1f} |")
        lists[g] = (res, flag, when)
print("\n".join(rows))
for g in ((0, 3, 1, 2), (0, 3, 2, 2), (0, 4, 3, 2)):
    res, flag, when = lists[g]
    print(f"\n--- early exits for wait {g[1]} min, not moved more than +{g[2]}, close at -2 ---")
    print("ticket | side | baseline result | with the rule | difference | baseline exit")
    for k in np.flatnonzero(flag):
        print(f"{T.ticket[k]} | {'BUY' if T.direction[k] > 0 else 'SELL'} | {base[k]:+.2f} | {res[k]:+.2f} | {res[k] - base[k]:+.2f} | {'initial stop' if init[k] else 'other (' + str(T.exit_reason[k])[:30] + ')'}")
print("\nbaseline net", round(base.sum(), 2), "| 26 stop trades", round(base[init].sum(), 2), "| 46 others", round(base[~init].sum(), 2))
