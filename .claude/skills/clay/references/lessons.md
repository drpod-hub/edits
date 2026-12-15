# Lessons from the reference render

Each item cost a re-render or a broken run once. Keep them.

## Environment
- `import bpy` **before** `import bmesh` (bmesh only exists after bpy loads).
- The `bpy` wheel must match the Python version (bpy 5.x ↔ Python 3.13; 4.x ↔ 3.11). `setup.sh` picks one.
- Blender 5.x: `Material.use_nodes` is deprecated (node tree exists already); legacy `ShaderNodeMixRGB` is gone — use `ShaderNodeMix` with `data_type="RGBA"`, colour inputs `[6]`/`[7]`, output `[2]`.
- Text align enum: `align_y="BOTTOM_BASELINE"` keeps letters of different shapes on one baseline.
- Rendered output lives in an ephemeral container: when a session resumes later the frames and MP4 may be gone. Deliver immediately; commit the script (not the media).

## Cost
- Per frame: ~5 s scene sync + ~10 s OIDN at 1080p + ~4 s/sample at 1080p. Rendering at 67 % and upscaling cut it ~5×.
- `scene.render.use_persistent_data = True`, adaptive sampling (threshold 0.04), bounces 3/1/1.

## Look
- AgX "Punchy" look; "Medium High Contrast" washed the letters out. Key 1700 W / fill 450 W area lights parented to the camera, tracked to a point 10 units ahead; one rim light per set.
- Letter spacing: layout by ink width (`obj.dimensions.x` after `view_layer.update()`) with gap **−0.02 × size**; +0.07 looked like "D I D".
- Captions must not cast shadows (`visible_shadow = False`) or they stripe the character.
- Yellow `#ffc414` and cream `#fbefd5` stay readable on teal; on pink use plum `#3a1f2b` and coral `#ff5f4f`.

## Framing (camera_state)
- Camera ~8.2 units from a 3.2-unit-tall character at z≈2.75, 50 mm, vertical sensor 36 mm: character fills the lower 60 %, captions the top 35 %. At 10 units the character looked lost.
- Props on the floor go at y ≈ −0.45 and inside x ±1.3 of the camera axis, or they clip at the bottom/right edge (the calendar did).
- Macro set: subject ends above z≈1.9 so bottom captions stay clear.

## Character / hair
- Short hair = nubby cap: sphere trimmed by `hair_keep()`, voronoi bumps, solidify + subsurf.
- Dreads: NURBS curves simulated per frame (gravity steps, collision with head radius + 0.085).
  - Remove anchors on the front-top of the scalp and push points out of the face box (|x| < 0.68, z < 0.6, y < −0.2) or locs cover the eyes.
  - Start direction = blend of normal and the tangent "down" by length (`out = lerp(1, 0.3, L/0.8)`): short buds stick out, long locs drape. Pure-normal start made crown locs stand straight up.
- Blink = scale eye z to 0.1 for one pose; hide pupil and glint while closed. Wink = same on one eye.
- Waving arm phi ≈ 2.0 with an oscillating bend; higher puts the hand behind the hair.

## Macro "mechanism" shots that worked
- Strands as POLY curves with ~170 points: helix coil around an axis, axes on a circle of radius `Rb` twisted by `tau * z + spin`. Animate `Rb` down, `tau` and `spin` up, strand thickness up → separate coils become one lumpy rope. New elements "fall in" by an offset that eases to 0.
- Same pattern works for anything that assembles: parametric curves/blobs whose parameters converge over time.
