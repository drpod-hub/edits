"""Karaoke-caption style for vertical Shorts (1080x1920): a second look next to shortkit.py.

Cinematic and dialogue-led: black canvas, the picture full-width in the middle with
a slow push-in on every shot, a fixed title above it, and big word-by-word
captions where the word being spoken lights up. No meme stickers. A dip to black
separates the cold-open hook from the story, and an end card asks a question.

Config names a short's build.py must define:
  SEGMENTS  [(src_start, src_end)], first entry is the cold-open hook; cut each
            shot as its own segment so the push-in restarts on every cut
  LINES     [(text, [word start times in source seconds])], one time per word
  TITLE     fixed title above the picture, *word* = highlighted, "\\n" = line break
  END_CARD  (text, src_start) replaces the title from that time to the end
Optional: PICTURE (crop of the source that holds the picture, "w:h:x:y"),
  SUB_BAND (y0, y1) rows of the output picture to blur, to hide burned-in subtitles,
  BOOMS [src_time], CAPTION_Y (centre of the captions, default the band centre).
"""
import os
import re
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

import shortkit
from shortkit import WHITE, YELLOW, draw_lines

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_CAP = os.path.join(HERE, "fonts", "Montserrat-Black.ttf")

W, H = 1080, 1920
FPS = 25
MAX_WORDS = 3  # words per caption card


def _seg_offsets(segments):
    offs, t = [], 0.0
    for s, e in segments:
        offs.append(t)
        t += e - s
    return offs, t


class Timeline:
    def __init__(self, segments):
        self.segments = segments
        self.offs, self.total = _seg_offsets(segments)

    def to_out(self, t, story=True):
        """Map a source time to output time; story segments win over the hook."""
        idxs = range(1, len(self.segments)) if story else [0]
        for i in idxs:
            s, e = self.segments[i]
            if s - 1e-3 <= t < e + 1e-3:
                return self.offs[i] + (t - s)
        return None


# ---------------------------------------------------------------- captions

def caption_cards(lines):
    """Split lines into cards of <= MAX_WORDS words, breaking after punctuation.
    Returns [(words, starts)]."""
    cards = []
    for text, starts in lines:
        words = text.split()
        assert len(words) == len(starts), text
        cur_w, cur_t = [], []
        for w, t in zip(words, starts):
            cur_w.append(w)
            cur_t.append(t)
            if len(cur_w) == MAX_WORDS or re.search(r"[.,?!]$", w):
                cards.append((cur_w, cur_t))
                cur_w, cur_t = [], []
        if cur_w:
            cards.append((cur_w, cur_t))
    return cards


def render_caption(im, words, active, cy, size=74):
    """Draw a caption card centred on cy, the active word yellow and bigger."""
    words = [w.upper() for w in words]
    font = ImageFont.truetype(FONT_CAP, size)
    big = ImageFont.truetype(FONT_CAP, int(size * 1.14))
    space = font.getlength(" ")
    widths = [(big if i == active else font).getlength(w) for i, w in enumerate(words)]
    # wrap to at most two lines
    lines, cur, cur_w = [], [], 0
    for i, wd in enumerate(widths):
        if cur and cur_w + space + wd > W - 110:
            lines.append(cur)
            cur, cur_w = [], 0
        cur_w += (space if cur else 0) + wd
        cur.append(i)
    lines.append(cur)
    d = ImageDraw.Draw(im)
    lh = size * 1.2
    y = cy - lh * len(lines) / 2
    for ln in lines:
        lw = sum(widths[i] for i in ln) + space * (len(ln) - 1)
        x = W / 2 - lw / 2
        for i in ln:
            f = big if i == active else font
            col = YELLOW if i == active else WHITE
            dy = -(size * 0.07) if i == active else 0
            d.text((x + 5, y + dy + 7), words[i], font=f, fill=(0, 0, 0, 170),
                   stroke_width=9, stroke_fill=(0, 0, 0, 170))
            d.text((x, y + dy), words[i], font=f, fill=col, stroke_width=9, stroke_fill=(0, 0, 0))
            x += widths[i] + space
        y += lh


def render_title(im, text, cy, size=80):
    font = ImageFont.truetype(FONT_CAP, size)
    lines = shortkit.wrap(text, font, size, W - 120)
    top = cy - (len(lines) * size * 1.12) / 2
    draw_lines(im, lines, FONT_CAP, size, W / 2, top, stroke=8)


# ---------------------------------------------------------------- build

