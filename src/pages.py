"""Turn raw store facts into (a) model features and (b) an anonymised page for the reviewers."""
import html, json, re
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent.parent
RAW = HERE / "data" / "raw" / "appdetails"
DATA = HERE / "data"
STUDY = DATA / "study"                             # copied from the original study
STUDY_END = pd.Timestamp("2026-12-01")

FEATURES = ["price", "free", "dlc", "iap", "online_only", "multiplayer", "account", "drm_or_anticheat",
            "early_access", "rpg", "strategy", "simulation", "publisher_games", "age"]


def load_raw():
    out = {}
    for p in RAW.glob("*.json"):
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("success"):
            out[int(p.stem)] = d["data"]
    return out


def text_of(d):
    short, about = d.get("short_description", ""), d.get("about_the_game", "")
    parts = [about] if short[:80] and short[:80] in about else [short, about]
    t = "\n".join(re.sub(r"<(br|/p|/li|/h\d)[^>]*>", "\n", x) for x in parts)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    t = re.sub(r"https?://\S+", "[LINK]", t)
    return re.sub(r"[ \t]+", " ", re.sub(r"\s*\n\s*", "\n", t)).strip()


PORTERS = re.compile(r"feral interactive|aspyr|\((mac|linux)[^)]*\)", re.I)   # they port other companies' games


def companies(d, field="publishers"):
    names = [c for c in d.get(field) or [] if not PORTERS.search(c)]
    keys = [re.sub(r"\W|\b(inc|ltd|llc|co|gmbh|corp|entertainment|games|studios?|interactive)\b", "", c.lower())
            for c in names]
    return [k for k in keys if k]


def owner_groups(raw):
    """Games sharing any publisher or developer get one group, so a company never sits on both sides."""
    parent = {a: a for a in raw}

    def find(a):
        while parent[a] != a:
            a = parent[a]
        return a

    seen = {}
    for a, d in raw.items():
        for key in companies(d) + companies(d, "developers"):
            if key in seen:
                parent[find(a)] = find(seen[key])
            seen[key] = a
    return {a: find(a) for a in raw}


def table():
    """One row per game: label, matching variables, model features."""
    raw = load_raw()
    games = pd.read_csv(STUDY / "games.csv").set_index("appid")
    bombs = pd.read_csv(STUDY / "bombs.csv", parse_dates=["month"])
    hist = pd.read_csv(STUDY / "reviews_history.csv", parse_dates=["date"])
    first = hist[(hist.up + hist.down) > 0].groupby("appid").date.min()
    group = owner_groups(raw)
    main = {a: (companies(d) or companies(d, "developers") or [str(a)])[0] for a, d in raw.items()}
    size = Counter(main.values())
    rows = []
    for a, d in raw.items():
        if a not in games.index or a not in first.index:
            continue
        cats = {c["description"] for c in d.get("categories") or []}
        genres = {g["description"] for g in d.get("genres") or []}
        price = (d.get("price_overview") or {}).get("initial", 0) / 100
        blob = " ".join([text_of(d), d.get("drm_notice") or "", d.get("legal_notice") or ""]).lower()
        multi = any("multi" in c.lower() or "co-op" in c.lower() or "pvp" in c.lower() for c in cats)
        rows.append(dict(
            appid=a, name=games.name[a], reviews=games.reviews[a], group=group[a],
            bombed=int(a in set(bombs.appid)), first_bomb=bombs[bombs.appid == a].month.min(),
            released=first[a], age=(STUDY_END - first[a]).days / 365.25,
            price=price, free=int(bool(d.get("is_free"))), dlc=np.log1p(len(d.get("dlc") or [])),
            iap=int("In-App Purchases" in cats), multiplayer=int(multi),
            online_only=int(multi and "Single-player" not in cats),
            account=int(bool(d.get("ext_user_account_notice"))),
            drm_or_anticheat=int(bool(d.get("drm_notice")) or "Valve Anti-Cheat enabled" in cats
                                 or bool(re.search(r"denuvo|anti-?cheat|battleye|3rd-party drm", blob))),
            early_access=int("Early Access" in genres), rpg=int("RPG" in genres),
            strategy=int("Strategy" in genres), simulation=int("Simulation" in genres),
            publisher_games=np.log(size[main[a]])))
    return pd.DataFrame(rows).set_index("appid"), raw


