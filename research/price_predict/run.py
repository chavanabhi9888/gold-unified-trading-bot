"""PLAN.md. READ-ONLY: reads data/gold/M15.parquet, writes reports/price_predict/REPORT.md"""
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "price_predict"; OUT.mkdir(parents=True, exist_ok=True)
d = pd.read_parquet(ROOT / "data" / "gold" / "M15.parquet")
d["time"] = pd.to_datetime(d["time"]); d = d.sort_values("time").drop_duplicates("time").reset_index(drop=True)
c = d.close.astype(float); h_, l_ = d.high.astype(float), d.low.astype(float)
ret = np.log(c).diff()
F = {}
for n in (1, 2, 4, 8, 16, 32, 96):
    F[f"r{n}"] = np.log(c).diff(n)
F["vol"] = ret.rolling(16).std() / ret.rolling(96).std()
tr = pd.concat([h_ - l_, (h_ - c.shift()).abs(), (l_ - c.shift()).abs()], axis=1).max(axis=1)
atr = tr.rolling(14).mean()
for n in (20, 50):
    F[f"ema{n}"] = (c - c.ewm(span=n, adjust=False).mean()) / atr
dl = c.diff(); up = dl.clip(lower=0).rolling(14).mean(); dn = (-dl.clip(upper=0)).rolling(14).mean()
F["rsi"] = 100 - 100 / (1 + up / dn.replace(0, np.nan))
F["pos"] = (c - l_.rolling(96).min()) / (h_.rolling(96).max() - l_.rolling(96).min()).replace(0, np.nan)
hr = d.time.dt.hour + d.time.dt.minute / 60
F["hs"], F["hc"] = np.sin(2 * np.pi * hr / 24), np.cos(2 * np.pi * hr / 24)
F["ds"], F["dc"] = np.sin(2 * np.pi * d.time.dt.dayofweek / 5), np.cos(2 * np.pi * d.time.dt.dayofweek / 5)
X = pd.DataFrame(F)
year = d.time.dt.year.to_numpy()
COST = 0.38


def logit_fit(x, y, l2=1.0, it=300):
    w = np.zeros(x.shape[1]); b = 0.0
    for _ in range(it):                                                  # plain gradient descent, enough for ~13 weak features
        p = 1 / (1 + np.exp(-(x @ w + b)))
        g = x.T @ (p - y) / len(y) + l2 * w / len(y)
        w -= 1.0 * g; b -= 1.0 * float((p - y).mean())
    return w, b


def boot_lo(hit, draws=2000):
    rng = np.random.default_rng(3); n = len(hit); blk = 96
    nb = n // blk; arr = hit[:nb * blk].reshape(nb, blk).mean(1)
    pick = rng.integers(0, nb, (draws, nb)); return float(np.percentile(arr[pick].mean(1), 2.5))


rows, L = [], ["# Price-direction prediction study (plan: PLAN.md)", "", "Read-only. 15-minute gold, 2013-2026, walk-forward by year (train on all earlier years, test on the next). Cost 0.38 per trade (spread 0.26 + slip 0.12). Profit in price units (1.00 = $1.00 for 0.01 lot).", ""]
verd = {}
for H in (1, 4, 16):
    fwd = np.log(c).shift(-H) - np.log(c)
    y = (fwd > 0).astype(float).to_numpy(); ok = X.notna().all(axis=1).to_numpy() & fwd.notna().to_numpy()
    fp = (c.shift(-H) - c).to_numpy()
    res = []
    for Y in range(2019, 2027):
        trn = ok & (year < Y); tst = ok & (year == Y)
        if tst.sum() < 500:
            continue
        mu, sd = X[trn].mean(), X[trn].std().replace(0, 1)
        xt, xs = ((X[trn] - mu) / sd).to_numpy(), ((X[tst] - mu) / sd).to_numpy()
        w, b = logit_fit(xt, y[trn]); ptr = 1 / (1 + np.exp(-(xt @ w + b))); pts = 1 / (1 + np.exp(-(xs @ w + b)))
        # threshold from the train years only (non-overlapping H-bar trades)
        best_t, best_v = 0.0, -1e18
        for t in (0.0, 0.01, 0.02, 0.03):
            s = np.where(ptr > .5 + t, 1, np.where(ptr < .5 - t, -1, 0)); idx = np.flatnonzero(s)[::H]
            v = float((s[idx] * fp[trn][idx] - COST).sum()) if len(idx) else -1e18
            if v > best_v: best_t, best_v = t, v
        s = np.where(pts > .5 + best_t, 1, np.where(pts < .5 - best_t, -1, 0)); idx = np.flatnonzero(s)[::H]
        pnl = s[idx] * fp[tst][idx] - COST
        hit = ((pts > .5) == (y[tst] > 0)).astype(float)
        mom = ((X["r1"].to_numpy()[tst] > 0) == (y[tst] > 0)).astype(float)
        res.append(dict(H=H, year=Y, n=int(tst.sum()), acc=hit.mean(), up=y[tst].mean(), mom=mom.mean(), t=best_t, trades=len(idx), pnl=float(pnl.sum()), gross=float((pnl + COST).sum()), hit=hit))
    R = pd.DataFrame(res); allhit = np.concatenate(R.hit.to_list())
    acc, lo = allhit.mean(), boot_lo(allhit)
    pos = int((R.pnl > 0).sum())
    v = "PASS" if (acc > .5 and lo > .5 and pos >= 6 and R.pnl.sum() > 0) else ("INCONCLUSIVE" if acc > .5 else "FAIL")
    verd[H] = v
    L += [f"## Horizon {H} bars ({H*15} minutes): **{v}**", "", f"Pooled accuracy {acc*100:.2f}% (95% lower bound {lo*100:.2f}%); always-up baseline {np.average(R.up, weights=R.n)*100:.2f}%; previous-bar momentum {np.average(R.mom, weights=R.n)*100:.2f}%. Years with net profit: {pos} of {len(R)}. Net total {R.pnl.sum():.0f}, before costs {R.gross.sum():.0f}.", "",
          "| Year | Bars | Accuracy % | Always-up % | Trades | Gross | Net after cost |", "|---|---|---|---|---|---|---|"]
    for _, x in R.iterrows():
        L.append(f"| {x.year} | {x.n} | {x.acc*100:.2f} | {x.up*100:.1f} | {x.trades} | {x.gross:.0f} | {x.pnl:.0f} |")
    L.append("")
L += ["## Limits", "", "- Only past data of each test year's start was used for training; features use closed bars only.", "- Simple models (logistic regression). More complex models were not tried, to avoid searching until something fits.", "- Nothing was changed, deployed or approved."]
(OUT / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
print("\n".join(L))
