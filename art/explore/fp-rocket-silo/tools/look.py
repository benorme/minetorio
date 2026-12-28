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
PLANT = [("assembling-machine-3", (1, 1)), ("lab", (5, 1)), ("electric-furnace", (13, 1)), ("oil-refinery", (17, 1)), ("storage-tank", (18, 7)), ("beacon", (18, 11)),
         ("big-mining-drill", (0, 6)), ("assembling-machine-2", (1, 12)), ("chemical-plant", (18, 15))]


def yard(open_=0, extra=()):
    """The silo among Field Plant's machines, fed on two sides."""
    its = [("rocket-silo", (7, 6), 0, 0, {"progress": open_})] + [(n, a, 0, 0, None) for n, a in PLANT]
    its += [("transport-belt", (x, 16), 4, 0, None) for x in range(5, 18)]
    its += [("inserter", (x, 15), 8, 0, None) for x in (10, 11, 12)] + [("fast-inserter", (16, z), 12, 0, None) for z in (9, 10, 11)] + [("steel-chest", (17, z), 0, 0, None) for z in (9, 10, 11)]
    pl = P.Place(lib, "yard", (23, 19), lambda x, z: "stone" if 5 <= x < 18 and 5 <= z < 17 else "grass", its, [(8.2, 17.3), (14.5, 17.4), (5.4, 11.2)])
    pl.extra += list(extra)
    return pl


def cycle():
    """Shut, opening, and holding the rocket."""
    ims = [iso(q + WHO, 2, 10) for q in (silo(), silo(.5), silo(1) + rocket())]
    caps = "Shut: parts go in at any side", "The cover opens, the claws lean in", "Held for launch"
    out = Image.new("RGB", (sum(i.width for i in ims) + 40, max(i.height for i in ims) + 60), P.BG)
    x = 0
    for i, c in zip(ims, caps):
        out.paste(i, (x, out.height - 60 - i.height))
        P.text(out, (x + i.width / 2, out.height - 44), c, 30, P.INK, "ma")
        x += i.width + 20
    return out


SHOTS = {
    "cycle": cycle,
    "rocket": lambda: eye(rocket(0) + person(5.6, 7.6) + person(1.9, 6.6), 1100, 1500, pos=(72 + 70, 13, 72 + 95), yaw=-37, pitch=33, fov=88),
    "yard": lambda: yard().iso(2),
    "yard-open": lambda: yard(1, rocket(at=(7, 6))).iso(2),
    "yard-eye": lambda: yard().eye(dict(pos=(5.6 * 16, 13, 18.6 * 16), yaw=24, pitch=6), 1600, 900),
    "top": lambda: R.render(lib, R.top(6), silo())[0].convert("RGB"),
    "black": lambda: black(),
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
def black():
    """The outline alone: shut, and with the rocket up."""
    ims = [R.render(lib, R.iso(1), q)[0] for q in (silo(), silo(1) + rocket(), rocket(0))]
    out = Image.new("RGB", (sum(i.width for i in ims) + 160, max(i.height for i in ims) + 60), P.BG)
    x = 40
    for i in ims:
        out.paste(P.BLACK, (x, out.height - 30 - i.height), P.mask_of(i))
        x += i.width + 40
    return out


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for n in sys.argv[1:]:
        P.save(SHOTS[n](), OUT / ("look-%s.png" % n))
        print(OUT / ("look-%s.png" % n))
