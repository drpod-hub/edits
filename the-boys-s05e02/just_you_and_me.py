#!/usr/bin/env python3
"""Butcher vs. Soldier Boy in the street (39:29). Usage: python3 just_you_and_me.py SOURCE OUTPUT.mp4 [WORKDIR]"""
from common import *  # noqa: F401,F403
from common import minimal

SEGMENTS = [(2369.3, 2376.9), (2378.9, 2392.6), (2398.0, 2414.30), (2420.7, 2442.50),
            (2443.9, 2465.4)]

FOCUS = [
    (2369.30, 1370), (2370.43, 840), (2371.85, 1310), (2373.01, 600), (2373.35, 675),
    (2373.89, 868), (2374.43, 1180), (2378.90, 725), (2382.77, 1440), (2387.57, 1300),
    (2389.53, 815), (2391.07, 1280), (2398.00, 1230), (2400.21, 805), (2401.21, 1375),
    (2403.08, 830), (2407.96, 1315), (2420.70, 700), (2423.61, 1160), (2427.11, 715),
    (2429.07, 1330), (2435.33, 700), (2439.50, 1230), (2443.90, 628), (2445.79, 1265),
    (2447.42, 917), (2454.64, 1205), (2456.22, 750), (2457.68, 1375), (2462.10, 598),
    (2463.10, 1190), (2463.48, 1450), (2464.60, 1000),
]

LINES = [
    ("No, mate.", [2369.45, 2369.85]),
    ("Just you and me.", [2370.74, 2372.18]),
    ("I guess it's true.", [2381.59, 2382.31]),
    ("You one of us now?", [2383.35, 2384.21]),
    ("Well, if you can't beat him, join him.", [2384.97, 2387.09]),
    ("Then f*ck it, beat him.", [2387.73, 2388.69]),
    ("Being super's not gonna save you.", [2388.89, 2390.49]),
    ("Don't stop us helping each other.", [2390.85, 2392.25]),
    ("You still fancy a seat on the Seven, don't you?", [2398.10, 2399.85]),
    ("F*ck you! We had a deal!", [2400.14, 2401.82]),
    ("I held up my end of the bargain, and you sold me out.", [2402.34, 2405.30]),
    ("Put me back in a f*cking box. And for what?", [2406.20, 2408.52]),
    ("'Cause I was gonna kill some dumb kid?", [2409.00, 2410.60]),
    ("That kid is your grandson.", [2411.20, 2412.34]),
    ("Well, was it worth it?", [2413.10, 2414.02]),
    ("Or did he mention that we've got an uber-virus", [2420.79, 2422.79]),
    ("strong enough to kill every f*cking supe on the planet?", [2423.43, 2426.27]),
    ("Bullsh*t.", [2426.96, 2426.96]),
    ("God's honest.", [2428.02, 2428.42]),
    ("Things this virus can do...", [2429.46, 2430.70]),
    ("F*cking diabolical.", [2432.83, 2433.91]),
    ("Why'd you think he sent you here instead of coming himself?", [2435.51, 2438.39]),
    ("You're a sacrificial c*nt. Again.", [2440.08, 2441.72]),
    ("I guess we'll see.", [2444.05, 2444.85]),
    ("You don't get it, do you?", [2445.53, 2446.81]),
    ("Me, Homelander, your old crew...", [2448.51, 2451.35]),
    ("Everyone f*cks you over.", [2452.79, 2453.99]),
    ("Do you wanna know why?", [2454.63, 2455.59]),
    ("'Cause you are a dumb f*cking tw*t.", [2458.10, 2461.10]),
]

if __name__ == "__main__":
    minimal.main(globals())
