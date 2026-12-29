#!/usr/bin/env python3
"""Dr. Bloom's sacrifice (15:50). Usage: python3 autopilot.py SOURCE OUTPUT.mp4 [WORKDIR]"""
from common import *  # noqa: F401,F403
from common import minimal

SEGMENTS = [(950.12, 981.68)]

FOCUS = [
    (950.12, 1136), (954.80, 970), (957.38, 1280), (959.59, 950), (962.35, 1370),
    (966.68, 900), (968.64, 1150), (971.98, 1010), (975.74, 1300),
]

LINES = [
    ("There's no autopilot.", [950.42, 951.30]),
    ("One of us will have to stay here and operate it manually.", [951.86, 954.42]),
    ("Oh, well...", [960.34, 960.90]),
    ("No, you're right.", [961.42, 962.22]),
    ("It was a d*ck move for me to even pause like that.", [962.42, 964.42]),
    ("This is all my fault. You go on.", [964.58, 965.98]),
    ("What the hell is that?", [966.90, 968.18]),
    ("E. coli outbreak! Hurry!", [968.98, 970.90]),
    ("Wait, there IS an autopilot!", [973.25, 974.85]),
    ("Wait! It's okay! Never mind!", [975.73, 978.17]),
    ("I don't want to sacrifice myself anymore!", [978.40, 980.29]),
]

if __name__ == "__main__":
    minimal.main(globals())
