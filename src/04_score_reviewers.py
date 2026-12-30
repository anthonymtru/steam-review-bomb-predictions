"""Score the three reviewers on the pilot games, next to the baselines."""
import importlib, json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score
from pages import DATA, FEATURES, table
model = importlib.import_module("03_baselines").model

BOOT = 5000
PERSONAS = ["casual", "mid", "extensive"]
df, _ = table()
key = pd.read_csv(DATA / "pilot_key.csv").set_index("id").sort_index()
y, base = key.bombed.to_numpy(), df.bombed.mean()
w = np.where(y == 1, base / y.mean(), (1 - base) / (1 - y.mean()))   # weight 50/50 pilot back to reality


def load(name):
    d = pd.DataFrame(json.loads((DATA / "verdicts" / f"{name}.json").read_text(encoding="utf-8"))).set_index("id")
    assert set(d.index) == set(key.index), f"{name}: games missing or extra"
    return d.loc[key.index]


runs = {(p, r): load(f"{p}_{r}") for p in PERSONAS for r in "ab"}
P = pd.DataFrame({p: (runs[p, "a"].chance + runs[p, "b"].chance) / 200 for p in PERSONAS})
P["three averaged"] = P[PERSONAS].mean(axis=1)

# Baselines trained only on companies that aren't in the pilot
train = df[~df.group.isin(df.group[key.appid])]
test = df.loc[key.appid]
P["regression on page facts"] = model().fit(train[FEATURES], train.bombed).predict_proba(test[FEATURES])[:, 1]
P["always guess the base rate"] = base
if (DATA / "verdicts/names_only.json").exists():
    P["AI told only the name (memory check)"] = load("names_only").chance / 100


def scores(i, p):
    return roc_auc_score(y[i], p[i]), np.average((p[i] - y[i]) ** 2, weights=w[i])


rng = np.random.default_rng(1)
pos, neg = np.flatnonzero(y == 1), np.flatnonzero(y == 0)
draws = [np.concatenate([rng.choice(pos, len(pos)), rng.choice(neg, len(neg))]) for _ in range(BOOT)]
rows = []
for c in P:
    p = P[c].to_numpy()
    a, b = scores(np.arange(len(y)), p)
    lo, hi = np.percentile([scores(i, p) for i in draws], [2.5, 97.5], axis=0)
    rows.append(dict(method=c, auc=a, auc_low=lo[0], auc_high=hi[0], brier=b, brier_low=lo[1], brier_high=hi[1],
                     mean_chance=np.average(p, weights=w)))
res = pd.DataFrame(rows).round(3)
res.to_csv(DATA / "pilot_results.csv", index=False)
print(f"pilot: {len(y)} games, {y.sum()} bombed; regression trained on {len(train)} other games\n")
print(res.to_string(index=False))

print("\n--- do the reviewers really differ? (rank agreement, 1 = identical) ---")
same = {p: spearmanr(runs[p, "a"].chance, runs[p, "b"].chance)[0] for p in PERSONAS}
print("same reviewer, asked twice:", {k: round(v, 2) for k, v in same.items()})
cross = {f"{p} vs {q}": np.mean([spearmanr(runs[p, r].chance, runs[q, s].chance)[0] for r in "ab" for s in "ab"])
         for i, p in enumerate(PERSONAS) for q in PERSONAS[i + 1:]}
print("different reviewers:", {k: round(v, 2) for k, v in cross.items()})

print("\n--- recognition ---")
rec = pd.DataFrame({f"{p}_{r}": v.recognised.astype(bool) for (p, r), v in runs.items()})
print("share of pages recognised per run:", rec.mean().round(2).to_dict())
known = rec.any(axis=1).to_numpy()
print(f"recognised by at least one run: {known.sum()} of {len(y)}")
for label, m in [("recognised", known), ("not recognised", ~known)]:
    k = y[m]
    line = f"{label}: {m.sum()} games, {k.sum()} bombed"
    if 0 < k.sum() < len(k):
        line += " | AUC " + ", ".join(f"{c} {roc_auc_score(k, P[c][m]):.2f}" for c in PERSONAS + ["three averaged"])
    print(line)

