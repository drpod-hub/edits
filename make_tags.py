#!/usr/bin/env python3
"""Render a "WHAT SONG DO YOU HEAR? (from these producer tags)" short.

Five rows: PRODUCER on the left, SONG I HEAR on the right. In each segment
the producer's name pops in as the tag plays, then the song name pops in
`song_delay` seconds later while the song keeps playing over its clip.

Usage:  python3 make_tags.py tags_config.json
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw

from make_video import H, ROOT, W, build_segment, hex_rgb, load_cover, paste_centered, resolve, run, text_runs
from make_review import POP_IN, anton, lilita, pop

HANDLE_Y = 175
TITLE_CY = 270
TITLE_BOX_W, TITLE_BOX_H = 900, 100
SUB_Y = 345
HEAD_Y = 420
ROW_TOP = 535
ROW_PITCH = 220
NUM_X = W // 2          # centre of the number column
LEFT_CX = 280           # centre of the producer column
RIGHT_CX = 800          # centre of the song column

WHITE = (255, 255, 255)
GREEN = (52, 255, 40)
YELLOW = (255, 214, 10)
SKY = (110, 170, 255)


def centred(img, pad, cx):
    """x of the left edge so that img's text is centred on cx."""
    return cx - (img.width - 2 * pad) / 2


class TagsOverlay:
    def __init__(self, cfg):
        base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        if cfg.get("handle"):
            h, _ = text_runs([(cfg["handle"], WHITE)], lilita(34), stroke=2, shadow=4)
            paste_centered(base, h, W / 2, HANDLE_Y)
        ImageDraw.Draw(base).rounded_rectangle(
            [W / 2 - TITLE_BOX_W / 2, TITLE_CY - TITLE_BOX_H / 2, W / 2 + TITLE_BOX_W / 2, TITLE_CY + TITLE_BOX_H / 2],
            TITLE_BOX_H // 2, fill=WHITE)
        tf = lilita(68)
        while tf.getlength(cfg["title"]) > TITLE_BOX_W - 60:
            tf = lilita(tf.size - 2)
        t, _ = text_runs([(cfg["title"], GREEN)], tf, stroke=4, shadow=3)
        paste_centered(base, t, W / 2, TITLE_CY + 2)
        sub, _ = text_runs([(cfg["subtitle"], SKY)], lilita(32), stroke=2, shadow=3)
        paste_centered(base, sub, W / 2, SUB_Y)
        for label, cx in (("PRODUCER", LEFT_CX), ("SONG I HEAR", RIGHT_CX)):
            im, _ = text_runs([(label, YELLOW)], lilita(52), stroke=3, shadow=5)
            paste_centered(base, im, cx, HEAD_Y)
            ImageDraw.Draw(base).rectangle([cx - im.width / 2 + 20, HEAD_Y + 30, cx + im.width / 2 - 20, HEAD_Y + 35], fill=(20, 20, 20))

        num_font = lilita(78)
        self.slots = []  # per row: (producer slot, song slot); slot = (x, cy, img, pad)
        for i, r in enumerate(cfg["rows"]):
            cy = ROW_TOP + i * ROW_PITCH
            n, _ = text_runs([(f"{i + 1}.", WHITE)], num_font, stroke=4, shadow=6)
            paste_centered(base, n, NUM_X, cy)
            col = hex_rgb(r.get("color", "#ffffff"))
            slots = []
            for text, cx in ((r["producer"], LEFT_CX), (r["song"], RIGHT_CX)):
                f = lilita(56)
                while f.getlength(text) > 400 and f.size > 28:
                    f = lilita(f.size - 1)
                im, pad = text_runs([(text, col)], f, stroke=4, shadow=6)
                slots.append((centred(im, pad, cx), cy, im, pad))
            self.slots.append(slots)
        self.base = base
        self._static = {}

    def static(self, rows, with_song):
        key = (rows, with_song)
        if key not in self._static:
            img = self.base.copy()
            for i in range(rows):
                for j, (x, cy, im, pad) in enumerate(self.slots[i]):
                    if j == 1 and i == rows - 1 and not with_song:
                        continue
                    img.alpha_composite(im, (int(x - pad), int(cy - im.height / 2)))
            self._static[key] = img
        return self._static[key]

    def frame(self, seg, t, song_delay):
        """Return (image, cache_key or None if animating)."""
        if t < POP_IN:  # producer popping in
            img = self.static(seg, True).copy()
            x, cy, im, pad = self.slots[seg][0]
            pim, pos = pop(im, x, cy, pad, t)
            img.alpha_composite(pim, pos)
            return img, None
        if t < song_delay:
            return self.static(seg + 1, False), (seg + 1, False)
        if t < song_delay + POP_IN:
            img = self.static(seg + 1, False).copy()
            x, cy, im, pad = self.slots[seg][1]
            pim, pos = pop(im, x, cy, pad, t - song_delay)
            img.alpha_composite(pim, pos)
            return img, None
        return self.static(seg + 1, True), (seg + 1, True)


def main():
    cfg_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "tags_config.json")
    with open(cfg_path) as f:
        cfg = json.load(f)
    fps, dur = cfg["fps"], cfg["segment_seconds"]
    delay = cfg.get("song_delay", 1.6)
    out = os.path.join(ROOT, cfg["output"])
    os.makedirs(os.path.dirname(out), exist_ok=True)

    tmp = tempfile.mkdtemp(prefix="tags_")
    try:
        print("Building background segments…")
        segs = []
        for i, r in enumerate(cfg["rows"]):
            cover = load_cover(r) if resolve(r.get("cover")) else Image.new("RGB", (800, 800), (18, 16, 24))
            segs.append(build_segment(i, r, cover, cfg, tmp))
        lst = os.path.join(tmp, "list.txt")
        with open(lst, "w") as f:
            f.writelines(f"file '{p}'\n" for p in segs)
        bg = os.path.join(tmp, "bg.mp4")
        run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", bg])

        print("Rendering overlay + compositing…")
        ov = TagsOverlay(cfg)
        per = int(round(dur * fps))
        enc = subprocess.Popen(
            ["ffmpeg", "-y", "-v", "error", "-i", bg,
             "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
             "-filter_complex", "[0:v][1:v]overlay=0:0:format=auto,format=yuv420p[v]",
             "-map", "[v]", "-map", "0:a", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
             "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", out],
            stdin=subprocess.PIPE)
        cache = {}
        for k in range(per * len(cfg["rows"])):
            seg, j = divmod(k, per)
            img, key = ov.frame(seg, j / fps, delay)
            if key is None:
                enc.stdin.write(img.tobytes())
            else:
                if key not in cache:
                    cache[key] = img.tobytes()
                enc.stdin.write(cache[key])
        enc.stdin.close()
        if enc.wait():
            sys.exit("final encode failed")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("Done ->", out)


if __name__ == "__main__":
    main()
