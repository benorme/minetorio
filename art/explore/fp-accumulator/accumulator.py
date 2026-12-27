"""Accumulator: a tray-mounted station battery. Two steel trays of tall black cells,
their copper links running on to the next unit on all four sides, and between them a
breaker cabinet carrying a hydrometer: the lit float stands as high as the charge."""
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bolts, box, chequer, door, fill, frame, hazard, hseam, light, plate, pocket, ribs, run, shade, text)
from shapes import lamp, lug, skid

STATES = {"accumulator": ("cold", 4, .6),            # charging: blue, the float climbing
          "accumulator-full": ("go", 0, 1),          # full: green, at the top
          "accumulator-draining": ("amber", 0, .3)}  # draining: amber, sinking
CELLS = [(3, 16), (18, 31), (33, 46), (48, 61)]
TOP = 42


def jar(f):
    """Ebonite cell: moulded ribs, a filling line, a paler lid flange."""
    fill("graphite", .9)(f)
    for y in range(f.h):
        for x in range(f.w):
            if y > 6 and x % 4 == 1:
                add(f, x, y, .8)
            if y > 6 and x % 4 == 2:
                add(f, x, y, -.7)
    f.rect(0, 0, f.w, 3, T("char", .8))
    f.rect(0, 3, f.w, 1, T("ink"))


def lid(f):
    fill("char", .3)(f)
    frame("char", 1.2, 1)(f)


def vent(f):
    """Screw-in vent cap: round, slotted for a key."""
    fill("radome", .2)(f)
    for x in (0, f.w - 1):
        for y in (0, f.h - 1):
            f.set(x, y, T("char", -.5))
    f.rect(f.w // 2, 1, 1, f.h - 2, T("ink"))


def float_(mat, tone):
    """The lit float, graduated like a hydrometer stem."""
    return Paint(lambda f: [f.set(x, y, ("ink", 0) if y % 4 == 3 else (mat, tone - (mat == "cold" and x in (0, f.w - 1)), 1)) for y in range(f.h) for x in range(f.w)] and None)


def gauge(mat, tone, n):
    """The same reading for whoever looks down: one, two or three lit bars in the roof."""
    def fn(f):
        f.rect(2, 2, 12, 8, T("ink"))
        for i in range(3):
            f.rect(3 + 4 * i, 3, 2 + (i < 3), 6, (mat, tone, 1) if i < n else T("graphite", 1.5))
    return Paint(fn)


def cage(f):
    """Sight-glass guard: corner posts and two hoops, open between."""
    for y in range(f.h):
        for x in range(f.w):
            on = x < 2 or x >= f.w - 2 or y in (0, f.h - 1) or y == f.h // 2
            f.set(x, y, T("kiosk", 1.4 if x in (0, f.w - 1) else .4) if on else None)


def build(name):
    mat, tone, level = STATES[name]
    m = Model(name, (2, 2), "none", res=32, contact=0, pose={"progress": level})
    b = m.part("body")
    k = fill("kiosk", .3)
    fp = pocket(10, -21, y=2, h=3, c="kiosk")
    skid(b, (1, 1), (63, 63), 0, 7, "char", up=fill("char", .1) + chequer() + frame("kiosk", .6, 2), ns=fp, ew=fp)
    copper = fill("copper", -.3) + Paint(lambda f: [add(f, x, 0, .7) for x in range(f.w)] and None)
    strap = fill("copper", -.4)
    for r in (0, 1):
        z = lambda a, c: (a, c) if r == 0 else (64 - c, 64 - a)          # noqa: E731  the south rank mirrors the north
        z0, z1 = z(2, 27)
        side = k + ribs(15, 2, .6, start=14) + bolts(y=2, pitch=5) + hseam(4)
        long = side + text("48V" if r else "21T", 18, 9) + run(20, 4, 9) + run(47, 4, 7)
        b.box((2, 7, z0), (62, 27, z1), side, north=long, south=long, up=fill("kiosk", .7))
        z0, z1 = z(3, 26)
        for x0, x1 in CELLS:
            b.box((x0, 27, z0), (x1, TOP, z1), Paint(jar), up=Paint(lid))
            c0, c1 = z(12, 17)
            b.box((x0 + 4, TOP, c0), (x1 - 4, TOP + 3, c1), fill("radome", -.8), up=Paint(vent)).clean = True
        y0, y1 = TOP, TOP + 3
        o0, o1 = z(5, 9)
        i0, i1 = z(20, 24)
        for x0, x1 in ((0, 11), (23, 41), (53, 64)):
            b.box((x0, y0, o0), (x1, y1, o1), copper, up=strap + bolts(y=1, pitch=max(3, x1 - x0 - 5), d=2))
        for x0, x1 in ((8, 26), (38, 56)):
            b.box((x0, y0, i0), (x1, y1, i1), copper, up=strap + bolts(y=1, pitch=13, d=2))
        s0, s1 = z(0, 5)
        b.box((30, y0, s0), (34, y1, s1), copper, up=strap)
    # the breaker cabinet, standing out of the cells
    d = k + door(2, 6, 8, 34, handle=False) + box(4, 16, 4, 9, "ink") + box(5, 17, 2, 4, "valve", 1) + box(4, 28, 4, 4, "safety", .8)
    n = k + bolts(y=1, pitch=4) + box(3, 4, 8, 6, "ink") + box(5, 5, 2, 4, "valve", 1) + box(13, 4, 5, 5, "safety", 1) + box(15, 5, 1, 3, "ink")
    b.box((22, 7, 27), (42, 55, 37), k, east=d, west=d, north=n, south=n, up=fill("kiosk", .5) + bolts(y=1, pitch=4))
    b.box((26, 55, 27), (38, 69, 37), Paint(cage), only=("north", "south", "east", "west"), solid=False)
    b.box((24, 69, 26), (40, 71, 38), k, up=fill("kiosk", .7) + gauge(mat, tone, round(level * 3)))
    c = m.part("float", anim=anim("slide", (32, 55, 32), (0, 1, 0), "progress", scale=12))
    c.box((29, 43, 29), (35, 56, 35), float_(mat, tone), only=("north", "south", "east", "west", "up"))
    for x in (7, 55):
        lug(b, x, 7, 32, "z", "kiosk", 1.6, s=12)
    return m


def models():
    return [build(n) for n in STATES]
