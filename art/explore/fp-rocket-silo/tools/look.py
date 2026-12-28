#!/usr/bin/env python3
"""Pictures the shared presenter cannot take: the silo open, the rocket standing in it.

    python3 art/explore/fp-rocket-silo/tools/look.py closed open eye launch sheet shape"""
import math
import sys
from pathlib import Path
from PIL import Image
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2] / "_shared2"))
import present as P                                              # noqa: E402
import render as R                                               # noqa: E402

SLUG = "fp-rocket-silo"
OUT = P.OUT / SLUG / "sheets"
lib = P.load(SLUG)
STAND = 62                      # px from the ground to the engine bells when the claws hold it


def silo(open_=0, at=(0, 0), d=0):
    return R.placed(lib.mesh("rocket-silo", 0, {"progress": open_}), 9, 9, at, d)


def rocket(y=STAND, at=(0, 0), d=0):
    return [q for q in R.placed(lib.mesh("rocket-silo-rocket"), 4, 4, (at[0] + 2.5, at[1] + 2.5), d, y / 2)]


def person(x, z, y=0):
    return [((p[0], p[1] + y / 2, p[2]), *r) for p, *r in P.person(lib, x, z)]


def iso(qs, k=2, pad=30):
    c = R.render(lib, R.iso(k), qs)[0]
    im = Image.new("RGB", (c.width + 2 * pad, c.height + 2 * pad), P.BG)
    im.paste(c.convert("RGB"), (pad, pad), P.mask_of(c))
    return im


def eye(qs, w=1600, h=1000, **spec):
    c = R.Canvas(w, h, (*P.SKY, 255), persp=True)
    g = P.ground_quads(lib, "look", lambda x, z: "grass", -40, -40, 56, 56)
    return c.quads(lib, R.Eye(w, h, **{"fov": 70, **spec}), qs + g).image()


WHO = person(2.2, 9.4) + person(7.6, 9.8)
SHOTS = {
    "closed": lambda: iso(silo() + WHO),
    "open": lambda: iso(silo(1) + rocket() + WHO, 2),
    "half": lambda: iso(silo(.5) + WHO, 2),
    "empty": lambda: iso(silo(1) + WHO, 2),
    "eye": lambda: eye(silo() + WHO, pos=(72 + 60, 13, 144 + 60), yaw=-32, pitch=5),
    "eye2": lambda: eye(silo() + WHO, pos=(20, 13, 144 + 26), yaw=30, pitch=3),
    "deck": lambda: eye(silo() + person(4, 7.2, 40), pos=(118, 20 + 13, 130), yaw=-38, pitch=-6),
    "launch": lambda: eye(silo(1) + rocket() + WHO, 1200, 1500, pos=(72 + 130, 13, 144 + 150), yaw=-41, pitch=24),
    "lip": lambda: eye(silo(1), pos=(110, 80, 110), yaw=-45, pitch=-42),
}
if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for n in sys.argv[1:]:
        P.save(SHOTS[n](), OUT / ("look-%s.png" % n))
        print(OUT / ("look-%s.png" % n))