def build(cfg, src, out, work):
    os.makedirs(work, exist_ok=True)
    segs = cfg["SEGMENTS"]
    tl = Timeline(segs)
    picture = cfg.get("PICTURE")
    band = cfg.get("SUB_BAND")
    pic_h = cfg.get("PIC_H", 1134)
    vid_y = (H - pic_h) // 2
    cap_y = cfg.get("CAPTION_Y", vid_y + (band[0] + band[1]) // 2 if band else vid_y + pic_h - 160)

    # caption events in output time: (start, end, words, active index)
    events = []
    cards = caption_cards(cfg["LINES"])
    for story in (False, True):
        for ci, (words, starts) in enumerate(cards):
            outs = [tl.to_out(t, story) for t in starts]
            if any(o is None for o in outs):
                continue
            nxt = cards[ci + 1][1][0] if ci + 1 < len(cards) else starts[-1] + 0.6
            card_end = tl.to_out(min(nxt, starts[-1] + 0.9), story)
            if card_end is None or card_end <= outs[-1]:
                card_end = outs[-1] + 0.45
            for wi, o in enumerate(outs):
                e = outs[wi + 1] if wi + 1 < len(outs) else card_end
                events.append((o, e, words, wi))
    events.sort()

    end_text, end_src = cfg["END_CARD"]
    end_t = tl.to_out(end_src)

    # Flatten every overlay into one PNG per interval, fed through the concat demuxer.
    cuts = {0.0, tl.total, end_t}
    for a, b, *_ in events:
        cuts.update((a, b))
    cuts = sorted(c for c in cuts if 0 <= c <= tl.total)
    title_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    render_title(title_layer, cfg["TITLE"], vid_y / 2 + 30)
    end_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    render_title(end_layer, end_text, vid_y / 2 + 30)

    concat = ["ffconcat version 1.0"]
    for k, (a, b) in enumerate(zip(cuts, cuts[1:])):
        if b - a < 1e-3:
            continue
        mid = (a + b) / 2
        im = end_layer.copy() if mid >= end_t else title_layer.copy()
        for ea, eb, words, wi in events:
            if ea <= mid < eb:
                render_caption(im, words, wi, cap_y)
                break
        p = os.path.join(work, f"ov{k:04d}.png")
        im.save(p)
        concat += [f"file '{os.path.abspath(p)}'", f"duration {b - a:.4f}"]
    concat.append(f"file '{os.path.abspath(p)}'")
    ov_list = os.path.join(work, "overlay.ffconcat")
    with open(ov_list, "w") as f:
        f.write("\n".join(concat) + "\n")

    fc = []
    for i, (s, e) in enumerate(segs):
        d = e - s
        zoom_in = i % 2 == 0
        z = f"(1+0.05*t/{d:.3f})" if zoom_in else f"(1.05-0.05*t/{d:.3f})"
        crop_src = f"crop={picture}," if picture else ""
        fc.append(f"[0:v]trim={s}:{e},setpts=PTS-STARTPTS,fps={FPS},{crop_src}"
                  f"scale={W}:{pic_h}:flags=lanczos,"
                  f"scale=w='trunc({W}*{z}/2)*2':h='trunc({pic_h}*{z}/2)*2':eval=frame:flags=bicubic,"
                  f"crop={W}:{pic_h},setsar=1[v{i}]")
        fade_v = ""
        if i == 0:
            fade_v = f",fade=t=out:st={d - 0.25:.3f}:d=0.25"
        elif i == 1:
            fade_v = ",fade=t=in:st=0:d=0.25"
        if fade_v:
            fc[-1] = fc[-1].replace(f"[v{i}]", f"{fade_v}[v{i}]")
        fc.append(f"[0:a]atrim={s}:{e},asetpts=PTS-STARTPTS,"
                  f"afade=t=in:d=0.02,afade=t=out:st={d - 0.03:.3f}:d=0.03[a{i}]")
    n = len(segs)
    fc.append("".join(f"[v{i}][a{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[pic][dlg]")
    grade = "unsharp=5:5:0.6:5:5:0.0,eq=contrast=1.06:saturation=1.12,vignette=PI/5"
    if band:
        y0, y1 = band
        fc.append(f"[pic]{grade},split[p1][p2]")
        fc.append(f"[p2]crop={W}:{y1 - y0}:0:{y0},boxblur=14:3,eq=brightness=-0.18[bandv]")
        fc.append(f"[p1][bandv]overlay=0:{y0}[picb]")
    else:
        fc.append(f"[pic]{grade}[picb]")
    fc.append(f"color=c=black:s={W}x{H}:r={FPS}:d={tl.total:.3f}[bg]")
    fc.append(f"[bg][picb]overlay=0:{vid_y}:shortest=1,noise=alls=5:allf=t[base]")
    fc.append("[1:v]format=rgba[ov]")
    fc.append("[base][ov]overlay=0:0:eof_action=repeat,format=yuv420p[vout]")

    booms = []
    for k, t in enumerate(cfg.get("BOOMS", [])):
        ot = tl.to_out(t)
        fc.append(f"aevalsrc='0.8*sin(2*PI*(46+40*exp(-12*t))*t)*exp(-3*t)':s=48000:d=1.2,"
                  f"aformat=channel_layouts=stereo,adelay={int(ot * 1000)}:all=1[boom{k}]")
        booms.append(f"[boom{k}]")
    fc.append("[dlg]aformat=sample_rates=48000:channel_layouts=stereo[dlg2]")
    fc.append(f"[dlg2]{''.join(booms)}amix=inputs={1 + len(booms)}:duration=first:normalize=0,"
              f"loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[aout]")

    graph = os.path.join(work, "graph.txt")
    with open(graph, "w") as f:
        f.write(";\n".join(fc))
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", src, "-f", "concat", "-safe", "0", "-i", ov_list,
           "-filter_complex_script", graph, "-map", "[vout]", "-map", "[aout]",
           "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-profile:v", "high",
           "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
           "-t", f"{tl.total:.3f}", out]
    subprocess.run(cmd, check=True)
    print(f"done: {out}  ({tl.total:.1f}s)")


def main(cfg):
    """Entry point for a short's build.py: python3 build.py SOURCE.mp4 OUTPUT.mp4 [WORKDIR]"""
    src, out = sys.argv[1], sys.argv[2]
    work = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(out)), "_work")
    build(cfg, src, out, work)
