#!/usr/bin/env python3
"""Homelander wakes up Soldier Boy (17:26). Usage: python3 wake_up.py SOURCE OUTPUT.mp4 [WORKDIR]"""
from common import *  # noqa: F401,F403
from common import minimal

SEGMENTS = [(1046.6, 1068.70), (1070.6, 1072.92), (1084.25, 1091.0), (1097.6, 1101.28),
            (1104.1, 1109.6), (1129.8, 1142.9), (1145.0, 1160.20), (1175.5, 1181.48)]

FOCUS = [
    (1046.60, 735), (1051.48, 1300), (1054.07, 735), (1055.61, 1360), (1056.57, 735),
    (1057.49, 846), (1058.90, 1030), (1060.28, 850), (1063.91, 950), (1064.95, 865),
    (1066.08, 970), (1066.87, 757), (1070.60, 1336), (1084.25, 700), (1088.31, 1290),
    (1097.60, 1270), (1104.10, 720), (1129.80, 1025), (1130.43, 880), (1135.36, 915),
    (1139.40, 1200), (1146.37, 1050), (1149.66, 1290), (1154.92, 830), (1175.50, 1290),
]

# (text, [first word start, last word start])
LINES = [
    ("How long?", [1047.05, 1047.45]),
    ("Almost two years in a CIA black site.", [1048.09, 1050.73]),
    ("I just found out this morning.", [1051.49, 1052.89]),
    ("You found out this morning?", [1054.25, 1055.10]),
    ("Yeah.", [1055.70, 1055.70]),
    ("That just happens to be in your room?", [1056.75, 1058.34]),
    ("Did you f*ck me?", [1062.96, 1063.64]),
    ("What?", [1064.00, 1064.00]),
    ("Is this some kind of incest thing?", [1064.44, 1065.76]),
    ("No!", [1066.16, 1066.16]),
    ("Then what the f*ck is this?", [1066.60, 1067.84]),
    ("I want you to find William Butcher.", [1070.74, 1072.26]),
    ("You want me", [1085.04, 1085.64]),
    ("to work for you?", [1087.35, 1088.09]),
    ("Well, why don't we say work with me?", [1088.45, 1090.25]),
    ("Well, the whole world does think that you're a Russian spy, so...", [1097.94, 1100.70]),
    ("Listen to me.", [1104.28, 1104.84]),
    ("I'm no ass-felching commie.", [1106.10, 1107.58]),
    ("You got that?", [1108.60, 1109.12]),
    ("Or how about I finish the job", [1130.04, 1131.44]),
    ("and blast you to kingdom f*ck?", [1133.27, 1134.79]),
    ("Yeah, you could try.", [1137.56, 1138.16]),
    ("Who knows, you might even fry the V right out of my blood.", [1140.02, 1142.34]),
    ("Or you might not.", [1145.20, 1146.00]),
    ("I'm betting that you hate William Butcher", [1148.79, 1150.47]),
    ("more than you hate me.", [1151.03, 1153.20]),
    ("After all, I'm not the one that betrayed you, am I?", [1155.19, 1158.03]),
    ("I tried to kill you.", [1159.19, 1160.03]),
    ("You find William Butcher for me...", [1175.80, 1177.24]),
    ("All is forgiven.", [1180.12, 1180.52]),
]

if __name__ == "__main__":
    minimal.main(globals())
