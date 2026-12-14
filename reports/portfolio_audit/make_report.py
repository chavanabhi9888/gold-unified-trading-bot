"""Writes REPORT.md and DATA_COVERAGE.md from the CSV files build_audit.py made. Tables come from the files; the text is the auditor's reading of them."""
import json
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parent
read = lambda n: pd.read_csv(OUT / n)
comp, per, port, contrib, pairs, combos = read("strategy_comparison.csv"), read("strategy_periods.csv"), read("portfolio_summary.csv"), read("contribution.csv"), read("overlap_correlation.csv"), read("combinations.csv")
monthly, yearly, dist, recent, shadow, demo = read("monthly.csv"), read("yearly.csv"), read("daily_distribution_usd.csv"), read("recent_30_60_90.csv"), read("shadow_records.csv"), read("demo_trades.csv")
target, stops, checks, sources, byside = read("target_feasibility.csv"), read("stop_and_loss_limit.csv"), read("calculation_checks.csv"), read("sources.csv"), read("by_year_and_side.csv")
extra = json.loads((OUT / "extra.json").read_text(encoding="utf-8"))
DD, ALL, RD = "USD de-duplicated (P6, P9b, S4, H4PB)", "USD every order (P9b copies kept)", "R de-duplicated (P6, P9b, S4, H4B, H4PB)"


def f(v, d=1, sign=False):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "n/a"
    return f"{v:+,.{d}f}" if sign else f"{v:,.{d}f}"


def md(head, rows):
    return ["| " + " | ".join(head) + " |", "|---" * len(head) + "|"] + ["| " + " | ".join(str(x) for x in r) + " |" for r in rows] + [""]


def pick(frame, **k):
    for key, v in k.items():
        frame = frame[frame[key] == v]
    return frame.iloc[0]


p = {n: pick(port, portfolio=n) for n in (DD, ALL, RD)}
L = []
add = L.extend

add(["# Existing gold strategies: combined portfolio audit", "",
     "Prepared 28 Nov 2026 from saved records only. No backtest, replay, simulation, parameter change or order. Dollar figures are for **0.01 lot (1 ounce)**. "
     "**R** means the result divided by that trade's planned risk.", ""])

add(["## 1. Executive summary", "",
     "1. **None of the six strategies has a proven edge.** The project registry (`gold_unified/registry.py`) lists all six as Tier C (not proven).",
     "2. **A verified six-strategy portfolio cannot be built from the records.** S4N has no saved trade list; H4B has results in R only (no prices, so no dollars); the four with dollars use different cost assumptions; "
     "and their records take one trade at a time (except H4PB) while the demo settings allow several at once.",
     f"3. What can be added up is a **record combination of four** (P6, P9b without its identical copies, S4, H4PB), {extra['common_window'][0]} to {extra['common_window'][1]}: **{f(p[DD].net, 0, True)} dollars** on "
     f"{int(p[DD].trades):,} trades, profit factor {f(p[DD].profit_factor, 2)}, largest closed-trade fall ${f(p[DD].max_fall_closed, 0)}. It is a bookkeeping total, **not** a tested portfolio.",
     f"4. **The $10-a-day aim is not supported.** The four averaged **${f(p[DD].average_daily, 2)} per trading day**. No calendar year averaged $10 (best: 2025). "
     f"{f(p[DD].days_lt_minus10_pct)}% of days lost more than $10; the worst day lost ${f(-p[DD].worst_day, 0)}.",
     "5. Much of the profit comes from in-sample records (P6, P9b, H4PB) and from 2025-2026, when gold's price and daily moves were larger.",
     "6. Real forward evidence is tiny: **3 actual demo trades, all losses, -$118.19**, all from H4PB.", "",
     "Note on an earlier answer: the 5-year dollar table given in chat earlier on 28 Nov 2026 **replayed** the H4B and S4N rules and **added a spread charge** to P6/P9b BUY trades. This audit allows none of that, so its figures differ and should be preferred as the record-only view.", ""])

add(["## 2. The six strategies", "",
     "The six are those in the registry and the demo settings: the written `registry/STRATEGY_REGISTRY.md` lists five (P6, P9b, S4, S4N, forward_h4b); the sixth, forward_h4pb, is in the registry code `gold_unified/registry.py`. (GB4/GB4-C was created later and is not one of the six; it is left out. BTC is not gold.)", ""])
