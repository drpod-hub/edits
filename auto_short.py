#!/usr/bin/env python3
"""Turn any horizontal video into a vertical YouTube Short, automatically.

The video is analysed at low resolution (scene cuts, motion, loudness,
colour, brightness), the strongest moment becomes the hook, the best moment
of each other shot is kept in story order, every clip is framed on where the
action is, and the edit is rendered with clash_short/make_short.py.

Usage:
  python auto_short.py                      # every video in entrada/ -> prontos/
  python auto_short.py video.mp4 [...]      # just these videos
Options:
  --titulo "TEXTO"     header shown at the top (default: from the file name)
  --gancho "TEXTO"     caption on the opening hook
  --legendas "A|B|C"   captions spread over the clips, in order
  --final "TEXTO"      caption on the last clip
  --musica arquivo     background music (your own, rights-cleared track)
  --duracao 35         target length in seconds
  --idioma pt|en       language of the default captions
Words between *asterisks* are highlighted in yellow; | breaks a line.

Every render also writes <name>_edit.json next to the video: tweak it and
re-render with  python clash_short/make_short.py prontos/<name>_edit.json
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "clash_short"))
import make_short  # noqa: E402

AF = 5                  # analysis samples per second
AW, AH = 64, 36         # analysis frame size
MAX_CLIP = 2.4          # longest clip, seconds
MIN_CLIP = 0.8          # shortest clip worth keeping
HOOK_MAX = 2.0
VIDEO_EXT = (".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v")

DEFAULTS = {
    "pt": {"hook": "ESPERA O *FINAL*...", "mid": "*OLHA ISSO*", "end": "COMENTA O QUE *ACHOU*"},
    "en": {"hook": "WAIT FOR *IT*...", "mid": "*LOOK AT THIS*", "end": "COMMENT *BELOW*"},
}


# --------------------------------------------------------------------------
# Analysis
# --------------------------------------------------------------------------
def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        sys.exit(f"Não consegui ler o vídeo: {path}")


def analyse_video(path):
    """Per-sample stats at AF fps: luma frames (n, AH, AW) and colour histograms."""
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf",
                        f"fps={AF},scale={AW}:{AH}:flags=area,format=rgb24", "-f", "rawvideo", "-"],
                       capture_output=True)
    rgb = np.frombuffer(p.stdout, np.uint8)
    n = len(rgb) // (AW * AH * 3)
    rgb = rgb[:n * AW * AH * 3].reshape(n, AH, AW, 3).astype(np.float32) / 255
    luma = rgb @ np.array([0.299, 0.587, 0.114], np.float32)
    sat = (rgb.max(-1) - rgb.min(-1)).mean((1, 2))
    q = np.minimum((rgb * 6).astype(np.int32), 5)          # 6x6x6 colour bins
    codes = (q[..., 0] * 36 + q[..., 1] * 6 + q[..., 2]).reshape(n, -1)
    hist = np.stack([np.bincount(c, minlength=216) for c in codes]).astype(np.float32) / codes.shape[1]
    return luma, sat, hist


def analyse_audio(path, n):
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", "8000",
                        "-f", "s16le", "-"], capture_output=True)
    pcm = np.frombuffer(p.stdout, np.int16).astype(np.float32) / 32768
    win = 8000 // AF
    if len(pcm) < win:
        return np.full(n, -60.0, np.float32)
    m = len(pcm) // win
    rms = np.sqrt((pcm[:m * win].reshape(m, win) ** 2).mean(1) + 1e-9)
    db = 20 * np.log10(rms)
    out = np.full(n, -60.0, np.float32)
    out[:min(n, m)] = db[:n]
    return out


def z(x):
    s = x.std()
    return (x - np.median(x)) / (s if s > 1e-6 else 1)


def score_samples(luma, sat, hist, audio_db):
    n = len(luma)
    diff = np.zeros(n, np.float32)
    diff[1:] = np.abs(luma[1:] - luma[:-1]).mean((1, 2))
    hdist = np.zeros(n, np.float32)
    hdist[1:] = np.abs(hist[1:] - hist[:-1]).sum(1)
    cut = (hdist > 0.55) | (diff > 0.22)
    cut[0] = True

    motion = diff.copy()
    motion[cut] = np.median(diff)                         # a cut is not motion
    motion = np.convolve(motion, np.ones(3) / 3, "same")
    bright = luma.mean((1, 2))
    detail = luma.std((1, 2))
    score = 1.0 * z(motion) + 0.8 * z(audio_db) + 0.4 * z(sat) + 0.3 * z(detail)
    score -= 3.0 * ((bright < 0.07) | (bright > 0.94))    # black / white frames
    score -= 2.0 * (detail < 0.035)                       # flat frames, fades
    return score, cut, diff


def shots_from_cuts(cut):
    idx = list(np.flatnonzero(cut)) + [len(cut)]
    return [(a, b) for a, b in zip(idx[:-1], idx[1:]) if b > a]


def best_window(score, a, b, length):
    """Start sample of the best-scoring `length`-sample window in [a, b)."""
    if b - a <= length:
        return a
    sums = np.convolve(score[a:b], np.ones(length), "valid")
    return a + int(sums.argmax())


def candidates(score, shots):
    out = []
    for a, b in shots:
        a2, b2 = a + 1, b - 1                             # stay clear of the cuts
        avail = (b2 - a2) / AF
        if avail < MIN_CLIP:
            continue
        L = int(round(min(MAX_CLIP, avail) * AF))
        s = best_window(score, a2, b2, L)
        out.append({"a": s, "b": s + L, "score": float(score[s:s + L].mean())})
        if avail > 3 * MAX_CLIP:                          # long shot: a second moment
            gap = int(AF * 1.0)
            for lo, hi in ((a2, s - gap), (s + L + gap, b2)):
                if hi - lo >= L:
                    s2 = best_window(score, lo, hi, L)
                    out.append({"a": s2, "b": s2 + L, "score": float(score[s2:s2 + L].mean()) - 0.15})
    return out


def framing(luma, a, b):
    """Horizontal centre of the action, and whether it is too spread for a square crop."""
    seg = luma[a:b + 1]
    if len(seg) > 1:
        act = np.abs(seg[1:] - seg[:-1]).sum((0, 1))
    else:
        act = np.zeros(AW, np.float32)
    if act.sum() < 0.5:                                   # little motion: use detail instead
        gx = np.abs(np.diff(seg, axis=2)).sum((0, 1))
        act = np.concatenate([gx, gx[-1:]])
    act = np.convolve(act, np.ones(5) / 5, "same") + 1e-6
    xs = (np.arange(AW) + 0.5) / AW
    cx = float((act * xs).sum() / act.sum())
    spread = float(np.sqrt((act * (xs - cx) ** 2).sum() / act.sum()))

    def half_cx(part):
        if len(part) < 2:
            return cx
        h = np.convolve(np.abs(part[1:] - part[:-1]).sum((0, 1)), np.ones(5) / 5, "same") + 1e-6
        return float((h * xs).sum() / h.sum())
    mid = len(seg) // 2
    c0, c1 = half_cx(seg[:mid + 1]), half_cx(seg[mid:])
    return cx, spread, (c0, c1)


# --------------------------------------------------------------------------
# Edit decision list
# --------------------------------------------------------------------------
def title_from_name(path):
    name = os.path.splitext(os.path.basename(path))[0]
    name = re.sub(r"YTDown\.com_YouTube_Media_[A-Za-z0-9_-]{11}_", "", name)
    name = re.sub(r"\b(\d{3,4}p|h264|h265|x264|hevc|\d{3})\b", " ", name, flags=re.I)
    name = re.sub(r"[_\-.]+", " ", name)
    words = [w for w in name.split() if w]
    words = words[:4] if words else ["ASSISTA"]
    words[-1] = f"*{words[-1]}*"
    return " ".join(words).upper()


def build_edl(src, opts):
    dur = probe(src)
    print(f"Analisando {os.path.basename(src)} ({dur:.0f}s)…")
    luma, sat, hist = analyse_video(src)
    audio_db = analyse_audio(src, len(luma))
    score, cut, diff = score_samples(luma, sat, hist, audio_db)
    shots = shots_from_cuts(cut)
    cands = candidates(score, shots)
    if not cands:
        sys.exit("Não encontrei trechos utilizáveis nesse vídeo.")

    target = min(opts.duracao, max(10.0, dur * 0.6))
    cands.sort(key=lambda c: -c["score"])
    hook = dict(cands[0])
    hook["b"] = min(hook["b"], hook["a"] + int(HOOK_MAX * AF))
    picked, total = [], (hook["b"] - hook["a"]) / AF
    for c in cands[1:]:
        if total >= target:
            break
        if any(c["a"] < p["b"] and p["a"] < c["b"] for p in picked + [hook]):
            continue
        picked.append(c)
        total += (c["b"] - c["a"]) / AF
    picked.sort(key=lambda c: c["a"])
    order = [hook] + picked

    # shake on the hook and on the clips that start on the loudest hits
    jumps = [float(audio_db[c["a"]:c["b"]].max() - np.median(audio_db)) for c in order]
    loud = set(np.argsort(jumps)[-3:]) | {0}

    d = DEFAULTS[opts.idioma]
    captions = [None] * len(order)
    captions[0] = opts.gancho or d["hook"]
    captions[-1] = opts.final or d["end"]
    if opts.legendas:
        mids = [t.strip() for t in opts.legendas.split("|") if t.strip()]
        slots = list(range(1, len(order) - 1))
        mids = mids[:len(slots)]
        for k, text in enumerate(mids):  # spread evenly over the middle clips
            pos = round(k * (len(slots) - 1) / (len(mids) - 1)) if len(mids) > 1 else len(slots) // 2
            captions[slots[pos]] = text
    elif len(order) > 4:
        captions[int(len(order) * 0.6)] = d["mid"]

    clips = []
    for i, c in enumerate(order):
        cx, spread, (c0, c1) = framing(luma, c["a"], c["b"])
        wide = spread > 0.27
        clip = {"chapter": "hook" if i == 0 else "main",
                "src": round(c["a"] / AF, 2), "dur": round((c["b"] - c["a"]) / AF, 2),
                "mode": "wide" if wide else "square",
                "cx": round(cx, 3) if wide or abs(c1 - c0) < 0.08 else [round(c0, 3), round(c1, 3)],
                "zoom": 1.08 if wide else 1.0}
        if i in loud:
            clip["shake"] = True
        if captions[i]:
            clip["caption"] = captions[i]
        clips.append(clip)

    title = opts.titulo or title_from_name(src)
    edl = {"source": os.path.abspath(src), "fps": 30,
           "sharpen": make_short.probe_size(src)[1] < 900,   # only upscaled sources
           "chapters": {"hook": {"header": title, "badge": None},
                        "main": {"header": title, "badge": None}},
           "clips": clips}
    if opts.musica:
        edl["music"] = os.path.abspath(opts.musica)
    print(f"  {len(shots)} cenas, {len(clips)} trechos escolhidos, {sum(c['dur'] for c in clips):.1f}s")
    return edl


# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Gera Shorts verticais automaticamente.")
    ap.add_argument("videos", nargs="*")
    ap.add_argument("--titulo")
    ap.add_argument("--gancho")
    ap.add_argument("--legendas")
    ap.add_argument("--final")
    ap.add_argument("--musica")
    ap.add_argument("--duracao", type=float, default=35.0)
    ap.add_argument("--idioma", choices=("pt", "en"), default="pt")
    ap.add_argument("--saida", default=os.path.join(ROOT, "prontos"))
    opts = ap.parse_args()

    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"'{tool}' não encontrado. Instale o ffmpeg e coloque-o no PATH.")
    if opts.musica and not os.path.exists(opts.musica):
        sys.exit(f"Música não encontrada: {opts.musica}")

    videos = opts.videos
    batch = not videos
    if batch:
        inbox = os.path.join(ROOT, "entrada")
        os.makedirs(inbox, exist_ok=True)
        videos = sorted(os.path.join(inbox, f) for f in os.listdir(inbox)
                        if f.lower().endswith(VIDEO_EXT))
        if not videos:
            sys.exit(f"Coloque os vídeos na pasta {inbox} e rode de novo.")
    os.makedirs(opts.saida, exist_ok=True)

    for src in videos:
        if not os.path.exists(src):
            print(f"! não encontrado: {src}")
            continue
        name = os.path.splitext(os.path.basename(src))[0]
        out = os.path.join(opts.saida, f"{name}_short.mp4")
        if batch and os.path.exists(out):
            print(f"= já pronto: {os.path.basename(out)}")
            continue
        edl = build_edl(src, opts)
        edl["output"] = out
        with open(os.path.join(opts.saida, f"{name}_edit.json"), "w", encoding="utf-8") as f:
            json.dump(edl, f, ensure_ascii=False, indent=1)
        make_short.render(edl, src, out)


if __name__ == "__main__":
    main()
