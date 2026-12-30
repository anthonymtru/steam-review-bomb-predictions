"""How much do plain page facts say? Tested on all games, never on a company seen in training."""
import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from pages import DATA, FEATURES, table

SETS = {"age only": ["age"],
        "page facts without age": [f for f in FEATURES if f != "age"],
        "page facts": FEATURES,
        "review count only (not on the reviewers' page)": ["size"]}
REPEATS, BOOT = 20, 2000


def model():
    return make_pipeline(StandardScaler(), LogisticRegression(alpha=10, max_iter=1000))


def held_out(df, cols, seed):
    p = np.zeros(len(df))
    for tr, te in StratifiedGroupKFold(5, shuffle=True, random_state=seed).split(df, df.bombed, df.group):
        p[te] = model().fit(df[cols].iloc[tr], df.bombed.iloc[tr]).predict_proba(df[cols].iloc[te])[:, 1]
    return p


def interval(df, p, seed=1):
    """Resample whole companies, since one company's games aren't independent."""
    rng = np.random.default_rng(seed)
    idx = [g.to_numpy() for _, g in pd.Series(np.arange(len(df))).groupby(df.group.to_numpy())]
    y, out = df.bombed.to_numpy(), []
    for _ in range(BOOT):
        i = np.concatenate([idx[k] for k in rng.integers(len(idx), size=len(idx))])
        if 0 < y[i].sum() < len(i):
            out.append((roc_auc_score(y[i], p[i]), brier_score_loss(y[i], p[i])))
    return np.percentile(out, [2.5, 97.5], axis=0)


if __name__ == "__main__":
    df, _ = table()
    df["size"] = np.log(df.reviews)
    base = df.bombed.mean()
    rows = [dict(method="always guess the base rate", auc=0.5, auc_low=np.nan, auc_high=np.nan,
                 brier=base * (1 - base), brier_low=np.nan, brier_high=np.nan)]
    for name, cols in SETS.items():
        p = np.mean(Parallel(4)(delayed(held_out)(df, cols, s) for s in range(REPEATS)), axis=0)
        lo, hi = interval(df, p)
        rows.append(dict(method=name, auc=roc_auc_score(df.bombed, p), auc_low=lo[0], auc_high=hi[0],
                         brier=brier_score_loss(df.bombed, p), brier_low=lo[1], brier_high=hi[1]))
    out = pd.DataFrame(rows).round(3)
    out.to_csv(DATA / "baselines_all_games.csv", index=False)
    print(f"{len(df)} games, base rate {base:.1%}\n", out.to_string(index=False))
    m = model().fit(df[FEATURES], df.bombed)
    coef = pd.Series(m[-1].coef_[0], FEATURES).sort_values(key=abs, ascending=False).round(2)
    print("\nweights (standardised, whole set):\n", coef.to_string())