add(md(["Strategy", "Candles", "Frozen identity and main rules", "Cost model inside its saved records", "Trades per record"],
    [["P6", "M15 (levels M15/H1/H4/D1)", "legacy: S/R levels + tick volume, H1 EMA200 and daily EMA200 agreement, stop at least 1.5 ATR(14), next level capped at 3R; bull/bear flag, triple bottom, hammer; H1 entries blocked", "flat $0.55 spread applied to SELL exits only; **BUY entry spread not charged**; no slippage, swap or commission", "one at a time"],
     ["P9b", "same", "P6 plus stop at least 2.5 ATR and the signal candle closing in its favourable half", "same as P6", "one at a time"],
     ["S4 (v1.0)", "H4", "close beyond the 80-candle channel with EMA50 slope (6 bars); initial stop 2.5 ATR, trailing 3 ATR, no target, 40-day limit", "recorded spread + $0.10 slippage per fill, 1-minute delay; no swap", "frozen backtest"],
     ["S4N (v1.1.0-news)", "H4", "S4 plus the USD news entry gate (T1 30/90 min, T2 30/30 min) and market guards", "as S4; the history used a proxy news calendar", "summary only"],
     ["H4B (forward_h4b)", "M5 (H1 range filter)", "London 07:00-08:00 and New York 13:30-14:30 UTC ranges; M5 close beyond with volume over 1.5 x 20-candle mean; stop = smaller of range side or 1.5 ATR; 15% cost filter; 3R; time, rollover and 96-candle exits", "recorded spread + $0.10 slippage on entry and stop", "one at a time (engine)"],
     ["H4PB (forward_h4pb)", "H4 + D1", "D1 EMA50/200 trend; H4 EMA20/50 pullback; stop beyond 3-bar extreme + 0.25 ATR, clipped 0.8-3.0 ATR; 3R; 30-bar limit; Amendment 1 (24 Nov 2026): several may be open", "recorded spread on entry; no slippage, swap or commission", "**several at once** (record used here)"]]))
add(["P6 has a second saved version using the recorded per-bar spread (716 trades, +107.8R for 2018-26; 288 trades, -31.0R for 2014-18). The reproduced flat-spread record is used below.",
     "H4PB has a saved one-at-a-time version too: 392 trades, +44.6R (against 978 trades, +201.6R with several open), and its 95% range includes zero.", ""])

add(["## 3. Individual results by period (development, validation, untouched)", ""])
rows = []
for r in per.itertuples():
    rows.append([r.strategy, r.period, r.kind, int(r.trades), "n/a" if pd.isna(r.buy) else f"{int(r.buy)}/{int(r.sell)}", f(r.win_pct), f(r.net_R, 1, True), f(r.average_R, 3, True), f(r.profit_factor_R, 2),
                 f(r.max_fall_R), "n/a" if pd.isna(r.max_losses_in_a_row) else int(r.max_losses_in_a_row), f(r.net_usd_001, 0, True), f(r.max_fall_usd, 0)])
add(md(["Strategy", "Period", "What the period is", "Trades", "BUY/SELL", "Win %", "Net R", "Avg R", "PF (R)", "Fall R", "Losses in a row", "Net $", "Fall $"], rows))
add(["Two saved S4 validation results disagree and are **not reconciled**: the reproduced trade file gives 73 trades, -0.003R (as in PROJECT_REVIEW); the S4N comparison run reports its original S4 validation as 74 trades, +0.053R. "
     "S4's 2023-26 out-of-sample result has a saved p-value of about 0.10, and earlier documents call it optimistically biased (34+ development settings, one added validation run).", ""])

add(["## 4. Individual comparison, full saved record", ""])
rows = []
for r in comp[comp.scope.isin(["full record", "summary only"])].itertuples():
    rows.append([r.strategy, r.unit, "summary" if r.scope == "summary only" else f"{r.first} to {r.last}", int(r.trades), "n/a" if pd.isna(r.buy) else f"{int(r.buy)}/{int(r.sell)}", f(r.win_pct), f(r.net, 1, True), f(r.average, 3, True),
                 f(r.profit_factor, 2), f(r.max_fall_closed), "n/a" if pd.isna(r.max_losses_in_a_row) else int(r.max_losses_in_a_row), f(r.avg_trades_per_day, 2), f(r.profitable_days_pct), f(r.average_daily, 3, True), f(r.median_daily, 2), f(r.worst_day, 1, True)])
