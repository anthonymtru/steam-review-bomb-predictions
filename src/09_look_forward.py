"""Look forward: which games get bombed in 2027? Predictions are saved now and scored after 2027 ends.

  python src/09_look_forward.py packets FOLDER   writes one task folder per AI run
  python src/09_look_forward.py collect FOLDER   checks the answers and freezes data/look_forward_2027.csv"""
import hashlib, importlib, json, sys
from pathlib import Path
import numpy as np
import pandas as pd
from pages import DATA, FEATURES, REPO, table
from views import READERS, instructions, viewer
unseen = importlib.import_module("06_time_split").unseen

START, SEED = pd.Timestamp("2027-01-01"), 20270101
RUNS = {"casual": 2, "mid": 3, "extensive": 5, "name_only": 1}
OUT = DATA / "look_forward_2027.csv"
FORMAT = """
Below are {n} games. Judge each one on its own, not against its neighbours, and read all of them.

Write your answers to `answers.json` in this folder: a JSON list with one object per game, in the order shown:
{{"id": "P001", "reason": "...", "chance": 3.5, "guess": ""}}

Your own judgment only: no script or formula to set the chances, no searching, and open no file but this one.

# The games
"""


def games():
    df, raw = table()
    return df[df.released <= START - pd.DateOffset(months=3)].copy(), raw


def split(df, reader):
    """Random groups in random order, and an id that says nothing about the game."""
    order = np.random.default_rng([SEED, READERS.index(reader)]).permutation(df.index)
    ids = {a: f"P{i:03d}" for i, a in enumerate(order, 1)}
    return ids, np.array_split(order, RUNS[reader])


def packets(folder):
    df, raw = games()
    view = viewer(raw, df)
    for r in READERS:
        ids, groups = split(df, r)
        for k, g in enumerate(groups, 1):
            d = folder / f"{r}_{k}"
            d.mkdir(parents=True)
            text = instructions(r, "January 2027", "December 2027") + FORMAT.format(n=len(g)) + \
                "\n\n".join(f"=== {ids[a]} ===\n{view(a, r)}" for a in g)
            (d / "task.md").write_text(text, encoding="utf-8")
            print(d.name, len(g), "games", f"{len(text):,} characters")


def collect(folder):
    if OUT.exists():
        raise SystemExit(f"{OUT.name} is already frozen. Predictions must not change after the fact.")
    df, _ = games()
    bombs = pd.read_csv(REPO / "data/processed/bombs.csv", parse_dates=["month"])
    out = df[["name"]].copy()
    for r in READERS:
        ids, groups = split(df, r)
        got = {}
        for k, g in enumerate(groups, 1):
            rows = json.loads((folder / f"{r}_{k}" / "answers.json").read_text(encoding="utf-8"))
            want = [ids[a] for a in g]
            assert [x["id"] for x in rows] == want, f"{r}_{k}: games missing, extra or out of order"
            assert all(0 <= x["chance"] <= 100 for x in rows), f"{r}_{k}: chance out of range"
            got |= {x["id"]: x for x in rows}
        out[r] = [got[ids[a]]["chance"] / 100 for a in df.index]
        out[f"{r}_reason"] = [got[ids[a]]["reason"] for a in df.index]
        if r != "name_only":
            out[f"{r}_guess"] = [got[ids[a]]["guess"] for a in df.index]
    out.insert(1, "three_averaged", out[READERS[:3]].mean(axis=1))
    df["before"] = df.index.isin(bombs[bombs.month < START].appid).astype(int)
    out.insert(6, "bombed_before", df.before)
    out.insert(7, "page_facts", unseen(df, FEATURES))
    out.insert(8, "age_only", unseen(df, ["age"]))
    out.round(4).to_csv(OUT, lineterminator="\n")
    print(f"{len(out)} games frozen in {OUT.name}\nSHA-256 {hashlib.sha256(OUT.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    {"packets": packets, "collect": collect}[sys.argv[1]](Path(sys.argv[2]))
