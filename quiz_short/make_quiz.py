#!/usr/bin/env python3
"""Render a "Guess who" quiz Short (1080x1920) from a Supercell video.

Each round freezes a frame of the source, hides the character (heavy
pixelation that slowly clears, or an extreme zoom that slowly pulls out),
counts down 3-2-1, then reveals the live clip with a flash and the answer.
The quiz.json file lists the rounds: source time, the square crop that
frames the character, the hint mode and the answer.

Audio is synthesized (ticks, reveal chime, boom), leaving room for a
trending sound added in the YouTube Shorts editor.

Usage:  python3 quiz_short/make_quiz.py [quiz.json] [--source path.mp4]
"""
import json
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "clash_short"))
from make_short import (W, H, FG_Y, FG_H, HEADER_Y, CAPTION_Y, BAR_Y, YELLOW,  # noqa: E402
                        WHITE, BLACK, font, ease_out_cubic, render_text, popped,
                        paste_c, probe_size, read_frames, compose_bg, run)

INTRO = 1.6             # title card before round 1
GUESS = 3.0             # countdown length
REVEAL = 1.8            # live clip + answer
OUTRO = 2.2             # "how many did you get?" on the last reveal


def grab(src, t, sw, sh):
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", src, "-frames:v", "1",
                        "-vf", "eq=saturation=1.25:contrast=1.06,format=rgb24", "-f", "rawvideo", "-"],
                       capture_output=True, check=True)
    return Image.frombytes("RGB", (sw, sh), r.stdout)


def crop_box(rnd, sw, sh, zoom=1.0, focus=False):
    """Square crop around the round's focus point; size is a fraction of source height.
    focus=True centres on zx/zy (the detail a zoom hint starts on) when given."""
    side = sh * rnd.get("size", 1.0) / zoom
    cx, cy = rnd.get("cx", 0.5), rnd.get("cy", 0.5)
    if focus:
        cx, cy = rnd.get("zx", cx), rnd.get("zy", cy)
    cx, cy = cx * sw, cy * sh
    x0 = min(max(cx - side / 2, 0), sw - side)
    y0 = min(max(cy - side / 2, 0), sh - side)
    return (x0, y0, x0 + side, y0 + side)


def hidden(frame, rnd, p, sw, sh):
    """The character during the countdown; p goes 0 -> 1 as time runs out."""
    if rnd.get("hint", "pixel") == "zoom":
        z = 4.0 - 2.2 * ease_out_cubic(p)  # 4x on the detail, pulling out to 1.8x
        return frame.resize((W, FG_H), Image.LANCZOS, box=crop_box(rnd, sw, sh, z, focus=True))
    img = frame.resize((W, FG_H), Image.LANCZOS, box=crop_box(rnd, sw, sh))
    blocks = int(9 + 22 * p)  # 9x9 blocks clearing to ~31x31
    return img.resize((blocks, blocks), Image.BILINEAR).resize((W, FG_H), Image.NEAREST)


def countdown_ring(n, frac):
    """Big number in a ring that drains over the current second."""
    s = 230
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([8, 8, s - 8, s - 8], fill=(0, 0, 0, 190))
    d.arc([14, 14, s - 14, s - 14], -90, -90 + 360 * (1 - frac), fill=YELLOW + (255,), width=16)
    d.text((s / 2, s / 2 + 4), str(n), font=font("ExtraBold", 130), fill=WHITE, anchor="mm",
           stroke_width=5, stroke_fill=BLACK)
    return img


