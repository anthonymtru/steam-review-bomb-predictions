"""Second pilot round: the same 30 games with everything recognisable removed.
No description, no exact year, price or DLC count: only ranges and yes/no facts."""
import numpy as np
import pandas as pd
from pages import DATA, HERE, table

df, raw = table()
key = pd.read_csv(DATA / "pilot_key.csv")
COMMON = {"Family Sharing", "Steam Achievements"}


def band(x, edges, names):
    return names[int(np.searchsorted(edges, x, side="right"))]


def page(r):
    d, row = raw[r.appid], df.loc[r.appid]
    cats = {c["description"] for c in d.get("categories") or []}
    acc = d.get("ext_user_account_notice") or ""
    modes = [n for n, on in [("single-player", "Single-player" in cats), ("online or co-op multiplayer", row.multiplayer),
                             ("player against player", any("PvP" in c for c in cats))] if on]
    price = "free to play" if row.free else "unknown" if not row.price else \
        band(row.price, [10, 20, 40], ["under $10", "$10-20", "$20-40", "$40 or more"])
    langs = len((d.get("supported_languages") or "").split("<br>")[0].split(","))
    return "\n".join([
        f"=== {r.id} ===",
        f"Age: {band(row.age, [3, 6, 10], ['under 3 years', '3-6 years', '6-10 years', 'over 10 years'])}",
        f"Price: {price}",
        f"DLC listed: {band(len(d.get('dlc') or []), [1, 4, 11, 31], ['none', '1-3', '4-10', '11-30', 'more than 30'])}",
        f"Broad genre: {', '.join(g['description'] for g in d.get('genres') or [] if g['description'] in {'Action', 'RPG', 'Strategy', 'Simulation', 'Sports', 'Racing', 'Casual', 'Adventure', 'Early Access'}) or 'not listed'}",
        f"Modes: {', '.join(modes) or 'not listed'}",
        f"In-app purchases: {'yes' if row.iap else 'no'}",
        f"Mod support (Steam Workshop): {'yes' if 'Steam Workshop' in cats else 'no'}",
        f"Third-party account: {'none' if not acc else 'optional' if 'supports linking' in acc.lower() else 'required'}",
        f"DRM or anti-cheat: {'yes' if row.drm_or_anticheat else 'no'}",
        f"Languages: {band(langs, [6, 13], ['1-5', '6-12', '13 or more'])}",
        f"Company: {band(np.exp(row.publisher_games) + .01, [2, 6], ['one popular game', '2-5 popular games', '6 or more popular games'])}"])


order = key.sample(frac=1, random_state=7)
pages = "\n\n".join(page(r) for r in order.itertuples())
(DATA / "pilot_facts_only_pages.txt").write_text(pages, encoding="utf-8")   # facts only, safe to share
shared = (HERE / "personas/shared.md").read_text(encoding="utf-8")
for p in ["casual", "mid", "extensive"]:
    (DATA / "raw/packets" / f"facts_{p}.md").write_text(
        (HERE / f"personas/{p}.md").read_text(encoding="utf-8") + "\n" + shared +
        "\nThe pages below are cut down to basic facts, with no description.\n\n# The pages\n" + pages, encoding="utf-8")
print("\n\n".join(pages.split("\n\n")[:3]))
