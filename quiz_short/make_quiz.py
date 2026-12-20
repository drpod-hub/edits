#!/usr/bin/env python3
"""Render a "Guess the brawler" quiz Short (1080x1920).

Each round cuts the brawler out of its source frame (difference against an
empty background plate from the same video), places it full-screen on that
background, hides it for a 3-2-1 countdown (silhouette, heavy pixels, or an
extreme zoom on a detail) and then reveals it with its name. Text uses
Lilita One, the face Brawl Stars' own UI is drawn in.

Audio is synthesized (ticks, whoosh, hit) so a trending sound can be laid
under it in the Shorts editor.

Usage:  python3 quiz_short/make_quiz.py [quiz.json] [--source path.mp4]
"""
import json
import math
import os
import random
import subprocess
import sys
import tempfile
from io import BytesIO

import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FONT = os.path.join(ROOT, "fonts", "LilitaOne-Regular.ttf")

CHAR_FEET = 1390        # y of the brawler's feet
CHAR_MAX_H, CHAR_MAX_W = 1020, 980
LABEL_Y = 1545          # countdown number, then the name
TITLE_Y, COUNTER_Y = 215, 330

INTRO, GUESS, REVEAL, OUTRO = 1.5, 3.0, 1.5, 2.0

WHITE, BLACK, YELLOW, RED = (255, 255, 255), (0, 0, 0), (255, 214, 0), (255, 64, 64)
SHADOW_COL = (14, 16, 40)


# --------------------------------------------------------------------------
# Text: Brawl Stars style, heavy black outline and a hard drop shadow.
# "*word*" is yellow.
# --------------------------------------------------------------------------
def text(s, size, fill=WHITE, tilt=0.0):
    f = ImageFont.truetype(FONT, size)
    runs = [(part, YELLOW if i % 2 else fill) for i, part in enumerate(s.split("*")) if part]
    stroke = max(3, size // 10)
    drop = max(3, size // 11)
    w = int(sum(f.getlength(t) for t, _ in runs))
    asc, desc = f.getmetrics()
    pad = stroke + drop + 6
    img = Image.new("RGBA", (w + pad * 2, asc + desc + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for dy, solid in ((drop, True), (0, False)):
        x = pad
        for t, col in runs:
            d.text((x, pad + dy), t, font=f, fill=BLACK if solid else col,
                   stroke_width=stroke, stroke_fill=BLACK)
            x += f.getlength(t)
    if tilt:
        img = img.rotate(tilt, resample=Image.BICUBIC, expand=True)
    return img


def ease_out_back(p):
    return 1 + 2.70158 * (p - 1) ** 3 + 1.70158 * (p - 1) ** 2


def pop(img, t, dur=0.2, start=1.6):
    if t <= 0:
        return None
    if t >= dur:
        return img
    p = t / dur
    s = start - (start - 1) * ease_out_back(p)
    im = img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))), Image.BICUBIC)
    if p < 0.4:
        im.putalpha(im.getchannel("A").point(lambda v: int(v * p / 0.4)))
    return im


def comp(canvas, img, x, y):
    """alpha_composite that tolerates images hanging off the canvas edge."""
    l, t = max(0, -x), max(0, -y)
    r, b = min(img.width, canvas.width - x), min(img.height, canvas.height - y)
    if r > l and b > t:
        canvas.alpha_composite(img.crop((l, t, r, b)), (x + l, y + t))


def put(canvas, img, cx, cy):
    if img is not None:
        comp(canvas, img, int(cx - img.width / 2), int(cy - img.height / 2))


# --------------------------------------------------------------------------
# Source frames and cut-outs
# --------------------------------------------------------------------------
def grab(src, t):
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", src, "-frames:v", "1",
                        "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, check=True)
    return Image.open(BytesIO(r.stdout)).convert("RGB")


