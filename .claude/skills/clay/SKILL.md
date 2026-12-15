---
name: clay
description: Make vertical 9:16 3D clay stop-motion "Did you know…?" curiosity Shorts — a plasticine character, chunky clay letters that drop and pop in, a macro "how it works" shot, a payoff end card, shot on twos with hand-jitter, music and pop SFX — built procedurally with Blender (bpy) and rendered with Cycles. Use when the user types /clay or asks for a claymation, stop-motion, clay or plasticine-style curiosity/fact/explainer short or animation, in English or Portuguese (claymation, stop motion, massinha, animação de curiosidade, "você sabia?").
---

# Clay stop-motion curiosity Shorts

Produces a 1080×1920, ~30 s MP4 like the reference short *"Did you know you can grow dreads naturally?"*: everything is code. A clay character on a paper cyclorama reacts to clay captions, the camera zooms into a macro set that shows the mechanism, a time/consequence beat follows and an end card names the thing.

The working reference is `scripts/template_dreads.py` (≈950 lines, runs as-is). **Every new video = copy the template and edit it**; never start from scratch. Its sections:

| Section | What it holds | Reuse as-is? |
|---|---|---|
| helpers, materials (`clay()`), meshes (`blob`, `rounded_box`, `cyclorama`, `curve_obj`) | the clay look | yes |
| `letter`, `Caption` | camera-parented clay letters, `drop`/`pop` styles, auto-fit width | yes |
| `Character` | head, face, eyes/blink/wink, brows, mouth (smile / O), noodle arms, hair cap + growable dreads | yes; restyle colours/hair |
| `Strands`, `Calendar` | topic-specific props (macro set, month counter) | **replace for the new topic** |
| `month_state`, `char_state`, `camera_state` | the timeline: expression, arms, camera per second | **rewrite** |
| `build()` caption list, `pose()` | scene assembly, which captions when | **rewrite captions** |
| `synth_audio` | marimba loop + pops/whooshes/thocks synced to captions | yes (update SFX times) |
| `main` | `--preview`, `--times`, `--frames A:B`, `--encode-only`, resume | yes |

## Workflow

1. **Brief** (ask only what you can't infer): topic, caption language (EN or PT — write captions in the language the user writes in unless told), length (default 30 s). Don't ask about style; this skill *is* the style.
2. **Check the facts.** Search the web for the claim and any numbers. Captions must be true and hedged where needed ("~100 hairs a day", "any hair type can lock"). Never ship a made-up number.
3. **Beat sheet** — five beats, ~30 s (adjust times, keep the shape):
   | Beat | Time | Content |
   |---|---|---|
   | Hook | 0–4 s | "DID YOU / KNOW?" letters `drop` in; character looks up |
   | Claim | 4–8.5 s | the surprising fact in ≤3 lines, character reacts (O-mouth, big eyes, arms out); a visible change starts |
   | How | 8.5–20.5 s | camera dives in → macro set (other cyclorama colour) shows the mechanism in 2–3 caption steps |
   | Time / consequence | 21–26 s | back to character; a prop counts progress (calendar, counter, thermometer…) |
   | Payoff | 26–30 s | name of the thing big + small "a.k.a." line; wave + wink, bouncy idle |
   Captions: ≤ 4 words per line, 2–3 lines, each block on screen ≥ 2.5 s, one key word in yellow/coral. Main-set captions sit at the top (`y_top≈1.8`), macro-set captions at the bottom (`y_top≈-0.8`) so they don't cover the subject.
4. **Write the script**: copy `scripts/template_dreads.py` to the project (e.g. `<topic>/make_animation.py`), then
   - replace `Strands`/`Calendar` with the topic's props, built only from `blob`, `rounded_box`, `curve_obj` (+`set_spline` per frame), `letter` — that keeps the clay look;
   - rewrite `CAPS` in `build()`, `char_state`, `camera_state`, `MONTHS`-style step tables and the SFX times in `synth_audio`;
   - pick palette constants (backdrop + skin/hair/shirt). Keep contrast: cream/yellow letters on teal, plum/coral letters on pink.
   - All motion is computed in `pose(t, frame)` from the time `t` — no keyframes. Use `jit(key, frame, amp)` for boil on anything you add.
5. **Look before rendering**: `--preview --times <one time per beat>` (≈15 s/still), hstack them into a contact sheet with ffmpeg and Read it. Check: captions readable and not clipped, nothing covering the face, props inside the frame, letters not overlapping. Fix, re-check. Then one full-res still (`--times X`) to confirm the look.
6. **Render** (see budget below), **encode**, make a copy under 30 MB if needed, **deliver** with `SendUserFile`, and commit/push the script (outputs are gitignored and the container can be wiped — deliver the MP4 the moment it exists).

## Setup and render budget

```bash
bash <skill>/scripts/setup.sh            # venv at ~/.clay-venv with bpy (Blender as a module), numpy, pillow; needs ffmpeg
~/.clay-venv/bin/python make_animation.py --preview --times 2,6,14,19,24,28   # review stills
~/.clay-venv/bin/python make_animation.py --frames 0:180 --no-encode          # chunk 1
~/.clay-venv/bin/python make_animation.py --frames 180:360 --no-encode        # chunk 2
~/.clay-venv/bin/python make_animation.py --encode-only                       # audio + MP4
```

- Output goes to `$CLAY_OUT` or `./output/<script name>/` (frames, `audio.wav`, MP4).
- Defaults: render at 67 % (720×1280), 10 samples + OpenImageDenoise, upscaled with lanczos on encode, plus grain + vignette. On 4 CPU cores ≈ 22 s/frame → 360 frames ≈ 2.2 h. Full 1080p at 24 samples was ≈110 s/frame (11 h) with no visible gain under the grain — don't.
- **Background tasks die at 2 h.** Render in chunks of ≤ 250 frames (`--frames A:B`, each its own background task); finished frames are skipped, so a killed run just resumes. Check a half-written last PNG (open it with PIL) before resuming.
- Final file is ~100 MB at crf 18. For chat delivery re-encode at crf 21 (≈28 MB) and offer crf 26 (≈5 MB) for phones; the upload limit is 30 MB.
- Tell the user the honest ETA up front and send one finished frame early so they see the look.

## Rules that keep the look right

Read `references/lessons.md` before changing the engine; it lists the pitfalls that already cost a render (bpy import order, text spacing, text shadows, AgX look, face-covering hair, crown hair sticking up, clipped props, camera framing numbers).

- 12 poses/s, each held 2 frames at 24 fps. Never interpolate to 24 — the stepping *is* the style.
- Every object, the camera and the key/fill light energy get a fresh tiny random offset each pose (`jit`, ±0.004–0.012 units, ±1.5°, ±3.5 % light).
- Clay materials only (`clay()`): blotchy colour + lumps + thumb dents. No glossy, no emission, no glass.
- Letters are 3D clay too, parented to the camera at `CAP_D = 6`, `visible_shadow = False`, a fixed random tilt of ±4° each.
- Transitions are physical: dolly + lens 50→70 mm into the subject over 6 poses, cut, settle out. No crossfades.
- Sound is quiet under-music so the user can add a voice-over; mention that they can.
