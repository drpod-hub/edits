#!/usr/bin/env python3
"""Jerry's parents explain Jacob (5:42). Usage: python3 dressed_as_superman.py SOURCE OUTPUT.mp4 [WORKDIR]"""
from common import *  # noqa: F401,F403
from common import minimal

SEGMENTS = [(341.84, 406.95)]

FOCUS = [
    (341.84, 950), (343.92, 660), (351.55, 1406),  # Jerry, then Jacob, inside one shot
    (352.55, 870), (360.60, 540), (362.50, 1380), (364.46, 925), (373.47, 935),
    (375.26, 514), (378.35, 950), (384.44, 890), (386.19, 950), (386.98, 880),
    (390.57, 1390), (392.28, 880), (395.58, 560), (397.62, 950), (399.54, 514),
    (403.20, 634), (405.29, 950),
]

LINES = [
    ("I'm sorry, Jacob.", [342.40, 343.72]),
    ("I guess I'm still confused about the precise nature", [344.24, 346.52]),
    ("and origin of your relationship with my parents.", [347.00, 349.16]),
    ("Are you, like, their caretaker? Is that what it is?", [349.60, 351.90]),
    ("We can go into detail later, son.", [352.13, 353.65]),
    ("No, wait. There's no point to secrecy.", [353.89, 355.93]),
    ("Let's all live and die honestly.", [356.65, 358.01]),
    ("Your mother and I have shared 40 years of each other:", [358.61, 360.84]),
    ("mind, body and soul.", [361.16, 362.16]),
    ("And when minds and souls are joined for eternity,", [362.56, 364.64]),
    ("and when eternity is at the door,", [365.40, 367.28]),
    ("it's an invitation to let go of the body", [367.68, 370.00]),
    ("and an opportunity to share and experiment.", [370.44, 372.76]),
    ("Dad, please, what are you saying?", [373.56, 374.84]),
    ("Whatever it is, it's beautiful, Leonard, and we support you.", [375.16, 378.04]),
    ("Speak for yourself!", [378.44, 378.88]),
    ("Because it sounds like you're about to say Jacob is your lover!", [379.44, 382.54]),
    ("No, no, no, no.", [382.90, 383.42]),
    ("Jacob is your mother's lover.", [384.13, 385.85]),
    ("I watch them.", [387.27, 387.91]),
    ("Sometimes from a chair,", [388.20, 389.20]),
    ("sometimes from a closet.", [389.92, 391.12]),
    ("Almost always dressed as Superman.", [391.78, 393.38]),
    ("Jerry, this ham has got to be all you, right?", [398.60, 400.28]),
    ("It's incredible!", [400.68, 401.96]),
    ("Happy human holiday, Dad.", [403.62, 404.94]),
]

if __name__ == "__main__":
    minimal.main(globals())
