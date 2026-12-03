"""Short queue: each short folder NNN/ has a meta.json with a status.
  py auto/shortqueue.py status   what to upload now: free publish days in the next 3 days and which ready short fills each
  py auto/shortqueue.py new <video_id> <url> <creator> <hashtag>   new NNN folder (status "draft"), prints path
  py auto/shortqueue.py set <folder> key=value ...   e.g. status=ready  youtube_id=abc
  py auto/shortqueue.py schedule <folder> <YYYY-MM-DD> <youtube_id>   mark uploaded with publishAt on that day
  py auto/shortqueue.py tags <folder>                 fill meta "tags" (hashtags) and "keywords" from watchlist.json "hashtags"
  py auto/shortqueue.py bump <YYYY-MM-DD>            free that day for a fresh short: every scheduled short from that day on
                                                    moves one day later on YouTube (yt.py status) and in meta.json, up to the first gap
  py auto/shortqueue.py skip <video_id>             never offer this video again
  py auto/shortqueue.py week                         posted shorts of the last 7 days not yet in a compilation
Statuses: draft -> ready -> scheduled (on YouTube, publishAt set) -> posted (publish day reached), or failed/parked.
Every short goes public at PUBLISH_HOUR Europe/Berlin; YouTube always holds the next AHEAD days.
Day rotation: watchlist.json "rotation" {"anchor": day, "games": [...]} gives each day its game (anchor = games[0]);
a day is only filled with a ready short of that game ("game" in meta.json, else guessed from the tags).
Fresh games (rotation "fresh": {"games": [...], "max_age_h": 24}) never go into the buffer: they only count while the
clip is new, so the daily run builds one for tomorrow when a fresh clip exists (status "fresh_slot") and `bump`s the buffer.
"""
import datetime, glob, json, os, subprocess, sys
from zoneinfo import ZoneInfo  # needs the tzdata package on Windows
from common import HERE, ROOT, load, save, shorts

AHEAD = 3          # days that must be scheduled on YouTube in advance
SPARE = 1          # extra ready shorts kept locally on top of that
PUBLISH_HOUR = 8   # local publish time
TZ = ZoneInfo("Europe/Berlin")

now = datetime.datetime.now(TZ)
today = now.date()
cmd, *args = sys.argv[1:] or ["status"]


def publish_at(day):
    """publishAt (UTC, RFC 3339) for PUBLISH_HOUR on that local day."""
    d = datetime.date.fromisoformat(day) if isinstance(day, str) else day
    t = datetime.datetime(d.year, d.month, d.day, PUBLISH_HOUR, tzinfo=TZ)
    return t.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


ROT = load(os.path.join(HERE, "watchlist.json"), {}).get("rotation")
FRESH = (ROT or {}).get("fresh", {})


def game_of(day):
    """game of a publish day from the rotation (None = any game)."""
    if not ROT:
        return None
    d = datetime.date.fromisoformat(day) if isinstance(day, str) else day
    return ROT["games"][(d - datetime.date.fromisoformat(ROT["anchor"])).days % len(ROT["games"])]


def short_game(s):
    if s.get("game"):
        return s["game"]
    tags = (s.get("tags") or "").lower().replace(" ", "")
    games = (ROT or {}).get("games", []) + FRESH.get("games", [])
    return next((g for g in games if "#" + g.lower().replace(" ", "") in tags), None)


def promote(all_):
    """scheduled shorts whose day has come are posted (keeps the weekly compilation working)."""
    for s in all_:
        if s.get("status") == "scheduled" and s.get("publish_on", "9") <= today.isoformat():
            s["status"], s["posted"] = "posted", s["publish_on"]
            path = os.path.join(s.pop("folder"), "meta.json")
            save(path, s)
            s["folder"] = os.path.dirname(path)


if cmd == "status":
    all_ = shorts()
    promote(all_)
    taken = {s["publish_on"] for s in all_ if s.get("status") in ("scheduled", "posted") and s.get("publish_on")}
    taken |= {s["posted"] for s in all_ if s.get("status") == "posted" and s.get("posted")}
    days = [today + datetime.timedelta(days=i) for i in range(1, AHEAD + 1)]
    # today only counts as a gap while 08:00 is still ahead; later the fallback is "publish now"
    today_free = today.isoformat() not in taken
    free = [d.isoformat() for d in days if d.isoformat() not in taken]
    ready = sorted((s for s in all_ if s.get("status") == "ready" and short_game(s) not in FRESH.get("games", [])),
                   key=lambda s: (s.get("publish_on") or "9", s.get("created", "")))
    plan, pool = [], list(ready)
    for day in free:
        pick = next((s for s in pool if s.get("publish_on") == day), None) \
            or next((s for s in pool if not s.get("publish_on") or s["publish_on"] <= day), None)
        if pick:
            pool.remove(pick)
            plan.append({"day": day, "publishAt": publish_at(day), "folder": pick["folder"], "title": pick.get("yt_title")})
    scheduled = [s for s in all_ if s.get("status") == "scheduled"]
    tomorrow = (today + datetime.timedelta(days=1)).isoformat()
    fresh_near = any(short_game(s) in FRESH.get("games", []) and (s.get("publish_on") or s.get("posted")) in (today.isoformat(), tomorrow)
                     for s in all_ if s.get("status") in ("scheduled", "posted"))
    unfilled = [d for d in free if d not in {p["day"] for p in plan}]
    # what to create: one short per unfilled day plus SPARE for the days after the buffer, by rotation game
    after = [(today + datetime.timedelta(days=AHEAD + i)).isoformat() for i in range(1, SPARE + 1)]
    want = [game_of(d) for d in ([today.isoformat()] if today_free else []) + unfilled + after]
    for s in pool:  # ready shorts not used yet count against the spare days
        g = short_game(s)
        if g in want:
            want.remove(g)
    need = {}
    for g in want[:max(0, AHEAD + SPARE - len(scheduled) - len(plan) - len(pool))] if not unfilled else want:
        need[g or "any"] = need.get(g or "any", 0) + 1
    print(json.dumps({
        "today_covered": not today_free,
        "today_game": game_of(today),
        "upload_now": plan,                     # upload each with its publishAt, then `schedule`
        "unfilled_days": [{"day": d, "game": game_of(d)} for d in unfilled],  # create shorts for these first
        "scheduled": [{"day": s.get("publish_on"), "folder": s["folder"], "youtube_id": s.get("youtube_id")}
                      for s in sorted(scheduled, key=lambda s: s.get("publish_on", ""))],
        "ready_left": len(pool),
        "need_new": sum(need.values()),
        "need_by_game": need,                   # create this many new shorts per game
        "made_today": sum(s.get("created") == today.isoformat() for s in all_),
        # fresh game (GTA 6): only when find_videos has a clip of that game <= max_age_h old; build it for `day`,
        # `bump <day>`, upload with publishAt, `schedule`. allowed false = a fresh-game short is already on today/tomorrow
        "fresh_slot": {"day": tomorrow, "publishAt": publish_at(tomorrow), "games": FRESH.get("games", []),
                       "max_age_h": FRESH.get("max_age_h", 24), "allowed": not fresh_near} if FRESH else None,
    }, indent=1, ensure_ascii=False))
