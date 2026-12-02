"""PoE 2 currency/exchange prices from poe.ninja (no login, scripts allowed).
Usage: py auto/poe_prices.py [search] [--league "Runes of Aldur"] [--type Runes]
  search   part of the item name, e.g. "divine", "rune", "soul core" (empty = top 15 by value)
  --league default: the current indexed softcore league on poe.ninja
  --type   only one category (see TYPES)
Prints value in Divine and Exalted Orbs plus the 7-day change. Uniques are NOT on poe.ninja for PoE 2:
look those up on pathofexile.com/trade2 in Chrome.
"""
import json, sys, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

API = "https://poe.ninja/poe2/api"
TYPES = ["Currency", "Fragments", "Runes", "Essences", "SoulCores", "Idols", "UncutGems", "LineageSupportGems",
         "Ritual", "Expedition", "Delirium", "Breach", "Abyss"]

def get(path):
    req = urllib.request.Request(API + path, headers={"User-Agent": "Mozilla/5.0"})
    return json.load(urllib.request.urlopen(req, timeout=20))

def current_league():
    leagues = get("/data/index-state")["economyLeagues"]
    return next(l["name"] for l in leagues if l.get("indexed") and not l.get("hardcore"))

def overview(league, t):
    q = urllib.parse.urlencode({"league": league, "type": t})
    try:
        d = get(f"/economy/exchange/current/overview?{q}")
    except Exception:
        return []
    names = {i["id"]: i["name"] for i in d.get("items", [])}
    ex = d.get("core", {}).get("rates", {}).get("exalted", 0)
    return [{"name": names.get(l["id"], l["id"]), "type": t, "divine": l["primaryValue"],
             "exalted": l["primaryValue"] * ex, "change7d": (l.get("sparkline") or {}).get("totalChange")}
            for l in d.get("lines", [])]

def main(argv):
    league, types, words = None, TYPES, []
    it = iter(argv)
    for a in it:
        if a == "--league": league = next(it)
        elif a == "--type": types = [next(it)]
        else: words.append(a)
    league = league or current_league()
    with ThreadPoolExecutor(6) as ex:
        rows = [r for rs in ex.map(lambda t: overview(league, t), types) for r in rs]
    s = " ".join(words).lower()
    rows = [r for r in rows if s in r["name"].lower()] if s else rows
    rows.sort(key=lambda r: -r["divine"])
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"League: {league}  ({len(rows)} hits)")
    for r in rows[:30 if s else 15]:
        ch = f"{r['change7d']:+.0f}%" if r["change7d"] is not None else "-"
        num = lambda v: f"{v:,.0f}" if v >= 100 else f"{v:.3g}"
        print(f"{r['name'][:34]:<34} {r['type']:<18} {num(r['divine']):>8} div {num(r['exalted']):>11} ex  7d {ch}")
    return 0 if rows else 1

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