def clean_plate(src, t, others):
    """Empty background frame with the top-centre logo replaced by the per-pixel median of
    other frames there (their brawlers stand in different spots, so the median is background)."""
    plate = np.asarray(grab(src, t)).copy()
    sh, sw = plate.shape[:2]
    y1, x0, x1 = int(sh * 0.2), int(sw * 0.36), int(sw * 0.64)
    stack = np.stack([np.asarray(grab(src, o))[:y1, x0:x1] for o in others])
    plate[:y1, x0:x1] = np.median(stack, axis=0).astype(np.uint8)
    return Image.fromarray(plate)


def cutout(frame, plate, rnd):
    """RGBA brawler at final on-screen size, cut out by difference with the plate."""
    sw, sh = frame.size
    diff = np.abs(np.asarray(frame, int) - np.asarray(plate, int)).sum(2)
    f = np.asarray(frame, int)
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    bg_blue = (b > r + 70) & (b > g + 15) & (r < 110)  # the backdrop's own blues...
    bg_blue[int(sh * 0.22):, :] = False                 # ...only where the patched logo was
    m = ((diff > 60) & ~bg_blue).astype(np.uint8) * 255
    # drop the on-frame name label and the channel's round badge
    m[int(sh * rnd.get("cut_below", 0.78)):, :] = 0
    m[: int(sh * 0.17), : int(sw * 0.13)] = 0
    mask = (Image.fromarray(m).filter(ImageFilter.MedianFilter(5))
            .filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3)))
    # keep only sizeable pieces: drops compression specks, keeps props like Melodie's notes
    # brawlers have closed dark outlines, so blue parts inside them come back here
    filled = ndimage.binary_fill_holes(np.asarray(mask) > 0)
    lab, n = ndimage.label(filled)
    if n > 1:
        sizes = ndimage.sum(np.ones_like(lab), lab, range(1, n + 1))
        keep = np.isin(lab, 1 + np.flatnonzero(sizes >= sizes.max() * 0.03))
    else:
        keep = filled
    mask = Image.fromarray((keep * 255).astype(np.uint8))
    box = mask.getbbox()
    rgb, mask = frame.crop(box), mask.crop(box)
    k = min(CHAR_MAX_H / rgb.height, CHAR_MAX_W / rgb.width)
    size = (int(rgb.width * k), int(rgb.height * k))
    rgb = rgb.resize(size, Image.LANCZOS).filter(ImageFilter.UnsharpMask(2, 60, 2))
    mask = mask.resize(size, Image.BICUBIC).filter(ImageFilter.GaussianBlur(2.2))
    mask = mask.point(lambda v: 0 if v < 70 else 255 if v > 185 else int((v - 70) * 255 / 115))
    out = rgb.convert("RGBA")
    out.putalpha(mask)
    return out


def char_pos(ch, scale=1.0):
    w, h = int(ch.width * scale), int(ch.height * scale)
    return w, h, int(W / 2 - w / 2), int(CHAR_FEET - h + (1 - scale) * ch.height / 2)


