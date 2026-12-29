# Popular vs Best — Part 5

Generator for a 1080×1920 "Popular vs Best Songs" edit in the OWNeast format (title block, covers down the left, each song popping in with its rating while its clip plays behind it).

Albums: Life After Death · 4:44 · Donda · MBDTF · Utopia — 10 songs × 5.5 s = 55 s.

## Render

```bash
pip install pillow          # ffmpeg must be on PATH
python3 make_video.py                     # part 5 (config.json)
python3 make_video.py config_part6.json   # part 6
```

## Add your media

Drop files at the paths listed in `config.json` (or edit the paths):

| Folder | What | Notes |
|---|---|---|
| `assets/covers/` | album art (`life_after_death.jpg`, `4_44.jpg`, `donda.jpg`, `mbdtf.jpg`, `utopia.jpg`) | any size, centre-cropped to square |
| `assets/clips/` | music-video clip per song (`hypnotize.mp4`, …) | auto-cropped to 9:16; set `clip_start` (seconds) |
| `assets/audio/` | song audio per song (`hypnotize.mp3`, …) | set `audio_start` to the part you want (hook/drop) |

Anything missing falls back to a placeholder (generated cover card, blurred-cover background, silence). If a song has a clip but no audio file, the clip's own audio is used.

## Customize

In `config.json`: song picks, ratings, name colours, title lines, handle, `segment_seconds`, `fps` (reference is 60).

Any number of albums works: with fewer than 5, the covers grow so the list still fills the same space.

## Artist review format

`make_review.py` renders the "ARTIST REVIEW" format (red title box, 8 rows +
artist rating, green song + yellow stream count per row):

```bash
python3 make_review.py review_kanye.json   # -> output/kanye_review.mp4
```

Each of the 8 `items` (BIGGEST, SMALLEST, BEST, WORST, UNDERRATED, OVERRATED,
BEST FEATURE, BEST ALBUM, in that order) takes `song`, optional `streams`,
and the same `clip`/`audio`/`cover` fields as above. `segment_seconds`
(default 7.5 -> 60 s total) and `rating_delay` (seconds into the last item
when the rating pops in) control timing.

## Weekly chart countdown

`make_chart.py` renders a "TOP 10 THIS WEEK" countdown: ten numbered rows,
revealed from #10 up to #1, each song playing behind its reveal.

```bash
python3 make_chart.py chart_top10_2027-01-02.json
```

`songs` is listed from #1 to #10 (each with `song`, `artist`, `color`, and
the usual `clip`/`audio`/`cover` fields).

## Producer tags quiz

`make_tags.py` renders "WHAT SONG DO YOU HEAR? (from these producer tags)":
five rows, PRODUCER | SONG I HEAR. Each segment reveals the producer as the
tag plays, then the song `song_delay` seconds later.

```bash
python3 make_tags.py tags_1.json
```

Set each row's `audio_start` to just before the producer tag.
