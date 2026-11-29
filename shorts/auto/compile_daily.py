"""Daily long video (WoW recap, PoE 2 build overview): several 16:9 clips back to back.
Usage: py auto/compile_daily.py <out_folder>     (e.g. daily/2026-11-29)
Reads <out_folder>/plan.json:
  {"clips": [{"id": "<video id>", "url": "...", "creator": "Asmongold", "start": 120, "end": 230,
              "label": "Asmon reacts to the new raid",
              "info": "JUGGERNAUT · STATIC STRIKE\\N8.4M DPS · 5.8K LIFE"}, ...]}   (info optional)
Downloads only those windows (cached in src/), shows creator + label for 6 s at the start of each clip
and "info" (PoE build box, from auto/build_info.py) top right for the whole clip.
Writes video.mp4, chapters.txt and credits.txt (paste both into the description).
"""
import datetime, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from make_short import duration, ts  # noqa: E402
from common import COOKIES, YTDLP, load  # noqa: E402

out = os.path.abspath(sys.argv[1])
clips = load(os.path.join(out, "plan.json"))["clips"]
os.makedirs(os.path.join(out, "src"), exist_ok=True)
W, H = 1920, 1080
args, parts, chapters, notes, off = ["ffmpeg", "-y", "-v", "error"], [], [], [], 0.0
for i, c in enumerate(clips):
    mp4 = os.path.join(out, "src", f"clip_{i:02d}.mp4")
    if not os.path.exists(mp4):
        dl = YTDLP + ["-f", "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080]", "--merge-output-format", "mp4",
                      "--download-sections", f"*{c['start']}-{c['end']}", "--force-keyframes-at-cuts",
                      "-o", mp4, c["url"]]
        if subprocess.run(dl).returncode:
            subprocess.run(dl + COOKIES, check=True)  # age-restricted: Firefox must be closed
    args += ["-i", mp4]
    chapters.append(f"{datetime.timedelta(seconds=int(off))} {c['label']} ({c['creator']})")
    notes.append(f"Dialogue: 0,{ts(off + 0.3)},{ts(off + 6)},Name,,0,0,0,,{c['creator'].upper()}\\N"
                 f"{{\\rLabel}}{c['label']}")
    if c.get("info"):
        notes.append(f"Dialogue: 0,{ts(off)},{ts(off + duration(mp4))},Info,,0,0,0,,{c['info']}")
    off += duration(mp4)
    parts.append(f"[{i}:v]fps=30,scale={W}:{H}:force_original_aspect_ratio=decrease,"
                 f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,setsar=1[v{i}];"
                 f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,loudnorm=I=-16:TP=-1.5[s{i}];")

open(os.path.join(out, "overlay.ass"), "w", encoding="utf-8").write(f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Name,Arial Black,54,&H0000D7FF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,3,14,0,1,60,60,70,1
Style: Info,Arial Black,40,&H00000000,&H00000000,&H0000D7FF,&H00000000,1,0,0,0,100,100,0,0,3,14,0,9,60,60,60,1
Style: Label,Arial,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,3,12,0,1,60,60,70,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" + "\n".join(notes) + "\n")
n = len(clips)
parts.append("".join(f"[v{i}][s{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[cv][a];[cv]ass=overlay.ass[v]")
os.chdir(out)
subprocess.run(args + ["-filter_complex", "".join(parts), "-map", "[v]", "-map", "[a]",
                       "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                       "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "video.mp4"], check=True)
open("chapters.txt", "w", encoding="utf-8").write("\n".join(chapters) + "\n")
open("credits.txt", "w", encoding="utf-8").write(
    "\n".join(dict.fromkeys(f"{c['creator']}: {c['url']}" for c in clips)) + "\n")
print("wrote", os.path.abspath("video.mp4"), f"{off / 60:.1f} min")
