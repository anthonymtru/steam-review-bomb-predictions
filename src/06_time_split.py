"""Learn from bombs before August 2025, then predict which games were bombed from August 2025 to December 2026.
No AI involved. This is the test the full run would give the reviewers."""
import importlib
import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, roc_auc_score
from pages import DATA, FEATURES, REPO, table
from sklearn.model_selection import StratifiedGroupKFold
model = importlib.import_module("03_baselines").model


def unseen(df, cols, repeats=10):
    """Learn from earlier bombs at other companies only, so a game's own past can't leak into its score."""
    p = np.zeros(len(df))
    for s in range(repeats):
        for tr, te in StratifiedGroupKFold(5, shuffle=True, random_state=s).split(df, df.before, df.group):
            m = model().fit(df[cols].iloc[tr], df.before.iloc[tr])
            p[te] += m.predict_proba(df[cols].iloc[te])[:, 1] / repeats
    return p


if __name__ == "__main__":
    CUT = pd.Timestamp("2025-08-01")
    df, _ = table()
    bombs = pd.read_csv(REPO / "data/processed/bombs.csv", parse_dates=["month"])
    df = df[df.released <= CUT - pd.DateOffset(months=3)].copy()          # out long enough to be bombable
    df["before"] = df.index.isin(bombs[bombs.month < CUT].appid).astype(int)
    df["after"] = df.index.isin(bombs[bombs.month >= CUT].appid).astype(int)
    df["size"] = np.log(df.reviews)
    base = df.after.mean()
    print(f"{len(df)} games, {df.after.sum()} bombed since {CUT:%b %Y} ({base:.1%}); "
          f"{(df.after & df.before).sum()} of those had been bombed before")

    P = {"always guess the base rate": np.full(len(df), base)}
    for name, cols in {"age only": ["age"], "page facts without age": [f for f in FEATURES if f != "age"],
                       "page facts": FEATURES, "review count only": ["size"]}.items():
        P[name] = unseen(df, cols)
    P["was bombed before (yes/no)"] = np.where(df.before == 1, df.after[df.before == 1].mean(), df.after[df.before == 0].mean())

    y, rng = df.after.to_numpy(), np.random.default_rng(1)
    idx = [g.to_numpy() for _, g in pd.Series(np.arange(len(df))).groupby(df.group.to_numpy())]
    draws = [np.concatenate([idx[k] for k in rng.integers(len(idx), size=len(idx))]) for _ in range(2000)]
    rows = []
    for name, p in P.items():
        b = [roc_auc_score(y[i], p[i]) for i in draws if 0 < y[i].sum()]
        p = p * base / p.mean()                                            # same average as reality, so Brier is fair
        rows.append(dict(method=name, auc=roc_auc_score(y, p), auc_low=np.percentile(b, 2.5),
                         auc_high=np.percentile(b, 97.5), brier=brier_score_loss(y, p.clip(0, 1))))
    out = pd.DataFrame(rows).round(3)
    out.to_csv(DATA / "time_split.csv", index=False)
    print(out.to_string(index=False))
