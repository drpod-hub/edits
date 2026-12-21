#!/usr/bin/env python3
""""Guess the card in N hints" Short (1080x1920).

One frame of the answer is cropped to 9:16 around the troop, shown heavily
pixelated, and gets sharper with every hint; then the clean frame and the
name. Hints are our own text, in the same caption style as make_quiz.py.

Usage:  python3 quiz_short/card_quiz.py quiz_short/card_pekka.json [--source path.mp4]
"""
import json
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_quiz as mq  # noqa: E402

W, H = mq.W, mq.H
INTRO, HINT, REVEAL, OUTRO = 2.4, 2.6, 2.0, 3.0


import math
import random

import numpy as np
from PIL import ImageDraw, ImageFont

GREEN = (92, 230, 60)
RED = (255, 60, 60)


def checker_bg(c1, c2, tile=96):
    """Diamond checker, like the game's menus."""
    yy, xx = np.mgrid[0:H, 0:W]
    u, v = (xx + yy) // tile, (xx - yy) // tile
    m = ((u + v) % 2 == 0)[..., None]
    return Image.fromarray(np.where(m, np.array(c1), np.array(c2)).astype(np.uint8)).convert("RGBA")


def speed_lines(seed):
    """White streaks radiating from the centre toward the edges."""
    rng = random.Random(seed)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, cy = W / 2, H * 0.48
    for _ in range(46):
        a = rng.uniform(0, 2 * math.pi)
        r0 = rng.uniform(560, 900)
        r1 = r0 + rng.uniform(300, 900)
        w = rng.uniform(0.006, 0.016)
        pts = [(cx + r0 * math.cos(a), cy + r0 * math.sin(a)),
               (cx + r1 * math.cos(a - w), cy + r1 * math.sin(a - w)),
               (cx + r1 * math.cos(a + w), cy + r1 * math.sin(a + w))]
        d.polygon(pts, fill=(255, 255, 255, rng.randint(120, 230)))
    return im


