"""Minimal style for vertical Shorts (1080x1920): a third look next to shortkit.py and karaoke.py.

Black canvas, the picture full-width in the middle with no zoom or effects, a small
bold-italic show label above it on the left, and small plain white subtitles over
the bottom of the picture, one sentence at a time. Nothing else.

Burned-in subtitles in the source are removed by inpainting (OpenCV) before the
new ones are drawn, so the picture stays clean.

Config names a short's build.py must define:
  SEGMENTS  [(src_start, src_end)] played in order
  LINES     [(text, [word start times in source seconds])] as in karaoke.py;
            each line is shown from its first word until the next line starts
  LABEL     the small show label, e.g. "Injustice"
Optional: PICTURE (crop of the source that holds the picture, "w:h:x:y"),
  BURNED_SUBS (y0, y1) source rows that hold burned-in subtitles to inpaint,
  FOCUS [(src_time, centre_x)] for widescreen sources: from src_time on, a window
            of the picture's shape is cut out of the source around centre_x (source
            pixels). One entry per shot; a second entry inside a shot is a cut,
  SRC_SIZE (w, h) of the source, needed with FOCUS,
  SUB_STROKE outline of the subtitles in px (default 1), more for bright pictures,
  FPS output frame rate (default 25), e.g. "24000/1001",
  AUDIO_PAN ffmpeg pan filter, e.g. to lift the centre channel of a 5.1 mix.
"""
import os
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_SUB = os.path.join(HERE, "fonts", "LiberationSans-Regular.ttf")
FONT_LABEL = os.path.join(HERE, "fonts", "LiberationSans-BoldItalic.ttf")

W, H = 1080, 1920
FPS = 25
SUB_SIZE = 44
LINE_HOLD = 0.9  # max seconds a line stays up after its last word starts


def remove_burned_subs(src, dst, y0, y1, threshold=185):
    """Inpaint bright subtitle text in rows y0..y1 of every frame; video only."""
    cap = cv2.VideoCapture(src)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    enc = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}",
         "-r", f"{fps}", "-i", "-", "-c:v", "libx264", "-crf", "12", "-preset", "fast",
         "-pix_fmt", "yuv420p", dst], stdin=subprocess.PIPE)
    kernel = np.ones((5, 5), np.uint8)
    while True:
        ok, f = cap.read()
        if not ok:
            break
        band = f[y0:y1]
        m = (band.min(axis=2) > threshold).astype(np.uint8)
        # keep only letter-sized blobs, so white parts of the picture are left alone
        n, labels, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
        keep = np.zeros(n, bool)
        keep[1:] = (stats[1:, cv2.CC_STAT_HEIGHT] <= 24) & (stats[1:, cv2.CC_STAT_WIDTH] <= 30)
        m = keep[labels].astype(np.uint8) * 255
        if m.any():
            mask = np.zeros(f.shape[:2], np.uint8)
            mask[y0:y1] = cv2.dilate(m, kernel)
            f = cv2.inpaint(f, mask, 4, cv2.INPAINT_TELEA)
        enc.stdin.write(f.tobytes())
    enc.stdin.close()
    if enc.wait():
        raise RuntimeError("encoding the cleaned video failed")


def wrap(text, font, max_w):
    lines, cur = [], ""
    for wd in text.split():
        cand = (cur + " " + wd).strip()
        if cur and font.getlength(cand) > max_w:
            lines.append(cur)
            cur = wd
        else:
            cur = cand
    lines.append(cur)
    # no orphans: pull words down while the last line is much shorter than the one above
    while len(lines) > 1 and font.getlength(lines[-1]) < 0.4 * font.getlength(lines[-2]):
        head, last = lines[-2].rsplit(" ", 1)
        lines[-2:] = [head, last + " " + lines[-1]]
    return lines


def draw_text(d, xy, text, font, anchor, stroke=1):
    x, y = xy
    d.text((x + 2, y + 2), text, font=font, fill=(0, 0, 0, 200), anchor=anchor)
    d.text((x, y), text, font=font, fill=(255, 255, 255), anchor=anchor,
           stroke_width=stroke, stroke_fill=(0, 0, 0, 160 if stroke == 1 else 230))


def focus_crop(focus, s, e, src_size, pic_h):
    """ffmpeg crop that jumps to each shot's centre_x at its time (t = seconds since s)."""
    sw, sh = src_size
    cw = round(sh * W / pic_h / 2) * 2
    left = lambda cx: min(max(round(cx - cw / 2), 0), sw - cw)  # noqa: E731
    before = [f for f in focus if f[0] <= s + 0.05]
    expr = str(left(before[-1][1]))
    for ft, cx in focus:
        if s + 0.05 < ft < e:
            # 0.03 s early: lands between the last frame of a shot and the first of the next
            expr = f"if(gte(t,{ft - s - 0.03:.3f}),{left(cx)},{expr})"
    return f"crop={cw}:{sh}:x='{expr}':y=0"