add(md(["Strategy", "Unit", "Record", "Trades", "BUY/SELL", "Win %", "Net", "Avg/trade", "PF", "Largest fall", "Losses in a row", "Trades/day", "Profitable days % (all days)", "Avg/day", "Median/day", "Worst day"], rows))
add(["Gross profit, and the split into spread, commission and slippage, are **not available** for any historical record: the saved results are already net, and the cost parts were not stored per trade. "
     "Per-strategy monthly and yearly results are in `monthly.csv` and `yearly.csv`; the same figures limited to the common window are in `strategy_comparison.csv`.", "",
     "**Yearly, dollars at 0.01 lot (full records; H4B in R):**", ""])
years = sorted(yearly[yearly.portfolio.isin(["P6", "P9b", "S4", "H4PB", "H4B"])].period.unique())


def cell(name, unit, year):
    x = yearly[(yearly.portfolio == name) & (yearly.unit == unit) & (yearly.period == year)]
    return "-" if x.empty else f"{x.pnl.iloc[0]:+,.0f}" if unit != "R" else f"{x.pnl.iloc[0]:+.1f}R"


add(md(["Year", "P6 $", "P9b $", "S4 $", "H4PB $", "H4B (R)"], [[int(y), cell("P6", "USD at 0.01 lot", y), cell("P9b", "USD at 0.01 lot", y), cell("S4", "USD at 0.01 lot", y), cell("H4PB", "USD at 0.01 lot", y), cell("H4B", "R", y)] for y in years]))
add(["**Daily result distribution, common window, dollars (trading days):**", ""])
add(md(list(dist.columns), [[r[0]] + [int(v) for v in r[1:]] for r in dist.itertuples(index=False, name=None)]))

add(["## 5. Combined portfolio", "",
     f"Common window **{extra['common_window'][0]} to {extra['common_window'][1]}** (every file covers these days). Trades are ordered by their saved times (S4's UTC times converted to the server time the others use). "
     "A trade is counted in a day's result on the day it **closed**; trade counts use the day it **opened**. Days without a closed trade count as zero. "
     f"The market calendar has {extra['common_window'][2]:,} weekdays in the window; {int(p[DD].trading_days) - extra['common_window'][2]} further dates that carry a recorded entry or exit are added.",
     f"**Duplicates:** {extra['p9b_identical_to_p6']} of P9b's 361 trades are identical to a P6 trade (same time, side, entry, stop and target). The main combination counts them once. The second keeps them, because the demo settings would place both orders. "
     "Another 18 P9b trades share time and side with a P6 trade but differ in target or stop; they are kept as separate trades.",
     "**Position limit:** the demo settings do not enforce their caps (limit written as 10). The recorded trades never exceed 10 open positions, so that limit would not have removed any. No margin or capital rule is applied: the records contain no account.", ""])
metrics = [("Trades", "trades", 0), ("BUY", "buy", 0), ("SELL", "sell", 0), ("Win %", "win_pct", 1), ("Net", "net", 1), ("Average per trade", "average", 3), ("Profit factor", "profit_factor", 2), ("Largest fall, closed trades", "max_fall_closed", 1),
           ("Losing trades in a row", "max_losses_in_a_row", 0), ("Worst trade", "worst_trade", 1), ("Average daily net", "average_daily", 3), ("Median daily net", "median_daily", 2), ("Profitable days % (all days)", "profitable_days_pct", 1),
           ("Losing days %", "losing_days_pct", 1), ("Flat days %", "flat_days_pct", 1), ("Days +$10 or more %", "days_ge_10_pct", 1), ("Days losing more than $10", "days_lt_minus10", 0), ("Days losing more than $10 %", "days_lt_minus10_pct", 1),
           ("Worst day", "worst_day", 1), ("Best day", "best_day", 1), ("Average trades per day", "avg_trades_per_day", 2), ("Days with 0 trades", "days_0", 0), ("Days with 1", "days_1", 0), ("Days with 2-5", "days_2_5", 0), ("Days with over 5", "days_over_5", 0),
           ("Losing days in a row (a flat day ends the run)", "max_losing_days_in_a_row", 0), ("Losing result days in a row (flat days ignored)", "max_losing_result_days_ignoring_flat", 0)]
