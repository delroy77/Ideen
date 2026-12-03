"""Thumbnail (1280x720 JPEG) for long videos: blurred, darkened game frame + a big badge + 2-3 bold words.
Usage: py auto/thumbnail.py <folder> [thumb.json]   reads <folder>/thumb.json, writes <folder>/thumbnail.jpg
thumb.json:
 {"bg": "long.mp4@600" | "some.jpg",   frame of a video (seconds after @) or an image, relative to <folder>
  "zoom": 1.35, "focus": [0.5, 0.5],   crops around focus (fractions of the frame) (hides game UI at the edges); "blur": 5; "dark": 0.55
  "badge": "60",                        big golden circle on the left (a number: level, gold, rank...); "" = none
  "lines": ["NOW", "WHAT?"],            the words, max ~3 short lines; a line starting with "*" is gold
  "tag": "WOW FOREVER"}                 small yellow label top left
Rules: at most ~4 words, readable on a phone (the thumbnail is shown ~160 px wide), no faces of other creators.
Upload: py auto/yt.py thumb <video_id> <folder>/thumbnail.jpg
"""
import json, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance

W, H = 1280, 720
FONT = r"C:\Windows\Fonts\impact.ttf"
TAGFONT = r"C:\Windows\Fonts\arialbd.ttf"
GOLD, GOLD2, WHITE = (255, 210, 60), (255, 150, 20), (255, 255, 255)

folder = sys.argv[1]
cfg = json.load(open(sys.argv[2] if len(sys.argv) > 2 else os.path.join(folder, "thumb.json"), encoding="utf-8"))

# 1. background
src = cfg["bg"]
if "@" in src:
    video, t = src.rsplit("@", 1)
    tmp = os.path.join(tempfile.gettempdir(), "thumb_bg.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", t, "-i", os.path.join(folder, video), "-frames:v", "1", tmp], check=True)
    src = tmp
else:
    src = os.path.join(folder, src)
bg = Image.open(src).convert("RGB")
z = cfg.get("zoom", 1.35)
bw, bh = bg.size
cw, ch = bw / z, bh / z
fx, fy = cfg.get("focus", [0.5, 0.5])  # centre of the crop as a fraction of the frame (move away from UI)
x0 = min(max(fx * bw - cw / 2, 0), bw - cw)
y0 = min(max(fy * bh - ch / 2, 0), bh - ch)
bg = bg.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.LANCZOS)
bg = bg.filter(ImageFilter.GaussianBlur(cfg.get("blur", 5)))
bg = ImageEnhance.Color(bg).enhance(1.35)
bg = ImageEnhance.Brightness(bg).enhance(1 - cfg.get("dark", 0.55))
# vignette: darker at the edges, so the text pops
vig = Image.new("L", (W, H), 0)
ImageDraw.Draw(vig).ellipse((-W * 0.25, -H * 0.35, W * 1.25, H * 1.35), fill=255)
vig = vig.filter(ImageFilter.GaussianBlur(140))
img = Image.composite(bg, Image.new("RGB", (W, H), (5, 5, 10)), vig)
d = ImageDraw.Draw(img)


def text(xy, s, size, fill, anchor="la", stroke=None):
    f = ImageFont.truetype(FONT, size)
    sw = stroke if stroke is not None else max(6, size // 14)
    # soft drop shadow
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((xy[0] + 8, xy[1] + 10), s, font=f, fill=(0, 0, 0, 200), anchor=anchor, stroke_width=sw, stroke_fill=(0, 0, 0, 200))
    img.paste(sh.filter(ImageFilter.GaussianBlur(8)), (0, 0), sh.filter(ImageFilter.GaussianBlur(8)))
    if isinstance(fill, tuple) and fill == GOLD:  # vertical gold gradient
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).text(xy, s, font=f, fill=255, anchor=anchor)
        grad = Image.new("RGB", (W, H))
        box = ImageDraw.Draw(mask).textbbox(xy, s, font=f, anchor=anchor)
        for y in range(H):
            k = min(max((y - box[1]) / max(box[3] - box[1], 1), 0), 1)
            grad.paste(tuple(int(GOLD[i] * (1 - k) + GOLD2[i] * k) for i in range(3)), (0, y, W, y + 1))
        ImageDraw.Draw(img).text(xy, s, font=f, fill=(0, 0, 0), anchor=anchor, stroke_width=sw, stroke_fill=(0, 0, 0))
        img.paste(grad, (0, 0), mask)
    else:
        ImageDraw.Draw(img).text(xy, s, font=f, fill=fill, anchor=anchor, stroke_width=sw, stroke_fill=(0, 0, 0))
    return ImageDraw.Draw(img).textbbox(xy, s, font=f, anchor=anchor, stroke_width=sw)


# 2. badge (golden ring with a number, like the level ring of a WoW portrait)
x_text = 70
if cfg.get("badge"):
    cx, cy, r = 330, 380, 245
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((cx - r - 40, cy - r - 40, cx + r + 40, cy + r + 40), fill=(255, 180, 40, 150))
    img.paste(glow.filter(ImageFilter.GaussianBlur(45)), (0, 0), glow.filter(ImageFilter.GaussianBlur(45)))
    d = ImageDraw.Draw(img)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(15, 10, 5), outline=(0, 0, 0), width=14)
    d.ellipse((cx - r + 12, cy - r + 12, cx + r - 12, cy + r - 12), outline=GOLD, width=22)
    d.ellipse((cx - r + 34, cy - r + 34, cx + r - 34, cy + r - 34), outline=GOLD2, width=5)
    text((cx, cy + 8), cfg["badge"], 300 if len(cfg["badge"]) <= 2 else 210, GOLD, anchor="mm")
    x_text = cx + r + 45

# 3. words, as large as they fit right of the badge
lines = cfg["lines"]
avail_w, avail_h = W - x_text - 45, H - 170
size = 260
while size > 60:
    f = ImageFont.truetype(FONT, size)
    widths = [ImageDraw.Draw(img).textbbox((0, 0), l.lstrip("*"), font=f)[2] for l in lines]
    if max(widths) <= avail_w and size * 1.02 * len(lines) <= avail_h:
        break
    size -= 6
y = (H + 60 - size * 1.02 * len(lines)) / 2
for l in lines:
    text((x_text, y), l.lstrip("*"), size, GOLD if l.startswith("*") else WHITE)
    y += size * 1.02

# 4. tag label top left
if cfg.get("tag"):
    f = ImageFont.truetype(TAGFONT, 40)
    d = ImageDraw.Draw(img)
    b = d.textbbox((0, 0), cfg["tag"], font=f)
    d.rectangle((40, 36, 40 + b[2] + 36, 36 + b[3] + 24), fill=GOLD)
    d.text((58, 46), cfg["tag"], font=f, fill=(10, 10, 10))

out = os.path.join(folder, "thumbnail.jpg")
img.save(out, quality=92)
img.resize((320, 180), Image.LANCZOS).save(os.path.join(folder, "thumbnail_small.jpg"), quality=90)  # phone-size check
print(out, round(os.path.getsize(out) / 1024), "KB")
