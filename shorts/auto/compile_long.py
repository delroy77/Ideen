"""Long 16:9 video from sections of several YouTube videos (e.g. "best gold farms right now").
Usage: py auto/compile_long.py <folder>      (reads <folder>/long.json, writes <folder>/long.mp4 + chapters.txt)
long.json:
 {"target": 615,                      exact total length in seconds (the outro absorbs the difference)
  "intro": {"text": "TOP GOLD FARMS\\NWOW FOREVER", "dur": 6},
  "outro": {"text": "SUBSCRIBE\\Nfor more WoW Forever"},
  "segments": [{"id": "<yt id>", "start": 120, "end": 185, "farm": "MARAUDON · FERAL DRUID",
                "detail": "50g/h · solo · lvl 48+", "creator": "Lederen"}, ...]}
Every segment gets a lower third (farm, detail, creator credit) for its first 7 s and stays credited
small in the corner. Sections are downloaded with yt-dlp --download-sections into <folder>/src/.
"""
import datetime, json, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from make_short import duration, ts  # noqa: E402
from common import COOKIES, YTDLP, load  # noqa: E402

folder = sys.argv[1]
cfg = load(os.path.join(folder, "long.json"))
src = os.path.join(folder, "src")
os.makedirs(src, exist_ok=True)
W, H, FPS = 1920, 1080, 30
segs = cfg["segments"]

# 1. download + normalise each section
norm = []
for i, s in enumerate(segs):
    raw = os.path.join(src, f"raw_{i:02d}.mp4")
    out = os.path.join(src, f"seg_{i:02d}.mp4")
    if not os.path.exists(raw):
        cmd = YTDLP + ["-f", "bv*[height<=1080]+ba/b[height<=1080]", "--merge-output-format", "mp4",
                       "--download-sections", f"*{s['start']}-{s['end']}", "--force-keyframes-at-cuts",
                       "-o", raw, f"https://www.youtube.com/watch?v={s['id']}"]
        if subprocess.run(cmd).returncode:
            subprocess.run(cmd[:len(YTDLP)] + COOKIES + cmd[len(YTDLP):], check=True)
    if not os.path.exists(out):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-t", str(s["end"] - s["start"]),
                        "-vf", f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,fps={FPS},setsar=1",
                        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000", "-ac", "2",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "160k", out], check=True)
    norm.append(out)

lens = [duration(n) for n in norm]
intro_d = cfg["intro"].get("dur", 6)
outro_d = round(cfg["target"] - intro_d - sum(lens), 3)
if not 4 <= outro_d <= 40:
    sys.exit(f"segments sum to {sum(lens):.1f}s - outro would be {outro_d:.1f}s; adjust segments to hit {cfg['target']}s")

# 2. ASS overlay for the whole timeline
ev, chapters, t = [], ["0:00:00 Intro"], intro_d
ev.append(f"Dialogue: 1,{ts(0)},{ts(intro_d)},Title,,0,0,0,,{{\\fad(300,300)}}{cfg['intro']['text']}")
for s, d in zip(segs, lens):
    name = " ".join(w if len(w) <= 3 else w.capitalize() for w in s["farm"].split())  # keep EPL/WPL upper
    chapters.append(f"{datetime.timedelta(seconds=int(t))} {name} ({s['creator']})")
    ev.append(f"Dialogue: 1,{ts(t + 0.3)},{ts(t + 7)},Farm,,0,0,0,,{{\\fad(250,250)}}{s['farm']}")
    ev.append(f"Dialogue: 1,{ts(t + 0.3)},{ts(t + 7)},Detail,,0,0,0,,{{\\fad(250,250)}}{s.get('detail', '')}  ·  by {s['creator']}")
    ev.append(f"Dialogue: 0,{ts(t + 7)},{ts(t + d)},Credit,,0,0,0,,{s['creator']}")
    t += d
chapters.append(f"{datetime.timedelta(seconds=int(t))} Outro")
ev.append(f"Dialogue: 1,{ts(t)},{ts(t + outro_d)},Title,,0,0,0,,{{\\fad(300,300)}}{cfg['outro']['text']}")
ass = os.path.join(folder, "overlay.ass")
open(ass, "w", encoding="utf-8").write(f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Title,Arial Black,110,&H0000D7FF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,7,3,5,60,60,0,1
Style: Farm,Arial Black,64,&H0000D7FF,&H00FFFFFF,&H00000000,&HB4000000,1,0,0,0,100,100,0,0,3,14,0,1,60,60,170,1
Style: Detail,Arial,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&HB4000000,1,0,0,0,100,100,0,0,3,10,0,1,60,60,90,1
Style: Credit,Arial,30,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,1,0,0,0,100,100,0,0,3,8,0,9,40,40,30,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" + "\n".join(ev) + "\n")

# 3. intro/outro = blurred stills of the first/last segment, then concat everything and burn the overlay
parts = []
for name, n, at, d in (("intro", norm[0], min(5, lens[0] / 2), intro_d), ("outro", norm[-1], max(lens[-1] - 1, 0), outro_d)):
    p = os.path.join(src, f"{name}.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(at), "-i", n, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                    "-filter_complex", f"[0:v]boxblur=25:2,eq=brightness=-0.3,loop=-1:1,fps={FPS},trim=duration={d},setsar=1[v]",
                    "-map", "[v]", "-map", "1:a", "-t", str(d), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                    "-c:a", "aac", "-b:a", "160k", p], check=True)
    parts.append(p)
order = [parts[0]] + norm + [parts[1]]
lst = os.path.join(src, "concat.txt")
open(lst, "w").write("".join(f"file '{os.path.abspath(p)}'\n" for p in order))
out = os.path.join(folder, "long.mp4")
assf = os.path.abspath(ass).replace("\\", "/").replace(":", "\\:")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst,
                "-vf", f"subtitles='{assf}'", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-t", str(cfg["target"]), out], check=True)
open(os.path.join(folder, "chapters.txt"), "w", encoding="utf-8").write("\n".join(chapters) + "\n")
print(f"{out}: {duration(out):.2f}s (target {cfg['target']}s), outro {outro_d:.1f}s")
