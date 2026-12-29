#!/usr/bin/env python3
"""The three roboports on one sheet for the owner: python3 art/proposals/sheet.py OUT.jpg"""
import math
import sys
from multiprocessing import Pool
from pathlib import Path
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
import roboports as P                               # noqa: E402
import roboport_robots as R                         # noqa: E402

KEYS = list(P.MODELS)
SINKS, RISES = 164, 98                               # ticks of the film at which one is half in, and just out
TITLE = {"roboport-760": "760  The riveted cask", "roboport-761": "761  The open bottle", "roboport-762": "762  The crown"}
WORDS = {
    "roboport-760": "A barrel of riveted plates, fattest a third of the way up. Closest to today's: flat aerials in a ring round its neck, four whips and a spoked one on the rim. 9 blocks high.",
    "roboport-761": "The tallest and slimmest, 12 blocks. Its ribs are open: you see the cells inside and which robots are at home. A slender neck, one tall mast with covered dishes, one short.",
    "roboport-762": "Low, dark and fat, 9 blocks to the tips. Eight blade aerials grow from its shoulder and lean out round the opening; robots drop in between them.",
}


def facing(pos, at):
    """Yaw and pitch from an eye to a point: tiles, blocks, tiles."""
    dx, dy, dz = at[0] - pos[0], at[1] - pos[1], at[2] - pos[2]
    return math.degrees(math.atan2(dx, -dz)), math.degrees(math.atan2(dy, 2 * math.hypot(dx, dz)))


def one(a):
    kind, key, w, h = a
    P.enter()
    if R._LIB is None:
        from scene import Lib
        R._LIB = Lib()
    top, mouth, tip = {"roboport-760": 9.1, "roboport-761": 11.8, "roboport-762": 8.9}[key], P.MOUTH[key] / 16, P.CHARGE[key] / 16
    if kind == "whole":
        pos, at, fov, t = (4.6, 7.4, 7.6), (0, top * .47, 0), 46, 150
    elif kind == "ground":
        pos, at, fov, t = (-4.2, 1.62, 7.4), (0, top * .55, 0), 50, 95
    elif kind == "into":
        pos, at, fov, t = (1.6, mouth + 7.5, 4.0), (0, mouth - 1.2, 0), 54, 207
    elif kind == "charge":
        pos, at, fov, t = (3.9, tip + 1.6, 3.3), (1.5, tip + .7, 1.0), 50, 150
    elif kind == "sink":
        pos, at, fov, t = (-3.3, mouth + 4.4, 3.6), (0, mouth + .6, 0), 54, SINKS
    elif kind == "rise":
        pos, at, fov, t = (-3.3, mouth + 4.4, 3.6), (0, mouth + .9, 0), 54, RISES
    elif kind == "queue":
        pos, at, fov, t = (0.8, 5.5, 9.6), (4.2, 8.6, 3.0), 50, 150
    yaw, pitch = facing(pos, at)
    return R.scene(R._LIB, key, t, pos, yaw, pitch).eye(w, h, pos, yaw, pitch, fov, 99)


def main():
    from PIL import Image
    from show import Page, wrap
    out = Path(sys.argv[1])
    jobs = [("whole", k, 940, 1000) for k in KEYS] + [("ground", k, 940, 600) for k in KEYS] + [("into", k, 940, 600) for k in KEYS]
    steps = [("queue", "Waiting: they hang on a ring ten blocks out, one below another, and bob"),
             ("charge", "Charging: over the point, with arcs from it to the copper feet"),
             ("sink", "Going in: it stands over the opening, squares up and sinks out of sight"),
             ("rise", "Coming out: it rises from the dark, turns to where it must go, and is off")]
    jobs += [(k, "roboport-760", 700, 560) for k, _ in steps]
    with Pool(3) as p:
        pics = p.map(one, jobs, chunksize=1)
    g = Page()
    g.words(60, "The roboport anew: three to choose from", 62)
    g.words(60, "All three: a round tower that bulges, thicker at the ground than at the top; one large round opening on top; aerials near the top; four little spikes wound with copper wire that robots charge over. "
                "Proposals: nothing of this is in the game before you say yes to one, by its number.", 27, width=2880)
    g.y += 14
    y = g.y
    for i, k in enumerate(KEYS):
        g.y = y
        g.words(60 + 970 * i, TITLE[k], 44)
        for line in wrap(WORDS[k], 25, 930):
            g.words(60 + 970 * i, line, 25, dy=34)
    g.y = y + 60 + 34 * 4 + 16
    for r in range(3):
        g.pictures([(60 + 970 * i, pics[3 * r + i]) for i in range(3)], top=14)
    g.y += 30
    g.words(60, "How the robots move (the same for each of the three; there is a film as well)", 40)
    g.pictures([(60 + 727 * i, pics[9 + i]) for i in range(4)], top=10)
    y = g.y + 12
    for i, (_, s) in enumerate(steps):
        g.y = y
        for line in wrap(s, 24, 690):
            g.words(60 + 727 * i, line, 24, dy=32)
    out.parent.mkdir(parents=True, exist_ok=True)
    g.image().save(out, quality=90)
    print(out)


if __name__ == "__main__":
    main()