add(md(["Measure", "$ de-duplicated (4)", "$ every order (4)", "R de-duplicated (5, adds H4B)"], [[label] + [f(p[n][k], d, k in ("net", "average", "average_daily", "worst_day", "best_day", "worst_trade")) for n in (DD, ALL, RD)] for label, k, d in metrics]))
add(["The R column gives each trade equal risk. That is **not** how 0.01-lot trading works and is shown only so H4B can be included.", ""])
x = extra["exposure"][DD]
add(["### Combined exposure (recorded trades)", "", f"- Most positions open at once: **{x['max_open_positions']}** (0.10 lot gross; largest one-way exposure {x['max_net_lots']:.2f} lot).",
     f"- Largest total planned stop risk open at once: **${x['max_open_planned_stop_usd']:,.2f}**.",
     f"- Entries made while a BUY and a SELL were both open: {x['entries_made_while_BUY_and_SELL_were_both_open']}.",
     "- Losses while trades were still open are not in the files, so the combined open-position drawdown is **unavailable**. The only saved figure with open trades is H4PB alone: $1,146 largest fall over 2014-26 (H4PB concurrency report), against $929 on closed trades.", ""])
add(["### Yearly, combined", ""])
yy = yearly[yearly.portfolio.isin([DD, ALL, RD])]
rows = []
for y in sorted(yy.period.unique()):
    a, b, c = (pick(yy, portfolio=n, period=y) for n in (DD, ALL, RD))
    rows.append([int(y), f(a.pnl, 0, True), f(a.average_daily, 2, True), int(a.trades), f(a.worst_day, 0, True), f(b.pnl, 0, True), f(c.pnl, 1, True) + "R"])
add(md(["Year (2018 from 18 Jun; 2026 to 19 Nov, later for open S4 exits)", "$ de-dup", "$ per trading day", "Trades", "Worst day $", "$ every order", "R (5)"], rows))
add(["### Monthly, $ de-duplicated", ""])
m = monthly[monthly.portfolio == DD].copy()
m["y"], m["m"] = m.period.str[:4], m.period.str[5:7].astype(int)
grid = m.pivot_table(index="y", columns="m", values="pnl", aggfunc="sum")
add(md(["Year"] + ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], [[y] + ["-" if k not in grid or pd.isna(grid.loc[y, k]) else f"{grid.loc[y, k]:+,.0f}" for k in range(1, 13)] for y in grid.index]))
add([f"Profitable months: {int((m.pnl > 0).sum())} of {len(m)}. All monthly series are in `monthly.csv`; the day-by-day series is `combined_daily.csv`.", ""])
add(["### Who contributes", ""])
add(md(["Strategy", "Trades counted", "Net $", "Share of net %", "Winners $", "Losers $", "Share of all losses %", "In the largest fall $", "On the 20 worst days $", "On the 20 best days $"],
    [[r.strategy, int(r.trades_counted), f(r.net_usd, 0, True), f(r.share_of_net_pct), f(r.winners_usd, 0, True), f(r.losers_usd, 0, True), f(r.share_of_all_losses_pct), f(r.in_worst_fall_usd, 0, True), f(r.on_20_worst_days_usd, 0, True), f(r.on_20_best_days_usd, 0, True)] for r in contrib.itertuples()]))
w = extra["worst_fall"]
add([f"**H4PB dominates:** about 54% of the net, 53% of all losing dollars, most of the 20 worst days, and most of the largest fall (${w['usd']:,.0f}, {w['from_date']} to {w['to_date']}). P9b's share counts only its 116 trades that are not copies of P6 trades.",
     f"**P6/P9b cost warning (not applied):** their flat-spread records do not charge the spread on BUY entries. In the window P6 has {extra['p6_buys_in_window']} BUY trades; $0.55 on each would be about ${0.55 * extra['p6_buys_in_window']:,.0f} against its $759 net. "
     f"P9b has {extra['p9b_buys_in_window']} (about ${0.55 * extra['p9b_buys_in_window']:,.0f} against $670). The combined dollar total is therefore too high by an amount these records do not state per trade.", ""])

