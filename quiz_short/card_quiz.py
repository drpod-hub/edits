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

from PIL import ImageOps, Image, ImageFilter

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


def checker_bg(c1, c2, tile=96, h=H):
    """Diamond checker, like the game's menus."""
    yy, xx = np.mgrid[0:h, 0:W]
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
    d.ellipse([40, 40, 40 + 2 * r, 40 + 2 * r], fill=(40, 44, 54))
    rw = max(3, r // 18)
    d.ellipse([40 + rw, 40 + rw, 40 + 2 * r - rw, 40 + 2 * r - rw], fill=(8, 8, 10))
    f = ImageFont.truetype(mq.CAPTION_FONT, int(r * 1.0))
    f.set_variation_by_axes([36, 100, 700, 0])
    s = f"{n:02d}"
    txt = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(txt).text((40 + r, 40 + r + 2), s, font=f, fill=(255, 255, 255), anchor="mm")
    halo = Image.new("RGBA", img.size, (255, 255, 255, 0))
    halo.putalpha(txt.getchannel("A").filter(ImageFilter.GaussianBlur(max(4, r // 14))).point(lambda v: min(255, v * 2)))
    img.alpha_composite(halo)
    img.alpha_composite(txt)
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


VOICE_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/{n}/high/en_US-{n}-high.onnx"


def narrate(lines, voice, tmp):
    """Piper TTS, one wav per line; returns [(path, seconds)]. The voice model is
    downloaded once into quiz_short/voices/ (gitignored)."""
    import urllib.request
    import wave
    from piper import PiperVoice
    from piper.config import SynthesisConfig
    vdir = os.path.join(mq.HERE, "voices")
    os.makedirs(vdir, exist_ok=True)
    model = os.path.join(vdir, f"en_US-{voice}-high.onnx")
    for ext in ("", ".json"):
        if not os.path.exists(model + ext):
            urllib.request.urlretrieve(VOICE_URL.format(n=voice) + ext, model + ext)
    v = PiperVoice.load(model)
    out = []
    for i, line in enumerate(lines):
        fn = os.path.join(tmp, f"vo_{i}.wav")
        with wave.open(fn, "wb") as w:
            v.synthesize_wav(line, w, syn_config=SynthesisConfig(length_scale=0.85))
        with wave.open(fn) as w:
            out.append((fn, w.getnframes() / w.getframerate()))
    return out


def build_audio(n_hints, total, reveal_at, intro_pops, end_pops, tmp, vo=()):
    inputs, parts, k = [], [], 0
    duck = 0.55 if vo else 1.0

    def at(sec, name, vol, trim=None, path=None):
        nonlocal k
        inputs.extend(["-i", path or os.path.join(mq.SFX, name + ".mp3")])
        vol = vol if path else vol * duck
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
    for t0, path in vo:
        at(t0, None, 1.9, path=path)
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

    hints = cfg["hints"]
    n = len(hints)
    cols = cfg.get("cols", [5, 7, 10, 14, 20])
    pix = []
    if cfg.get("card_image"):
        # card mode: the card itself, big, on the blue menu checker; the card gets pixelated
        card = Image.open(os.path.join(mq.ROOT, cfg["card_image"])).convert("RGBA")
        cw = cfg.get("card_width", 800)
        card = card.resize((cw, int(card.height * cw / card.width)), Image.LANCZOS)
        card = card.filter(ImageFilter.UnsharpMask(2, 70, 2))
        base = checker_bg((22, 78, 190), (30, 92, 210), 120)
        g = Image.new("L", (W, H), 0)
        ImageDraw.Draw(g).ellipse([W / 2 - 520, 900 - 620, W / 2 + 520, 900 + 620], fill=150)
        g = g.filter(ImageFilter.GaussianBlur(150))
        halo = Image.new("RGBA", (W, H), (190, 225, 255, 0)); halo.putalpha(g)
        base.alpha_composite(halo)
        cy = cfg.get("card_y", 900)

        def on_base(im):
            c = base.copy()
            mq.put(c, im, W / 2, cy)
            return c
        clean = on_base(card)
        zooms = cfg.get("zooms")
        if zooms:
            # hard mode: start on a tiny grey, blocky piece of the art and open up one step per hint
            fx, fy = cfg.get("zoom_center", [0.5, 0.4])
            gray_until = cfg.get("gray_until", 3)
            mask = card.getchannel("A")
            for i, (z, col) in enumerate(zip(zooms[:n], cols[:n])):
                cw2, ch2 = card.width * z, card.height * z
                x0 = min(max(fx * card.width - cw2 / 2, 0), card.width - cw2)
                y0 = min(max(fy * card.height - ch2 / 2, 0), card.height - ch2)
                piece = card.crop((round(x0), round(y0), round(x0 + cw2), round(y0 + ch2))).convert("RGB")
                rows = round(col * card.height / card.width)
                piece = piece.resize((col, rows), Image.BOX).resize(card.size, Image.NEAREST)
                if i < gray_until:
                    piece = ImageOps.grayscale(piece).convert("RGB")
                piece = piece.convert("RGBA"); piece.putalpha(mask)
                pix.append(on_base(piece))
        for col in ([] if zooms else cols[:n]):
            rows = round(col * card.height / card.width)
            sm = card.resize((col, rows), Image.BOX)
            sm.putalpha(sm.getchannel("A").point(lambda v: 255 if v > 100 else 0))
            pix.append(on_base(sm.resize(card.size, Image.NEAREST)))
    else:
        x0, y0, x1, y1 = cfg["crop"]
        shot = mq.grab(src, cfg["frame"]).crop((x0, y0, x1, y1))
        clean = shot.resize((W, H), Image.LANCZOS).filter(ImageFilter.UnsharpMask(3, 90, 2)).convert("RGBA")
        for c in cols[:n]:
            rows = round(c * shot.height / shot.width)
            pix.append(shot.resize((c, rows), Image.BOX).resize((W, H), Image.NEAREST).convert("RGBA"))

    words_y = cfg.get("words_y", 1330)
    reveal_at = INTRO + n * HINT
    end_at = reveal_at + REVEAL
    total = end_at + OUTRO
    print(f"{n} hints, {total:.1f}s")

    # intro, two screens like the reference: "Guess The" + logo + mystery card, then "In" + timer + emote
    A = os.path.join(mq.HERE, "assets")
    def asset(name, w):
        im = Image.open(os.path.join(A, name)).convert("RGBA")
        return im.resize((w, int(im.height * w / im.width)), Image.LANCZOS)
    blue_tall = checker_bg((22, 78, 190), (30, 92, 210), 120, 2 * H)
    lines = [speed_lines(s) for s in range(4)]
    w_guess = mq.text("Guess", 150, GREEN)
    w_the = mq.text("The", 150)
    logo = asset("cr_logo.png", 900)
    qcard = asset("card_back.png", 430)
    w_in = mq.text("In", 150)
    emote = asset("king_emote.png", 420)
    pops = [0.05, 0.25, 0.5, 0.8, 1.42, 1.55, 1.8]
    SCROLL0, SCROLL1 = 1.18, 1.38
    secs = lambda t: max(0, round(reveal_at - t))  # noqa: E731
    big_badges = {v: timer_badge(v, 240) for v in range(0, int(reveal_at) + 3)}
    badges = {v: timer_badge(v, 95) for v in range(0, int(reveal_at) + 3)}

    hint_tags = [mq.text(f"Hint #{i + 1}", 130) for i in range(n)]
    hint_words = [[mq.text(wd, 140) for wd in h.split()] for h in hints]
    name = mq.text(cfg["answer"], 150)

    # end: the game's chest screen, words one at a time
    gold = Image.open(os.path.join(A, "end_chest.png")).convert("RGB").resize((W, H), Image.LANCZOS)
    gold = gold.filter(ImageFilter.UnsharpMask(2, 60, 2)).convert("RGBA")
    words = cfg.get("end_words", ["subscribe", "for", "part", "2"])
    wimgs = [mq.text(wd, 150, RED if i == 0 else mq.WHITE) for i, wd in enumerate(words)]
    wstep = (OUTRO - 0.4) / len(words)
    end_pops = [end_at + 0.1 + i * wstep for i in range(len(words))]

    stills = os.environ.get("QUIZ_STILLS")
    want = {int(round(float(v) * fps)) for v in stills.split(",")} if stills else None
    with tempfile.TemporaryDirectory(prefix="card_") as tmp:
        vo = []
        hint_win = [(0.3, HINT - 0.2)] * n  # when a hint's words are on screen (relative to the hint)
        if cfg.get("voice"):
            nums = ["one", "two", "three", "four", "five", "six", "seven", "eight"]
            says = cfg.get("hints_say", hints)
            vo_lines = [cfg.get("intro_line", "Guess the card!")]
            vo_lines += [f"Hint {nums[i]}: {says[i]}" for i in range(n)]
            vo_lines += [cfg.get("reveal_line", f"It's {cfg['answer']}!"), cfg.get("end_line", "Subscribe for part two!")]
            clips = narrate(vo_lines, cfg["voice"], tmp)
            starts = [0.3] + [INTRO + i * HINT + 0.15 for i in range(n)] + [reveal_at + 0.2, end_at + 0.1]
            vo = [(t0, c[0]) for t0, c in zip(starts, clips)]
            # "Hint one:" takes ~0.6 s; show the hint's words while the rest is spoken
            hint_win = [(0.15 + 0.6, 0.15 + clips[1 + i][1]) for i in range(n)]
            ed = clips[-1][1]
            wstep_vo = max(0.2, (ed - 0.1) / len(words))
            end_pops[:] = [end_at + 0.1 + i * wstep_vo for i in range(len(words))]
        enc = None
        if not stills:
            audio = build_audio(n, total, reveal_at, pops, end_pops, tmp, vo)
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
                k = min(1, max(0, (t - SCROLL0) / (SCROLL1 - SCROLL0)))
                k = k * k * (3 - 2 * k)
                off = -int(H * k)
                c = blue_tall.crop((0, -off, W, -off + H))
                c.alpha_composite(lines[(f // 3) % len(lines)])
                if off > -H:
                    gw = w_guess.width + w_the.width - 10
                    mq.put(c, mq.pop(w_guess, t - pops[0], 0.14, 1.6), W / 2 - gw / 2 + w_guess.width / 2, 330 + off)
                    mq.put(c, mq.pop(w_the, t - pops[1], 0.14, 1.6), W / 2 + gw / 2 - w_the.width / 2, 330 + off)
                    mq.put(c, mq.pop(logo, t - pops[2], 0.18, 1.5), W / 2, 700 + off)
                    if t >= pops[3]:  # card slides in from the right
                        p = min(1, (t - pops[3]) / 0.2)
                        p = 1 - (1 - p) ** 3
                        mq.put(c, qcard, W / 2 + (1 - p) * 700, 1260 + off)
                if off < 0:
                    o2 = off + H
                    mq.put(c, mq.pop(w_in, t - pops[4], 0.14, 1.6), W / 2, 380 + o2)
                    mq.put(c, mq.pop(big_badges[secs(t)], t - pops[5], 0.16, 1.4), W / 2, 920 + o2)
                    mq.put(c, mq.pop(emote, t - pops[6], 0.18, 1.6), W / 2, 1520 + o2)
            elif t < reveal_at:
                hi = min(n - 1, int((t - INTRO) // HINT))
                ht = t - INTRO - hi * HINT
                c = pix[hi].copy()
                mq.put(c, badges[secs(t)], W / 2, 200)
                mq.put(c, mq.pop(hint_tags[hi], ht, 0.14, 1.6), W / 2, 420)
                ws = hint_words[hi]
                w0, w1 = hint_win[hi]
                step = max(0.15, (w1 - w0) / len(ws))
                wi = min(len(ws) - 1, int(max(0, ht - w0) / step))
                if ht >= w0:
                    mq.put(c, mq.pop(ws[wi], ht - w0 - wi * step, 0.1, 1.4), W / 2, words_y)
            elif t < end_at:
                rt = t - reveal_at
                z = 1.0 + 0.03 * rt
                big = clean.resize((int(W * z), int(H * z)), Image.BICUBIC)
                ox, oy = (big.width - W) // 2, (big.height - H) // 2
                c = big.crop((ox, oy, ox + W, oy + H))
                mq.put(c, mq.pop(name, rt, 0.2, 1.8), W / 2, cfg.get("name_y", 1540))
            else:
                et = t - end_at
                z = 1.0 + 0.02 * et
                big = gold.resize((int(W * z), int(H * z)), Image.BICUBIC)
                ox, oy = (big.width - W) // 2, (big.height - H) // 2
                c = big.crop((ox, oy, ox + W, oy + H))
                if et >= end_pops[0] - end_at:
                    wi = max(i for i in range(len(words)) if end_pops[i] - end_at <= et)
                    mq.put(c, mq.pop(wimgs[wi], et - (end_pops[wi] - end_at), 0.1, 1.4), W / 2, 1310)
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
