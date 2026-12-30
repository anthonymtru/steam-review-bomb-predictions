"""Download the public store facts for every game in the study (cached, about 13 minutes)."""
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parent.parent
STUDY = HERE / "data" / "study"
import client  # rate-limited, cached requests, copied from the study

client.RAW = HERE / "data" / "raw"                 # keep this project's cache in this folder
client.DELAY["store.steampowered.com"] = 1.6       # this endpoint allows ~200 calls per 5 minutes


def fetch(appid):
    r = client.get("https://store.steampowered.com/api/appdetails",
                   {"appids": appid, "cc": "us", "l": "english"})
    r.raise_for_status()
    return (r.json() or {}).get(str(appid)) or {"success": False}


games = pd.read_csv(STUDY / "games.csv")
missing = []
for i, a in enumerate(games.appid, 1):
    if not client.cached(f"appdetails/{a}.json", lambda: fetch(a)).get("success"):
        missing.append(int(a))
    if i % 50 == 0:
        print(i, "done", flush=True)
print("no store page returned for:", missing)