def mystery_card(w=300, h=380):
    """Grey card with a big question mark."""
    img = Image.new("RGBA", (w + 24, h + 34), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([12, 22, w + 12, h + 22], 34, fill=(0, 0, 0, 120))
    d.rounded_rectangle([0, 0, w, h], 34, fill=(30, 32, 40))
    g = np.linspace(205, 120, h - 24)[:, None].repeat(w - 24, 1)
    grad = Image.fromarray(np.dstack([g, g * 1.01, g * 1.06]).clip(0, 255).astype(np.uint8))
    mask = Image.new("L", grad.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, grad.width - 1, grad.height - 1], 24, fill=255)
    img.paste(grad, (12, 12), mask)
    q = mq.text("?", int(h * 0.62), (70, 74, 86))
    img.alpha_composite(q, ((w - q.width) // 2 + 6, (h - q.height) // 2))
    return img


def timer_badge(n, r=92):
    img = Image.new("RGBA", (r * 2 + 80, r * 2 + 80), (0, 0, 0, 0))
    glow = Image.new("L", img.size, 0)
    ImageDraw.Draw(glow).ellipse([40 - 10, 40 - 10, 40 + 2 * r + 10, 40 + 2 * r + 10], fill=150)
    glow = glow.filter(ImageFilter.GaussianBlur(16))
    gl = Image.new("RGBA", img.size, (255, 255, 255, 0)); gl.putalpha(glow)
    img.alpha_composite(gl)
    d = ImageDraw.Draw(img)
    d.ellipse([40, 40, 40 + 2 * r, 40 + 2 * r], fill=(12, 12, 14))
    f = ImageFont.truetype(mq.CAPTION_FONT, int(r * 1.05))
    f.set_variation_by_axes([36, 100, 800, 0])
    s = f"{n:02d}"
    d.text((40 + r, 40 + r + 4), s, font=f, fill=(255, 255, 255), anchor="mm")
    return img


def star(size):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = size / 2 if i % 2 == 0 else size / 4.6
        pts.append((size / 2 + rr * math.cos(a), size / 2 + rr * math.sin(a)))
    ImageDraw.Draw(img).polygon(pts, fill=(255, 255, 255))
    return img


def gold_bg():
    """Glowing yellow backdrop with a tiled floor in perspective."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.hypot((xx - W / 2) / W, (yy - H * 0.42) / H)
    c0, c1 = np.array([255, 236, 90]), np.array([255, 150, 20])
    k = np.clip(r * 1.6, 0, 1)[..., None]
    img = c0 * (1 - k) + c1 * k
    hz = int(H * 0.62)
    fy = yy[hz:] - hz
    depth = 260 / (fy + 40)
    u = (xx[hz:] - W / 2) * depth / 60
    v = depth * 14
    tile = ((np.floor(u + v) + np.floor(u - v)) % 2 == 0)[..., None]
    floor = np.where(tile, np.array([255, 170, 40]), np.array([250, 128, 22]))
    fade = np.clip(fy / 220, 0, 1)[..., None]
    img[hz:] = img[hz:] * (1 - fade) + floor * fade
    return Image.fromarray(img.clip(0, 255).astype(np.uint8)).convert("RGBA")


def card_frame(thumb, w=420):
    """The answer framed like a game card, with a gold border."""
    h = int(w * 1.24)
    img = Image.new("RGBA", (w + 30, h + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([15, 30, w + 15, h + 30], 38, fill=(0, 0, 0, 90))
    d.rounded_rectangle([0, 0, w, h], 38, fill=(40, 24, 10))
    d.rounded_rectangle([8, 8, w - 8, h - 8], 32, fill=(255, 196, 40))
    d.rounded_rectangle([22, 22, w - 22, h - 22], 22, fill=(70, 40, 110))
    tw, th = w - 52, h - 52
    t = thumb.copy()
    k = max(tw / t.width, th / t.height)
    t = t.resize((int(t.width * k), int(t.height * k)), Image.LANCZOS)
    t = t.crop(((t.width - tw) // 2, (t.height - th) // 2, (t.width - tw) // 2 + tw, (t.height - th) // 2 + th))
    m = Image.new("L", t.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, tw - 1, th - 1], 18, fill=255)
    img.paste(t, (26, 26), m)
    return img


def build_audio(n_hints, total, reveal_at, intro_pops, end_pops, tmp):
    inputs, parts, k = [], [], 0

    def at(sec, name, vol, trim=None):
        nonlocal k
        inputs.extend(["-i", os.path.join(mq.SFX, name + ".mp3")])
        ms = int(sec * 1000)
        tr = f"atrim={trim[0]}:{trim[1]},asetpts=PTS-STARTPTS," if trim else ""
        parts.append(f"[{k}:a]{tr}aformat=sample_rates=48000:channel_layouts=stereo,"
                     f"volume={vol},adelay={ms}|{ms}[s{k}]")
        k += 1

    for t in intro_pops:
        at(t, "whoosh", 0.45)
    at(intro_pops[-1], "punch", 0.6)
    t = math.ceil(INTRO)
    while t < reveal_at - 0.2:
        at(t, "tick", 1.2, (0.10, 0.75))
        t += 1
    for i in range(n_hints):
        at(INTRO + i * HINT, "whoosh", 0.6)
    at(reveal_at, "punch", 0.7)
    at(reveal_at + 0.03, "correct", 1.3)
    for t in end_pops:
        at(t, "whoosh", 0.5)
    at(end_pops[0], "correct2", 0.9)
    graph = (f"aevalsrc=0:s=48000:c=stereo:d={total:.3f}[base];" + ";".join(parts) +
             f";[base]{''.join(f'[s{j}]' for j in range(k))}amix=inputs={k + 1}:normalize=0:duration=first,"
             "loudnorm=I=-15:TP=-1.0:LRA=11,aresample=48000,"
             "alimiter=limit=0.84:attack=0.5:release=40:level=false[out]")
    out = os.path.join(tmp, "audio.m4a")
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", graph, "-map", "[out]",
                        "-t", f"{total:.3f}", "-c:a", "aac", "-b:a", "192k", out], capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr[-2000:])
    return out


def main():
    args = sys.argv[1:]
    src_override = None
    if "--source" in args:
        i = args.index("--source")
        src_override = args[i + 1]
        del args[i:i + 2]
    cfg = json.load(open(args[0]))
    fps = cfg.get("fps", 30)
    src = src_override or os.path.join(mq.ROOT, cfg["source"])
    out = os.path.join(mq.ROOT, cfg["output"])
    os.makedirs(os.path.dirname(out), exist_ok=True)

    x0, y0, x1, y1 = cfg["crop"]
    shot = mq.grab(src, cfg["frame"]).crop((x0, y0, x1, y1))
    clean = shot.resize((W, H), Image.LANCZOS).filter(ImageFilter.UnsharpMask(3, 90, 2)).convert("RGBA")
    hints = cfg["hints"]
    n = len(hints)
    cols = cfg.get("cols", [5, 7, 10, 14, 20])
    pix = []
    for c in cols[:n]:
        rows = round(c * shot.height / shot.width)
        pix.append(shot.resize((c, rows), Image.BOX).resize((W, H), Image.NEAREST).convert("RGBA"))

    reveal_at = INTRO + n * HINT
    end_at = reveal_at + REVEAL
    total = end_at + OUTRO
    print(f"{n} hints, {total:.1f}s")

    # intro: words land one after another, then the timer
    blue = checker_bg((28, 84, 214), (36, 98, 232))
    lines = [speed_lines(s) for s in range(4)]
    w_guess = mq.text("GUESS", 150, GREEN)
    w_the = mq.text("THE", 150)
    w_card = mq.text(cfg.get("what", "CARD"), 210, mq.YELLOW, tilt=-3)
    w_game = mq.caption(cfg.get("subtitle", "clash royale edition"), 54)
    w_in = mq.text("IN", 120)
    qcard = mystery_card()
    pops = [0.05, 0.35, 0.65, 0.95, 1.3, 1.6]
    secs = lambda t: max(1, math.ceil(reveal_at - t))  # noqa: E731
    badges = {v: timer_badge(v) for v in range(1, int(reveal_at) + 3)}

    hint_tags = [mq.text(f"HINT #{i + 1}", 120) for i in range(n)]
    hint_caps = [mq.caption(h, 66) for h in hints]
    name = mq.text(cfg["answer"], 150, mq.YELLOW)

    # end card: glowing gold, the answer floating in a card frame, words one at a time
    gold = gold_bg()
    framed = card_frame(shot, 560)
    glow = Image.new("L", (900, 900), 0)
    ImageDraw.Draw(glow).ellipse([150, 150, 750, 750], fill=210)
    glow = glow.filter(ImageFilter.GaussianBlur(110))
    halo = Image.new("RGBA", glow.size, (255, 255, 230, 0)); halo.putalpha(glow)
    think = Image.open(os.path.join(mq.EMOJI, "1f914.png")).convert("RGBA").resize((240, 240), Image.LANCZOS)
    stars = star(70)
    words = cfg.get("end_words", ["SUBSCRIBE", "FOR", "PART", "2"])
    wimgs = [mq.text(wd, 170, RED if i == 0 else mq.WHITE) for i, wd in enumerate(words)]
    wstep = (OUTRO - 0.4) / len(words)
    end_pops = [end_at + 0.1 + i * wstep for i in range(len(words))]

    stills = os.environ.get("QUIZ_STILLS")
    want = {int(round(float(v) * fps)) for v in stills.split(",")} if stills else None
    with tempfile.TemporaryDirectory(prefix="card_") as tmp:
        enc = None
        if not stills:
            audio = build_audio(n, total, reveal_at, pops, end_pops, tmp)
            enc = subprocess.Popen(
                ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                 "-r", str(fps), "-i", "-", "-i", audio, "-map", "0:v", "-map", "1:a",
                 "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                 "-c:a", "copy", "-movflags", "+faststart", "-shortest", out], stdin=subprocess.PIPE)
        for f in range(int(round(total * fps))):
            if want is not None and f not in want:
                continue
            t = f / fps
            if t < INTRO:
                c = blue.copy()
                c.alpha_composite(lines[(f // 3) % len(lines)])
                gw = w_guess.width + w_the.width - 30
                mq.put(c, mq.pop(w_guess, t - pops[0], 0.16, 1.6), W / 2 - gw / 2 + w_guess.width / 2, 250)
                mq.put(c, mq.pop(w_the, t - pops[1], 0.16, 1.6), W / 2 + gw / 2 - w_the.width / 2, 250)
                mq.put(c, mq.pop(w_card, t - pops[2], 0.18, 1.8), W / 2, 450)
                mq.put(c, mq.pop(w_game, t - pops[2] - 0.1, 0.16, 1.4), W / 2, 590)
                bob = 10 * math.sin(2 * math.pi * 1.2 * t)
                mq.put(c, mq.pop(qcard.rotate(-6 + 3 * math.sin(t * 5), resample=Image.BICUBIC, expand=True),
                                 t - pops[3], 0.2, 1.8), W / 2, 880 + bob)
                mq.put(c, mq.pop(w_in, t - pops[4], 0.14, 1.6), W / 2, 1210)
                mq.put(c, mq.pop(badges[secs(t)], t - pops[5], 0.16, 1.5), W / 2, 1440)
                mq.put(c, mq.pop(think, t - pops[5] - 0.2, 0.2, 1.8), W / 2, 1720 + 12 * math.sin(2 * math.pi * 1.4 * t))
            elif t < reveal_at:
                hi = min(n - 1, int((t - INTRO) // HINT))
                ht = t - INTRO - hi * HINT
                c = pix[hi].copy()
                mq.put(c, badges[secs(t)], W / 2, 210)
                mq.put(c, mq.pop(hint_tags[hi], ht, 0.16, 1.6), W / 2, 430)
                mq.put(c, mq.pop(hint_caps[hi], ht - 0.15, 0.14, 1.3), W / 2, 1560)
            elif t < end_at:
                rt = t - reveal_at
                z = 1.0 + 0.03 * rt
                big = clean.resize((int(W * z), int(H * z)), Image.BICUBIC)
                ox, oy = (big.width - W) // 2, (big.height - H) // 2
                c = big.crop((ox, oy, ox + W, oy + H))
                mq.put(c, mq.pop(name, rt, 0.2, 1.8), W / 2, 1540)
            else:
                et = t - end_at
                c = gold.copy()
                for i, (sx, sy) in enumerate([(-90, 250), (90, 250), (-180, 330), (0, 320), (180, 330)]):
                    tw = 0.75 + 0.25 * math.sin(2 * math.pi * 1.5 * et + i)
                    st = stars.resize((int(70 * tw), int(70 * tw)))
                    mq.put(c, mq.pop(st, et - 0.05 * i, 0.15, 2), W / 2 + sx, sy)
                mq.put(c, halo, W / 2, 860)
                mq.put(c, mq.pop(framed, et, 0.22, 0.6), W / 2, 860 + 22 * math.sin(2 * math.pi * 0.8 * et))
                wi = max(i for i in range(len(words)) if end_pops[i] - end_at <= et) if et >= end_pops[0] - end_at else None
                if wi is not None:
                    mq.put(c, mq.pop(wimgs[wi], et - (end_pops[wi] - end_at), 0.12, 1.5), W / 2, 1420)
            if stills:
                c.convert("RGB").save(os.path.join(os.environ.get("QUIZ_STILLS_DIR", "."), f"still_{f:04d}.png"))
                continue
            enc.stdin.write(c.convert("RGB").tobytes())
        if enc:
            enc.stdin.close()
            if enc.wait():
                sys.exit("encode failed")
            print("Done ->", out)


if __name__ == "__main__":
    main()
