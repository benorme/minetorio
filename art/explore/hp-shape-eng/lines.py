"""Conveyors, handlers and the wall: the things laid by the thousand.

Belt: a rubber belt on channel stringers, legs with sole plates, idler shafts
through the web. The curve is a powered turn with stringers rolled to the bend.
Handler: a pedestal loader. Slew ring on a bolted pedestal, turret with a
counterweight, two-piece boom moved by rams, clamshell grab.
Wall: one poured section with a splayed foot and a weathered (chamfered) top."""
import math
from kit import Model, anim, belt
from kit.paint import Paint, at, hash_, rect
from painters import (NOTHING, T, bare, bars, cast, concrete, flat, galv, hatch, iron, lamp, louvre, nameplate, on, plate, px, rows, stainless)
from parts import ALL5, beam, bolts, drum, edgebolts, strut

LO, HI, TOP = 6, 26, 10
S4 = ("north", "south", "east", "west")
S5 = S4 + ("up",)


def conveyor(name, tier):
    m = Model(name, (1, 1), "belt", res=32, contact=0)
    late = tier == 3
    pitch = 16 if not late else 8
    W = HI - LO

    def texel(lat, s):
        e = abs(lat - W / 2)
        q = (s + e * .8) % pitch
        if 2 < e < W / 2 - 1.5 and q < 1.2:
            return T("rubber", 2)                               # moulded chevron
        if 2 < e < W / 2 - 1.5 and q > pitch - 1.2:
            return T("rubber", -1)                              # its shade
        if e > W / 2 - 1:
            return T("rubber", -1)
        return T("rubber", 1 if hash_(int(lat), int(s) % 32, 3) % 9 == 0 or e < 1.5 else 0)     # dusty wear along the middle
    belt.strips(m, texel, LO, HI)
    belt.surface(m, TOP, LO, HI)
    mat = "stainless" if late else "charcoal"
    base = stainless(0, True) if late else flat("charcoal")
    y0, y1 = (0, 14) if late else (5, 13)
    mark = bars(3, "ink", 0, 1, 1, 2) if late else bars(1, "stencil", 0, 1, 1, 2)

    def side(f):                                                # channel: lit top flange, shaded web, idler shaft ends
        if late:
            f.rect(0, f.h - 3, f.w, 3, T("graphite", 0))
            for x in range(4, f.w, 8):
                f.set(x, f.h - 7, T("steel", -1)), f.step(x, f.h - 6, -2)
            return
        for x in range(f.w):
            f.set(x, 0, T(mat, 2)), f.set(x, 1, T(mat, 1)), f.set(x, f.h - 1, T(mat, 1))
            for y in range(2, f.h - 1):
                f.set(x, y, T(mat, -1))
        for x in range(8, f.w, 16):
            f.rect(x - 1, 4, 3, 2, T("steel", -1)), f.set(x, 4, T("steel", 2))
    ch = base + on(side)

    def toprail(f):
        n = 3 if late else 1
        L = max(f.w, f.h)
        if L == 32:
            for k in range(n):
                a = 16 - 3 * n // 2 + 3 * k
                f.rect(*((1, a, 1, 2) if f.h > f.w else (a, 1, 2, 1)), T("ink" if late else "stencil"))
    top = (stainless(1) if late else flat("charcoal", 1)) + on(toprail)
    dark = flat("rubber", -1)
    p = m.part("rails", shapes=[0])
    for x in (2, 27):
        p.box((x, y0, 0), (x + 3, y1, 32), base, east=ch, west=ch, up=top, only=ALL5)
        if not late:
            p.box((x, 1, 14), (x + 3, 5, 18), beam("charcoal"), only=("north", "south", "east", "west"))
            p.box((x - 1, 0, 13), (x + 4, 1, 19), flat("charcoal", 0), up=flat("charcoal", 1) + bolts([(0, 1), (0, -2)]), only=ALL5)
    p.box((5, 7, 0), (27, 9, 32), dark, only=("north", "south", "up"))
    if not late:
        p.box((5, 2, 15), (27, 4, 17), flat("charcoal", -1), only=("north", "south", "up"))       # cross-tie

    def bend(m, code):
        p = m.part("rails")

        def bx(x0, z0, x1, z1, paint, a, b, **kw):
            if code == 2:
                x0, x1 = 32 - x1, 32 - x0
            return p.box((x0, a, z0), (x1, b, z1), paint, **kw)

        def rolled(f):                                          # the rolled stringer has no shafts, only its flanges
            f.rect(0, 0, f.w, 1, T(mat, 2)), f.rect(0, 1, f.w, 1, T(mat, 1)), f.rect(0, 2, f.w, f.h - 3, T(mat, -1)), f.rect(0, f.h - 1, f.w, 1, T(mat, 1))
        ox = 0 if code == 1 else 32
        for deg, z0, z1 in ((15, -7, 8), (45, -8, 8), (75, -8, 7)):                                            # outer stringer in three mitred lengths
            x0, x1 = (26, 30) if code == 1 else (2, 6)
            q = p.box((x0, y0, z0), (x1, y1, z1), base, side=on(rolled) if not late else ch, up=flat(mat, 1), only=ALL5, rot=("y", -deg if code == 1 else deg, (ox, 0, 0)))
            q.raw = True
        bx(0, 0, 5, 5, base, y0, y1, side=ch, up=stainless(1) if late else flat("charcoal", 1), only=ALL5)
        if not late:
            for x, z in ((18, 18), (27, 2), (2, 27)):
                bx(x, z, x + 3, z + 3, flat("charcoal"), 1, 5, only=("north", "south", "east", "west"))
                bx(x - 1, z - 1, x + 4, z + 4, flat("charcoal"), 0, 1, only=ALL5)
        a, b = (5, 27) if code == 1 else (5, 27)
        p.box((a, 7, 0), (b, 9, 1), dark, only=("north",))
        x = 0 if code == 1 else 31
        p.box((x, 7, 5), (x + 1, 9, 27), dark, only=("west" if code == 1 else "east",))
    m.by_shape((1, 2), bend)
    return m


