#!/usr/bin/env python3
"""Render a narrated music-commentary short (1080x1920): fast cuts of real footage under a voice.

Usage:  python3 make_story.py [config.json] [--sheet out.jpg]   (--sheet: 3 frames per shot, no encode)

Each line is one audio file (narration, or a "quote" cut from a video) with word
times for the yellow captions and the shots that play over it. A shot:
  src, t      source name and in-point (seconds); after "dur" seconds
              of footage the last frame is held
  x           horizontal centre of the crop, 0..1
  aspect      width/height of the picture; below-HD footage sits in a band over a blurred
              copy of itself instead of being blown up to full screen (default: full screen)
  zoom        [from, to] slow push   still  freeze the first frame
  fx          "vhs" | "fried"        hook/top  big red / white text   pip  pop-up picture
"""
import json
import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from make_worst import H, RED, ROOT, W, WHITE, clamp01, ease_out_back, fit, head_font, lyric_font, paste_c, resolve, text_img

FPS, SR = 30, 44100
YELLOW = (255, 224, 32)
CAP_Y, TOP_Y = 1400, 215
OVER = 1.16                      # source frames are read this much larger so pushes stay sharp


# ---- footage ----------------------------------------------------------------
class Shot:
    def __init__(self, cfg, s, dur):
        src = cfg["src"][s["src"]]
        path = resolve(src["file"])
        if not path:
            sys.exit(f"missing footage: {src['file']}")
        cw, ch = map(int, src["crop"].split(":")[:2])
        self.s, self.dur, self.n = s, dur, 0
        self.asp = s.get("aspect", W / H)
        self.bw, self.bh = (W, H) if "aspect" not in s else (W, int(W / self.asp))
        self.w, self.h = (int(v * OVER) // 2 * 2 for v in (self.bw, self.bh))
        k = max(self.w / cw, self.h / ch)
        sw, sh = math.ceil(cw * k / 2) * 2, math.ceil(ch * k / 2) * 2
        ox = int(max(0, min(sw - self.w, s.get("x", .5) * sw - self.w / 2)))
        vf = f"crop={src['crop']},scale={sw}:{sh}:flags=lanczos,crop={self.w}:{self.h}:{ox}:{(sh - self.h) // 2},fps={FPS}"
        self.p = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "quiet", "-ss", str(s["t"]), "-i", path, "-t",
                                   str(min(s.get("dur", 99), dur + .1)), "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                  stdout=subprocess.PIPE)
        self.last = None
        self.pip = None
        if "pip" in s:
            self.pip = Shot(cfg, dict(s["pip"], aspect=1.0), dur)

    def raw(self):
        if self.last is None or not self.s.get("still"):
            b = self.p.stdout.read(self.w * self.h * 3)
            if len(b) == self.w * self.h * 3:
                self.last = Image.frombuffer("RGB", (self.w, self.h), b)
        if self.last is None:
            sys.exit(f"no frames at {self.s}")
        return self.last

    def picture(self):
        im = self.raw()
        a, b = self.s.get("zoom", [1, 1])
        z = a + (b - a) * clamp01(self.n / FPS / max(self.dur, .01))
        self.n += 1
        w, h = self.w / z, self.h / z
        cx, cy = self.w / 2, self.h / 2
        return im.resize((self.bw, self.bh), Image.BICUBIC, box=(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2))

    def frame(self, u):
        pic, fx = self.picture(), self.s.get("fx")
        if "bright" in self.s:
            pic = ImageEnhance.Brightness(pic).enhance(self.s["bright"])
        if fx == "fried":
            pic = fried(pic)
        if fx == "vhs":
            pic = vhs(pic, self.n)
        if self.bh == H:
            cv = pic.convert("RGBA")
        else:
            bg = pic.resize((64, 114)).filter(ImageFilter.GaussianBlur(3)).resize((W, H), Image.BICUBIC)
            cv = ImageEnhance.Brightness(bg).enhance(.45).convert("RGBA")
            cv.paste(pic, (0, 900 - self.bh // 2))
        if self.pip:
            p = self.s["pip"]
            img = self.pip.picture().resize((400, 400), Image.LANCZOS)
            t = u - p["at"]
            if t >= 0:
                card = Image.new("RGBA", (424, 424), WHITE)
                card.paste(img, (12, 12))
                card = card.rotate(p.get("angle", 0), expand=True, resample=Image.BICUBIC)
                k = clamp01(t / .25)
                paste_c(cv, card, W + 260 - (W + 260 - p.get("cx", 780)) * ease_out_back(k), p["cy"])
        return cv

    def close(self):
        self.p.stdout.close()
        self.p.kill()
        self.p.wait()
        if self.pip:
            self.pip.close()


def fried(im):
    """Deep-fried meme look: crushed JPEG, blown-out colour and contrast."""
    im = im.resize((W // 3, H // 3), Image.BILINEAR)
    im = ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(2.3)).enhance(1.45)
    im = im.filter(ImageFilter.UnsharpMask(3, 260, 2))
    return im.resize((W, H), Image.BICUBIC)


def vhs(im, n):
    a = np.asarray(im).astype(np.int16)
    out = a.copy()
    out[:, 5:, 0] = a[:, :-5, 0]                    # colour fringing
    out[:, :-5, 2] = a[:, 5:, 2]
    out[::4] -= 16
    y = (n * 23) % (a.shape[0] + 200) - 100         # tracking band drifting down
    out[max(0, y):max(0, y + 46)] += 20
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


GRAIN = [np.random.default_rng(i).normal(0, 5, (H // 2, W // 2)).astype(np.int8).repeat(2, 0).repeat(2, 1)[..., None] for i in range(5)]


# ---- text -------------------------------------------------------------------
def chunks(words, dur):
    out, cur = [], []
    for t, w in words:
        if cur and (len(cur) == 3 or len(" ".join(x for _, x in cur) + w) > 16):
            out.append(cur)
            cur = []
        cur.append((t, w))
        if w.rstrip("”")[-1] in ".,?!":
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    ends = [c[0][0] for c in out[1:]] + [dur]
    return [(0 if i == 0 else c[0][0], e, " ".join(w for _, w in c).rstrip(",")) for i, (c, e) in enumerate(zip(out, ends))]


def overlay_text(cv, line, shot, u, su):
    for a, b, s in line["chs"]:
        if a <= u < b:
            f = fit(lyric_font, s, 108, W - 140)
            k = .86 + .14 * ease_out_back(clamp01((u - a) / .12))
            paste_c(cv, text_img(s, f, WHITE if line.get("quote") else YELLOW, 9, 8), W / 2, CAP_Y, k)
    for i, s in enumerate(shot.get("top", [])):
        k = ease_out_back(clamp01((su + .03) / .16))
        paste_c(cv, text_img(s, fit(head_font, s, 112, W - 130), WHITE, 9, 9), W / 2, TOP_Y + i * 118, max(.05, k))
    for i, s in enumerate(shot.get("hook", [])):
        k = 1 + .5 * (1 - clamp01(su / .12)) ** 2
        paste_c(cv, hook_img(s), W / 2, 1010 + i * 150, k)


_hooks = {}


def hook_img(s):
    """Heavy caps, red gradient fill, white outline, dark shadow."""
    if s not in _hooks:
        f = fit(head_font, s, 150, W - 120)
        l, t, r, b = f.getbbox(s, stroke_width=12)
        im = Image.new("RGBA", (r - l + 80, b - t + 80), (0, 0, 0, 0))
        o = (40 - l, 40 - t)
        big, core = Image.new("L", im.size, 0), Image.new("L", im.size, 0)
        ImageDraw.Draw(big).text(o, s, font=f, fill=255, stroke_width=12, stroke_fill=255)
        ImageDraw.Draw(core).text(o, s, font=f, fill=255)
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.putalpha(big.filter(ImageFilter.GaussianBlur(9)))
        im.alpha_composite(sh, (5, 10))
        im.paste(Image.new("RGBA", im.size, WHITE), (0, 0), big)
        g = np.linspace(0, 1, im.height)[:, None, None]
        grad = (np.array([255, 48, 40]) * (1 - g) + np.array([140, 0, 8]) * g).repeat(im.width, 1).astype(np.uint8)
        im.paste(Image.fromarray(grad).convert("RGBA"), (0, 0), core)
        _hooks[s] = im
    return _hooks[s]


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
        t = np.arange(int(.4 * SR)) / SR
        return .75 * np.sin(2 * np.pi * (48 * t + 2 * (1 - np.exp(-t * 30)))) * np.exp(-t * 11) + .12 * rng.normal(0, 1, len(t)) * np.exp(-t * 70)
    n = int(.24 * SR)
    return .3 * np.convolve(rng.normal(0, 1, n), np.ones(12) / 12, "same") * np.hanning(n)


def build_audio(cfg, lines, total, path):
    mix = np.zeros(int(total * SR), np.float32)

    def add(x, t, g=1.0):
        i = max(0, int(t * SR))
        x = x[:len(mix) - i]
        mix[i:i + len(x)] += (x * g).astype(np.float32)

    b = cfg["bed"]
    loop = bar_loop(resolve(b["audio"]), b["start"], b["bar"])
    bed = np.tile(loop, len(mix) // len(loop) + 1)[:len(mix)]
    bed = bed / np.abs(bed).max() * b["gain"]
    for ln in lines:
        if "duck" in ln:
            i, j = int(ln["t0"] * SR), int((ln["t0"] + ln["len"]) * SR)
            bed[i:j] *= ln["duck"]
    add(bed, 0)
    for ln in lines:
        v = ln["pcm"].copy()
        if ln.get("quote"):                          # room recording: even it out, soften the cut points
            k = int(.15 * SR)
            v /= (np.sqrt(np.convolve(v ** 2, np.ones(k) / k, "same")) + .015) ** .6
            f = int(.03 * SR)
            v[:f] *= np.linspace(0, 1, f)
            v[-f:] *= np.linspace(1, 0, f)
        add(v / (np.sqrt((v ** 2).mean()) + 1e-9) * .16, ln["t0"])
        for s in ln["shots"]:
            t = ln["t0"] + s["at"]
            if s.get("top") or s.get("hook"):
                add(sfx("thud"), t, .8)
            elif t > .2:
                add(sfx("whoosh"), t - .1, .45)
            if "pip" in s:
                add(sfx("whoosh"), t + s["pip"]["at"] - .05, .8)
    mix = np.tanh(mix * 1.15)
    with wave.open(path, "wb") as f:
        f.setnchannels(1), f.setsampwidth(2), f.setframerate(SR)
        f.writeframes((np.clip(mix, -1, 1) * 32000).astype("<i2").tobytes())


# ---- main -------------------------------------------------------------------
def main():
    args = sys.argv[1:]
    sheet = None
    if "--sheet" in args:
        i = args.index("--sheet")
        sheet = args[i + 1]
        del args[i:i + 2]
    cfg = json.load(open(args[0] if args else os.path.join(ROOT, "soulja_story_config.json")))
    t, lines, plan = 0.0, cfg["lines"], []
    for ln in lines:
        ln["pcm"] = pcm(resolve(ln["audio"]), ln.get("start", 0), ln.get("dur"))
        ln["len"] = len(ln["pcm"]) / SR + ln["gap"]
        ln["t0"] = t
        ln["chs"] = chunks(ln["words"], ln["len"])
        ends = [s["at"] for s in ln["shots"][1:]] + [ln["len"]]
        plan += [(t + s["at"], t + e, ln, s) for s, e in zip(ln["shots"], ends)]
        t += ln["len"]
    total = t

    def frames():
        for a, b, ln, s in plan:
            shot = Shot(cfg, s, b - a)
            for n in range(math.ceil(a * FPS - 1e-6), math.ceil(b * FPS - 1e-6)):
                u = n / FPS
                cv = shot.frame(u - a)
                overlay_text(cv, ln, s, u - ln["t0"], u - a)
                rgb = np.asarray(cv.convert("RGB")).astype(np.int16) + GRAIN[n % 5]
                yield n, u - a, b - a, np.clip(rgb, 0, 255).astype(np.uint8)
            shot.close()

    if sheet:
        ims, last = [], -1
        for n, su, d, f in frames():
            k = int(su / d * 3)
            if su < 1 / FPS or k != last:
                ims.append(Image.fromarray(f).resize((216, 384)))
            last = k
        c = 12
        o = Image.new("RGB", (216 * c, 384 * math.ceil(len(ims) / c)))
        for i, im in enumerate(ims):
            o.paste(im, (i % c * 216, i // c * 384))
        o.save(sheet)
        return
    out = os.path.join(ROOT, cfg["output"])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    wav = out[:-4] + ".wav"
    build_audio(cfg, lines, total, wav)
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-crf", "21", "-maxrate", "14M", "-bufsize", "28M", "-preset", "veryfast",
                            "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-14:TP=-1.5", "-ar", "48000", "-c:a", "aac",
                            "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    for _, _, _, f in frames():
        enc.stdin.write(f.tobytes())
    enc.stdin.close()
    if enc.wait():
        sys.exit("encode failed")
    os.remove(wav)
    print(f"Done {total:.1f}s, {len(plan)} shots ->", out)


if __name__ == "__main__":
    main()
