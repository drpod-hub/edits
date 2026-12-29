# edits

Vertical YouTube Shorts built from anime/animation clips with ffmpeg + Pillow.

- `shortkit.py`: meme style (blurred background, title, meme stickers, hook flash, progress bar)
- `karaoke.py`: karaoke style (cinematic frame, word-by-word captions, push-in per shot, end card)
- `minimal.py`: minimal style (black canvas, small label, small plain subtitles, burned-in subtitles inpainted)
- `fonts/`: Anton, Bangers, Montserrat Black, Liberation Sans (SIL OFL)
- `ranga-playtime/`: That Time I Got Reincarnated as a Slime, "Survive Ranga Playtime Challenge"
- `invincible-conquest/`: Invincible S4, "Invincible vs. Conquest Rematch"
- `injustice/`: Injustice (2021), Superman vs. Batman in the Batcave (minimal style)
- `the-boys-s05e02/`: The Boys S05E02, three shorts from one episode (minimal style, shot-by-shot crop)
- `rick-and-morty-s01e03/`: Rick and Morty S01E03, three shorts from one episode (minimal style)

Each folder's `build.py` holds the cut list, captions and stickers as data:
`python3 <folder>/build.py SOURCE.mp4 OUTPUT.mp4`. Rendered videos are not committed.