def handler(name, fast=False):
    m = Model(name, (1, 1), "none", pose={"arm_rot": .12}, res=32, contact=0)
    m.attach = {"rest_ext": 2, "hand": {"part": "arm", "pos": [16, 14, -16]}}
    O = plate("orange", 0, 0) if fast else flat("orange")
    dark = flat("charcoal") if fast else iron()
    b = m.part("base")
    b.box((3, 0, 3), (29, 2, 29), dark, up=dark + bolts([(2, 2), (-3, 2), (2, -3), (-3, -3), (12, 2), (12, -3)]), only=ALL5)     # sole plate
    drum(b, (16, 2, 16), 8, 7, dark, cap=dark)                                                                 # pedestal
    drum(b, (16, 9, 16), 10, 2, on(lambda f: [f.set(x, y, T("steel", -2 + 2 * (x % 2))) for y in range(f.h) for x in range(f.w)]), cap=flat("steel", -2))     # toothed slew ring
    t = m.part("arm", anim=anim("swing", (16, 0, 16), (0, -1, 0), "arm_rot", scale=360))
    n = 2 if fast else 1
    mk = bars(n, x=1, y=1, w=2, h=3)
    if fast:
        t.box((7, 11, 7), (25, 18, 21), O, up=O, only=ALL5 + ("down",))                                         # enclosed slew drive housing
        t.box((7, 11, 21), (25, 28, 29), flat("charcoal"), south=flat("charcoal") + louvre(2, 3, 14, 8) + lamp(3, 13, "go") + lamp(5, 13, "amber"), up=flat("charcoal", 1) + mk)    # hydraulic pack
    else:
        t.box((8, 11, 5), (24, 14, 23), iron(1), only=ALL5)                                                               # turntable
        t.box((7, 13, 22), (25, 22, 28), iron(0), south=iron(0) + nameplate(5, 3, 8, 4), up=iron(1) + mk)      # cast counterweight
        t.box((21, 14, 8), (25, 20, 14), iron(1), up=flat("steel", -1))                                        # slew motor
    ky = 18 if fast else 14
    for x in (10, 20):                                                                                         # king-post cheeks, tapered to the boom pin
        out = O + on(lambda f: (f.rect(2, 2, 3, 3, T("steel", -1)), f.set(3, 3, T("steel", 2))))
        t.box((x, ky, 9), (x + 2, 25, 21), O, only=("north", "south", "east", "west", "up"))
        t.box((x, 25, 11), (x + 2, 32, 18), O, east=out, west=out, only=ALL5)
    steel = flat("steel", 1)
    band = on(lambda f: [f.rect(0, y, f.w, 2, T("stencil")) for y in ((17, 13)[:n])])
    P0, P1, P2 = (28, 15), (40, -9), (22, -16)                                                                 # pivot, elbow, wrist as (y, z)
    strut(t, "yz", 12, P0, (33, 5), 8, 8, O + (band if False else NOTHING))                                    # boom foot, deep section
    strut(t, "yz", 13, (31, 9), P1, 6, 6, O + band, only=S5)                                                            # boom
    strut(t, "yz", 14, (43, -8), P2, 4, 4, O if not fast else O + on(lambda f: f.rect(0, 0, f.w, 9, T("steel", 0))), only=S4)      # stick
    t.box((12, 38, -11), (20, 42, -7), flat("orange", -1), east=flat("orange", -1) + px(1, 1, "steel", 1, 2, 2), west=flat("orange", -1) + px(1, 1, "steel", 1, 2, 2))      # elbow pin
    for x in ((11, 19) if fast else (15,)):                                                                    # boom ram: barrel and bright rod
        strut(t, "yz", x, (14, 7), (24, 0), 2, 3, flat("charcoal", 1), only=S5)
        strut(t, "yz", x, (23, 1), (33, -4), 2, 2, steel, only=S4)
    strut(t, "yz", 15, (37, 6), (42, -5), 2, 2, flat("charcoal", 1), only=S5)                                           # stick ram on the boom's back
    strut(t, "yz", 15, (42, -4), (44, -9), 2, 1, steel, only=S4)
    strut(t, "yz", 19, (30, 13), (39, -6), 1, 1, flat("rubber", 1), only=("south", "east", "north"))                                            # hose down the side
    t.box((13, 20, -19), (19, 24, -13), dark)                                                                  # grab head
    jaw = bare(-1, True) + on(lambda f: f.rect(0, f.h - 2, f.w, 2, T("steel", 1)))
    t.box((12, 11, -21), (20, 20, -18), jaw)                                                                   # clamshell jaws
    t.box((12, 11, -14), (20, 20, -11), jaw)
    return m


H = 40


def wall():
    m = Model("stone-wall", (1, 1), "pipe", res=32, contact=0)
    C, lit = concrete(), concrete(1)
    # (y0, y1, half-width) of each course of the section: foot, haunch, stem, weathered top
    sec = ((0, 5, 13), (5, 8, 10), (8, H - 2, 8), (H - 2, H, 6))
    hub = m.part("hub")
    for a, b, w in sec:
        hub.box((16 - w, a, 16 - w), (16 + w, b, 16 + w), C, up=lit, only=ALL5)

    def arm(p, side):
        for a, b, w in sec:
            lo, hi = {"north": ((16 - w, a, 0), (16 + w, b, 16 - w)), "south": ((16 - w, a, 16 + w), (16 + w, b, 32)),
                      "west": ((0, a, 16 - w), (16 - w, b, 16 + w)), "east": ((16 + w, a, 16 - w), (32, b, 16 + w))}[side]
            p.box(lo, hi, C, up=lit, only=("east", "west", "up") if side in ("north", "south") else ("north", "south", "up"))
    m.connect(None, arm)
    return m


def models():
    return [conveyor("transport-belt", 1), conveyor("express-transport-belt", 3), handler("inserter"), handler("fast-inserter", True), wall()]
