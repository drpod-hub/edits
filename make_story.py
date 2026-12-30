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
  in          how the cut arrives: "left" "right" "up" "down" (whip pan) "zoom" "spin" "flash" "cut" (plain)
  timer       [from, to] minutes counted up on a clock    weeks  seconds at which week cards land
  mark        hand-drawn circle: {"at": s, "path": [[time, x, y], ...], "r": [w, h]}
  track       [[seconds, x], ...] moves the crop    ramp  "pulse" | "hang" bends time
  out "dive" + in "land"   one continuous zoom through the cut
  sfx         recorded sounds placed by hand, see sfx()
Config "plain": true is the restrained cut: hard cuts, still camera, no grain, and each
"words" entry is a whole caption phrase that simply appears.
Otherwise the camera also sways, and bumps on the kick drum of the bed.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import wave
from multiprocessing import Pool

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
        self.plain = cfg.get("plain")
        self.asp = s.get("aspect", W / H)
        self.bw, self.bh = (W, H) if "aspect" not in s else (W, int(W / self.asp))
        self.w, self.h = (int(v * OVER) // 2 * 2 for v in (self.bw, self.bh))
        k = max(self.w / cw, self.h / ch)
        sw, sh = math.ceil(cw * k / 2) * 2, math.ceil(ch * k / 2) * 2
        ox = str(int(max(0, min(sw - self.w, s.get("x", .5) * sw - self.w / 2))))
        if "track" in s:                             # [[seconds into the shot, x], ...]: the crop follows the face
            k = s["track"]
            e = f"{k[-1][1]}"
            for (t0, x0), (t1, x1) in reversed(list(zip(k, k[1:]))):
                e = f"if(lt(t,{t1}),{x0}+({x1}-{x0})*(t-{t0})/{t1 - t0:.3f},{e})"
            ox = f"'max(0,min(iw-ow,({e})*iw-ow/2))'"
        vf = f"crop={src['crop']}{src.get('pre', '')},scale={sw}:{sh}:flags=lanczos,crop={self.w}:{self.h}:{ox}:{(sh - self.h) // 2}{src.get('post', '')},fps={FPS}"
        self.p = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "quiet", "-ss", str(s["t"]), "-i", path, "-t",
                                   str(min(s.get("dur", 99), dur + .1)), "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                  stdout=subprocess.PIPE)
        self.last = None
        self.reel = None
        if "ramp" in s:                              # keep the whole shot so time can be bent
            n = self.w * self.h * 3
            self.reel = []
            while len(b := self.p.stdout.read(n)) == n:
                self.reel.append(Image.frombuffer("RGB", (self.w, self.h), b))
            self.reel = self.reel[:max(2, round(min(s.get("dur", 99), dur) * FPS))]
        self.pip = None
        if "pip" in s:
            self.pip = Shot(cfg, dict(s["pip"], aspect=1.0), dur)

    def raw(self):
        if self.reel:
            p = clamp01(self.n / FPS / self.dur)
            # "pulse": rush in, hang on the beat, rush out.  "hang": rush in and settle.
            q = p + .55 * math.sin(2 * math.pi * p) / (2 * math.pi) if self.s["ramp"] == "pulse" else 1 - (1 - p) ** 2.2
            f = clamp01(q) * (len(self.reel) - 1)
            i = min(int(f), len(self.reel) - 2)
            return Image.blend(self.reel[i], self.reel[i + 1], clamp01((f - i - .35) / .3))       # short blend: no ghosting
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

    def frame(self, u, beat):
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
            z = 1 + .25 * clamp01(self.n / FPS / self.dur)
            m = .5 - .5 / z
            bg = pic.resize((64, 114), box=(pic.width * m, pic.height * m, pic.width * (1 - m), pic.height * (1 - m))).filter(ImageFilter.GaussianBlur(3)).resize((W, H), Image.BICUBIC)
            cv = ImageEnhance.Brightness(bg).enhance(.45).convert("RGBA")
            cv.paste(pic, (0, 900 - self.bh // 2))
            d = ImageDraw.Draw(cv)
            for y in () if self.plain else (900 - self.bh // 2 - 5, 900 + self.bh // 2 - 5):
                d.rectangle((0, y, W, y + 9), fill=WHITE)
        if "mark" in self.s:
            draw_mark(cv, self.s["mark"], u)
        return cv

    def popup(self, cv, u, beat):
        if self.pip:
            p = self.s["pip"]
            img = self.pip.picture().resize((400, 400), Image.LANCZOS)
            t = u - p["at"]
            if t >= 0:
                card = Image.new("RGBA", (424, 424), WHITE)
                card.paste(img, (12, 12))
                card = card.rotate(p.get("angle", 0) + 5 * math.sin(t * 5) + 40 * (1 - ease_out(t / .3)), expand=True, resample=Image.BICUBIC)
                k = clamp01(t / .25)
                paste_c(cv, card, W + 260 - (W + 260 - p.get("cx", 780)) * ease_out_back(k), p["cy"] + 12 * math.sin(t * 4), 1 + .06 * beat)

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


# ---- motion -----------------------------------------------------------------
T_IN, T_OUT = .2, .1
T_DIVE, T_LAND = .46, .42


def ease_out(p, k=4):
    return 1 - (1 - clamp01(p)) ** k


def smear(im, amount, vertical=False):
    """Cheap directional motion blur: squash along one axis and stretch back."""
    k = 1 + amount * 26
    if k < 1.3:
        return im
    sm = (im.width, max(8, int(H / k))) if vertical else (max(8, int(W / k)), im.height)
    return im.resize(sm, Image.BOX).resize(im.size, Image.BICUBIC)


def whip(im, off, vertical=False):
    """Slide by off (in screens); mirrored copies fill what would be empty."""
    a = np.asarray(im)
    ax = 0 if vertical else 1
    n = a.shape[ax]
    idx = (np.arange(n) - int(off * n)) % (2 * n)
    return Image.fromarray(np.take(a, np.where(idx < n, idx, 2 * n - 1 - idx), axis=ax))


def camera(im, zoom, rot, dx, dy):
    c, s = math.cos(math.radians(rot)) / zoom, math.sin(math.radians(rot)) / zoom
    cx, cy = W / 2, H / 2
    return im.transform((W, H), Image.AFFINE,
                        (c, s, cx - c * (cx + dx) - s * (cy + dy), -s, c, cy + s * (cx + dx) - c * (cy + dy)), Image.BICUBIC)


def roll(im, deg):
    """Rotate, zoomed just enough that no corner shows."""
    t = math.radians(abs(deg))
    return camera(im, math.cos(t) + H / W * math.sin(t), deg, 0, 0) if deg else im


def zoom_blur(im, z, amount):
    out = im
    for i in range(1, 4):
        out = Image.blend(out, camera(im, 1 + amount * i / 3, 0, 0, 0), 1 / (i + 1))
    return camera(out, z, 0, 0, 0)


def transition(im, su, left, kind_in, kind_out):
    """Move the picture in after a cut and off before the next one, with matching blur."""
    if kind_out == "dive" and left < T_DIVE:
        q = (1 - left / T_DIVE) ** 2.4                                # falls in slowly, then all at once
        im = zoom_blur(roll(im, q * 34), math.exp(q * 1.6), q * .5)
    if kind_in == "land" and su < T_LAND:
        q = 1 - ease_out(su / T_LAND, 4)                              # keeps falling, brakes into the new scene
        im = zoom_blur(roll(im, -34 * q), math.exp(q * 1.2), q * .5)
        im = Image.blend(im, Image.new("RGB", (W, H), WHITE), .9 * math.exp(-su * 16))
    for kind, p, out in ((kind_in, su / T_IN, False), (kind_out, 1 - left / T_OUT, True)):
        if kind is None or (p >= 1 and not out) or (p <= 0 and out):
            continue
        q = clamp01(p) ** 2 if out else 1 - ease_out(p, 3)            # 0 at rest, 1 at the cut
        if kind in ("left", "right", "up", "down"):
            sign = {"left": -1, "up": -1, "right": 1, "down": 1}[kind] * (1 if out else -1)
            vert = kind in ("up", "down")
            im = smear(whip(im, sign * q * .75, vert), min(1, 2.2 * q ** .5) if q > .02 else 0, vert)   # stays blurred while it moves
        elif kind == "zoom":
            im = zoom_blur(im, 1 + q * (.9 if out else .55), q * .35)
        elif kind == "spin":
            im = smear(camera(im, 1 + q * .9, q * (28 if out else -28), 0, 0), q * .5)
        elif kind == "flash" and not out:
            im = Image.blend(zoom_blur(im, 1 + q * .3, q * .15), Image.new("RGB", (W, H), WHITE), q * .85)
    return im


def live_camera(im, u, su, beat, hit):
    """Never quite still: slow sway, a bump on each kick, a shake when something lands."""
    shake = 26 * math.exp(-max(0, su - hit) * 11) if hit is not None and su >= hit else 0
    return camera(im, 1.045 + .035 * beat, .7 * math.sin(u * 2.1) + shake * .05 * math.sin(su * 71),
                  8 * math.sin(u * 1.7) + shake * math.sin(su * 83), 8 * math.cos(u * 1.3) + shake * math.cos(su * 67))


def clock_img(m, done):
    im = Image.new("RGBA", (560, 210), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((4, 4, 555, 205), 36, fill=(10, 10, 12, 235), outline=RED if done else WHITE, width=9)
    d.text((280, 106), f"{int(m):02d}:{int(m * 60) % 60:02d}", font=head_font(150), fill=RED if done else WHITE, anchor="mm")
    return im


def week_img(n):
    im = Image.new("RGBA", (132, 160), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((3, 3, 128, 156), 18, fill=WHITE, outline=(20, 20, 20), width=5)
    d.rounded_rectangle((3, 3, 128, 52), 18, fill=RED)
    d.text((66, 29), "WEEK", font=head_font(30), fill=WHITE, anchor="mm")
    d.text((66, 104), str(n), font=head_font(80), fill=(20, 20, 20), anchor="mm")
    return im


def draw_mark(cv, m, su):
    p = ease_out((su - m["at"]) / .3, 2)
    if p <= 0:
        return
    t, xs, ys = zip(*m["path"])
    cx, cy = np.interp(su, t, xs) * W, np.interp(su, t, ys) * H
    a = np.linspace(-2.2, -2.2 + p * 2 * math.pi * 1.12, max(3, int(70 * p)))
    g = 1 + .07 * (a + 2.2) / 6.3                                    # the pen drifts outward, like a real circle
    pts = list(zip(cx + np.cos(a) * m["r"][0] * g, cy + np.sin(a) * m["r"][1] * g))
    d = ImageDraw.Draw(cv)
    for w, c in ((26, (20, 0, 0, 255)), (16, (*RED, 255))):
        d.line(pts, fill=c, width=w, joint="curve")
        for q in (pts[0], pts[-1]):
            d.ellipse((q[0] - w / 2, q[1] - w / 2, q[0] + w / 2, q[1] + w / 2), fill=c)


# ---- text -------------------------------------------------------------------
def chunks(words, dur):
    """1-3 word captions as (start, end, [(time, word), ...])."""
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
    return [(0 if i == 0 else c[0][0], e, [(t, w.rstrip(",")) for t, w in c]) for i, (c, e) in enumerate(zip(out, ends))]


def plain_text(cv, line, shot, u):
    ph = [w for t, w in line["words"] if t <= u + .01]
    if ph:
        paste_c(cv, text_img(ph[-1], lyric_font(58), YELLOW, 7, 6), W / 2, CAP_Y)
    for i, s in enumerate(shot.get("top", [])):
        paste_c(cv, text_img(s, fit(head_font, s, 92, W - 130), WHITE, 8, 7), W / 2, TOP_Y - 15 + i * 98)


def overlay_text(cv, line, shot, u, su, beat):
    for a, b, ws in line["chs"]:
        if not a <= u < b:
            continue
        s = " ".join(w for _, w in ws)
        f = fit(lyric_font, s, 112, W - 230)
        sp = f.getlength(" ") * 1.5
        x = W / 2 - (sum(f.getlength(w) for _, w in ws) + sp * (len(ws) - 1)) / 2
        now = max((t for t, _ in ws if t <= u + .02), default=ws[0][0])
        for i, (t, w) in enumerate(ws):                              # each word jumps up as it is spoken
            wd = f.getlength(w)
            p = clamp01((u - t + .03) / .14)
            if p > 0:
                k = ease_out_back(p)
                hot = t == now
                img = text_img(w, f, (WHITE if line.get("quote") else YELLOW), 9, 8)
                if p < 1:
                    img = img.rotate((1 - p) * (9 if i % 2 else -9), expand=True, resample=Image.BICUBIC)
                paste_c(cv, img, x + wd / 2, CAP_Y + (1 - k) * 70, .55 + .45 * k + (.06 * p if hot else 0))
            x += wd + sp
    for i, s in enumerate(shot.get("top", [])):                      # letters drop in one after another
        f = fit(head_font, s, 112, W - 130)
        x = W / 2 - f.getlength(s) / 2
        for j, ch in enumerate(s):
            wd = f.getlength(s[:j + 1]) - f.getlength(s[:j])
            p = clamp01((su - .04 - j * .018) / .16)
            if ch != " " and p > 0:
                paste_c(cv, text_img(ch, f, WHITE, 9, 9), x + f.getlength(s[:j]) + wd / 2,
                        TOP_Y + i * 118 - (1 - ease_out_back(p)) * 150 + 7 * math.sin(su * 7 + j * .6), 1 + .05 * beat)
    if "timer" in shot:
        t0, t1 = shot["timer"]
        d = .95
        p = ease_out(su / d, 2)
        done = su >= d
        k = ease_out_back(clamp01(su / .18)) + (.22 * math.exp(-(su - d) * 9) if done else 0)
        paste_c(cv, clock_img(t0 + (t1 - t0) * (1 if done else p), done), W / 2, TOP_Y + 20, max(.05, k))
    for i, t in enumerate(shot.get("weeks", [])):
        p = clamp01((su - t) / .14)
        if p > 0:
            c = week_img(i + 1).rotate((-6, 5, -3, 6, -5, 3, -6)[i % 7], expand=True, resample=Image.BICUBIC)
            paste_c(cv, c, 126 + i * 138, 250 + (i % 2) * 26 + 6 * math.sin(su * 8 + i), 2.2 - 1.2 * ease_out(p, 3), p)


def hook_words(cv, shot, su):
    """The hook lands word by word on the first shot; "hook_off" carries it over a jump cut."""
    su += shot.get("hook_off", 0)
    n = 0
    for i, row in enumerate(shot.get("hook", [])):
        f = fit(head_font, row, 150, W - 200)
        x = W / 2 - f.getlength(row) / 2
        for w in row.split():
            wd, p = f.getlength(w), clamp01((su - .05 - n * .09) / .08)
            if p > 0:
                paste_c(cv, text_img(w, f, RED if i else WHITE, 11, 9), x + wd / 2, 1100 + i * 150, 1.35 - .35 * p)
            x += wd + f.getlength(" ")
            n += 1


# ---- audio ------------------------------------------------------------------
def pcm(path, ss=0, dur=None, af="anull"):
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-ss", str(ss)] + (["-t", str(dur)] if dur else [])
    raw = subprocess.run(cmd + ["-i", path, "-af", af, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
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


def sfx(c):
    """One recorded sound (assets/sfx/<f>.mp3), peak-normalised: {"f", "at", "g"ain, "from", "dur", "rate"}."""
    x = pcm(resolve(c["file"]) if "file" in c else os.path.join(ROOT, "assets/sfx", c["f"] + ".mp3"),
            c.get("from", 0), c.get("dur", 9) * c.get("rate", 1))
    if c.get("rev"):                                                 # played backwards: swells into the next hit
        x = x[::-1] * np.linspace(0, 1, len(x)) ** 1.6
    if "rate" in c:
        x = np.interp(np.arange(0, len(x) - 1, c["rate"]), np.arange(len(x)), x)
    n = min(len(x), int(.05 * SR if "dur" in c else .01 * SR))
    x[-n:] *= np.linspace(1, 0, n)
    return x / (np.abs(x).max() + 1e-9) * c.get("g", .5)


def make_bed(cfg, n):
    b = cfg["bed"]
    loop = bar_loop(resolve(b["audio"]), b["start"], b["bar"])
    bed = np.tile(loop, n // len(loop) + 1)[:n]
    return bed / np.abs(bed).max()


def kicks(bed):
    """0..1 per frame: jumps to 1 on each low-end hit and decays."""
    k = int(SR / 120)
    low = np.convolve(np.convolve(bed, np.ones(k) / k, "same"), np.ones(k) / k, "same")
    h = SR // FPS
    e = np.sqrt((low[:len(low) // h * h].reshape(-1, h) ** 2).mean(1))
    on = np.maximum(0, np.diff(e, prepend=e[0]))
    out, v = np.zeros(len(e) + 5), 0.0
    for i in range(len(e)):
        v = max(v * .78, min(1.0, on[i] / (np.percentile(on, 97) + 1e-9)) if on[i] > np.percentile(on, 88) else 0)
        out[i] = v
    return out


def build_audio(cfg, lines, total, path):
    mix = np.zeros(int(total * SR), np.float32)

    def add(x, t, g=1.0):
        i = max(0, int(t * SR))
        x = x[:len(mix) - i]
        mix[i:i + len(x)] += (x * g).astype(np.float32)

    bed = make_bed(cfg, len(mix)) * cfg["bed"]["gain"]
    for ln in lines:
        if "duck" in ln:
            i, j = int(ln["t0"] * SR), int((ln["t0"] + ln["len"]) * SR)
            i = max(0, i - int(ln.get("stop", 0) * SR))              # the music can cut out before the line starts
            f = min(600, i)
            bed[i:j] *= ln["duck"]
            bed[i - f:i] *= np.linspace(1, ln["duck"], f)
    add(bed, 0)
    for ln in lines:
        v = ln["pcm"].copy()
        if ln.get("quote"):                          # room recording: even it out, soften the cut points
            k = int(.15 * SR)
            v /= (np.sqrt(np.convolve(v ** 2, np.ones(k) / k, "same")) + .015) ** .6
            f = int(.03 * SR)
            v[:f] *= np.linspace(0, 1, f)
            v[-f:] *= np.linspace(1, 0, f)
        if ln.get("motion"):
            v[-int(.5 * SR):] *= np.linspace(1, 0, int(.5 * SR)) ** 1.5
        add(v / (np.sqrt((v ** 2).mean()) + 1e-9) * .16 * ln.get("vol", 1), ln["t0"])
        for s in ln["shots"]:
            for c in s.get("sfx", []):
                add(sfx(c), ln["t0"] + s["at"] + c.get("at", 0))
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
        ln["pcm"] = pcm(resolve(ln["audio"]), ln.get("start", 0), ln.get("dur"), "anull" if ln.get("motion") else cfg.get("voice_af", "anull"))
        ln["len"] = len(ln["pcm"]) / SR + ln["gap"]
        ln["t0"] = t
        ln["chs"] = chunks(ln["words"], ln["len"])
        ends = [s["at"] for s in ln["shots"][1:]] + [ln["len"]]
        plan += [(t + s["at"], t + e, ln, s) for s, e in zip(ln["shots"], ends)]
        t += ln["len"]
    total = t

    n_all = int(total * SR)
    beats = kicks(make_bed(cfg, n_all))
    for ln in lines:
        if ln.get("motion"):                                         # the song itself drives the camera here
            i, k = int(ln["t0"] * FPS), kicks(ln["pcm"])
            beats[i:i + len(k)] = k[:len(beats) - i]
    for ln in lines:
        del ln["pcm"]
    jobs = []
    tmp = tempfile.mkdtemp()
    for i, (a, b, ln, s) in enumerate(plan):
        nxt = plan[i + 1][3].get("in", "zoom") if i + 1 < len(plan) else None
        jobs.append((cfg, i, a, b, ln, s, s.get("in", "zoom") if i else None, nxt, beats, None if sheet else f"{tmp}/{i:02d}.mp4"))
    with Pool(min(4, os.cpu_count() or 1)) as pool:
        thumbs = pool.map(render_shot, jobs, chunksize=1)
    if sheet:
        ims = [t for ts in thumbs for t in ts]
        c = 14
        o = Image.new("RGB", (180 * c, 320 * math.ceil(len(ims) / c)))
        for i, im in enumerate(ims):
            o.paste(im, (i % c * 180, i // c * 320))
        o.save(sheet)
        shutil.rmtree(tmp)
        return
    out = os.path.join(ROOT, cfg["output"])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    wav = f"{tmp}/a.wav"
    for ln in lines:
        ln["pcm"] = pcm(resolve(ln["audio"]), ln.get("start", 0), ln.get("dur"), "anull" if ln.get("motion") else cfg.get("voice_af", "anull"))
    build_audio(cfg, lines, total, wav)
    with open(f"{tmp}/list.txt", "w") as f:
        f.writelines(f"file '{j[-1]}'\n" for j in jobs)
    subprocess.run(["ffmpeg", "-nostdin", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", f"{tmp}/list.txt", "-i", wav,
                    "-c:v", "libx264", "-crf", "21", "-maxrate", "16M", "-bufsize", "32M", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                    "-af", cfg.get("master_af", "loudnorm=I=-14:TP=-1.5"), "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-shortest",
                    "-movflags", "+faststart", out], check=True)
    shutil.rmtree(tmp)
    print(f"Done {total:.1f}s, {len(plan)} shots ->", out)


def render_shot(job):
    """One shot to a near-lossless part (or thumbnails when previewing)."""
    cfg, idx, a, b, ln, s, kin, kout, beats, part = job
    shot = Shot(cfg, s, b - a)
    hit = .02 if s.get("top") or "timer" in s or kin in ("flash", "zoom") else None
    enc = part and subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                                     "-i", "-", "-c:v", "libx264", "-qp", "12", "-preset", "ultrafast", "-pix_fmt", "yuv420p", part],
                                    stdin=subprocess.PIPE)
    thumbs, first, last = [], math.ceil(a * FPS - 1e-6), math.ceil(b * FPS - 1e-6)
    if ln.get("motion") and kin in ("left", "right", "up", "down", "zoom", "spin", "land"):
        hit = 0
    show = {first, first + 2, (first + last) // 2, last - 5, last - 1}
    for n in range(first, last):
        u, su, bt = n / FPS - ln["t0"], n / FPS - a, float(beats[n])
        cv = shot.frame(su, bt)
        hook_words(cv, s, su)
        if cfg.get("plain") and not ln.get("motion"):
            if s.get("out") == "dive" and b - n / FPS < T_DIVE:
                cv = transition(cv.convert("RGB"), 9, b - n / FPS, None, "dive")
            else:
                plain_text(cv, ln, s, u)
            enc.stdin.write(cv.convert("RGB").tobytes()) if part else n in show and thumbs.append(cv.convert("RGB").resize((180, 320)))
            continue
        im = live_camera(cv.convert("RGB"), n / FPS, su, bt, hit)
        im = transition(im, su, b - n / FPS, kin, kout)
        cv = im.convert("RGBA")
        shot.popup(cv, su, bt)
        if not ln.get("motion"):
            overlay_text(cv, ln, s, u, su, bt)
        if part:
            f = np.asarray(cv.convert("RGB")).astype(np.int16) + GRAIN[n % 5]
            enc.stdin.write(np.clip(f, 0, 255).astype(np.uint8).tobytes())
        elif n in show:
            thumbs.append(cv.convert("RGB").resize((180, 320)))
    shot.close()
    if part:
        enc.stdin.close()
        if enc.wait():
            raise RuntimeError(f"part {idx} failed")
    return thumbs


if __name__ == "__main__":
    main()
