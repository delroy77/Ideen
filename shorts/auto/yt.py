"""Direct YouTube access through the user's own Google project (yt-automation), without Composio.
  py auto/yt.py auth                                   one-time Google sign-in (pick channel Delroy), stores auto/yt_token.json
  py auto/yt.py upload <folder> [--publish-at ISO | --public] [--file x.mp4]
        uploads <folder>/short.mp4 (or --file) with yt_title / description / tags / keywords from <folder>/meta.json.
        Default private; --publish-at schedules it; --public publishes now. Audience is always "not made for kids".
        Prints the video id, then verifies the status YouTube actually stored.
  py auto/yt.py status <id> (--publish-at ISO | --public | --private)   change visibility, keeps "not made for kids"
  py auto/yt.py thumb <id> <image.jpg>                 set a custom thumbnail (long videos; auto/thumbnail.py makes one)
  py auto/yt.py comments <id>                          top-level comments by relevance (likes, replies, text)
  py auto/yt.py recent [n]                            last n uploads: id, privacy, publishAt, madeForKids, views, title
                                                        and fixes any whose audience is not set (prints FIX)
Quota (10,000/day, resets 09:00 Berlin): upload ~1,600 (?), update 50, list 1.
"""
import json, os, sys, time
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

HERE = os.path.dirname(os.path.abspath(__file__))
SECRET = os.path.join(HERE, "client_secret.json")
TOKEN = os.path.join(HERE, "yt_token.json")
SCOPES = ["https://www.googleapis.com/auth/youtube", "https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube.force-ssl"]  # force-ssl: read/answer comments
CHANNEL = "UCL98n_R7IDSZcWbBeBNUc7A"  # Delroy (@delroygames) - never "Mein Kanal"
AUDIENCE = {"selfDeclaredMadeForKids": False, "containsSyntheticMedia": False,
            "embeddable": True, "license": "youtube", "publicStatsViewable": True}


def creds(interactive=False):
    c = Credentials.from_authorized_user_file(TOKEN, SCOPES) if os.path.exists(TOKEN) else None
    if c and c.expired and c.refresh_token:
        try:
            c.refresh(Request())
        except RefreshError:  # token revoked or expired for good
            c = None
    if not (c and c.valid):
        if not interactive:
            sys.exit("no valid token - run: py auto/yt.py auth")
        c = InstalledAppFlow.from_client_secrets_file(SECRET, SCOPES).run_local_server(port=0, prompt="consent")
    open(TOKEN, "w").write(c.to_json())
    return c


def api(interactive=False):
    yt = build("youtube", "v3", credentials=creds(interactive), cache_discovery=False)
    ch = yt.channels().list(part="snippet", mine=True).execute()["items"][0]
    if ch["id"] != CHANNEL:
        if interactive:
            os.remove(TOKEN)
        sys.exit(f"signed in as channel '{ch['snippet']['title']}' ({ch['id']}) - must be Delroy ({CHANNEL}). Run auth again and pick Delroy.")
    return yt


def status_body(mode, at=None):
    st = dict(AUDIENCE, privacyStatus=mode if mode in ("public", "unlisted") else "private")
    if mode == "schedule":
        st["publishAt"] = at
    return st


def check(yt, vid, mode, at=None):
    st = yt.videos().list(part="status", id=vid).execute()["items"][0]["status"]
    # selfDeclaredMadeForKids missing = Studio shows the audience question unanswered; madeForKids is False either way
    ok = st.get("selfDeclaredMadeForKids") is False and (mode != "schedule" or st.get("publishAt", "").startswith(at[:16]))
    print(json.dumps({"id": vid, "ok": ok, **{k: st.get(k) for k in ("privacyStatus", "publishAt", "selfDeclaredMadeForKids", "uploadStatus")}}))
    return ok


def mode_of(args):
    if "--public" in args:
        return "public", None
    if "--publish-at" in args:
        return "schedule", args[args.index("--publish-at") + 1]
    return "private", None


