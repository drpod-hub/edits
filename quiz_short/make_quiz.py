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
# Look: kept plain on purpose, like a creator typing captions in the app.
# Brawl font for the title and names, the app's own caption box for the chat.
# --------------------------------------------------------------------------
CAPTION_FONT = os.path.join(ROOT, "fonts", "TikTokSans.ttf")
EMOJI = os.path.join(HERE, "emoji")
EMOJI_CODES = {"💀": "1f480", "👇": "1f447", "👀": "1f440", "🤔": "1f914", "😭": "1f62d",
               "🔥": "1f525", "😳": "1f633", "🤯": "1f92f", "🔍": "1f50d", "🦋": "1f98b"}


def background(plate):
    """9:16 fill from the plate, skipping its top fifth (the source channel's logo lives there)."""
    sw, sh = plate.size
    top = int(sh * 0.2)
    cw = (sh - top) * W // H
    bg = plate.crop(((sw - cw) // 2, top, (sw - cw) // 2 + cw, sh)).resize((W, H), Image.BICUBIC)
    bg = bg.filter(ImageFilter.GaussianBlur(4))
    return Image.blend(bg, Image.new("RGB", bg.size, (0, 0, 0)), 0.12).convert("RGBA")


def caption(s, size=54):
    """Black text on a white rounded box: the native 'text with background' caption.
    Emoji in the string are drawn inline from the Twemoji PNGs."""
    f = ImageFont.truetype(CAPTION_FONT, size)
    f.set_variation_by_axes([36, 100, 760, 0])
    runs, buf = [], ""
    for ch in s:
        if ch in EMOJI_CODES:
            if buf:
                runs.append(("t", buf)); buf = ""
            runs.append(("e", EMOJI_CODES[ch]))
        elif ch != "\ufe0f":
            buf += ch
    if buf:
        runs.append(("t", buf))
    es = int(size * 1.05)
    w = int(sum(f.getlength(v) if k == "t" else es + 6 for k, v in runs))
    asc, desc = f.getmetrics()
    px, py = int(size * 0.42), int(size * 0.26)
    bh = asc + desc + py * 2
    img = Image.new("RGBA", (w + px * 2, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, img.width - 1, bh - 1], int(size * 0.32), fill=WHITE)
    x = px
    for k, v in runs:
        if k == "t":
            d.text((x, py), v, font=f, fill=(22, 22, 22))
            x += f.getlength(v)
        else:
            e = Image.open(os.path.join(EMOJI, v + ".png")).convert("RGBA").resize((es, es), Image.LANCZOS)
            img.alpha_composite(e, (int(x) + 3, (bh - es) // 2))
            x += es + 6
    return img


def appear(img, t, dur=0.08):
    """Quick fade-in, the only text animation (no bouncy pops)."""
    if img is None or t <= 0:
        return None
    if t >= dur:
        return img
    im = img.copy()
    im.putalpha(im.getchannel("A").point(lambda v: int(v * t / dur)))
    return im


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

    for i, t0 in enumerate(starts):
        for s in range(3):
            at(t0 + s, "tick", 1.6, (0.10, 0.75))
        at(t0 + GUESS, "correct" if i % 2 == 0 else "correct2", 1.2)
    graph = (f"aevalsrc=0:s=48000:c=stereo:d={total:.3f}[base];" + ";".join(parts) +
             f";[base]{''.join(f'[s{j}]' for j in range(k))}amix=inputs={k + 1}:normalize=0:duration=first,"
             "loudnorm=I=-15:TP=-1.0:LRA=11,aresample=48000,"
             "alimiter=limit=0.84:attack=0.5:release=40:level=false[out]")
    out = os.path.join(tmp, "audio.m4a")
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", graph, "-map", "[out]",
                        "-t", f"{total:.3f}", "-c:a", "aac", "-b:a", "192k", out],
                       capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr[-2000:])
    return out


# --------------------------------------------------------------------------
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
    bg = background(plate)
    chars = [cutout(grab(src, r["src"]), plate, r) for r in rounds]

    # reveals are not all the same length, like a hand cut
    rng = random.Random(cfg.get("seed", 5))
    reveal = [r.get("reveal", round(rng.uniform(1.2, 1.8), 2)) for r in rounds]
    starts, t0 = [], INTRO
    for rv in reveal:
        starts.append(t0)
        t0 += GUESS + rv
    total = t0 + OUTRO
    print(f"{nr} rounds, {total:.1f}s")

    title = text(cfg.get("title", "GUESS THE BRAWLER"), 92)
    sub = caption(cfg.get("subtitle", "hard mode 💀"), 50)
    hook = caption(cfg.get("hook", "bet you can't get all 7"), 62)
    says = [caption(f"#{i + 1}  " + r["say"], 60) if r.get("say") else None for i, r in enumerate(rounds)]
    numbers = [text(str(n), 150) for n in (3, 2, 1)]
    names = [text(r["answer"], 128, YELLOW) for r in rounds]
    outro = caption(cfg.get("outro", "how many did you get? 👇"), 62)

    stills = os.environ.get("QUIZ_STILLS")  # e.g. "0.5,3.2" -> PNGs only, for quick checks
    if stills:
        want = {int(round(float(v) * fps)) for v in stills.split(",")}
    with tempfile.TemporaryDirectory(prefix="quiz_") as tmp:
        audio = None if stills else build_audio(starts, total, tmp)
        enc = None if stills else subprocess.Popen(
            ["ffmpeg", "-y", "-v", "error",
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
             "-i", audio, "-map", "0:v", "-map", "1:a",
             "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
             "-c:a", "copy", "-movflags", "+faststart", "-shortest", out],
            stdin=subprocess.PIPE)
        for n in range(int(round(total * fps))):
            if stills and n not in want:
                continue
            t = n / fps
            c = bg.copy()
            put(c, title, W / 2, 190)
            if t < INTRO:
                img, x, y = hidden(chars[0], rounds[0], 0)
                comp(c, img, x, y)
                put(c, sub, W / 2, 300)
                put(c, appear(hook, t - 0.15), W / 2, 1560)
            else:
                ri = max(i for i in range(nr) if starts[i] <= t)
                tr = t - starts[ri]
                ch, rnd = chars[ri], rounds[ri]
                if tr < GUESS:
                    img, x, y = hidden(ch, rnd, tr / GUESS)
                    comp(c, img, x, y)
                    put(c, title, W / 2, 190)  # stays readable over a full-screen zoom
                    put(c, numbers[int(tr)], W / 2, 1530)
                    put(c, says[ri], W / 2, 1700)
                else:
                    rt = tr - GUESS
                    s = 1 + 0.035 * rt  # slow push-in while the answer is up
                    w, h, x, y = char_pos(ch, s)
                    comp(c, ch.resize((w, h), Image.BICUBIC), x, y)
                    put(c, names[ri], W / 2, 1540)
                if ri == nr - 1 and tr >= GUESS + reveal[ri] - 0.25:
                    put(c, appear(outro, tr - GUESS - reveal[ri] + 0.25), W / 2, 300)
                else:
                    put(c, sub, W / 2, 300)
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