add(["## 6. Correlation and overlap", "", "Correlation of daily results in R (1 = move together, 0 = unrelated). Most days are zero for each strategy, which pushes daily figures toward zero.", ""])
names = ["P6", "P9b", "S4", "H4B", "H4PB"]
for col, label in (("daily_correlation_R", "Daily"), ("monthly_correlation_R", "Monthly")):
    add([f"**{label}:**", ""])
    add(md([""] + names, [[a] + ["1" if a == b else f(pick(pairs, a=a, b=b)[col], 2) for b in names] for a in names]))
add(["**How often one strategy's trade meets another's** (read: share of A's trades). Dollar correlations are in `overlap_correlation.csv`.", ""])
add(md(["A → B", "Same day, same side %", "Same day, opposite %", "Open together, same side %", "Open together, opposite %", "Same signal time and side (count)", "Months both lost %", "Expected if unrelated %"],
    [[f"{r.a} → {r.b}", f(r.same_day_same_side_pct), f(r.same_day_opposite_pct), f(r.open_together_same_side_pct), f(r.open_together_opposite_pct), int(r.same_signal_candle_and_side), f(r.months_both_lost_pct), f(r.expected_if_unrelated_pct)]
     for r in pairs.itertuples() if (r.a, r.b) in [("P9b", "P6"), ("P6", "P9b"), ("P6", "S4"), ("P6", "H4PB"), ("P9b", "H4PB"), ("S4", "H4PB"), ("H4PB", "S4"), ("H4B", "H4PB"), ("H4B", "S4"), ("H4B", "P6")]]))
add(["H4B's open times are derived from its saved candle count (`bars_held`), so its overlap figures are approximate.", "",
     "- **Duplicates:** P9b is largely P6 (94% of P9b trades fall on a day with a same-side P6 trade; daily correlation 0.67). S4N is largely S4: its saved comparison blocked 18 of 806 signals (291 against 288 trades). No S4N trade list exists to measure it directly.",
     "- **Others** have low daily correlation. Low correlation does not mean safe: trend strategies still hold the same side together (about half of P6 trades overlap a same-side S4 or H4PB position).",
     "- **Shared losing months:** P6 and P9b lose together far more often than unrelated strategies would (25% against 14%). P6 with S4, and S4 with H4PB, lose together somewhat more often than chance (about 25-27% against 20-23%).", "",
     "**Net R by year and side** (the only market conditions recorded consistently):", ""])
g = byside.pivot_table(index="year", columns=["strategy", "side"], values="net_R")
add(md(["Year"] + [f"{a} {b}" for a, b in g.columns], [[y] + ["-" if pd.isna(v) else f"{v:+.1f}" for v in g.loc[y]] for y in g.index]))
add(["**2021 was a bad year for all five** with records (each had a losing total). 2019 hurt H4PB and H4B. Volatility or session regimes shared across strategies are **unavailable**: the files do not hold a common regime label.", ""])

add(["## 7. Subsets and removing one strategy", "",
     "**Selection bias warning:** every row below was chosen after seeing the results. The best row is expected to look better than it will be in future. No weights or parameters were changed. 'Net per fall' = net divided by the largest closed-trade fall.", "",
     "**Dollars (all 15 subsets of the four):**", ""])
add(md(["Strategies", "Trades", "Net $", "PF", "Largest fall $", "Net per fall", "$ per day", "Worst day $"],
    [[r.strategies, int(r.trades), f(r.net, 0, True), f(r.profit_factor, 2), f(r.max_fall, 0), f(r.net_per_fall, 2), f(r.average_daily, 2, True), f(r.worst_day, 0, True)] for r in combos[combos.unit == "USD"].sort_values("net_per_fall", ascending=False).itertuples()]))
add(["**Removing one strategy from the full set:**", ""])
rows = []
for unit, full_names in (("USD", ["P6", "P9b", "S4", "H4PB"]), ("R", ["P6", "P9b", "S4", "H4B", "H4PB"])):
    full = pick(combos, unit=unit, strategies="+".join(full_names))
    for n in full_names:
        r = pick(combos, unit=unit, strategies="+".join([x for x in full_names if x != n]))
        rows.append([unit, f"without {n}", f(r.net - full.net, 1, True), f(r.max_fall - full.max_fall, 1, True), f"{full.net_per_fall:.2f} → {r.net_per_fall:.2f}", "better" if r.net_per_fall > full.net_per_fall else "worse"])
