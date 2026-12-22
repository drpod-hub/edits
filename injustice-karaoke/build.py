#!/usr/bin/env python3
"""Build a vertical YouTube Short from the Injustice (2021) Batcave scene:
Superman and Batman's confrontation over the Joker.

Usage: python3 build.py SOURCE.mp4 OUTPUT.mp4 [WORKDIR]

Karaoke-caption style (see ../karaoke.py). The source is a 480x640 upload with
black bars and burned-in subtitles: the picture is cropped out of the bars and the
burned-in subtitle rows are blurred under the new captions. Opens cold on
"What's your excuse?", then plays the scene from Damian thanking Superman.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import karaoke  # noqa: E402

PICTURE = "480:504:0:68"  # the picture between the black bars
SUB_BAND = (820, 1000)    # rows of the 1080x1134 picture holding the burned-in subtitles

_CUTS = [11.44, 12.00, 13.04, 14.68, 15.48, 22.52, 23.84, 25.48, 26.56, 29.00, 30.52, 36.56,
         38.96, 40.12, 40.56, 42.80, 44.24, 45.12, 45.80, 46.40, 47.68, 51.60, 52.68, 53.40]
# Cold-open hook ("Your parents were murdered... What's your excuse?"), then one
# segment per shot so the push-in restarts on every cut.
SEGMENTS = [(36.56, 40.12)] + list(zip(_CUTS, _CUTS[1:]))

TITLE = "THE DAY SUPERMAN\n*CROSSED THE LINE*"
END_CARD = ("WHO WAS RIGHT?\n*BATMAN* OR *SUPERMAN* 👇", 47.68)
BOOMS = [36.65, 46.40]  # the hook line, the X-ray of Batman's crushed hand

# (text, start time of each word in source seconds), from speech recognition + hand fixes
LINES = [
    ("Superman, I'd like to say thanks.", [11.45, 11.97, 12.17, 12.29, 12.41, 12.61]),
    ("The Joker deserved to die years ago.", [12.97, 13.13, 13.49, 13.81, 13.93, 14.25, 14.45]),
    ("They took my father and you couldn't be bothered to help?",
     [15.56, 15.64, 15.88, 16.08, 16.36, 16.44, 16.6, 16.76, 16.92, 17.28, 17.4]),
    ("I was.", [17.72, 17.92]),
    ("And you have to stop what you're doing.", [18.28, 18.52, 18.8, 19.0, 19.12, 19.4, 19.56, 19.84]),
    ("Stop what? Bringing dictators to justice?", [20.2, 20.6, 20.84, 21.24, 21.84, 22.04]),
    ("You're scaring them.", [22.56, 22.92, 23.4]),
    ("Good. You taught me that.", [23.88, 24.28, 24.68, 25.08, 25.28]),
    ("You killed a man.", [25.52, 25.76, 26.16, 26.32]),
    ("One death. Not a man. A monster.", [26.68, 26.96, 27.4, 27.64, 27.8, 28.16, 28.36]),
    ("It always starts with one.", [29.0, 29.24, 29.64, 30.04, 30.24]),
    ("I came here to make peace,", [30.52, 30.72, 30.92, 31.2, 31.36, 31.54]),
    ("but you can't possibly understand what the Joker took from me.",
     [31.72, 32.08, 32.28, 32.56, 33.16, 33.6, 33.72, 33.84, 34.24, 34.44, 34.6]),
    ("I understand.", [34.8, 35.0]),
    ("Look at you.", [35.84, 35.98, 36.1]),
    ("Your parents were murdered.", [36.65, 36.81, 37.13, 37.29]),
    ("They couldn't be there for you.", [37.77, 37.93, 38.25, 38.41, 38.61, 38.81]),
    ("What's your excuse?", [39.01, 39.33, 39.61]),
    ("Show me your hand.", [41.91, 42.15, 42.31, 42.51]),
    ("Come on, don't be you.", [42.83, 43.07, 43.35, 43.75, 43.99]),
    ("You'll be fine in three weeks.", [46.51, 46.67, 46.75, 46.99, 47.11, 47.35]),
    ("Good to know.", [47.75, 47.99, 48.19]),
    ("I have an announcement planned for tomorrow in Gotham.",
     [48.47, 48.67, 48.79, 48.95, 49.31, 49.67, 49.93, 50.19, 50.31]),
    ("I'd like you to be there.", [50.63, 50.83, 50.99, 51.07, 51.23, 51.43]),
    ("I'm sorry, Clark.", [51.59, 51.91, 52.41]),
]


if __name__ == "__main__":
    karaoke.main(globals())
