import pandas as pd, numpy as np
R = "reports/ma_any_of_three/"
def tab(x, groups):
    x = x.assign(MAIN=x.A | x.B | x.V, ALL=True)
    out = []
    for g, d in groups(x):
        for k in ["ALL", "A", "B", "V", "MAIN"]:
            s = d[d[k]].usd.dropna()
            out.append(dict(set=g, rule=k, n=len(s), win=round((s > 0).mean() * 100), per=round(s.mean(), 2), total=round(s.sum(), 1)))
    return pd.DataFrame(out).pivot(index="rule", columns="set", values=["n", "per", "total", "win"])
t = pd.read_csv(R + "ticks.csv")
print("TICKS\n", tab(t, lambda x: x.groupby("ds")).to_string())
h = pd.read_csv(R + "history.csv", parse_dates=["time"])
h["p"] = np.where(h.time.dt.year <= 2019, "2015-19", "2020-22")
print("HISTORY\n", tab(h, lambda x: x.groupby("p")).to_string())
