#!/usr/bin/env python3
"""Render a "TOP 10 THIS WEEK" countdown (1080x1920).

A title block, then ten numbered rows (1 at the top). The songs are revealed
as a countdown, #10 first and #1 last: each one pops into its row while that
song's clip/audio plays behind it.

Usage:  python3 make_chart.py chart_config.json

Background/audio handling is shared with make_video.py.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw

from make_video import (H, ROOT, W, build_segment, font, hex_rgb, load_cover,
                        paste_centered, paste_left, resolve, run, text_runs)
from make_review import POP_IN, anton, pop

TITLE_Y = 250
SUB_Y = 330
ROW_TOP = 460           # centre y of row #1
ROW_PITCH = 128
RANK_X = 70             # left edge of the rank number
SONG_X = 215            # left edge of song/artist text
ARTIST_DY = 40          # artist line below the song line

WHITE = (255, 255, 255)
YELLOW = (255, 214, 10)
GREEN = (34, 230, 28)
# rank colours: gold, silver, bronze, then white
RANK_COLOURS = [(255, 204, 0), (210, 215, 225), (214, 140, 70)] + [WHITE] * 7


class ChartOverlay:
    def __init__(self, cfg):
        base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        tf = anton(92)
        while tf.getlength(cfg["title"]) > W - 80:
            tf = anton(tf.size - 2)
        title, _ = text_runs([(cfg["title"], YELLOW)], tf, stroke=4, shadow=8)
        paste_centered(base, title, W / 2, TITLE_Y)
        sub, _ = text_runs([(cfg["subtitle"], WHITE)], font("SemiBold", 34), stroke=2, shadow=6)
        paste_centered(base, sub, W / 2, SUB_Y)

        n = len(cfg["songs"])
        rank_font = anton(76)
        self.slots = {}  # rank -> (x, cy, img, pad)
        for i in range(n):
            rank = i + 1
            cy = ROW_TOP + i * ROW_PITCH
            rimg, rpad = text_runs([(f"#{rank}", RANK_COLOURS[i])], rank_font, stroke=3, shadow=6)
            paste_left(base, rimg, rpad, RANK_X, cy)

            s = cfg["songs"][i]
            sf = font("ExtraBold", 46)
            while sf.getlength(s["song"]) > W - SONG_X - 40 and sf.size > 26:
                sf = font("ExtraBold", sf.size - 1)
            song, spad = text_runs([(s["song"], hex_rgb(s.get("color", "#22e61c")))], sf, stroke=3, shadow=6)
            af = font("SemiBold", 30)
            while af.getlength(s["artist"]) > W - SONG_X - 40 and af.size > 20:
                af = font("SemiBold", af.size - 1)
            art, apad = text_runs([(s["artist"], WHITE)], af, stroke=2, shadow=5)
            # stack song + artist into one image so they pop in together
            pad = max(spad, apad)
            top = -song.height / 2 - 14
            bottom = ARTIST_DY + art.height / 2 - 14
            img = Image.new("RGBA", (int(max(song.width - spad, art.width - apad) + pad + 4),
                                     int(bottom - top)), (0, 0, 0, 0))
            img.alpha_composite(song, (pad - spad, int(-14 - song.height / 2 - top)))
            img.alpha_composite(art, (pad - apad, int(ARTIST_DY - 14 - art.height / 2 - top)))
            self.slots[rank] = (SONG_X, cy + (top + bottom) / 2 + 6, img, pad)
        self.base = base
        self.n = n
        self._static = {}

    def static(self, shown):
        """shown: number of songs revealed so far (from the bottom rank up)."""
        if shown not in self._static:
            img = self.base.copy()
            for rank in range(self.n, self.n - shown, -1):
                x, cy, simg, spad = self.slots[rank]
                paste_left(img, simg, spad, x, cy)
            self._static[shown] = img
        return self._static[shown]

    def frame(self, seg, t):
        if t >= POP_IN:
            return self.static(seg + 1)
        img = self.static(seg).copy()
        x, cy, simg, spad = self.slots[self.n - seg]
        im, pos = pop(simg, x, cy, spad, t)
        img.alpha_composite(im, pos)
        return img


def placeholder(tmp):
    img = Image.new("RGB", (800, 800))
    d = ImageDraw.Draw(img)
    for y in range(800):
        k = y / 800
        d.line([(0, y), (800, y)], fill=(int(25 + 20 * k), int(15 + 10 * k), int(35 + 30 * k)))
    return img


def main():
    cfg_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "chart_config.json")
    with open(cfg_path) as f:
        cfg = json.load(f)
    fps, dur = cfg["fps"], cfg["segment_seconds"]
    out = os.path.join(ROOT, cfg["output"])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    songs = cfg["songs"]
    order = list(reversed(songs))  # countdown: last rank plays first

    tmp = tempfile.mkdtemp(prefix="chart_")
    try:
        print("Building background segments…")
        segs = []
        for i, s in enumerate(order):
            cover = load_cover(s) if resolve(s.get("cover")) else placeholder(tmp)
            segs.append(build_segment(i, s, cover, cfg, tmp))
        lst = os.path.join(tmp, "list.txt")
        with open(lst, "w") as f:
            f.writelines(f"file '{p}'\n" for p in segs)
        bg = os.path.join(tmp, "bg.mp4")
        run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", bg])

        print("Rendering overlay + compositing…")
        overlay = ChartOverlay(cfg)
        per = int(round(dur * fps))
        enc = subprocess.Popen(
            ["ffmpeg", "-y", "-v", "error", "-i", bg,
             "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
             "-filter_complex", "[0:v][1:v]overlay=0:0:format=auto,format=yuv420p[v]",
             "-map", "[v]", "-map", "0:a", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
             "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", out],
            stdin=subprocess.PIPE)
        cache = {}
        for k in range(per * len(order)):
            seg, j = divmod(k, per)
            t = j / fps
            if t >= POP_IN:
                if seg not in cache:
                    cache[seg] = overlay.frame(seg, t).tobytes()
                enc.stdin.write(cache[seg])
            else:
                enc.stdin.write(overlay.frame(seg, t).tobytes())
        enc.stdin.close()
        if enc.wait():
            sys.exit("final encode failed")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("Done ->", out)


if __name__ == "__main__":
    main()
