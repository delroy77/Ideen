"""Check how posted shorts perform and pause creators whose shorts flop.
Usage: py auto/perf.py
- Reads the view count of every posted short (yt-dlp, no API quota) into meta.json ("views", "views_checked").
- 2 days after publishing it freezes "views_48h". A short is a flop when views_48h < max(FLOOR, SHARE x median
  of the other shorts' views_48h). Big creators' clips are often held back by YouTube (Content ID / suppression of
  re-uploads, e.g. IShowSpeed: short 004 got 5 views while others got >1,000).
- A flop puts its creator into watchlist.json "cooldown" for COOLDOWN_DAYS; find_videos.py skips them meanwhile.
Prints a JSON report (flops, new cooldowns, all views).
"""
import datetime, json, os, statistics, subprocess
from common import HERE, YTDLP, load, save, shorts

FLOOR, SHARE, COOLDOWN_DAYS, FREEZE_DAYS = 100, 0.1, 30, 2
today = datetime.date.today()
wl_path = os.path.join(HERE, "watchlist.json")
wl = load(wl_path)
cool = wl.setdefault("cooldown", {})


def views(vid):
    r = subprocess.run(YTDLP + ["--skip-download", "--print", "view_count", f"https://www.youtube.com/shorts/{vid}"],
                       capture_output=True, text=True)
    try:
        return int(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return None


posted = [s for s in shorts() if s.get("status") == "posted" and s.get("youtube_id")]
for s in posted:
    v = views(s["youtube_id"])
    if v is None:
        continue
    s["views"], s["views_checked"] = v, today.isoformat()
    day = datetime.date.fromisoformat(s.get("posted") or s.get("publish_on") or today.isoformat())
    if "views_48h" not in s and (today - day).days >= FREEZE_DAYS:
        s["views_48h"] = v

flops, new_cool = [], []
for s in posted:
    if "views_48h" not in s or "flop" in s:
        continue
    others = [o["views_48h"] for o in posted if o is not s and "views_48h" in o]
    bar = max(FLOOR, SHARE * statistics.median(others)) if others else FLOOR
    s["flop"] = s["views_48h"] < bar
    if s["flop"]:
        flops.append(f"{os.path.basename(s['folder'])} {s.get('creator')}: {s['views_48h']} views (bar {bar:.0f})")
        key = (s.get("creator") or "").lower()
        if key and key not in cool:
            until = (today + datetime.timedelta(days=COOLDOWN_DAYS)).isoformat()
            cool[key] = {"until": until, "reason": f"short {os.path.basename(s['folder'])} flopped: {s['views_48h']} views after 48 h"}
            new_cool.append(f"{s.get('creator')} until {until}")

for s in posted:
    folder = s.pop("folder")
    save(os.path.join(folder, "meta.json"), s)
    s["folder"] = folder
for k in [k for k, c in cool.items() if c["until"] < today.isoformat()]:
    del cool[k]  # expired
save(wl_path, wl)
print(json.dumps({"flops": flops, "new_cooldowns": new_cool, "cooldown": cool,
                  "views": {os.path.basename(s["folder"]): s.get("views") for s in posted}}, indent=1, ensure_ascii=False))