elif cmd == "new":
    vid, url, creator, tag = args
    nums = [int(os.path.basename(p)) for p in glob.glob(os.path.join(ROOT, "[0-9][0-9][0-9]"))]
    folder = os.path.join(ROOT, f"{max(nums, default=0) + 1:03d}")
    os.makedirs(os.path.join(folder, "src"))
    save(os.path.join(folder, "meta.json"), {"status": "draft", "created": today.isoformat(), "source_id": vid,
                                             "source_url": url, "creator": creator, "hashtag": tag})
    print(folder)
elif cmd == "set":
    path = os.path.join(args[0], "meta.json")
    meta = load(path)
    for kv in args[1:]:
        k, v = kv.split("=", 1)
        meta[k] = v
        if kv == "status=posted":
            meta["posted"] = today.isoformat()
    save(path, meta)
elif cmd == "schedule":
    folder, day, vid = args
    path = os.path.join(folder, "meta.json")
    meta = load(path)
    meta.update(status="scheduled", publish_on=day, publish_at=publish_at(day), youtube_id=vid)
    save(path, meta)
    print(day, publish_at(day))
elif cmd == "tags":
    # hashtags = streamer + game set + base set (+ meta "extra_tags") from watchlist.json "hashtags"
    path = os.path.join(args[0], "meta.json")
    meta = load(path)
    ht = load(os.path.join(HERE, "watchlist.json"), {})["hashtags"]
    game = short_game(meta) or ""
    # games without a set (PoE 2, anything new) still get their own name as hashtag; add a set to watchlist.json when one recurs
    game_tags = ht["games"].get(game) or ([game.replace(" ", "")] if game else [])
    words = [meta["hashtag"]] + game_tags + (meta.get("extra_tags") or "").split() + ht["base"]
    words = list(dict.fromkeys(w.lstrip("#") for w in words))
    meta["tags"] = " ".join("#" + w for w in words)
    # snippet.tags for the API (search keywords): readable names first, then the hashtag words
    meta["keywords"] = [k for k in dict.fromkeys([meta["creator"], game] + words) if k]
    save(path, meta)
    print(meta["tags"])
elif cmd == "bump":
    day = args[0]
    on = {s["publish_on"]: s for s in shorts() if s.get("status") == "scheduled" and s.get("publish_on")}
    chain, d = [], datetime.date.fromisoformat(day)
    while d.isoformat() in on:
        chain.append(on[d.isoformat()])
        d += datetime.timedelta(days=1)
    for s in reversed(chain):  # latest first, so two shorts never share a day
        new = (datetime.date.fromisoformat(s["publish_on"]) + datetime.timedelta(days=1)).isoformat()
        r = subprocess.run([sys.executable, os.path.join(HERE, "yt.py"), "status", s["youtube_id"], "--publish-at", publish_at(new)])
        if r.returncode:
            sys.exit(f"bump stopped: {s['folder']} could not move to {new}")
        path = os.path.join(s.pop("folder"), "meta.json")
        s.update(publish_on=new, publish_at=publish_at(new))
        save(path, s)
        print("moved", os.path.basename(os.path.dirname(path)), "->", new)
    print("free:", day)
elif cmd == "skip":
    path = os.path.join(HERE, "skipped.json")
    save(path, sorted(set(load(path, [])) | set(args)))
elif cmd == "week":
    since = (today - datetime.timedelta(days=7)).isoformat()
    all_ = shorts()
    promote(all_)
    week = [s for s in all_ if s.get("status") == "posted" and s.get("posted", "") > since
            and not s.get("compilation")]
    print(json.dumps([{"folder": s["folder"], "title": s.get("yt_title"), "creator": s.get("creator"),
                       "youtube_id": s.get("youtube_id")} for s in week], indent=1, ensure_ascii=False))
else:
    sys.exit(__doc__)
