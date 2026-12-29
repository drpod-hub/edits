#!/usr/bin/env python3
"""Rick shrinks Morty into Reuben (2:45). Usage: python3 welcome_to_anatomy_park.py SOURCE OUTPUT.mp4 [WORKDIR]"""
from common import *  # noqa: F401,F403
from common import minimal

SEGMENTS = [(165.06, 243.15)]

FOCUS = [
    (165.06, 995), (171.30, 968), (175.64, 600), (180.10, 980), (194.03, 1000),
    (198.16, 940), (200.46, 960), (205.34, 1060), (210.34, 885), (213.30, 968),
    (215.89, 1055), (218.48, 514), (222.02, 700), (224.86, 830), (228.24, 1150),
    (229.45, 1200), (230.90, 880), (234.16, 860), (238.50, 1080),
]

LINES = [
    ("He's in bad shape, Morty.", [165.24, 166.28]),
    ("Oh, jeez, Rick, what did you do?", [166.68, 167.96]),
    ("Gee, thanks, Morty.", [168.20, 168.80]),
    ("What kind of monster do you think I am?", [169.40, 170.80]),
    ("I'm sitting here trying to save the guy's life. I need your help!", [171.24, 173.63]),
    ("I want you to find Dr. Xenon Bloom.", [174.10, 175.74]),
    ("He'll know what's going on.", [176.14, 176.98]),
    ("Uh... where do I find Dr. Bloom?", [177.22, 179.58]),
    ("In Reuben.", [180.14, 180.38]),
    ("Reuben... Min... Minnesota?", [180.94, 181.80]),
    ("Reuben on the table, Morty!", [182.34, 183.38]),
    ("I don't have time for you to wrap your little walnut around everything.", [184.99, 188.11]),
    ("Just hold your breath until the process is over", [188.50, 190.11]),
    ("or your lungs will collapse.", [190.31, 191.07]),
    ("What process?", [191.67, 191.91]),
    ("Hey, Dad, where's Morty?", [196.10, 196.83]),
    ("He's busy.", [197.45, 197.70]),
    ("Morty, can you hear me? Head north.", [201.60, 203.15]),
    ("Rick, where am I?", [203.95, 204.91]),
    ("Depending on my aim, you should be just south of the entrance.", [205.11, 207.67]),
    ("Entrance to what?", [208.19, 208.95]),
    ("Welcome, Morty...", [209.31, 209.83]),
    ("Welcome to Anatomy Park!", [210.80, 213.52]),
    ("It's a little business venture I've been cooking up with Dr. Bloom.", [215.40, 218.08]),
    ("An amusement park inside a human body.", [218.56, 220.32]),
    ("Science isn't cheap, Morty.", [220.76, 222.28]),
    ("This should really help put a dent in the overhead.", [222.60, 224.16]),
    ("Oh my God! This is insane!", [224.60, 226.24]),
    ("Spleen Mountain... Bladder Falls...", [227.16, 229.04]),
    ("Pirates of the Pancreas?", [229.68, 230.40]),
    ("Got a problem with that last one, Morty?", [230.96, 232.16]),
    ("Huh? No, no, I'm just reading them out loud in the order I'm seeing them.", [232.48, 234.96]),
    ("Okay, all right. If I sounded a little defensive,", [235.24, 236.56]),
    ("it's because Pirates of the Pancreas was my baby.", [237.08, 239.08]),
    ("I got a lot of pushback when I pitched it, Morty.", [239.48, 241.48]),
    ("I guess I'm still a little defensive.", [241.76, 242.68]),
]

if __name__ == "__main__":
    minimal.main(globals())
