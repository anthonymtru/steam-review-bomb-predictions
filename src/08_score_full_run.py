"""Score the full run against the bombs that happened afterwards.

  python src/08_score_full_run.py back       Claude Haiku 4.5's answers, bombs August 2025 to December 2026
  python src/08_score_full_run.py forward    the frozen 2027 predictions, once the study's data covers 2027

Decided before any answer was seen: the main result is the AUC of the three reviewers averaged (first answers only),
and whether it beats the name-only AI and "was it bombed before?"."""
import importlib, re, sys
import numpy as np
import pandas as pd
from scipy.stats import rankdata, spearmanr
from pages import DATA, FEATURES, REPO, table
from views import READERS
unseen = importlib.import_module("06_time_split").unseen
PERSONAS, BOOT = READERS[:3], 2000


def auc(y, p):
    n = y.sum()
    return (rankdata(p)[y == 1].sum() - n * (n + 1) / 2) / (n * (len(y) - n))


def plain(s):
    return re.sub(r"\W", "", str(s).lower())


def evaluate(P, y, group, out):
    rng, base = np.random.default_rng(1), y.mean()
    idx = [g.to_numpy() for _, g in pd.Series(np.arange(len(y))).groupby(np.asarray(group))]
    draws = [np.concatenate([idx[k] for k in rng.integers(len(idx), size=len(idx))]) for _ in range(BOOT)]
    draws = [i for i in draws if 0 < y[i].sum() < len(i)]
    boot = {c: np.array([auc(y[i], P[c].to_numpy()[i]) for i in draws]) for c in P}
    rows = []
    for c in P:
        p = P[c].to_numpy()
        q = (p * base / p.mean()).clip(0, 1)                   # same average as reality, so Brier compares fairly
        lo, hi = np.percentile(boot[c], [2.5, 97.5])
        rows.append(dict(method=c, auc=auc(y, p), auc_low=lo, auc_high=hi, brier=np.mean((q - y) ** 2), mean_chance=p.mean()))
    res = pd.DataFrame(rows).round(3)
    res.to_csv(DATA / out, index=False)
    print(f"{len(y)} games, {y.sum()} bombed ({base:.1%})\n{res.to_string(index=False)}\n")
    for c in P.columns.drop("three averaged"):
        d = boot["three averaged"] - boot[c]
        print(f"three averaged minus {c}: {auc(y, P['three averaged'].to_numpy()) - auc(y, P[c].to_numpy()):+.3f} "
              f"({np.percentile(d, 2.5):+.3f} to {np.percentile(d, 97.5):+.3f})")


def extras(P, y, before, right):
    print("\nagreement between reviewers:", {f"{p} vs {q}": round(float(spearmanr(P[p], P[q])[0]), 2)
                                             for i, p in enumerate(PERSONAS) for q in PERSONAS[i + 1:]})
    for label, m in [("never bombed before", before == 0), ("a reviewer named the game", right), ("nobody named it", ~right)]:
        k = y[m]
        line = f"{label}: {m.sum()} games, {k.sum()} bombed"
        if 0 < k.sum() < len(k):
            line += " | AUC " + ", ".join(f"{c} {auc(k, P[c].to_numpy()[m]):.2f}" for c in ["three averaged", "AI told only the name"])
        print(line)


def back():
    start = pd.Timestamp("2025-08-01")
    df, _ = table()
    df = df[df.released <= start - pd.DateOffset(months=3)].copy()
    bombs = pd.read_csv(REPO / "data/processed/bombs.csv", parse_dates=["month"])
    df["before"] = df.index.isin(bombs[bombs.month < start].appid).astype(int)
    y = df.index.isin(bombs[(bombs.month >= start) & (bombs.month < "2027-01-01")].appid).astype(int)
    ans = pd.read_csv(DATA / "look_back_answers.csv", keep_default_na=False)
    wide = ans[ans.ask == 1].pivot(index="appid", columns="reader", values="chance").reindex(df.index)[READERS] / 100
    if wide.isna().any().any():
        raise SystemExit(f"answers missing: {wide.isna().sum().to_dict()}. Run 07_look_back.py --send again first.")
    P = wide[PERSONAS].copy()
    P["three averaged"] = P.mean(axis=1)
    P["AI told only the name"] = wide.name_only
    P["page facts, no AI"] = unseen(df, FEATURES)
    P["age only"] = unseen(df, ["age"])
    P["bombed before"] = df.before + 0.01                      # only its order matters for AUC
    evaluate(P, y, df.group, "look_back_results.csv")
    names = df.name.map(plain)
    g = ans[(ans.ask == 1) & (ans.reader != "name_only")].assign(guess=lambda d: d.guess.map(plain))
    ok = {a for a, x in zip(g.appid, g.guess) if len(x) > 2 and (x in names[a] or names[a] in x)}
    extras(P, y, df.before.to_numpy(), df.index.isin(ok))
    for r in PERSONAS:
        two = ans[ans.reader == r].pivot(index="appid", columns="ask", values="chance").dropna()
        print(f"{r} asked twice, {len(two)} games: agreement {spearmanr(two[1], two[2])[0]:.2f}")


def forward():
    bombs = pd.read_csv(REPO / "data/processed/bombs.csv", parse_dates=["month"])
    hist = pd.read_csv(REPO / "data/processed/reviews_history.csv", parse_dates=["date"])
    if hist.date.max() < pd.Timestamp("2027-12-31"):
        raise SystemExit(f"Too early: the study's data stops at {hist.date.max():%d %B %Y}. Re-run its steps 1 and 2 in January 2028.")
    f = pd.read_csv(DATA / "look_forward_2027.csv", keep_default_na=False).set_index("appid")
    y = f.index.isin(bombs[(bombs.month >= "2027-01-01") & (bombs.month < "2028-01-01")].appid).astype(int)
    P = f[PERSONAS].copy()
    P["three averaged"] = f.three_averaged
    P["AI told only the name"], P["page facts, no AI"], P["age only"] = f.name_only, f.page_facts, f.age_only
    P["bombed before"] = f.bombed_before + 0.01
    evaluate(P, y, table()[0].group.reindex(f.index).fillna(-1), "look_forward_results.csv")
    names = f.name.map(plain)
    right = np.array([any(len(plain(f.at[a, f"{r}_guess"])) > 2 and
                          (plain(f.at[a, f"{r}_guess"]) in names[a] or names[a] in plain(f.at[a, f"{r}_guess"]))
                          for r in PERSONAS) for a in f.index])
    extras(P, y, f.bombed_before.to_numpy(), right)


if __name__ == "__main__":
    {"back": back, "forward": forward}[sys.argv[1]]()
