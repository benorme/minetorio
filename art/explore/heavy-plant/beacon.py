"""Beacon: a surveillance radar head on an equipment shelter. Late: moulded
housing, stainless neck, nothing worn."""
from kit import Model, anim
from kit.paint import Paint, at, rect
from painters import T, fan, flat, lamp, louvre, moulded, px, rows, stainless


def bands(f):
    """Obstruction marking: orange and white in 6 px bands, on the face and along the top edge."""
    n = max(f.w, f.h)
    for k in range(n):
        t = T("orange", 0) if (k // 6) % 2 == 0 else T("stencil", 0)
        f.rect(k if f.w >= f.h else 0, 0 if f.w >= f.h else k, 1 if f.w >= f.h else f.w, f.h if f.w >= f.h else 1, t)


def status(f):
    """A dark instrument strip with a row of status lights."""
    f.rect(0, 0, f.w, f.h, T("graphite", 0))
    for i, x in enumerate(range(1, f.w - 1, 2)):
        f.set(x, 1, (("go", 0, 1), ("go", 0, 1), ("screen", 1, 1), ("amber", 0, 1), ("go", 0, 1))[i % 5])


def back(f):
    for x in range(f.w):
        for y in range(f.h):
            f.set(x, y, T("stainless", -1 if x % 4 == 1 or y in (3, f.h - 4) else -2))


def beacon():
    m = Model("beacon", (3, 3), "none", pose={"work": 1.5})
    b = m.part("body")
    kick = Paint(lambda f: f.rect(0, f.h - 1, f.w, 1, T("charcoal", -2)))
    b.box((1, 0, 1), (47, 3, 47), flat("charcoal", -1) + kick, up=flat("charcoal", -1))    # plinth
    shell = moulded("radome", 0, 10)
    door = px(27, 4, "radome", -2, 1, 10) + px(34, 4, "radome", -2, 1, 10) + px(27, 4, "radome", -2, 8, 1) + px(32, 9, "stainless", 1)
    trim = Paint(lambda f: f.rect(0, 0, f.w, 1, T("stainless", 0)))
    b.box((4, 3, 8), (44, 17, 40), shell + trim, south=shell + trim + door + at(4, 3, 19, 3, Paint(status)) + louvre(5, 9, 10, 3, "radome", 0),
          east=shell + trim + at(3, 3, 11, 3, Paint(status)),
          up=moulded("radome", 0, 10) + Paint(lambda f: [f.set(x, y, T("radome", -1)) for y in range(f.h) for x in range(f.w) if x in (0, f.w - 1) or y in (0, f.h - 1)]))   # shelter
    unit = flat("graphite", 0)
    for x in (6, 34):
        b.box((x, 17, 10), (x + 8, 22, 18), unit, south=unit + louvre(1, 1, 6, 3, "graphite", 1), up=flat("graphite", -1))   # condenser units
    b.cyl((24, 17, 24), 6, 14, stainless(0), cap=flat("stainless", -1))                    # neck
    b.cyl((24, 31, 24), 7, 1, flat("steel", -1), cap=flat("steel", 0))                     # bearing ring
    for i, x in enumerate((6, 34)):
        r = m.part("fan%d" % i, anim=anim("spin", (x + 4, 0, 14), (0, 1, 0), "work", scale=150))
        r.box((x + 1, 22, 11), (x + 7, 23, 17), fan("stainless", -1), only=("up",))
    s = m.part("scanner", anim=anim("spin", (24, 0, 24), (0, 1, 0), "work", scale=30))
    face, rear, rim = Paint(bands), Paint(back), flat("stainless", -1)
    s.box((18, 32, 23), (30, 44, 25), rim, south=face, north=rear, up=face)
    s.box((6, 32, 23), (18, 44, 25), rim, south=face, north=rear, up=face, rot=("y", 22.5, (18, 38, 24)))
    s.box((30, 32, 23), (42, 44, 25), rim, south=face, north=rear, up=face, rot=("y", -22.5, (30, 38, 24)))
    s.box((23, 36, 25), (25, 38, 33), flat("stainless", -1))        # feed boom
    s.box((22, 35, 33), (26, 39, 36), flat("graphite", 1), north=flat("graphite", -1))     # horn
    s.box((23, 32, 19), (25, 36, 23), flat("stainless", -2))        # back frame
    s.box((23, 44, 23), (25, 46, 25), flat("stainless", -1))
    b.box((38, 17, 34), (39, 27, 35), flat("stainless", -1))        # whip aerial
    b.box((16, 17, 26), (18, 19, 38), flat("graphite", 1))          # cable trunk to the neck
    m.part("lamp", parent="scanner").box((23, 46, 23), (25, 48, 25), flat("red"), glow=True)
    return m


def models():
    return [beacon()]