cmd, *args = sys.argv[1:] or ["help"]
if cmd == "auth":
    if os.path.exists(TOKEN):  # always ask again, e.g. after new scopes were added
        os.remove(TOKEN)
    yt = api(interactive=True)
    print("ok: signed in as Delroy")
elif cmd == "upload":
    folder = args[0]
    meta = json.load(open(os.path.join(folder, "meta.json"), encoding="utf-8"))
    video = args[args.index("--file") + 1] if "--file" in args else os.path.join(folder, "short.mp4")
    mode, at = mode_of(args)
    desc = (meta.get("description") or "").rstrip()
    if meta.get("tags") and meta["tags"] not in desc:
        desc += "\n\n" + meta["tags"]
    body = {"snippet": {"title": meta["yt_title"], "description": desc, "tags": meta.get("keywords") or [],
                        "categoryId": "20", "defaultLanguage": "en", "defaultAudioLanguage": "en"},
            "status": status_body(mode, at)}
    yt = api()
    req = yt.videos().insert(part="snippet,status", body=body, notifySubscribers=True,
                             media_body=MediaFileUpload(video, chunksize=8 * 1024 * 1024, resumable=True))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    vid = resp["id"]
    print("uploaded", vid)
    if not check(yt, vid, mode, at):  # insert ignored a field -> set it again once
        yt.videos().update(part="status", body={"id": vid, "status": status_body(mode, at)}).execute()
        check(yt, vid, mode, at) or sys.exit(f"status of {vid} still wrong - report it")
elif cmd == "status":
    vid = args[0]
    mode, at = mode_of(args)
    yt = api()
    yt.videos().update(part="status", body={"id": vid, "status": status_body(mode, at)}).execute()
    time.sleep(5)  # a GET right after the update can still return the old publishAt
    check(yt, vid, mode, at) or (time.sleep(10), check(yt, vid, mode, at))[1] or sys.exit(1)
elif cmd == "recent":
    yt = api()
    n = int(args[0]) if args else 15
    up = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    ids = [i["contentDetails"]["videoId"] for i in
           yt.playlistItems().list(part="contentDetails", playlistId=up, maxResults=n).execute()["items"]]
    for v in yt.videos().list(part="snippet,status,statistics", id=",".join(ids)).execute()["items"]:
        st = v["status"]
        print(v["id"], st["privacyStatus"], st.get("publishAt", "-"), "audience=" + str(st.get("selfDeclaredMadeForKids", "UNSET")),
              "altered=" + str(st.get("containsSyntheticMedia", "no(omitted)")),  # API omits it when false
              v["statistics"].get("viewCount", "0"), v["snippet"]["title"][:60].encode("ascii", "replace").decode())
        if st.get("selfDeclaredMadeForKids") is not False or st.get("containsSyntheticMedia"):  # unset -> fix, keeping visibility and schedule
            mode = "schedule" if st.get("publishAt") else st["privacyStatus"]
            yt.videos().update(part="status", body={"id": v["id"], "status": status_body(mode, st.get("publishAt"))}).execute()
            print("  FIX audience/altered-content set to 'no'")
elif cmd == "thumb":
    yt = api()
    r = yt.thumbnails().set(videoId=args[0], media_body=MediaFileUpload(args[1], mimetype="image/jpeg")).execute()
    print("thumbnail set:", r["items"][0]["default"]["url"])
elif cmd == "comments":
    yt = api()
    r = yt.commentThreads().list(part="snippet", videoId=args[0], maxResults=100, order="relevance",
                                 textFormat="plainText").execute()
    print(len(r["items"]), "threads")
    for t in r["items"]:
        s = t["snippet"]["topLevelComment"]["snippet"]
        print(f"[{s['likeCount']} likes, {t['snippet']['totalReplyCount']} replies] {s['textDisplay'][:220]!r}")
else:
    sys.exit(__doc__)