def hidden(ch, rnd, p):
    """(image, x, y) of the brawler hidden for countdown progress p in [0, 1]."""
    hint = rnd.get("hint", "silhouette")
    if hint == "silhouette":
        s = Image.new("RGBA", ch.size, SHADOW_COL + (255,))
        s.putalpha(ch.getchannel("A"))
        _, _, x, y = char_pos(ch)
        return s, x, y
    if hint in ("pixel", "pixel_silhouette"):
        rows = int(rnd.get("blocks", 9) + rnd.get("blocks_gain", 4) * p)  # stays coarse throughout
        src = ch
        if hint == "pixel_silhouette":
            src = Image.new("RGBA", ch.size, SHADOW_COL + (255,))
            src.putalpha(ch.getchannel("A"))
        k = rows / ch.height
        small = src.resize((max(1, int(ch.width * k)), rows), Image.BOX)
        small.putalpha(small.getchannel("A").point(lambda v: 255 if v > 110 else 0))
        _, _, x, y = char_pos(ch)
        return small.resize(ch.size, Image.NEAREST), x, y
    if hint == "spotlight":
        # dark screen; a small circle of light wanders over the brawler
        w, h, x, y = char_pos(ch)
        t = p * GUESS
        cx = x + w * rnd.get("sx", 0.5) + rnd.get("ax", 0.3) * w * math.sin(2 * math.pi * 0.42 * t + rnd.get("phase", 0.6))
        cy = y + h * 0.45 + rnd.get("ay", 0.33) * h * math.sin(2 * math.pi * 0.67 * t + 1.9)
        r = rnd.get("radius", 150)
        hole = Image.new("L", (W, H), 0)
        ImageDraw.Draw(hole).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
        hole = hole.filter(ImageFilter.GaussianBlur(r * 0.18))
        dark = Image.new("RGBA", (W, H), (4, 5, 16, 0))
        dark.putalpha(hole.point(lambda v: int((255 - v) * 0.94)))
        lit = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        lit.alpha_composite(ch, (x, y))
        a = np.asarray(lit.getchannel("A"), np.float32) * np.asarray(hole, np.float32) / 255
        lit.putalpha(Image.fromarray(a.astype(np.uint8)))
        dark.alpha_composite(lit)
        return dark, 0, 0
    # zoom: the whole screen is a close-up around a detail, pulling out only partway
    z0, z1 = rnd.get("zoom_from", 6.0), rnd.get("zoom_to", 3.4)
    z = z0 + (z1 - z0) * (1 - (1 - p) ** 3)
    vw, vh = W / z, H / z
    fx, fy = rnd.get("zx", 0.5) * ch.width, rnd.get("zy", 0.5) * ch.height
    x0, y0 = fx - vw / 2, fy - vh / 2
    win = Image.new("RGBA", (int(vw), int(vh)), (0, 0, 0, 0))
    win.alpha_composite(ch.crop((int(max(x0, 0)), int(max(y0, 0)),
                                 int(min(x0 + vw, ch.width)), int(min(y0 + vh, ch.height)))),
                        (int(max(-x0, 0)), int(max(-y0, 0))))
    return win.resize((W, H), Image.BICUBIC), 0, 0




# --------------------------------------------------------------------------
# Look: game-menu backdrop, pills, stickers, timer bar
# --------------------------------------------------------------------------
STRIPE = 150          # diagonal stripe period (px)
EMOJI = os.path.join(HERE, "emoji")


