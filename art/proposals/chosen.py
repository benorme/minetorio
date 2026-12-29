#!/usr/bin/env python3
"""760 as it is and with the shape changed at the owner's word, side by side: python3 art/proposals/chosen.py OUT.jpg"""
import sys
from multiprocessing import Pool
from pathlib import Path
sys.dont_write_bytecode = True
sys.path[:0] = [str(Path(__file__).resolve().parent)]
import roboports as P                               # noqa: E402
import roboport_robots as R                         # noqa: E402
from sheet import facing                            # noqa: E402

KEYS = (("roboport-760", "As you saw it"), ("roboport-760-straight", "Changed"))
VIEWS = (("from the side", (.3, 3.4, 8.2), (0, 4.0, 0), 46, 150), ("from above", (-3.6, 14.5, 5.0), (0, 3.4, 0), 44, 150), ("from the ground, near", (-3.4, 1.62, 4.6), (.1, 4.1, 0), 66, 150))


def one(a):
    key, (_, pos, at, fov, t) = a
    P.enter()
    from scene import Lib
    yaw, pitch = facing(pos, at)
    return R.scene(Lib(), key, t, pos, yaw, pitch).eye(940, 800, pos, yaw, pitch, fov, 99)


if __name__ == "__main__":
    from show import Page
    with Pool(3) as p:
        pics = p.map(one, [(k, v) for k, _ in KEYS for v in VIEWS], chunksize=1)
    g = Page()
    g.words(60, "The riveted cask (760), a little less bulbous and a little more angular", 58)
    g.words(60, "Changed: it bulges less and runs straighter from the ground to the neck; twelve flat sides with clear folds instead of sixteen; the upper black part and the opening are wider. "
                "The coils are the same. Not in the game before you say yes to this picture.", 28, width=2880)
    for r, (k, name) in enumerate(KEYS):
        g.y += 18
        g.words(60, name, 40)
        g.pictures([(60 + 970 * i, p) for i, p in enumerate(pics[3 * r:3 * r + 3])], top=8)
    g.image().save(sys.argv[1], quality=91)
