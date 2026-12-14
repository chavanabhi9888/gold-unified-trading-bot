"""P6 / P9b WITHOUT the minimum ATR stop rule (owner's request, 3 Dec 2026, demo only). NOT the tested strategies.

Everything else is the frozen code through adapters/p6_adapter.py (hash-checked on every run); only the setting MIN_SL_ATR is set to 0 in memory for both versions. The frozen files are not changed.
Read-only on the local gold store. Same command line and JSON as p6_adapter.py signals.

  python p6_simple_adapter.py signals --out file.json"""
import inspect
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p6_adapter as P  # noqa: E402


def remove_min_atr_stop(mods) -> None:
    for settings in mods["compare_versions"].VERSIONS.values():
        settings["MIN_SL_ATR"] = 0


def remove_min_reward(mods, names) -> None:
    """The target stays the next level even when it is nearer than 1.5 x the stop (owner, 4 Dec 2026)."""
    for name in names:
        mods["compare_versions"].VERSIONS[name]["MIN_RR"] = 0.0


LEVEL_BARS = 48                     # how far back a support / resistance in the way is looked for (M15 candles)


def level_in_way(df, s) -> bool:
    """A confirmed swing low (SELL) or swing high (BUY), two candles each side, of the last 48 candles lies between the entry and the target."""
    i, buy = s["index"], s["side"] == "BUY"
    v = (df["high"] if buy else -df["low"]).to_numpy()
    low, high = sorted((s["entry"], s["tp"]))
    for k in range(max(i - LEVEL_BARS, 2), i - 1):                                     # k + 2 <= i: confirmed at the signal candle
        if v[k] > v[k - 1] and v[k] > v[k - 2] and v[k] >= v[k + 1] and v[k] >= v[k + 2] and low < (v[k] if buy else -v[k]) < high:
            return True
    return False


def weak_bounce_setup(strategy):
    """The frozen _setup with ONE line changed in memory: the support bounce (BUY) needs WEAK volume, like the resistance rejection (SELL)."""
    source = inspect.getsource(strategy._setup)
    old = "if buy_trend and vol_now:"
    if source.count(old) != 1:
        raise SystemExit("weak-volume bounce: the frozen setup code is not as expected - refusing to run")
    space = dict(strategy.__dict__)
    exec(source.replace(old, "if buy_trend and reject_vol:"), space)
    info = dict(strategy._SR_INFO, BOUNCE=("Support bounce", "candle tested support {lvl:.2f} and closed back above it on WEAK volume"))
    space["_SR_INFO"] = info
    return space["_setup"]


def add_owner_rules(mods, level_names, weak_names) -> None:
    """For the named versions only: the weak-volume bounce while their signals are found, then the support / resistance block (owner, 4 Dec 2026)."""
    cv, strategy = mods["compare_versions"], mods.get("strategy")
    run, frozen = cv.run_version, getattr(strategy, "_setup", None)
    weak = weak_bounce_setup(strategy) if weak_names else None

    def run_version(key, df, *args, **kw):
        if key in weak_names:
            strategy._setup = weak
        try:
            sigs, trades = run(key, df, *args, **kw)
        finally:
            if frozen is not None:
                strategy._setup = frozen
        if key in level_names:
            sigs = [s for s in sigs if not level_in_way(df, s)]
        return sigs, trades

    cv.run_version = run_version


def main():
    args = sys.argv[1:]
    if args[0] != "signals":
        raise SystemExit("unknown mode")
    mods = P.setup()
    remove_min_atr_stop(mods)
    if "--no-min-rr" in args:
        remove_min_reward(mods, args[args.index("--no-min-rr") + 1].split(","))
    named = lambda flag: args[args.index(flag) + 1].split(",") if flag in args else []
    if named("--level-block") or named("--weak-bounce"):
        add_owner_rules(mods, named("--level-block"), named("--weak-bounce"))
    Path(args[args.index("--out") + 1]).write_text(json.dumps(P.cmd_signals(mods, None), default=P.js), encoding="utf-8")


if __name__ == "__main__":
    main()