def build_audio(rounds, total, tmp):
    parts, k = [], 0

    def at(sec, src):
        nonlocal k
        ms = int(sec * 1000)
        parts.append(f"{src},aformat=sample_rates=48000:channel_layouts=stereo,adelay={ms}|{ms}[s{k}]")
        k += 1

    boom = "aevalsrc='0.9*sin(2*PI*(38+110*exp(-t*14))*t)*exp(-t*4.5)':s=48000:d=0.9"
    tick = "aevalsrc='0.35*sin(2*PI*1500*t)*exp(-t*60)':s=48000:d=0.08"
    ding = ("aevalsrc='0.4*(sin(2*PI*880*t)+0.6*sin(2*PI*1320*t)+0.3*sin(2*PI*1760*t))"
            "*exp(-t*3)':s=48000:d=1.2")
    whoosh = ("anoisesrc=d=0.34:c=pink:a=0.5:s=48000,highpass=f=500,lowpass=f=5000,"
              "afade=t=in:d=0.22:curve=exp,afade=t=out:st=0.22:d=0.12,volume=0.5")
    at(0, boom)
    for r in rounds:
        at(max(0, r["t0"] - 0.22), whoosh)
        for s in range(3):
            at(r["t0"] + s, tick)
        at(r["t0"] + GUESS, ding)
        at(r["t0"] + GUESS, boom)
    graph = (f"anullsrc=r=48000:cl=stereo:d={total:.3f}[base];" + ";".join(parts) +
             f";[base]{''.join(f'[s{j}]' for j in range(k))}amix=inputs={k + 1}:normalize=0:duration=first,"
             f"loudnorm=I=-14:TP=-1.0:LRA=11,aresample=48000,alimiter=limit=0.84:attack=0.5:release=40:level=false[out]")
    out = os.path.join(tmp, "audio.m4a")
    run(["ffmpeg", "-y", "-v", "error", "-filter_complex", graph, "-map", "[out]",
         "-t", f"{total:.3f}", "-c:a", "aac", "-b:a", "192k", out])
    return out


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
    sw, sh = probe_size(src)

    rounds = cfg["rounds"]
    t = INTRO
    for r in rounds:
        r["t0"] = t
        t += GUESS + REVEAL
    total = t + OUTRO - REVEAL  # the outro stretches the last reveal
    n_total = int(round(total * fps))
    nr = len(rounds)
    print(f"{nr} rounds, {total:.1f}s")

    title = render_text(cfg.get("title", "GUESS THE *BRAWLER*"), 84)
    hook = render_text(cfg.get("hook", f"ONLY *TRUE FANS*|GET {nr}/{nr}"), 96)
    ask = render_text(cfg.get("question", "WHO IS THIS?"), 92)
    outro = render_text(cfg.get("outro", "HOW MANY DID|YOU GET? *COMMENT*"), 92)
    answers = [render_text(f"*{r['answer']}*", 140) for r in rounds]
    badges = [render_text(f"ROUND *{i + 1}/{nr}*", 58) for i in range(nr)]

    with tempfile.TemporaryDirectory(prefix="quiz_") as tmp:
        print("Building audio…")
        audio = build_audio(rounds, total, tmp)
        print("Rendering frames…")
        enc = subprocess.Popen(
            ["ffmpeg", "-y", "-v", "error",
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
             "-i", audio, "-map", "0:v", "-map", "1:a",
             "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
             "-c:a", "copy", "-movflags", "+faststart", "-shortest", out],
            stdin=subprocess.PIPE)

        stills = [grab(src, r["src"], sw, sh) for r in rounds]
        live = {}
        frame_no = 0

        def emit(canvas):
            nonlocal frame_no
            d = ImageDraw.Draw(canvas)
            d.rectangle([0, BAR_Y, W, BAR_Y + 12], fill=(0, 0, 0, 255))
            d.rectangle([0, BAR_Y + 2, int(W * (frame_no + 1) / n_total), BAR_Y + 10],
                        fill=YELLOW + (255,))
            enc.stdin.write(canvas.convert("RGB").tobytes())
            frame_no += 1

        def base(frame):
            return compose_bg(frame)

        # intro: round 1 hidden at its starting state, title + hook
        first = hidden(stills[0], rounds[0], 0, sw, sh)
        for i in range(int(round(INTRO * fps))):
            tt = i / fps
            c = base(first)  # blur the hidden image, not the frame: the frame may show the name
            c.paste(first, (0, FG_Y))
            paste_c(c, popped(title, tt, 0.24, 1.5, tilt=-6), W / 2, HEADER_Y)
            paste_c(c, popped(hook, tt - 0.25), W / 2, CAPTION_Y - 300)
            emit(c)

        for ri, r in enumerate(rounds):
            last = ri == nr - 1
            # countdown
            for i in range(int(round(GUESS * fps))):
                tt = i / fps
                hid = hidden(stills[ri], r, tt / GUESS, sw, sh)
                c = base(hid)
                c.paste(hid, (0, FG_Y))
                paste_c(c, title, W / 2, HEADER_Y - 40)
                paste_c(c, popped(badges[ri], tt, 0.2, 1.4), W / 2, HEADER_Y + 70)
                paste_c(c, popped(ask, tt - 0.05), W / 2, CAPTION_Y)
                sec = int(tt)
                ring = countdown_ring(3 - sec, tt - sec)
                paste_c(c, popped(ring, tt - sec, 0.15, 1.35), W - 170, FG_Y + 160)
                emit(c)
            # reveal: live clip from the same moment
            n_rev = int(round(((OUTRO if last else REVEAL)) * fps))
            # "end": last clean source second; past it the reveal holds that frame
            n_live = n_rev if "end" not in r else max(1, min(n_rev, int((r["end"] - r["src"]) * fps)))
            frames = list(read_frames(src, r["src"], n_live, fps, sw, sh))
            frames += [frames[-1]] * (n_rev - len(frames))
            for i, fr in enumerate(frames):
                tt = i / fps
                c = base(fr)
                punch = 1 + 0.12 * (1 - ease_out_cubic(min(tt / 0.22, 1)))
                box = crop_box(r, sw, sh, punch)
                c.paste(fr.resize((W, FG_H), Image.LANCZOS, box=box), (0, FG_Y))
                paste_c(c, title, W / 2, HEADER_Y - 40)
                paste_c(c, badges[ri], W / 2, HEADER_Y + 70)
                paste_c(c, popped(answers[ri], tt, 0.22, 1.8, tilt=8), W / 2, CAPTION_Y)
                if last and tt > 0.9:
                    paste_c(c, popped(outro, tt - 0.9), W / 2, FG_Y + 260)
                if tt < 0.12:
                    a = int(220 * (1 - tt / 0.12))
                    c.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, a)))
                emit(c)
            print(f"  round {ri + 1}/{nr}")

        enc.stdin.close()
        if enc.wait():
            sys.exit("encode failed")
    print("Done ->", out)


if __name__ == "__main__":
    main()
