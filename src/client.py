"""Polite, cached HTTP access to the public data sources used in this project."""
import json, threading, time
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"

# Minimum seconds between requests, per host. SteamCharts is a small site, so it stays
# at one a second; Valve's hosts take a few a second. Any 429 backs off.
DELAY = {"store.steampowered.com": 0.34, "api.steampowered.com": 0.25}
_next, _lock, _local = {}, threading.Lock(), threading.local()


def _wait_turn(host):
    with _lock:
        slot = max(time.time(), _next.get(host, 0))
        _next[host] = slot + DELAY.get(host, 1.0)
    time.sleep(max(0, slot - time.time()))


def get(url, params=None, tries=5):
    host = url.split("/")[2]
    for attempt in range(tries):
        _wait_turn(host)
        if not hasattr(_local, "session"):
            _local.session = requests.Session()
        try:
            r = _local.session.get(url, params=params, timeout=45, allow_redirects=False)
        except requests.RequestException:
            time.sleep(5 * (attempt + 1))
            continue
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(float(r.headers.get("Retry-After") or 20 * (attempt + 1)))
            continue
        return r
    raise RuntimeError(f"gave up on {url}")


def cached(path, fetch):
    """Return JSON stored at data/raw/<path>, calling fetch() to create it once."""
    p = RAW / path
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    value = fetch()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value), encoding="utf-8")
    return value