def build(cfg, src, out, work):
    os.makedirs(work, exist_ok=True)
    segs = cfg["SEGMENTS"]
    offs, t = [], 0.0
    for s, e in segs:
        offs.append(t)
        t += e - s
    total = t

    def to_out(x):
        for (s, e), o in zip(segs, offs):
            if s - 1e-3 <= x < e + 1e-3:
                return o + (x - s)
        return None

    pic_h = cfg.get("PIC_H", 1134)
    vid_y = (H - pic_h) // 2
    sub_y = vid_y + pic_h - cfg.get("SUB_MARGIN", 214)  # baseline of the last subtitle line

    clean = src
    if cfg.get("BURNED_SUBS"):
        clean = os.path.join(work, "clean.mp4")
        if not os.path.exists(clean):
            remove_burned_subs(src, clean, *cfg["BURNED_SUBS"])

    # subtitle events in output time
    lines = cfg["LINES"]
    events = []
    for i, (text, starts) in enumerate(lines):
        a = to_out(starts[0])
        if a is None:
            continue
        nxt = lines[i + 1][1][0] if i + 1 < len(lines) else starts[-1] + LINE_HOLD
        seg_end = next(e for s, e in segs if s - 1e-3 <= starts[0] < e + 1e-3)
        b = a + min(nxt, starts[-1] + LINE_HOLD, seg_end) - starts[0]
        events.append((a, b, text))

    sub_font = ImageFont.truetype(FONT_SUB, SUB_SIZE)
    label = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_text(ImageDraw.Draw(label), (36, vid_y - 26), cfg["LABEL"],
              ImageFont.truetype(FONT_LABEL, 50), "ls")

    cuts = sorted({0.0, total, *[x for a, b, _ in events for x in (a, b)]})
    concat = ["ffconcat version 1.0"]
    for k, (a, b) in enumerate(zip(cuts, cuts[1:])):
        if b - a < 1e-3:
            continue
        mid = (a + b) / 2
        im = label.copy()
        for ea, eb, text in events:
            if ea <= mid < eb:
                d = ImageDraw.Draw(im)
                rows = wrap(text, sub_font, W - 160)
                for r, row in enumerate(rows):
                    draw_text(d, (W / 2, sub_y - (len(rows) - 1 - r) * SUB_SIZE * 1.18), row,
                              sub_font, "ms", cfg.get("SUB_STROKE", 1))
                break
        p = os.path.join(work, f"ov{k:04d}.png")
        im.save(p)
        concat += [f"file '{os.path.abspath(p)}'", f"duration {b - a:.4f}"]
    concat.append(f"file '{os.path.abspath(p)}'")
    ov_list = os.path.join(work, "overlay.ffconcat")
    with open(ov_list, "w") as f:
        f.write("\n".join(concat) + "\n")

    picture = cfg.get("PICTURE")
    focus = cfg.get("FOCUS")
    fps = cfg.get("FPS", FPS)
    pan = cfg["AUDIO_PAN"] + "," if cfg.get("AUDIO_PAN") else ""
    fc = []
    for i, (s, e) in enumerate(segs):
        if focus:
            # each segment is its own seeked input, so t is seconds since s
            fc.append(f"[{i}:v]{focus_crop(focus, s, e, cfg['SRC_SIZE'], pic_h)},"
                      f"setpts=PTS-STARTPTS,fps={fps},"
                      f"scale={W}:{pic_h}:flags=lanczos,unsharp=5:5:0.5:5:5:0.0,setsar=1[v{i}]")
            fc.append(f"[{i}:a]{pan}asetpts=PTS-STARTPTS,"
                      f"afade=t=in:d=0.02,afade=t=out:st={e - s - 0.03:.3f}:d=0.03[a{i}]")
            continue
        crop = f"crop={picture}," if picture else ""
        fc.append(f"[0:v]trim={s}:{e},setpts=PTS-STARTPTS,fps={fps},{crop}"
                  f"scale={W}:{pic_h}:flags=lanczos,unsharp=5:5:0.5:5:5:0.0,setsar=1[v{i}]")
        fc.append(f"[1:a]atrim={s}:{e},asetpts=PTS-STARTPTS,"
                  f"afade=t=in:d=0.02,afade=t=out:st={e - s - 0.03:.3f}:d=0.03[a{i}]")
    n = len(segs)
    fc.append("".join(f"[v{i}][a{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[pic][dlg]")
    fc.append(f"[pic]pad={W}:{H}:0:{vid_y}:black[base]")
    if focus:
        inputs = [x for s, e in segs for x in ("-ss", f"{s}", "-t", f"{e - s:.3f}", "-i", src)]
        ov_idx = n
    else:
        inputs = ["-i", clean, "-i", src]
        ov_idx = 2
    fc.append(f"[{ov_idx}:v]format=rgba[ov]")
    fc.append("[base][ov]overlay=0:0:eof_action=repeat,format=yuv420p[vout]")
    fc.append("[dlg]loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[aout]")
    graph = os.path.join(work, "graph.txt")
    with open(graph, "w") as f:
        f.write(";\n".join(fc))
    cmd = ["ffmpeg", "-y", "-v", "error", *inputs,
           "-f", "concat", "-safe", "0", "-i", ov_list,
           "-filter_complex_script", graph, "-map", "[vout]", "-map", "[aout]",
           "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-profile:v", "high",
           "-r", str(fps), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
           "-t", f"{total:.3f}", out]
    subprocess.run(cmd, check=True)
    print(f"done: {out}  ({total:.1f}s)")


def main(cfg):
    """Entry point for a short's build.py: python3 build.py SOURCE.mp4 OUTPUT.mp4 [WORKDIR]"""
    src, out = sys.argv[1], sys.argv[2]
    work = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(out)), "_work")
    build(cfg, src, out, work)
