"""Pick 15 bombed games and 15 similar un-bombed ones, and write the reviewers' packets."""
import sys
import numpy as np
import pandas as pd
from pages import DATA, FEATURES, anonymiser, render, table

PAIRS, SEED = 15, 20261229
packets = DATA / "raw" / "packets"
packets.mkdir(parents=True, exist_ok=True)

df, raw = table()
df.drop(columns="group").to_csv(DATA / "features.csv", float_format="%.3f")
print(f"{len(df)} games with a store page, {df.bombed.sum()} bombed ({df.bombed.mean():.1%}), "
      f"{df.group.nunique()} separate companies")
print(df.groupby("bombed")[FEATURES + ["reviews"]].mean().T.round(2).to_string())

rng = np.random.default_rng(SEED)
z = pd.DataFrame({"age": df.age / df.age.std(), "size": np.log(df.reviews) / np.log(df.reviews).std()})
used, rows = set(), []
for a in rng.permutation(df.index[df.bombed == 1]):
    if len(rows) == 2 * PAIRS:
        break
    if df.group[a] in used:
        continue
    pool = df[(df.bombed == 0) & ~df.group.isin(used | {df.group[a]})]
    gap = ((z.loc[pool.index] - z.loc[a]) ** 2).sum(axis=1) ** 0.5
    if gap.min() > 0.5:                      # no fair partner: skip rather than force one
        print("no close match for", df.name[a]); continue
    b = gap.idxmin()
    used |= {df.group[a], df.group[b]}
    rows += [(a, len(rows) // 2), (b, len(rows) // 2)]

key = pd.DataFrame(rows, columns=["appid", "pair"]).sample(frac=1, random_state=SEED)
key["id"] = [f"G{i:02d}" for i in range(1, len(key) + 1)]
key = key.merge(df[["name", "bombed", "age", "reviews"]], left_on="appid", right_index=True)
key.to_csv(DATA / "pilot_key.csv", index=False)
print("\nbalance check:\n", key.groupby("bombed")[["age", "reviews"]].median())

anon = anonymiser(raw)
pages = {r.id: f"=== {r.id} ===\n" + render(r.appid, raw[r.appid], df.loc[r.appid], anon)
         for r in key.itertuples()}
for run in "ab":                             # same pages, different order
    ids = np.random.default_rng(SEED + ord(run)).permutation(key.id)
    (packets / f"pages_{run}.txt").write_text("\n\n".join(pages[i] for i in ids), encoding="utf-8")
(packets / "names.txt").write_text(
    "\n".join(f"{r.id}: {r.name_}" for r in key.rename(columns={"name": "name_"}).itertuples()), encoding="utf-8")
print("\n", key.sort_values(["pair", "bombed"]).to_string(index=False))