add(md(["Unit", "Change", "Net change", "Fall change", "Net per fall", "Risk-adjusted"], rows))
add(["- In dollars, removing H4PB improves net per fall most (5.52 → 6.65) but more than halves the net. H4PB **raises the largest fall** most.",
     "- Diversification helps against H4PB alone (fall $843 against $929, with a larger net), and the four together score better than P6, S4 or H4PB alone in dollars, but **not** better than P9b alone (5.87) or P6+P9b+S4 (6.65).",
     "- In R, P9b alone has the highest ratio (8.33), from an in-sample record. H4B adds little (+10R) and slightly improves the five-strategy ratio.",
     "- All 31 R subsets are in `combinations.csv`.", ""])

add(["## 8. Recent 30, 60 and 90 days (windows ending 28 Nov 2026)", "",
     "**Coverage limit:** the historical files end between 20 and 24 Nov (P9b's last trade closed 20 Aug). Shadow and demo records only start on 23-26 Nov, so every window holds the same few days of them. The three kinds are never added together.", ""])
add(md(["Window", "Since", "Kind", "Strategy", "Trades", "Wins", "Net R", "Net $", "Latest saved exit"],
    [[f"{r.window_days} d", r.since, r.kind, r.strategy, int(r.trades), int(r.wins), f(r.net_R, 2, True), f(r.net_usd, 2, True), r.last_record_exit] for r in recent.itertuples()]))
add(["- **Historical** rows are simulated trades, not forward performance.",
     "- **Shadow:** no records for P6, P9b or H4B. S4 and S4N show the same single signal. Shadow dollar fields use other lot sizes and are not reported.",
     "- **Data fault, left as recorded:** the first legacy `forward_h4pb` shadow row has an exit time (14:25) earlier than its entry time (16:00), most likely mixed time zones. Its R value cannot be independently confirmed.",
     "- The 3 `forward_h4pb_native` shadow trades and the 3 demo trades are the **same three signals**, not six observations. Demo: commission $0, swap $0, spread at entry $0.26-0.27, entry slippage -0.13 to 0.00 price units as recorded.",
     "- Demo decisions for other strategies in this ledger were rejections only (stale or not eligible signals).", ""])

add(["## 9. The $10-a-day aim", ""])
t = pick(target, portfolio=DD)
u = pick(target, portfolio=ALL)
add(md(["Question (common window)", "$ de-duplicated", "$ every order"], [
    ["Average per trading day", f"${t.average_daily:.2f}", f"${u.average_daily:.2f}"], ["Calendar years averaging $10", t.years_averaging_10, u.years_averaging_10], ["Months averaging $10", t.months_averaging_10, u.months_averaging_10],
    ["60-day stretches averaging $10", f"{t.rolling_60_day_windows_averaging_10_pct:.1f}%", f"{u.rolling_60_day_windows_averaging_10_pct:.1f}%"], ["Days at +$10 or more", f"{t.days_ge_10_pct:.1f}%", f"{u.days_ge_10_pct:.1f}%"],
    ["Days with 2-5 trades", f"{t.days_2_to_5_trades_pct:.1f}%", f"{u.days_2_to_5_trades_pct:.1f}%"], ["Days with +$10 AND 2-5 trades", f"{t.days_ge_10_with_2_to_5_trades_pct:.1f}%", f"{u.days_ge_10_with_2_to_5_trades_pct:.1f}%"]]))
add([f"Average per day by year ($, de-duplicated): {t.average_daily_by_year}.",
     "**Forward and demo:** only a few days exist. Demo: no day reached +$10; one day lost $118.19 (all three closes on 27 Nov). Too little to measure any frequency.",
     "**Answer: not supported.** Historical records average about a fifth of the aim, with 2-5 trades on about one day in five.", ""])

add(["## 10. The -$10 daily loss limit", ""])
add(md(["", "$ de-duplicated", "$ every order"], [["Days with closed losses beyond -$10", f"{int(t.days_below_minus10)} ({t.days_below_minus10_pct:.1f}%)", f"{int(u.days_below_minus10)} ({u.days_below_minus10_pct:.1f}%)"],
    ["Worst day", f"-${-t.worst_day:,.2f}", f"-${-u.worst_day:,.2f}"], ["Days when stops of that day's new trades already added to over $10", f"{t.days_where_stops_of_new_trades_exceeded_10_pct:.1f}%", f"{u.days_where_stops_of_new_trades_exceeded_10_pct:.1f}%"],
    ["Single trades whose planned stop is over $10", f"{t.trades_with_planned_stop_over_10_pct:.1f}%", f"{u.trades_with_planned_stop_over_10_pct:.1f}%"]]))
