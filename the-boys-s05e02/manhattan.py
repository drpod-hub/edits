#!/usr/bin/env python3
"""Homelander introduces Soldier Boy to the President (23:34). Usage: python3 manhattan.py SOURCE OUTPUT.mp4 [WORKDIR]"""
from common import *  # noqa: F401,F403
from common import minimal

SEGMENTS = [(1414.55, 1476.6)]

FOCUS = [
    (1414.55, 930), (1416.61, 1371), (1418.36, 1030), (1421.28, 950), (1422.95, 880),
    (1426.07, 1050), (1427.78, 1115), (1428.99, 800), (1430.29, 765), (1431.45, 1270),
    (1432.29, 1050), (1433.50, 1440), (1435.04, 1375), (1436.04, 1028), (1437.63, 1370),
    (1440.76, 1070), (1442.59, 1285), (1444.18, 1250), (1449.01, 815), (1450.77, 835),
    (1452.60, 810), (1453.60, 1030),
    (1455.10, 1371), (1458.00, 470), (1461.00, 1371),  # cuts inside one wide two-shot
    (1461.99, 1230), (1464.78, 1070),
    (1466.24, 1415), (1468.90, 490), (1471.30, 1415), (1474.30, 490),  # the milk joke, same
]

LINES = [
    ("For f*ck's sake.", [1414.68, 1415.76]),
    ("Soldier Boy, the President,", [1416.85, 1418.33]),
    ("Vice President of the United States of America.", [1418.85, 1420.53]),
    ("They work for me.", [1421.60, 1422.07]),
    ("Everyone, Soldier Boy is gonna be number two in the Seven.", [1423.06, 1426.50]),
    ("Once he's located William Butcher and Annie January...", [1427.25, 1430.45]),
    ("Wait, wait, what? Sir?", [1431.21, 1431.97]),
    ("No, sir, I can do this. I can bring them in.", [1432.76, 1434.60]),
    ("Like you did with A-Train?", [1434.80, 1435.60]),
    ("We're going in a new direction, Deep.", [1436.56, 1437.80]),
    ("Competence.", [1439.03, 1439.03]),
    ("And Steve, Soldier Boy's gonna need a full pardon.", [1441.20, 1443.20]),
    ("Well, sir, he, uh...", [1443.64, 1444.76]),
    ("He was guilty of... treason.", [1445.68, 1448.12]),
    ("Consider it done, sir.", [1451.20, 1452.21]),
    ("Terrific.", [1452.85, 1452.85]),
    ("And you know what?", [1453.70, 1454.19]),
    ("I'm sure the man's dying for a drink.", [1454.50, 1455.70]),
    ("Steve, can you make him a...", [1456.40, 1457.66]),
    ("Manhattan.", [1459.75, 1459.75]),
    ("Manhattan. Thanks, Steve.", [1461.10, 1462.45]),
    ("Of course.", [1464.05, 1464.29]),
    ("Can I get you a glass of milk, sir?", [1465.88, 1467.68]),
    ("No.", [1468.12, 1468.12]),
    ("I'll also have a Manhattan.", [1471.92, 1472.88]),
]

if __name__ == "__main__":
    minimal.main(globals())
