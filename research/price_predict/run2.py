"""PLAN2.md. READ-ONLY. writes reports/price_predict/REPORT2.md"""
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "price_predict"; OUT.mkdir(parents=True, exist_ok=True)
d = pd.read_parquet(ROOT / "data" / "gold" / "M15.parquet")
d["time"] = pd.to_datetime(d["time"]); d = d.sort_values("time").drop_duplicates("time").reset_index(drop=True)
c, hi, lo = d.close.astype(float), d.high.astype(float), d.low.astype(float)
rng = (hi - lo).clip(lower=1e-6)
lr = np.log(rng)
year = d.time.dt.year.to_numpy()
hr = d.time.dt.hour + d.time.dt.minute / 60
dow = d.time.dt.day_of_week
F = pd.DataFrame({"lr1": lr, "lr4": np.log(rng.rolling(4).mean()), "lr16": np.log(rng.rolling(16).mean()), "lr96": np.log(rng.rolling(96).mean())})
F["atrr"] = F.lr16 - F.lr96
F["hs"], F["hc"] = np.sin(2 * np.pi * hr / 24), np.cos(2 * np.pi * hr / 24)
F["ds"], F["dc"] = np.sin(2 * np.pi * dow / 5), np.cos(2 * np.pi * dow / 5)
key = (d.time.dt.hour * 4 + d.time.dt.minute // 15).astype(int)
hod = lr.groupby(key).transform(lambda s: s.shift(1).rolling(60, min_periods=20).mean())      # same slot, previous 60 days (known at that time)
F["hod"] = hod
ridge = lambda x, y, a=10.0: np.linalg.solve(x.T @ x + a * np.eye(x.shape[1]), x.T @ y)
L = ["# Volatility prediction and MA-cross filter (plan: PLAN2.md)", "", "Read-only; 15-minute gold 2013-2026; walk-forward by year (train on earlier years, test the next).", ""]

# ------------------------------------------------------------------ part 1
tgt = np.log(rng[::-1].rolling(4).sum()[::-1].shift(-1))                  # next 4 bars (not including the current one)
ok = F.notna().all(axis=1).to_numpy() & tgt.notna().to_numpy()
rows = []
for Y in range(2019, 2027):
    trn, tst = ok & (year < Y), ok & (year == Y)
    mu, sd = F[trn].mean(), F[trn].std().replace(0, 1)
    xt = np.c_[np.ones(trn.sum()), ((F[trn] - mu) / sd).to_numpy()]; xs = np.c_[np.ones(tst.sum()), ((F[tst] - mu) / sd).to_numpy()]
    w = ridge(xt, tgt[trn].to_numpy()); p = xs @ w; y = tgt[tst].to_numpy()
    r2 = lambda q: 1 - ((y - q) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    def base(col):                                                          # best linear map of one baseline feature, fitted on train years
        b = np.polyfit(F[col][trn], tgt[trn], 1); return np.polyval(b, F[col][tst])
    b1, b2 = base("lr4"), base("hod")
    q = np.quantile(p, [1 / 3, 2 / 3]); top, bot = y[p >= q[1]], y[p <= q[0]]
    ratio = float(np.exp(top).mean() / np.exp(bot).mean())
    rows.append(dict(Y=Y, n=int(tst.sum()), r2=r2(p), r2_last=r2(b1), r2_hod=r2(b2), cor=float(np.corrcoef(p, y)[0, 1]), ratio=ratio))
R = pd.DataFrame(rows)
beat = int((R.r2 > R[["r2_last", "r2_hod"]].max(axis=1)).sum())
pooled_ok = R.r2.mean() > R[["r2_last", "r2_hod"]].max(axis=1).mean()
v1 = "PASS" if beat >= 6 and pooled_ok else ("INCONCLUSIVE" if R.r2.mean() > 0 else "FAIL")
L += [f"## Part 1: next-hour volatility: **{v1}**", "", f"Model beats the better baseline in {beat} of {len(R)} years. Mean R-squared: model {R.r2.mean():.3f}, last-4-bars {R.r2_last.mean():.3f}, same-hour average {R.r2_hod.mean():.3f}.",
      f"The third of hours the model calls most volatile actually moved on average {R.ratio.mean():.2f} times as much as the third it calls quietest.", "",
      "| Year | R2 model | R2 last 4 bars | R2 same-hour | Correlation | Top third / bottom third move |", "|---|---|---|---|---|---|"]
for _, x in R.iterrows():
    L.append(f"| {x.Y} | {x.r2:.3f} | {x.r2_last:.3f} | {x.r2_hod:.3f} | {x.cor:.3f} | {x.ratio:.2f} |")

# ------------------------------------------------------------------ part 2
COST, HOLD = 0.38, 8
e9, e21 = c.ewm(span=9, adjust=False).mean(), c.ewm(span=21, adjust=False).mean()
sgn = np.sign(e9 - e21).to_numpy(); cross = np.r_[0, (sgn[1:] != sgn[:-1]) & (sgn[1:] != 0) & (sgn[:-1] != 0)].astype(bool)
side = sgn
atr = pd.concat([hi - lo, (hi - c.shift()).abs(), (lo - c.shift()).abs()], axis=1).max(axis=1).rolling(14).mean()
G = F.copy()
for n in (1, 4, 16, 96):
    G[f"sr{n}"] = np.log(c).diff(n) * side
G["gap"] = (e9 - e21).abs() / atr
G["slope"] = (e21 - e21.shift(4)) * side / atr
G["side"] = side
pnl_all = side * (c.shift(-HOLD) - c).to_numpy() - COST
ev = cross & G.notna().all(axis=1).to_numpy() & ~np.isnan(pnl_all)
yw = (pnl_all > 0).astype(float)
def logit(x, y, it=400):
    w = np.zeros(x.shape[1]); b = 0.0
    for _ in range(it):
        p = 1 / (1 + np.exp(-(x @ w + b))); w -= x.T @ (p - y) / len(y) + 1e-3 * w; b -= float((p - y).mean())
    return w, b
res = []; allf = []
for Y in range(2019, 2027):
    trn, tst = ev & (year < Y), ev & (year == Y)
    mu, sd = G[trn].mean(), G[trn].std().replace(0, 1)
    xt, xs = ((G[trn] - mu) / sd).to_numpy(), ((G[tst] - mu) / sd).to_numpy()
    w, b = logit(xt, yw[trn]); ptr = 1 / (1 + np.exp(-(xt @ w + b))); pts = 1 / (1 + np.exp(-(xs @ w + b)))
    bt, bv = 0.0, -1e18
    for t in (0.0, 0.02, 0.04, 0.06):
        m = ptr > .5 + t; v = pnl_all[trn][m].sum() if m.any() else -1e18
        if v > bv: bt, bv = t, v
    pt = pnl_all[tst]; m = pts > .5 + bt
    wk = d.time[tst].dt.to_period("W").astype(str).to_numpy()
    res.append(dict(Y=Y, n=int(tst.sum()), un=float(pt.sum()), un_mean=float(pt.mean()), k=int(m.sum()), fl=float(pt[m].sum()), fl_mean=float(pt[m].mean()) if m.any() else 0.0, t=bt, win=float((pt[m] > 0).mean()) if m.any() else 0.0))
    allf.append(pd.DataFrame(dict(wk=wk[m], p=pt[m])))
R2 = pd.DataFrame(res); A = pd.concat(allf)
wkp = A.groupby("wk").p.agg(["sum", "count"]); rg = np.random.default_rng(5); pick = rg.integers(0, len(wkp), (3000, len(wkp)))
mb = wkp["sum"].to_numpy()[pick].sum(1) / wkp["count"].to_numpy()[pick].sum(1); lb = float(np.percentile(mb, 2.5)); ub = float(np.percentile(mb, 97.5))
posy = int((R2.fl > 0).sum())
v2 = "PASS" if (R2.fl.sum() > 0 and posy >= 6 and lb > 0 and R2.fl.sum() > R2.un.sum()) else ("INCONCLUSIVE" if R2.fl.sum() > R2.un.sum() else "FAIL")
L += ["", f"## Part 2: filter for M15 EMA 9/21 crosses (hold {HOLD} bars = 2 h, cost {COST}): **{v2}**", "",
      f"All crosses: {int(R2.n.sum())} trades, net {R2.un.sum():.0f}. Filtered: {int(R2.k.sum())} trades, net {R2.fl.sum():.0f}, profitable years {posy} of {len(R2)}. Mean net per filtered trade {A.p.mean():.3f} (95% range {lb:.3f} to {ub:.3f}).", "",
      "| Year | All crosses | All net | Filtered | Filtered net | Filtered mean | Filtered win % | Cut-off |", "|---|---|---|---|---|---|---|---|"]
for _, x in R2.iterrows():
    L.append(f"| {x.Y} | {x.n} | {x.un:.0f} | {x.k} | {x.fl:.0f} | {x.fl_mean:.2f} | {x.win*100:.0f} | {x.t:.2f} |")
L += ["", "## Limits", "", "- M15 only (13 years); the real bots trade M1/M5, so this only hints at what could work there.", "- Linear models, one fixed hold of 8 bars, no stop; nothing was tuned on a test year.", "- Nothing was changed, deployed or approved."]
(OUT / "REPORT2.md").write_text("\n".join(L), encoding="utf-8")
print("\n".join(L))
