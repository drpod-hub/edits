#!/usr/bin/env python3
"""Render a short narrated music story (1080x1920): voice, word captions, animated props.

Usage:  python3 make_story.py [soulja_story_config.json] [--still T out.png]

Each scene plays one narration file (voice_dir/<index>.wav) under one animated
prop ("art"). Set a scene's "clip" to {"clip": path, "start": s, "x": 0..1,
"src_crop": "w:h:x:y"} to put footage (or a photo) behind the prop. The video
ends on a "tag": a few seconds of the song itself, lyrics in the series style.
"""
import json
import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from make_worst import (GREY, H, IMAGE_EXTS, RED, ROOT, W, WHITE, ClipReader, PhotoReader, clamp01,
                        crumpled_paper, ease_out_back, envelope, fit, head_font, lyric_font, paste_c,
                        resolve, text_img)

FPS, SR = 30, 44100
INK, GOLD, GREEN = (18, 18, 20), (226, 176, 58), (74, 200, 96)
CAP_Y = 1370
ART = (W // 2, 760)


def pop(t, t0, d=0.22):
    """0 before t0, overshooting to 1 over d seconds."""
    return 0.0 if t < t0 else ease_out_back(clamp01((t - t0) / d))


def slam(t, t0, d=0.13):
    """(scale, alpha) of a rubber stamp hitting the page at t0."""
    p = clamp01((t - t0) / d)
    return (2.4 - 1.4 * p * p, p) if t >= t0 else (1, 0)


def shadowed(img, blur=16, off=(8, 14), a=0.45):
    pad = 60
    out = Image.new("RGBA", (img.width + pad * 2, img.height + pad * 2), (0, 0, 0, 0))
    m = Image.new("L", out.size, 0)
    m.paste(img.getchannel("A"), (pad + off[0], pad + off[1]))
    out.putalpha(m.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * a)))
    out.alpha_composite(img, (pad, pad))
    return out


def label(d, xy, s, size, fill, font=head_font, anchor="mm"):
    d.text(xy, s, font=font(size), fill=fill, anchor=anchor)