add(md(["Strategy", "Median planned stop $", "Largest planned stop $", "Trades with stop over $10 %", "Losses worse than -1R", "Worst R"],
    [[r.strategy, f(r.median_stop_usd, 2), f(r.max_stop_usd, 2), f(r.stop_over_10_pct), int(r.losses_beyond_minus_1R), f(r.worst_R, 3)] for r in stops.itertuples()]))
add(["- **A $10 daily limit is incompatible with these strategies as recorded**, above all S4 (98% of its stops exceed $10) and H4PB (60%). Enforcing it would mean skipping or cutting trades, which changes the strategies; its effect is **unknown** without a new test, which this audit does not run.",
     "- A planned stop is not a hard limit. S4 and H4B records contain losses slightly worse than -1R (slippage). The P6/P9b and H4PB records assume stops fill at their level, so they **cannot show gap losses**. Real gaps can be much larger.",
     "- Only closed results exist, so floating losses within a day are unknown. The actual number of days that breached -$10 including open trades is **unavailable**.", ""])

add(["## 11. Data quality and limits", "",
     "- **Different cost models** (section 2). None includes swap; none includes commission (none is configured). The dollar sum mixes these models.",
     "- **Records differ from the demo setup:** one-at-a-time records for P6, P9b and S4 (and the H4B engine), while the demo allows several open trades. No news block, drift check or kill switch is in the historical files (S4N's gate aside).",
     "- **In-sample dependence:** P6 and P9b were tuned on 2018-06 to 2026-11, the very window combined here. H4PB was selected in-sample. About 100 variants were tried in the wider project.",
     "- **Price source:** records come from XM Standard candle data; the demo trades on the Ultra Low account.",
     "- **Documentation conflicts, left unchanged:** the registry says Tier C means no orders and that the gateway refuses non-Tier-B strategies, while the current demo settings enable demo orders as the owner's demo-only choice; registry magic numbers (261101xx) differ from the settings (271101xx). A written proposal to switch S4N off in the demo is still pending.",
     "- **H4B bot's own saved state** (20 Nov) shows 0 trades; it adds no forward evidence.", "",
     "### Metrics that could not be calculated", ""])
add(md(["Metric", "Why"], [
    ["A verified, executable six-strategy portfolio", "S4N has no trades; H4B has no dollars; cost models and position rules differ; no shared-account record exists"],
    ["S4N: BUY/SELL, dollars, daily, monthly, yearly, overlap, correlation", "only period summaries were saved"],
    ["H4B: dollar P/L, dollar drawdown, planned stop $", "saved trades have R, not the entry and exit prices used"],
    ["Historical gross P/L and spread / commission / slippage split", "not saved per trade (S4 has the entry spread only)"],
    ["Swap", "not in any historical record"],
    ["Combined drawdown including open trades; true intraday -$10 breaches", "no mark-to-market series for the combination"],
    ["H4PB development / validation", "no such split was ever defined"],
    ["Forward results for P6, P9b, H4B", "no shadow or demo trades are recorded (this does not prove no signal occurred)"],
    ["Shared volatility / session regimes", "no common regime label in the records"],
    ["Effect of a $10 daily limit or a shared position limit below 10", "would need a new simulation, which is not allowed here"]]))

add(["## 12. Evidence and recommendation", "",
     "Meaning of the labels used here: **RETAIN** = has a positive result on a test period that was set aside beforehand, with costs, so it is worth continued observation (not proof, not permission to trade money). "
     "**SHADOW ONLY** = some positive evidence, too weak or in-sample for deployment. **REJECT** = the evidence on data not used to build it shows no reliable edge. **INCONCLUSIVE** = records too incomplete to judge.", ""])
