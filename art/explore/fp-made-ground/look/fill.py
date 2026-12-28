"""Landfill: a works on 30 by 26 tiles of it, grass on two sides, a lake on the others.
    python3 art/explore/fp-made-ground/look/fill.py [iso|top|eye|shore|verge]"""
import sys
from world import *                                              # noqa: F403
import layout as L                                               # noqa: E402

lib = load()
borrow(lib, "fp-pipe-c", "pipe"), borrow(lib, "fp-stone-furnace-b", "stone-furnace"), borrow(lib, "fp-small-electric-pole", "small-electric-pole")
borrow(lib, "fp-beacon-a", "beacon"), borrow(lib, "fp-stone-wall-d", "stone-wall"), borrow(lib, "fp-offshore-pump-c", "offshore-pump")
DX, DZ = 9, 9
items = [(n, (x + DX, z + DZ), d, s, p) for n, (x, z), d, s, p in L.factory() if "drill" not in n]
wob = lambda a, s: (hash_(a // 3, s) % 3)                         # noqa: E731


def kind(x, z):
    if x >= 6 + wob(z, 1) and x < 38 + wob(z, 2) // 2 and z >= 7 + wob(x, 3) and z < 30 + wob(x, 4):
        return "landfill"
    return "grass" if z < 9 + wob(x, 5) or x >= 37 else "water"


def scene(level):
    return World(lib, kind, (46, 40), items, [(8.5, 24.3), (30, 26.2), (15.4, 14.3)], level=level, margin=24 if "iso" not in sys.argv else 8)


if __name__ == "__main__":
    what = sys.argv[1:]
    for lv in (2,):
        w = scene(lv)
        if "iso" in what:
            w.iso(1, (22, 21), 1600, 1000).save(OUT / "look-fill-iso.png")
        if "top" in what:
            w.top(1, (23, 20), 1400, 1200).save(OUT / "look-fill-top.png")
        if "eye" in what:
            w.eye((8.2, 1.6, 22.2), 62, -9).save(OUT / "look-fill-eye.png")
        if "shore" in what:
            w.eye((12.0, 2.2, 34.5), 20, -16).save(OUT / "look-fill-shore.png")
        if "verge" in what:
            w.eye((33.5, 2.0, 6.2), 235, -18).save(OUT / "look-fill-verge.png")