class Backdrop:
    """Blue game-menu backdrop: gradient, sliding diagonal stripes, vignette, light grain."""

    def __init__(self):
        yy = np.linspace(0, 1, H + STRIPE)[:, None]
        xx = np.arange(W + STRIPE)[None, :]
        top, bot = np.array([18, 92, 214]), np.array([8, 34, 118])
        base = top * (1 - yy[..., None]) + bot * yy[..., None]
        band = ((xx + np.arange(H + STRIPE)[:, None]) % STRIPE) < STRIPE // 2
        base = base + band[..., None] * np.array([10, 18, 30])
        self.tex = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).convert("RGBA")
        v = np.hypot((np.arange(W) - W / 2) / (W * 0.62), (np.arange(H)[:, None] - H * 0.46) / (H * 0.55))
        self.vig = Image.fromarray(np.dstack([np.zeros((H, W, 3), np.uint8),
                                              (np.clip(v - 0.55, 0, 1) * 330).clip(0, 200).astype(np.uint8)]))
        g = np.random.default_rng(7)
        self.grain = []
        for _ in range(5):
            n = g.integers(0, 255, (H // 2, W // 2), dtype=np.uint8)
            im = Image.fromarray(np.dstack([n, n, n, np.full_like(n, 9)])).resize((W, H), Image.NEAREST)
            self.grain.append(im)
        rays = Image.new("L", (1500, 1500), 0)
        d = ImageDraw.Draw(rays)
        for k in range(14):
            a0 = k * 360 / 14
            d.pieslice([0, 0, 1500, 1500], a0, a0 + 11, fill=255)
        m = Image.new("L", (1500, 1500), 0)
        ImageDraw.Draw(m).ellipse([60, 60, 1440, 1440], fill=255)
        m = m.filter(ImageFilter.GaussianBlur(160))
        rays = Image.fromarray((np.asarray(rays, np.float32) * np.asarray(m, np.float32) / 255 * 0.32)
                               .astype(np.uint8))
        self.rays = Image.new("RGBA", rays.size, (255, 236, 150, 0))
        self.rays.putalpha(rays)

    def frame(self, t, n):
        o = int(t * 38) % STRIPE
        c = self.tex.crop((o, o, o + W, o + H))
        c.alpha_composite(self.vig)
        return c

    def finish(self, c, n):
        c.alpha_composite(self.grain[(n // 3) % len(self.grain)])

    def burst(self, c, t, cx, cy, alpha=1.0):
        r = self.rays.rotate(t * 14, resample=Image.BILINEAR)
        if alpha < 1:
            r.putalpha(r.getchannel("A").point(lambda v: int(v * alpha)))
        put(c, r, cx, cy)


def emoji(code, size, tilt=0):
    im = Image.open(os.path.join(EMOJI, code + ".png")).convert("RGBA").resize((size, size), Image.LANCZOS)
    # sticker look: white border and a hard shadow, like a CapCut sticker
    a = im.getchannel("A")
    border = a.filter(ImageFilter.MaxFilter(max(3, size // 18) | 1))
    out = Image.new("RGBA", (size + 30, size + 30), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 120)); sh.putalpha(border.point(lambda v: v * 120 // 255))
    wb = Image.new("RGBA", im.size, (255, 255, 255, 255)); wb.putalpha(border)
    out.alpha_composite(sh, (15, 23)); out.alpha_composite(wb, (15, 15)); out.alpha_composite(im, (15, 15))
    return out.rotate(tilt, resample=Image.BICUBIC, expand=True) if tilt else out


def pill(label, size, fill, fg=WHITE, tilt=0.0, pad=(34, 12)):
    """Game-UI badge: rounded box, thick black outline, hard bottom shadow, outlined text."""
    t = text(label, size, fg)
    w, h = t.width + pad[0] * 2 - 20, int(size * 1.25) + pad[1] * 2
    ow, sh = max(5, size // 10), max(6, size // 8)
    img = Image.new("RGBA", (w + ow * 2, h + ow * 2 + sh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rad = h // 2
    d.rounded_rectangle([0, sh, w + ow * 2 - 1, h + ow * 2 + sh - 1], rad, fill=BLACK)
    d.rounded_rectangle([0, 0, w + ow * 2 - 1, h + ow * 2 - 1], rad, fill=BLACK)
    d.rounded_rectangle([ow, ow, w + ow - 1, h + ow - 1], rad - ow, fill=fill)
    hl = tuple(min(255, c + 45) for c in fill)  # glossy top half, like the game's buttons
    d.rounded_rectangle([ow + 6, ow + 4, w + ow - 7, ow + h // 2], (h // 2 - 4) // 2, fill=hl)
    img.alpha_composite(t, ((img.width - t.width) // 2, (h + ow * 2 - t.height) // 2 + 2))
    return img.rotate(tilt, resample=Image.BICUBIC, expand=True) if tilt else img


def timer_bar(p, sec_left, wbar=640, hbar=58):
    """Draining bar with a round number badge on its left."""
    ow = 7
    img = Image.new("RGBA", (wbar + 200, 170), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x0, y0 = 120, 55
    d.rounded_rectangle([x0, y0 + 8, x0 + wbar, y0 + hbar + 8], hbar // 2, fill=BLACK)
    d.rounded_rectangle([x0, y0, x0 + wbar, y0 + hbar], hbar // 2, fill=BLACK)
    d.rounded_rectangle([x0 + ow, y0 + ow, x0 + wbar - ow, y0 + hbar - ow], hbar // 2 - ow, fill=(20, 30, 70))
    fw = int((wbar - 2 * ow) * (1 - p))
    col = (255, 70, 60) if sec_left <= 1 else YELLOW
    if fw > hbar - 2 * ow:
        d.rounded_rectangle([x0 + ow, y0 + ow, x0 + ow + fw, y0 + hbar - ow], hbar // 2 - ow, fill=col)
        d.rounded_rectangle([x0 + ow + 8, y0 + ow + 5, x0 + ow + fw - 8, y0 + ow + 15], 5,
                            fill=tuple(min(255, c + 60) for c in col))
    cx, cy, r = 85, y0 + hbar // 2, 78
    d.ellipse([cx - r, cy - r + 8, cx + r, cy + r + 8], fill=BLACK)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=BLACK)
    d.ellipse([cx - r + 9, cy - r + 9, cx + r - 9, cy + r - 9], fill=col)
    n = text(str(sec_left), 104)
    img.alpha_composite(n, (cx - n.width // 2, cy - n.height // 2 + 4))
    return img


def wobble(img, t, amp=7, speed=1.6, phase=0.0):
    a = amp * math.sin(2 * math.pi * speed * t + phase)
    return img.rotate(a, resample=Image.BICUBIC, expand=True)


# --------------------------------------------------------------------------
# Audio: real CC0 one-shots from freesound.org (see sfx/CREDITS.txt)
# --------------------------------------------------------------------------
SFX = os.path.join(HERE, "sfx")


def build_audio(starts, total, tmp):
    inputs, parts, k = [], [], 0

    def at(sec, name, vol=1.0, trim=None):
        nonlocal k
        inputs.extend(["-i", os.path.join(SFX, name + ".mp3")])
        ms = int(sec * 1000)
        tr = f"atrim={trim[0]}:{trim[1]},asetpts=PTS-STARTPTS," if trim else ""
        parts.append(f"[{k}:a]{tr}aformat=sample_rates=48000:channel_layouts=stereo,"
                     f"volume={vol},adelay={ms}|{ms}[s{k}]")
        k += 1

    at(0.0, "punch", 1.0)
    at(0.35, "whoosh", 0.7)
    for i, t0 in enumerate(starts):
        for s in range(3):
            at(t0 + s, "tick", 1.6 if s < 2 else 2.0, (0.10, 0.75))
        at(t0 + GUESS - 0.3, "whoosh", 0.9)
        at(t0 + GUESS, "punch", 0.9)
        at(t0 + GUESS + 0.04, "correct" if i % 2 == 0 else "correct2", 1.3)
    graph = (f"aevalsrc=0:s=48000:c=stereo:d={total:.3f}[base];" + ";".join(parts) +
             f";[base]{''.join(f'[s{j}]' for j in range(k))}amix=inputs={k + 1}:normalize=0:duration=first,"
             "loudnorm=I=-15:TP=-1.0:LRA=11,aresample=48000,"
             "alimiter=limit=0.84:attack=0.5:release=40:level=false[out]")
    out = os.path.join(tmp, "audio.m4a")
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", graph, "-map", "[out]", "-t", f"{total:.3f}", "-c:a", "aac", "-b:a", "192k", out],
                       capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr[-2000:])
    return out


# --------------------------------------------------------------------------
GUESS_STICKERS = ["2753", "1f914", "1f440"]
REACT_STICKERS = ["1f633", "1f525", "1f92f", "1f62d", "1f480"]


def main():
    args = sys.argv[1:]
    src_override = None
    if "--source" in args:
        i = args.index("--source")
        src_override = args[i + 1]
        del args[i:i + 2]
    cfg_path = args[0] if args else os.path.join(HERE, "quiz.json")
    with open(cfg_path) as f:
        cfg = json.load(f)
    fps = cfg.get("fps", 30)
    src = src_override or os.path.join(ROOT, cfg["source"])
    if not os.path.exists(src):
        sys.exit(f"source video not found: {src}  (pass --source path.mp4)")
    out = os.path.join(ROOT, cfg["output"])
    os.makedirs(os.path.dirname(out), exist_ok=True)

    rounds = cfg["rounds"]
    nr = len(rounds)
    plate = clean_plate(src, cfg["plate"], [r["src"] for r in rounds] + cfg.get("plate_extra", []))
    chars = [cutout(grab(src, r["src"]), plate, r) for r in rounds]
    bd = Backdrop()

    starts = [INTRO + i * (GUESS + REVEAL) for i in range(nr)]
    total = INTRO + nr * (GUESS + REVEAL) + OUTRO
    print(f"{nr} rounds, {total:.1f}s")

    rng = random.Random(cfg.get("seed", 5))
    ttl = cfg.get("title", "GUESS THE BRAWLER")
    if "*" not in ttl:  # last word in yellow
        head, _, last = ttl.rpartition(" ")
        ttl = f"{head} *{last}*"
    title = text(ttl, 96, tilt=-2)
    stamp = pill(cfg.get("stamp", "HARD MODE"), 48, (226, 44, 52), tilt=4)
    skull = emoji("1f480", 120, tilt=-14)
    rounds_p = [pill(f"ROUND {i + 1}/{nr}", 54, (246, 176, 0), tilt=-3) for i in range(nr)]
    hook = [text(line, 150, tilt=-3) for line in cfg.get("hook", ["ONLY 1% GET", "*7/7*"])]
    names = [text(r["answer"], 140, YELLOW, tilt=rng.choice((-4, -3, 3, 4))) for r in rounds]
    check = emoji("2705", 120, tilt=8)
    guess_st = [emoji(r.get("sticker", GUESS_STICKERS[i % 3]), 190, tilt=rng.choice((-12, 10)))
                for i, r in enumerate(rounds)]
    react_st = [emoji(r.get("react", REACT_STICKERS[i % len(REACT_STICKERS)]), 200, tilt=rng.choice((-10, 12)))
                for i, r in enumerate(rounds)]
    side = [rng.choice((-1, 1)) for _ in rounds]
    outro1 = text(cfg.get("outro", "HOW MANY DID *YOU* GET?"), 88, tilt=-2)
    outro2 = pill(cfg.get("outro2", "COMMENT YOUR SCORE"), 56, (246, 176, 0), tilt=2)
    down = emoji("1f447", 150)
    flash = Image.new("RGBA", (W, H), (255, 255, 255, 0))

    def header(c, ri, tr):
        put(c, title, W / 2, 175)
        put(c, pop(rounds_p[ri], tr, 0.16, 1.4), 250, 318)
        put(c, stamp, 680, 318)
        put(c, skull, 950, 312)

    stills = os.environ.get("QUIZ_STILLS")  # e.g. "0.5,3.2" -> PNGs only, for quick checks
    if stills:
        want = {int(round(float(v) * fps)) for v in stills.split(",")}
    with tempfile.TemporaryDirectory(prefix="quiz_") as tmp:
        audio = None if stills else build_audio(starts, total, tmp)
        enc = None if stills else subprocess.Popen(
            ["ffmpeg", "-y", "-v", "error",
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
             "-i", audio, "-map", "0:v", "-map", "1:a",
             "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-pix_fmt", "yuv420p",
             "-c:a", "copy", "-movflags", "+faststart", "-shortest", out],
            stdin=subprocess.PIPE)
        shake = random.Random(3)
        for n in range(int(round(total * fps))):
            if stills and n not in want:
                continue
            t = n / fps
            c = bd.frame(t, n)
            punch = 0.0
            if t < INTRO:
                img, x, y = hidden(chars[0], rounds[0], 0)
                comp(c, img, x, y)
                header(c, 0, t)
                for li, h in enumerate(hook):
                    put(c, pop(h, t - 0.12 - li * 0.18, 0.2, 1.8), W / 2 + (li * 30 - 15), 820 + li * 165)
                put(c, pop(emoji("1f480", 170, tilt=int(12 * math.sin(t * 9))), t - 0.6, 0.15, 1.8),
                    W / 2 + 330, 1000)
            else:
                ri = min(int((t - INTRO) // (GUESS + REVEAL)), nr - 1)
                tr = t - starts[ri]
                ch, rnd = chars[ri], rounds[ri]
                last_out = ri == nr - 1 and tr > GUESS + REVEAL - 0.2
                if tr < GUESS:
                    img, x, y = hidden(ch, rnd, tr / GUESS)
                    comp(c, img, x, y)
                    put(c, wobble(guess_st[ri], t, 8, 1.3, ri), W / 2 + side[ri] * 345, 640)
                    sec = 3 - int(tr)
                    bar = timer_bar(tr / GUESS, sec)
                    s = 1 + 0.12 * max(0, 1 - (tr - int(tr)) / 0.12)  # bump on each tick
                    if s > 1:
                        bar = bar.resize((int(bar.width * s), int(bar.height * s)), Image.BICUBIC)
                    put(c, bar, W / 2, 1570)
                    header(c, ri, tr)
                else:
                    rt = tr - GUESS
                    bd.burst(c, t, W / 2, CHAR_FEET - ch.height * 0.5, min(1, rt / 0.15))
                    s = 1.18 - 0.18 * ease_out_back(min(rt / 0.22, 1))
                    w, h, x, y = char_pos(ch, s)
                    if rt < 0.18:
                        a = 18 * (1 - rt / 0.18)
                        x, y = x + int(shake.uniform(-a, a)), y + int(shake.uniform(-a, a))
                    comp(c, ch.resize((w, h), Image.BICUBIC) if s != 1 else ch, x, y)
                    nm = pop(names[ri], rt - 0.04, 0.2, 1.8)
                    put(c, nm, W / 2, 1570)
                    if nm is not None:
                        put(c, pop(check, rt - 0.22, 0.14, 2.0), W / 2 + names[ri].width / 2 + 40, 1510)
                    put(c, pop(react_st[ri], rt - 0.3, 0.16, 2.0), W / 2 - side[ri] * 340, 600)
                    punch = max(0.0, 1 - rt / 0.2)
                    if last_out:
                        ot = tr - GUESS - REVEAL + 0.2
                        put(c, pop(outro1, ot, 0.2), W / 2, 175)
                        put(c, pop(outro2, ot - 0.25, 0.2), W / 2 - 50, 318)
                        put(c, pop(down, ot - 0.45, 0.15, 2), W / 2 + 390,
                            318 + 14 * math.sin(2 * math.pi * 2 * ot))
                    else:
                        header(c, ri, tr)
            if punch > 0:  # whole-frame zoom punch and a quick flash on the reveal
                z = 1 + 0.06 * punch
                big = c.resize((int(W * z), int(H * z)), Image.BILINEAR)
                ox, oy = (big.width - W) // 2, (big.height - H) // 2
                c = big.crop((ox, oy, ox + W, oy + H))
                if punch > 0.5:
                    flash.putalpha(int(170 * (punch - 0.5) * 2))
                    c.alpha_composite(flash)
            bd.finish(c, n)
            if stills:
                c.convert("RGB").save(os.path.join(os.environ.get("QUIZ_STILLS_DIR", "."), f"still_{n:04d}.png"))
                continue
            enc.stdin.write(c.convert("RGB").tobytes())
        if stills:
            return
        enc.stdin.close()
        if enc.wait():
            sys.exit("encode failed")
    print("Done ->", out)


if __name__ == "__main__":
    main()
