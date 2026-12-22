# edits

Vertical YouTube Shorts built from anime/animation clips with ffmpeg + Pillow.

- `shortkit.py`: meme style (blurred background, title, meme stickers, hook flash, progress bar)
- `karaoke.py`: karaoke style (cinematic frame, word-by-word captions, push-in per shot, end card)
- `fonts/`: Anton, Bangers, Montserrat Black (SIL OFL)
- `ranga-playtime/`: That Time I Got Reincarnated as a Slime, "Survive Ranga Playtime Challenge"
- `invincible-conquest/`: Invincible S4, "Invincible vs. Conquest Rematch"
- `injustice-karaoke/`: Injustice (2021), Superman vs. Batman in the Batcave (karaoke style)

Each folder's `build.py` holds the cut list, captions and stickers as data:
`python3 <folder>/build.py SOURCE.mp4 OUTPUT.mp4`. Rendered videos are not committed.