recall = [v.remember_bomb.eq("yes") for v in runs.values()] + [load("names_only").remember_bomb.eq("yes")]
quiet = ~pd.concat(recall, axis=1).any(axis=1).to_numpy()
print(f"no run said it remembers a bomb: {quiet.sum()} games, {y[quiet].sum()} bombed, "
      f"AUC {roc_auc_score(y[quiet], P['three averaged'][quiet]):.2f}")

full = P.round(3).join(key[["name", "bombed"]])
full["recognised"] = known
full["guesses"] = ["; ".join(sorted({runs[k].guess[i] for k in runs if runs[k].guess[i]})) for i in key.index]
full.to_csv(DATA / "pilot_predictions.csv")
print("\n", full.sort_values("three averaged", ascending=False).to_string())

# ---------- second round: facts only ----------
if (DATA / "verdicts/facts_casual.json").exists():
    F = {p: load(f"facts_{p}") for p in PERSONAS}
    Q = pd.DataFrame({p: F[p].chance / 100 for p in PERSONAS})
    Q["three averaged"] = Q.mean(axis=1)
    rows = []
    for c in Q:
        p = Q[c].to_numpy()
        a, b = scores(np.arange(len(y)), p)
        lo, hi = np.percentile([scores(i, p) for i in draws], [2.5, 97.5], axis=0)
        rows.append(dict(method=c, auc=a, auc_low=lo[0], auc_high=hi[0], brier=b, brier_low=lo[1],
                         brier_high=hi[1], mean_chance=np.average(p, weights=w)))
    r2 = pd.DataFrame(rows).round(3)
    r2.to_csv(DATA / "pilot_results_facts_only.csv", index=False)
    print("\n=== facts only: no description, ranges instead of numbers ===\n", r2.to_string(index=False))
    truth = key.name.str.lower().str.replace(r"\W", "", regex=True)
    for p in PERSONAS:
        g = F[p].guess.fillna("").str.lower().str.replace(r"\W", "", regex=True)
        right = [bool(a) and (a in t or t in a) for a, t in zip(g, truth)]
        print(f"{p}: said it recognised {F[p].recognised.astype(bool).sum()}, named a game {(g != '').sum()}, right {sum(right)}")
    print("agreement:", {f"{p} vs {q}": round(float(spearmanr(F[p].chance, F[q].chance)[0]), 2)
                         for i, p in enumerate(PERSONAS) for q in PERSONAS[i + 1:]})
    d = [roc_auc_score(y[i], P["three averaged"].to_numpy()[i]) - roc_auc_score(y[i], Q["three averaged"].to_numpy()[i]) for i in draws]
    print("drop in AUC from round 1 (95%):", np.percentile(d, [2.5, 50, 97.5]).round(2))
    Q.round(3).join(key[["name", "bombed"]]).to_csv(DATA / "pilot_predictions_facts_only.csv")
    print(Q.round(2).join(key[["name", "bombed"]]).sort_values("three averaged", ascending=False).to_string())
    named = np.zeros(len(y), bool)
    for p in PERSONAS:
        g = F[p].guess.fillna("").str.lower().str.replace(r"\W", "", regex=True)
        named |= np.array([bool(a) and (a in t or t in a) for a, t in zip(g, truth)])
    for label, m in [("correctly named by someone", named), ("named by nobody", ~named)]:
        q = Q["three averaged"].to_numpy()[m]
        ks = np.random.default_rng(1)
        a_, b_ = q[y[m] == 1], q[y[m] == 0]
        bs = [roc_auc_score([1] * len(a_) + [0] * len(b_), np.r_[ks.choice(a_, len(a_)), ks.choice(b_, len(b_))]) for _ in range(2000)]
        print(f"{label}: {m.sum()} games, {y[m].sum()} bombed, reviewers' AUC {roc_auc_score(y[m], q):.2f} "
              f"({np.percentile(bs, 2.5):.2f} to {np.percentile(bs, 97.5):.2f}), regression "
              f"{roc_auc_score(y[m], P['regression on page facts'].to_numpy()[m]):.2f}")