# ---------- anonymising ----------
def name_parts(name):
    clean = re.sub(r"[™®©]", "", name)
    bits = {clean, name} | set(re.split(r"\s*[:\-–|(]\s+|\s+[:\-–|(]\s*|:\s*", clean))
    bits |= {re.sub(r"\s+([IVX]+|\d+)$", "", b) for b in bits}
    return {b.strip(" ()") for b in bits if len(b.strip(" ()")) > 2}


def anonymiser(raw):
    """Hide titles and companies, then any capitalised word that looks like an invented name:
    never written in lower case in any game's text, and used by three games or fewer."""
    texts = {a: text_of(d) for a, d in raw.items()}
    lower, caps = set(), Counter()
    for t in texts.values():
        words = re.findall(r"[^\W\d_][\w'’]*", t)
        lower |= {w for w in words if w[0].islower()}
        caps.update({w.lower() for w in words if w[0].isupper()})
    full_names = {re.sub(r"[™®©]", "", d["name"]).strip() for d in raw.values()}
    full_names = sorted((n for n in full_names if len(n) > 5 and (" " in n or n.lower() not in lower)),
                        key=len, reverse=True)

    def run(a, limit=1500):
        d, t = raw[a], texts[a]
        for c in (d.get("publishers") or []) + (d.get("developers") or []):
            for form in {c, re.sub(r",? (inc|ltd|llc|co)\.?$", "", c, flags=re.I)}:
                t = re.sub(re.escape(form), "[COMPANY]", t, flags=re.I)
        for n in sorted(name_parts(d["name"]), key=len, reverse=True):
            t = re.sub(rf"(?<!\w){re.escape(n)}(?!\w)[™®]?", "[GAME]", t, flags=re.I)
        for n in full_names:
            t = re.sub(rf"(?<!\w){re.escape(n)}(?!\w)[™®]?", "[OTHER GAME]", t)

        def hide(m):
            w = m.group(0)
            if w in {"GAME", "COMPANY", "OTHER", "LINK", "NAME"}:
                return w
            base = re.sub(r"['’]s$", "", w).lower()
            known = base in lower or base.rstrip("s") in lower or caps[base] > 3
            return w if known else "[NAME]"

        t = re.sub(r"[A-Z][\w'’]*", hide, t)
        t = re.sub(r"\[NAME\](\s+\[NAME\])+", "[NAME]", t)
        return t if len(t) <= limit else t[:limit].rsplit(" ", 1)[0] + " ..."
    return run


HIDE_CATS = re.compile(r"trading cards|remote play|steam cloud|stats|leaderboards|timeline|hdr|sound|captions|adjustable|"
                       r"camera|color|volume|dualsense|dualshock|timed input|subtitle|save anytime|chat |mouse|"
                       r"narrated|touch|input api|commentary|controller", re.I)


def render(a, d, row, anon):
    price = "Free to play" if row.free else (f"${row.price:.2f}" if row.price else "not sold separately today")
    cats = sorted({c["description"] for c in d.get("categories") or [] if not HIDE_CATS.search(c["description"])})
    n = round(np.exp(row.publisher_games))
    scale = ("no other game" if n == 1 else "a few other games" if n < 6 else "many other games")
    acc, drm = d.get("ext_user_account_notice"), d.get("drm_notice")
    kind = None
    if acc:
        kind = "optional linking" if "supports linking" in acc.lower() else "required"
    langs = re.sub(r"<[^>]+>|\*|languages with full audio support", "", d.get("supported_languages") or "")
    notes = (d.get("content_descriptors") or {}).get("notes")
    lines = [
        f"Released: {row.released.year}" + (" (marked Early Access)" if row.early_access else ""),
        f"Price: {price}",
        f"DLC listed: {len(d.get('dlc') or [])}",
        f"Genres: {', '.join(g['description'] for g in d.get('genres') or []) or 'none listed'}",
        f"Features: {', '.join(cats)}",
        f"Third-party account: {kind or 'none listed'}",
        f"Third-party DRM notice: {'yes - ' + drm if drm else 'none listed'}",
        f"Languages: {len([x for x in langs.split(',') if x.strip()])}",
        f"Company behind it: has {scale} among Steam's most-reviewed",
        f"Mature content note: {'yes' if notes else 'no'}",
        "Description:", anon(a)]
    return "\n".join(lines)
