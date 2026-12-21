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
INTRO, HINT, REVEAL, OUTRO = 1.6, 2.6, 2.2, 1.8


def build_audio(cfg_hints, total, reveal_at, tmp):
    inputs, parts, k = [], [], 0

    def at(sec, name, vol, trim=None):
        nonlocal k
        inputs.extend(["-i", os.path.join(mq.SFX, name + ".mp3")])
        ms = int(sec * 1000)
        tr = f"atrim={trim[0]}:{trim[1]},asetpts=PTS-STARTPTS," if trim else ""
        parts.append(f"[{k}:a]{tr}aformat=sample_rates=48000:channel_layouts=stereo,"
                     f"volume={vol},adelay={ms}|{ms}[s{k}]")
        k += 1

    for i in range(cfg_hints):
        t0 = INTRO + i * HINT
        at(t0, "whoosh", 0.6)
        at(t0 + 0.9, "tick", 1.3, (0.10, 0.75))
        at(t0 + 1.8, "tick", 1.3, (0.10, 0.75))
    at(reveal_at, "correct", 1.3)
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
    total = reveal_at + REVEAL + OUTRO
    title = mq.text(cfg.get("title", "GUESS THE CARD"), 100)
    sub = mq.caption(cfg.get("subtitle", f"{n} hints"), 50)
    hook = mq.caption(cfg.get("hook", "how many hints do you need?"), 62)
    hint_caps = [mq.caption(f"hint {i + 1}/{n}:  {h}", 62) for i, h in enumerate(hints)]
    name = mq.text(cfg["answer"], 150, mq.YELLOW)
    outro = mq.caption(cfg.get("outro", "which hint did you get it on? 👇"), 60)
    print(f"{n} hints, {total:.1f}s")

    stills = os.environ.get("QUIZ_STILLS")
    want = {int(round(float(v) * fps)) for v in stills.split(",")} if stills else None
    with tempfile.TemporaryDirectory(prefix="card_") as tmp:
        enc = None
        if not stills:
            audio = build_audio(n, total, reveal_at, tmp)
            enc = subprocess.Popen(
                ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                 "-r", str(fps), "-i", "-", "-i", audio, "-map", "0:v", "-map", "1:a",
                 "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                 "-c:a", "copy", "-movflags", "+faststart", "-shortest", out], stdin=subprocess.PIPE)
        for f in range(int(round(total * fps))):
            if want is not None and f not in want:
                continue
            t = f / fps
            if t < reveal_at:
                hi = max(0, min(n - 1, int((t - INTRO) // HINT))) if t >= INTRO else 0
                c = pix[hi].copy()
            else:
                rt = t - reveal_at
                z = 1.0 + 0.03 * rt  # slow push-in on the answer
                big = clean.resize((int(W * z), int(H * z)), Image.BICUBIC)
                ox, oy = (big.width - W) // 2, (big.height - H) // 2
                c = big.crop((ox, oy, ox + W, oy + H))
            mq.put(c, title, W / 2, 190)
            if t < INTRO:
                mq.put(c, sub, W / 2, 300)
                mq.put(c, mq.appear(hook, t - 0.15), W / 2, 1560)
            elif t < reveal_at:
                mq.put(c, sub, W / 2, 300)
                hi = int((t - INTRO) // HINT)
                mq.put(c, mq.appear(hint_caps[hi], t - INTRO - hi * HINT), W / 2, 1560)
            else:
                mq.put(c, name, W / 2, 1540)
                mq.put(c, mq.appear(outro, t - reveal_at - REVEAL) if t >= reveal_at + REVEAL else sub, W / 2, 300)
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
