"""Handlers: a pedestal material handler, as on a dock or in a scrapyard.
Dominant line: the orange boom. Rams either side, hoses along the top, a
counterweight and power pack behind, a clamshell in front."""
from kit import Model, anim
from kit.paint import Paint
from fit import ALL5, EW, NS, drum, slab
from painters import (T, bars, boltrow, disc, flat, lamp, louvre, px, rows, weld, words)


def handler(name, fast=False):
    m = Model(name, (1, 1), "none", pose={"arm_rot": .12}, res=32, contact=0)
    m.attach = {"rest_ext": 1, "hand": {"part": "arm", "pos": [16, 14, -16]}}
    M = "charcoal" if fast else "cast"
    org, dark = flat("orange"), flat(M)
    b = m.part("base")
    b.box((3, 0, 3), (29, 2, 29), flat("concrete", 0), up=flat("concrete", 1))
    b.box((6, 2, 6), (26, 4, 26), dark, up=flat(M, 1) + boltrow(1, 1, 5, 4) + boltrow(1, -3, 5, 4))
    drum(b, (16, 4, 16), 8, 5, flat(M, 0), n=8, core=False)
    t = m.part("arm", anim=anim("swing", (16, 0, 16), (0, -1, 0), "arm_rot", scale=360))
    drum(t, (16, 8, 16), 10, 3, (org if fast else rows("steel", (0,), -2) + Paint(lambda f: [f.step(x, y, -1) for x in range(0, f.w, 2) for y in range(f.h)])),
         cap=disc(M, 0, rim=1), n=12, core=False)                                                          # slew ring
    t.box((8, 11, 9), (24, 13, 28), dark, up=flat(M, 1))                                                  # machinery deck
    n = 2 if fast else 1
    t.box((7, 13, 23), (25, 22, 29), dark, south=dark + bars(n, "stencil", x=2, y=2, w=2, h=5) + px(11, 3, "safety", 0, 5, 1), up=flat(M, 1) + bars(n, "stencil", x=2, y=0, w=2, h=5) + boltrow(-3, 2, 1))    # counterweight
    pack = flat(M, 1)
    t.box((19, 13, 17), (24, 20, 23), pack, east=pack + louvre(1, 1, 4, 5), up=pack + px(1, 1, "steel", 1, 2, 2))          # hydraulic pack
    if fast:
        t.box((8, 13, 17), (13, 20, 23), pack, west=pack + louvre(1, 1, 4, 5) + lamp(-2, 0, "go"), up=pack)
    # king post: two cheek plates carrying the boom pin
    for x in (10, 19):
        q = org + weld("h", -4) + px(3, 2, "steel", 0, 2, 2)
        t.box((x, 13, 8), (x + 3, 30, 17), org, east=q, west=q)
    band = Paint(lambda f: [f.rect(f.w - 9 - 4 * k, 0, 2, f.h, T("stencil", -1)) for k in range(n)] and None)
    bandw = Paint(lambda f: [f.rect(7 + 4 * k, 0, 2, f.h, T("stencil", -1)) for k in range(n)] and None)
    bandu = Paint(lambda f: [f.rect(0, 7 + 4 * k, f.w, 2, T("stencil", -1)) for k in range(n)] and None)
    pins = lambda d: px(d, 2, "steel", 1, 2, 2)                                                            # noqa: E731
    with t.rotated("x", 22, (16, 26, 12)):                                                                 # box-section boom, tapering
        t.box((13, 23, -4), (19, 29, 15), org, east=org + pins(2) + weld("h", -2), west=org + pins(-4) + weld("h", -2), up=org)
        t.box((14, 24, -15), (18, 28, -4), org, east=org + band, west=org + bandw, up=org + bandu)
        t.box((14, 29, -13), (15, 30, 13), flat("rubber", 1), only=("up", "west", "east", "north"))        # hoses clipped along the top
        t.box((16, 29, -9), (18, 31, 6), flat("steel", 1), up=flat("steel", 1) + px(0, 7, "charcoal", 1, 2, 9), east=flat("steel", 1) + px(0, 0, "charcoal", 1, 9, 2), only=ALL5)     # stick ram: barrel and bright rod
    for x in ((11, 20) if fast else (20,)):                                                                # lift rams, barrel and rod
        with t.rotated("x", -24, (16, 14, 8)):
            t.box((x - 1 if x == 20 else x - 1, 12, 5), (x + 2, 21, 8), flat("charcoal", 1))
            t.box((x, 21, 6), (x + 1, 31, 7), flat("steel", 2), only=NS + EW)
    with t.rotated("x", 20, (16, 36, -11)):                                                                # stick
        s = org + px(1, 3, "steel", 1, 2, 2)
        t.box((13, 24, -14), (19, 39, -9), org, east=s, west=s)
        t.box((14, 19, -13), (18, 24, -10), flat("steel", 1 if fast else 0))
    t.box((14, 19, -18), (18, 23, -14), dark)                                                              # rotator
    t.box((10, 16, -21), (22, 19, -11), flat(M, 1), side=flat(M, 1) + boltrow(1, 1, 4, 3))                    # clamshell head
    tooth = flat("steel", -1) + px(0, -2, "steel", 1, 99, 2) + Paint(lambda f: [f.set(x, f.h - 1, None) for x in range(2, f.w, 3)] if f.w > 4 else None)
    for z in (-22, -13):
        t.box((10, 11, z), (22, 16, z + 3), tooth, solid=False)
    if fast:
        t.box((20, 24, 0), (22, 26, 3), dark, north=lamp(0, 0, "lamp", 0, 2, 2))
    return m


def models():
    return [handler("inserter"), handler("fast-inserter", True)]
