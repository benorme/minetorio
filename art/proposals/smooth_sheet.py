#!/usr/bin/env python3
"""763 to 765 for the owner, with the changed 760 small beside them: python3 art/proposals/smooth_sheet.py OUT.jpg [design…]"""
import sys
from multiprocessing import Pool
from pathlib import Path
sys.dont_write_bytecode = True
sys.path[:0] = [str(Path(__file__).resolve().parent)]
import roboports as P                               # noqa: E402
import roboport_robots as R                         # noqa: E402
from sheet import facing                            # noqa: E402

VIEWS = {"side": ((3.3, 4.0, 7.8), (0, 4.6, 0), 40, 150), "above": ((-3.6, 14.5, 5.0), (0, 4.0, 0), 42, 150), "near": ((-1.2, 3.3, 3.5), (.05, 3.1, 0), 62, 150),
         "ground": ((-4.2, 1.62, 6.6), (0, 4.7, 0), 56, 95)}
SAID = {
    "roboport-763": ("763  The phone mast", "The shell is twelve tall cast staves with narrow shadow gaps, and a cable run climbs each side. Long slim aerials stand in groups of three, one more group on a pole, "
                     "because that is what a phone mast really looks like."),
    "roboport-764": ("764  The radar station", "A smooth, pale moulded shell in broad rings, with cooling fins under the black top. Covered dishes and a ball in place of the flat aerials, and the opening is a funnel with a pale lip, "
                     "because a smooth shell wants round things on it."),
    "roboport-765": ("765  The substation", "Darker: cooling columns rise behind the coils, where the current goes, with large service doors between. Its aerials are flat walls of many small ones, and the rim is a ring of blocks "
                     "with lights inside: the most angular of the three."),
}


def one(a):
    key, v, w, h = a
    P.enter()
    from scene import Lib
    pos, at, fov, t = VIEWS[v]
    yaw, pitch = facing(pos, at)
    return R.scene(Lib(), key, t, pos, yaw, pitch).eye(w, h, pos, yaw, pitch, fov, 99)


def main(out, keys):
    from show import Page, wrap
    small = [("roboport-760-straight", v, 520, 440) for v in ("side", "above", "near")]
    jobs = small + [(k, v, 940, h) for v, h in (("side", 900), ("above", 800), ("near", 760), ("ground", 640)) for k in keys]
    with Pool(3) as p:
        pics = p.map(one, jobs, chunksize=1)
    g = Page()
    g.words(60, "The roboport without rivets: three versions", 62)
    y = g.y
    for line in wrap("All three keep what you asked for so far: less bulbous, a little angular, a wide black top, one round opening, the short coils at the top of the black section. "
                     "No rivets anywhere: cast and bonded shells, narrow seams, flush doors with latches, cooling fins, small lights. How robots move is the same for all. "
                     "None of it is in the game before you say yes to one, by its number.", 28, 1180):
        g.words(60, line, 28, dy=40)
    g.y = y
    g.words(1300, "For comparison: 760 as last changed", 26, dy=40)
    g.pictures([(1300 + 540 * i, q) for i, q in enumerate(pics[:3])], top=4)
    g.y += 40
    y = g.y
    for i, k in enumerate(keys):
        g.y = y
        g.words(60 + 970 * i, SAID[k][0], 46, dy=66)
        for line in wrap(SAID[k][1], 25, 930):
            g.words(60 + 970 * i, line, 25, dy=34)
    g.y = y + 66 + 34 * 4 + 8
    for r, name in enumerate(("From the side", "From above", "Close to the shell, where the rivets were", "From the ground")):
        g.words(60, name, 30, dy=42)
        g.pictures([(60 + 970 * i, pics[3 + len(keys) * r + i]) for i in range(len(keys))])
        g.y += 24
    g.image().save(out, quality=91)
    print(out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:] or list(SAID))