add(md(["Strategy", "Reliable proven edge?", "Classification", "Why"], [
    ["S4", "No", "**RETAIN** (observe only)", "positive single-look 2023-26 result (+0.233R, 93 trades, p about 0.10), but flat or negative 2020-22, optimistic bias noted, weak SELL side, stops far above $10 (median $26, largest $134)"],
    ["H4PB", "No", "**SHADOW ONLY**", "in-sample choice; 2018-22 negative; one-at-a-time and $0.55-spread ranges include zero; the registry notes no entry edge over random; largest source of drawdown; 3 demo losses"],
    ["H4B", "No", "**SHADOW ONLY**", "small positive on development (+0.045R, 76) and lockbox (+0.058R, 182), not distinguishable from zero; its research plan concluded no viable strategy"],
    ["S4N", "No", "**INCONCLUSIVE**", "no trade list; proxy news calendar covered about 2% of signals; its own verdict is inconclusive, and its summaries are not better than S4"],
    ["P6", "No", "**REJECT** (as evidence of an edge)", "untouched 2014-18 negative (-44R flat spread, -31R per-bar); positive figures are in-sample"],
    ["P9b", "No", "**REJECT** (as evidence of an edge)", "untouched 2014-18 about zero (+0.5R); positive figures are in-sample; mostly copies P6"]]))
add(["These labels are an audit opinion. They change no registry tier or setting.", "",
     "### Final recommendation", "",
     "1. **No live deployment.** The records do not show a reliable edge, individually or combined.",
     "2. **Do not use $10 a day or a -$10 daily limit as expectations** for this set at 0.01 lot; the records support neither.",
     "3. Keep collecting **forward** results without rule changes. Judge each strategy on its own pre-written criteria (the registry asks for at least 100 closed trades, or 60 if low-frequency, and 6 months; H4PB's own plan asks for 60 trades).",
     "4. Count P6/P9b, and S4/S4N, as one idea each when reading results or risk. They are not independent confirmations.",
     "5. Before another combined study, save for every strategy a complete forward record in one format and one cost model: entry, exit, stop, dollars, costs, and open-trade value. The missing S4N list and H4B prices are why a six-strategy result is not possible today.", "",
     "## 13. Calculation checks", ""])
add(md(["Check", "Recorded", "Recalculated", "Match"], [[r.check, r.recorded_official, r.recalculated, "yes" if r.match else "**NO**"] for r in checks.itertuples()]))
add(["`build_audit.py` also confirmed that no source file changed while it ran (SHA-256 before and after, `sources.csv`). The two ledgers are live files that the bots may write to; they were opened read-only.", "", "## 14. Source files inspected", ""])
add([f"- `{r.file}`" for r in sources.itertuples()])
add(["- Also read for parameters and context: `legacy/p6/config.py`, `legacy/p6/versions.py`, `legacy/h4pb/strategies.py`, `adapters/s4_adapter.py`, `adapters/h4b_adapter.py`, `scalp_system/data/store/scalp.db` (read-only; holds no H4B trade list).", ""])
(OUT / "REPORT.md").write_text("\n".join(L), encoding="utf-8")

cov = ["# Data coverage and limitations", ""] + md(["Strategy", "Trade records", "Dates", "Dollars at 0.01 lot", "Shadow trades", "Actual demo trades", "Main gap"], [
    ["P6", "718 (+285 untouched; per-bar variants)", "2014-05 to 2026-11-14", "yes", 0, 0, "BUY entry spread not charged"],
    ["P9b", "361 (+166 untouched)", "2014-05 to 2026-08-20", "yes", 0, 0, "same as P6; 245 copies of P6 trades"],
    ["S4", "291", "2014-06 to 2026-11-23", "yes", 1, 0, "no swap"],
    ["S4N", "**none** (period summaries only)", "2014-2026", "no", 1, 0, "no trade list; proxy calendar"],
    ["H4B", "258 (R only)", "2014-12 to 2026-11-16", "no", 0, 0, "no prices"],
    ["H4PB", "978 (several open)", "2014-04 to 2026-11-18", "yes", f"{int(shadow[shadow.strategy.str.startswith('forward_h4pb') & shadow.r_net.notna()].shape[0])}", len(demo), "no slippage or swap; in-sample"]]) + [
    f"Combined window: {extra['common_window'][0]} to {extra['common_window'][1]}. Trades outside it (not in combined figures): {extra['excluded_by_window']}.",
    f"Demo equity record: {extra['demo_equity'][0]} to {extra['demo_equity'][1]}, balance {extra['demo_equity'][2]:,.2f} to {extra['demo_equity'][3]:,.2f}.", "",
    "See REPORT.md section 11 for limits and metrics that could not be calculated.", ""]
(OUT / "DATA_COVERAGE.md").write_text("\n".join(cov), encoding="utf-8")
print("written", len(L), "lines")