def stamp(s, size=120, angle=-10, color=RED):
    f = head_font(size)
    l, t, r, b = f.getbbox(s)
    im = Image.new("RGBA", (r - l + 90, b - t + 80), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((6, 6, im.width - 7, im.height - 7), 22, fill=(255, 255, 255, 240), outline=color, width=12)
    d.text((45 - l, 40 - t), s, font=f, fill=color)
    return shadowed(im.rotate(angle, expand=True, resample=Image.BICUBIC), 10, (4, 8))


def gold_record(size):
    k = 2
    s = size * k
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    y, x = np.mgrid[0:s, 0:s].astype(np.float32) - s / 2
    r, a = np.hypot(x, y) / (s / 2), np.arctan2(y, x)
    lum = 0.72 + 0.28 * np.cos(a * 2 + 0.8) ** 6 + 0.05 * np.sin(r * 150)
    rgb = np.stack([np.clip(c * lum * 1.1, 0, 255) for c in GOLD] + [np.where(r < 0.99, 255, 0)], -1)
    im = Image.fromarray(rgb.astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(im)
    c = s / 2
    d.ellipse((c - s * .17, c - s * .17, c + s * .17, c + s * .17), fill=(150, 22, 26, 255))
    d.ellipse((c - s * .025, c - s * .025, c + s * .025, c + s * .025), fill=INK)
    return im.resize((size, size), Image.LANCZOS)


def window(w, h, title, bar=(46, 48, 56), body=(28, 29, 34)):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 26, fill=body)
    d.rounded_rectangle((0, 0, w - 1, 100), 26, fill=bar)
    d.rectangle((0, 60, w - 1, 100), fill=bar)
    label(d, (36, 50), title, 36, WHITE, anchor="lm")
    for i in range(3):
        d.ellipse((w - 60 - i * 46, 36, w - 32 - i * 46, 64), fill=((225, 70, 60), (120, 122, 130), (120, 122, 130))[i])
    return im


# ---- one function per scene: draw(canvas, t, dur, word_time) ----------------
_c = {}


def once(key, make):
    if key not in _c:
        _c[key] = make()
    return _c[key]


def art_industry(cv, t, dur, w):
    rec = once("rec", lambda: gold_record(430))
    hit = w["free"]
    for i, (x, y, t0) in enumerate([(300, 560, .0), (780, 600, w["beat"]), (540, 900, w["music"])]):
        fall = max(0.0, t - hit - i * .05)          # the records drop off the page when the stamp lands
        img = once(("rs", i), lambda: shadowed(rec))
        spun = img.rotate(-t * 50 + i * 40 + fall * 200, resample=Image.BICUBIC)
        s = pop(t, t0) if i else 1.0
        if s > 0 and y + 2600 * fall ** 2 < H + 400:
            paste_c(cv, spun, x + (i - 1) * 260 * fall, y + 2600 * fall ** 2, s)
    s, a = slam(t, hit)
    paste_c(cv, once("free", lambda: stamp("FREE TRIAL", 142)), W / 2, 740, s, a)


def art_sixteen(cv, t, dur, w):
    s, a = slam(t, w["sixteen."], .16)
    paste_c(cv, once("16", lambda: text_img("16", head_font(620), RED, 14, 14)), W / 2, 760, s * (1 + .05 * t), a)


ROWS = [("KICK", [0, 3, 8, 11], (238, 92, 64)), ("SNAP", [4, 12], (246, 196, 70)),
        ("HAT", [0, 2, 4, 6, 8, 10, 12, 14], (88, 190, 236)), ("STEEL", [0, 3, 6, 7, 10, 13], (112, 214, 126))]


def draw_seq(t, fill, wd=960):
    im = once("seqbg", lambda: window(wd, 700, "beat_01  (TRIAL)")).copy()
    d = ImageDraw.Draw(im)
    order = [(r, s) for s in range(16) for r, row in enumerate(ROWS) if s in row[1]]
    on = set(order[:int(len(order) * clamp01(fill) + 1e-6)])
    head = int(t * 9.33) % 16
    for r, (name, _, col) in enumerate(ROWS):
        y = 150 + r * 132
        label(d, (34, y + 45), name, 32, (190, 192, 200), anchor="lm")
        for s in range(16):
            x = 172 + s * 47 + (s // 4) * 6
            c = col if (r, s) in on else ((64, 66, 76) if (s // 4) % 2 else (52, 54, 62))
            if (r, s) in on and s == head:
                c = WHITE
            d.rounded_rectangle((x, y, x + 39, y + 90), 9, fill=c)
    x = 172 + head * 47 + (head // 4) * 6
    d.rectangle((x, 126, x + 39, 134), fill=WHITE)
    return shadowed(im)


def art_sequencer(cv, t, dur, w):
    paste_c(cv, draw_seq(t, (t - .35) / (dur - .5)), *ART, max(.01, pop(t, 0)))
    s, a = slam(t, w["stock"])
    paste_c(cv, once("stock", lambda: stamp("STOCK SOUNDS", 84, 6)), W / 2, 1060, s, a)


def art_clock(cv, t, dur, w):
    paste_c(cv, draw_seq(t + 2.8, 1), *ART)
    p = clamp01((t - w["makes"]) / (w["hour."] - w["makes"]))
    m = int(60 * p)
    k = Image.new("RGBA", (560, 230), (0, 0, 0, 0))
    d = ImageDraw.Draw(k)
    d.rounded_rectangle((0, 0, 559, 229), 34, fill=(12, 12, 14, 255), outline=RED, width=8)
    label(d, (280, 118), f"{m // 60:02d}:{m % 60:02d}", 168, WHITE if m < 60 else RED)
    bump = 1 + .15 * max(0, 1 - (t - w["hour."]) / .2) if m >= 60 else 1
    paste_c(cv, shadowed(k), W / 2, 1060, max(.01, pop(t, 0, .18)) * bump)


def art_upload(cv, t, dur, w):
    im = once("up", lambda: window(900, 470, "Upload", (60, 110, 190), (240, 242, 246))).copy()
    d = ImageDraw.Draw(im)
    p = clamp01((t - .15) / (w["online."] - .05)) ** 1.6
    label(d, (50, 180), "crank_that.mp3", 58, INK, anchor="lm")
    d.rounded_rectangle((50, 245, 850, 315), 35, fill=(208, 212, 220))
    if p > .09:
        d.rounded_rectangle((50, 245, 50 + 800 * p, 315), 35, fill=GREEN)
    label(d, (50, 385), "Done!" if p >= 1 else "Sending...", 46, (90, 94, 104), anchor="lm")
    label(d, (850, 385), f"{int(p * 100)}%", 52, INK, anchor="rm")
    paste_c(cv, shadowed(im), *ART, max(.01, pop(t, 0)))


def art_chart(cv, t, dur, w):
    t1 = w["one."]
    p = clamp01(t / t1)
    n = max(1, int(round(100 * (1 - p) ** 2.2))) if t < t1 else 1
    col = GOLD if n == 1 else WHITE
    s = 1 + .35 * max(0, 1 - (t - t1) / .25) if t >= t1 else 1
    paste_c(cv, text_img(f"#{n}", head_font(400), col, 12, 12), W / 2, 640, s)
    for i in range(7):
        k = pop(t, .08 + i * .11, .18)
        c = once(("wk", i), lambda i=i: week(i + 1))
        if k > 0:
            paste_c(cv, c, 162 + i * 126, 1000, k)


def week(n):
    im = Image.new("RGBA", (110, 130), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, 109, 129), 16, fill=WHITE)
    d.rounded_rectangle((0, 0, 109, 42), 16, fill=RED)
    d.rectangle((0, 26, 109, 42), fill=RED)
    label(d, (55, 23), "WEEK", 24, WHITE)
    label(d, (55, 86), str(n), 60, INK)
    return shadowed(im, 8, (3, 6))


def receipt():
    im = Image.new("RGBA", (640, 800), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    zig = [(0, 0), (640, 0)] + [(640 - i * 20, 798 - (i % 2) * 20) for i in range(33)]
    d.polygon(zig, fill=(252, 251, 246, 255))
    label(d, (320, 90), "RECEIPT", 66, INK)
    d.line((50, 150, 590, 150), fill=(150, 150, 150), width=4)
    for i, (a, b) in enumerate([("Full version", "1"), ("Drum pack", "x14"), ("Plugins", "x37"), ("No. 1 hits", "0")]):
        y = 225 + i * 100
        label(d, (55, y), a, 46, RED if i == 3 else INK, lyric_font, "lm")
        label(d, (585, y), b, 50, RED if i == 3 else INK, anchor="rm")
    d.line((50, 610, 590, 610), fill=(150, 150, 150), width=4)
    return shadowed(im)


def art_receipt(cv, t, dur, w):
    p = 1 - (1 - clamp01(t / .45)) ** 3
    paste_c(cv, once("rcpt", receipt), W / 2, -500 + 1240 * p)
    s, a = slam(t, w["Paid"])
    paste_c(cv, once("paid", lambda: stamp("PAID", 130, -14)), W / 2 + 40, 990, s, a)


ARTS = {k[4:]: v for k, v in list(globals().items()) if k.startswith("art_")}


# ---- captions ---------------------------------------------------------------
def chunks(words, dur):
    """Group words into 1-3 word captions: (start, end, [(t, word), ...])."""
    out, cur = [], []
    for t, w in words:
        if cur and (len(cur) == 3 or len(" ".join(x for _, x in cur) + w) > 15):
            out.append(cur)
            cur = []
        cur.append((t, w))
        if w[-1] in ".,?!":
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    ends = [c[0][0] for c in out[1:]] + [dur]
    return [(c[0][0], e, c) for c, e in zip(out, ends)]


def caption(cv, chs, t):
    for a, b, ws in chs:
        if not a <= t < b:
            continue
        f = fit(lyric_font, " ".join(w for _, w in ws), 118, W - 150)
        sp = f.getlength(" ")
        x = W / 2 - (sum(f.getlength(w) for _, w in ws) + sp * (len(ws) - 1)) / 2
        k = .85 + .15 * pop(t, a, .12)
        now = max((u for u, _ in ws if u <= t), default=a)
        for u, w in ws:
            wd = f.getlength(w)
            cx = W / 2 + (x + wd / 2 - W / 2) * k
            paste_c(cv, text_img(w, f, RED if u == now else WHITE, 8, 8), cx, CAP_Y, k)
            x += wd + sp


# ---- audio ------------------------------------------------------------------
def pcm(path, ss=0, dur=None):
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-ss", str(ss)] + (["-t", str(dur)] if dur else [])
    raw = subprocess.run(cmd + ["-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def bar_loop(path, start, bar):
    """One bar of the song, evened out and crossfaded so it repeats seamlessly under the voice."""
    lag, n = int(bar * SR), 1500
    x = pcm(path, start, bar + .1)
    k = int(.2 * SR)
    x = x / (np.sqrt(np.convolve(x ** 2, np.ones(k) / k, "same")) + .02) ** .7
    y, r = x[:lag].copy(), np.linspace(0, 1, n)
    y[:n] = y[:n] * r + x[lag:lag + n] * (1 - r)
    return y


def sfx(kind):
    rng = np.random.default_rng(3)
    if kind == "thud":
        t = np.arange(int(.35 * SR)) / SR
        return .7 * np.sin(2 * np.pi * (55 * t + 60 * (1 - np.exp(-t * 30)) / 30)) * np.exp(-t * 13) + .18 * rng.normal(0, 1, len(t)) * np.exp(-t * 70)
    if kind == "tick":
        t = np.arange(int(.04 * SR)) / SR
        return .16 * np.sin(2 * np.pi * 1900 * t) * np.exp(-t * 120)
    if kind == "ding":
        t = np.arange(int(.8 * SR)) / SR
        return .16 * (np.sin(2 * np.pi * 1320 * t) + .6 * np.sin(2 * np.pi * 1980 * t)) * np.exp(-t * 6)
    n = int(.25 * SR)                                   # whoosh
    x = np.convolve(rng.normal(0, 1, n), np.ones(12) / 12, "same")
    return .3 * x * np.hanning(n)


def build_audio(cfg, scenes, tag0, total, path):
    mix = np.zeros(int((total + .1) * SR), np.float32)

    def add(x, t, g=1.0):
        i = int(t * SR)
        x = x[:len(mix) - i]
        mix[i:i + len(x)] += (x * g).astype(np.float32)

    song = resolve(cfg["song"])
    if song:
        b = cfg["bed"]
        loop = bar_loop(song, b["start"], b["bar"])
        bed = np.tile(loop, int(tag0 * SR / len(loop)) + 2)[:int(tag0 * SR)]
        bed[-2000:] *= np.linspace(1, 0, 2000)
        add(bed / (np.abs(bed).max() + 1e-9), 0, b["gain"])
        x = pcm(song, cfg["tag"]["start"], cfg["tag"]["dur"])
        x[-int(.4 * SR):] *= np.linspace(1, 0, int(.4 * SR))
        add(x / (np.abs(x).max() + 1e-9), tag0, .8)
    for s in scenes:
        w, t0 = s["w"], s["t0"]
        v = s["voice"]
        add(v / (np.sqrt((v ** 2).mean()) + 1e-9) * .16, t0)
        if t0:
            add(sfx("whoosh"), t0 - .12, .7)
        hit = {"industry": "free", "sixteen": "sixteen.", "sequencer": "stock", "receipt": "Paid"}.get(s["art"])
        if hit:
            add(sfx("thud"), t0 + w[hit] + .1)
        if s["art"] == "clock":
            for i in range(12):
                add(sfx("tick"), t0 + w["makes"] + i * (w["hour."] - w["makes"]) / 12)
        if s["art"] == "chart":
            for i in range(7):
                add(sfx("tick"), t0 + .08 + i * .11)
        for a, k in (("clock", "hour."), ("upload", "online."), ("chart", "one.")):
            if s["art"] == a:
                add(sfx("ding"), t0 + w[k] + .05)
    mix = np.tanh(mix * 1.15)
    with wave.open(path, "wb") as f:
        f.setnchannels(1), f.setsampwidth(2), f.setframerate(SR)
        f.writeframes((np.clip(mix, -1, 1) * 32000).astype("<i2").tobytes())


# ---- main -------------------------------------------------------------------
def reader(c, dur):
    p = resolve(c["clip"]) if c else None
    if not p:
        return None
    if p.lower().endswith(IMAGE_EXTS):
        return PhotoReader(p, dur, FPS, c.get("zoom", 1), c.get("x", .5))
    return ClipReader(p, c.get("start", 0), dur, FPS, c.get("zoom", 1), c.get("x", .5), c.get("src_crop"))


def main():
    args = sys.argv[1:]
    still = None
    if "--still" in args:
        i = args.index("--still")
        still = (float(args[i + 1]), args[i + 2])
        del args[i:i + 3]
    cfg = json.load(open(args[0] if args else os.path.join(ROOT, "soulja_story_config.json")))
    scenes, t = [], 0.0
    for i, s in enumerate(cfg["scenes"]):
        v = pcm(resolve(f"{cfg['voice_dir']}/{i}.wav"))
        dur = len(v) / SR + s["gap"]
        scenes.append(dict(s, t0=t, dur=dur, voice=v, w={w: u for u, w in s["words"]}, chs=chunks(s["words"], dur)))
        t += dur
    tag0, tag = t, cfg["tag"]
    total = tag0 + tag["dur"]
    papers = [crumpled_paper(k) for k in (7, 11, 19)]
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 105))
    song = resolve(cfg["song"])
    env = envelope(song, tag["start"], tag["dur"], FPS) if song else np.zeros(999)
    heads = [("SOULJA BOY", WHITE), ("(2007)", WHITE), ("“CRANK THAT”", RED)]
    rec = shadowed(gold_record(860))

    def frame(n, state):
        t = n / FPS
        if t >= tag0:
            u = t - tag0
            cv = Image.new("RGBA", (W, H), (22, 10, 12, 255))
            if state.get("i") != "tag":
                state.update(i="tag", r=reader(tag.get("clip"), tag["dur"]))
            if state["r"]:
                cv = state["r"].next().copy()
                cv.alpha_composite(shade)
            else:
                paste_c(cv, rec.rotate(-u * 90, resample=Image.BICUBIC), W / 2, 1390, 1 + .07 * env[min(int(u * FPS), len(env) - 1)])
            for (s, c), y in zip(heads, (282, 357, 435)):
                paste_c(cv, text_img(s, head_font(58), c), W / 2, y)
            for j, (a, s) in enumerate(tag["lines"]):
                if u >= a - .5:
                    paste_c(cv, text_img(s, fit(lyric_font, s, 96, W - 150), WHITE if u >= a else GREY), W / 2, 580 + j * 125)
            return cv
        i = max(k for k, s in enumerate(scenes) if s["t0"] <= t + 1e-6)
        s = scenes[i]
        u = t - s["t0"]
        if state.get("i") != i:
            state.update(i=i, r=reader(s.get("clip"), s["dur"]))
        if state["r"]:
            cv = state["r"].next().copy()
            cv.alpha_composite(shade)
        else:
            cv = papers[i % 3].copy()
        ARTS[s["art"]](cv, u, s["dur"], s["w"])
        caption(cv, s["chs"], u)
        return cv

    if still:
        frame(int(still[0] * FPS), {}).convert("RGB").save(still[1])
        return
    out = os.path.join(ROOT, cfg["output"])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    wav = out[:-4] + ".wav"
    build_audio(cfg, scenes, tag0, total, wav)
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
                            "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-14:TP=-1.5", "-ar", "48000", "-c:a", "aac",
                            "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    st = {}
    for n in range(int(total * FPS)):
        enc.stdin.write(frame(n, st).convert("RGB").tobytes())
    enc.stdin.close()
    if enc.wait():
        sys.exit("encode failed")
    os.remove(wav)
    print(f"Done {total:.1f}s ->", out, [round(s["t0"], 2) for s in scenes], round(tag0, 2))


if __name__ == "__main__":
    main()
