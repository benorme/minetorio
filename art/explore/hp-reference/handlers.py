"""Handlers: a pedestal knuckle-boom material handler, the kind bolted down in
a scrapyard or on a quay. Authored reaching north over the pickup tile; the
upper works slew with arm_rot. Dark foot and machinery, Safety Orange boom.
The long reach is a lattice-boom crane, the bulk machine a grab unloader."""
from rig import *


def hydraulic(split, m="charcoal"):
    """A ram from the side: bright rod above `split`, dark barrel below, gland between."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("steel", 2 if x == 0 else 1) if y < split else T("steel", -1) if y == split else T(m, 2 if x == 0 else 0))
    return Paint(fn)


def ram(p, a, b, x, t, share=.55, m="charcoal"):
    """A cylinder between two pins (z, y), `t` wide at x."""
    dz, dy = b[0] - a[0], b[1] - a[1]
    L = round(math.hypot(dz, dy))
    ang = math.degrees(math.atan2(dz, dy))
    with p.rotated("x", ang, (x + t / 2, a[1], a[0])):
        z = a[0] - t // 2
        p.box((x, a[1], z), (x + t, a[1] + L, z + t), hydraulic(round(L * (1 - share)), m), only=("north", "south", "east", "west"))


def claw(p, z, y, w, x0, lean, h=9, t=2):
    """One jaw: a forged plate, bright at the lip, leaning in."""
    jaw = flat("steel", -2) + rib_v(None, w=1) + Paint(lambda f: (f.rect(0, f.h - 2, f.w, 2, T("steel", 1)), f.rect(0, f.h - 4, f.w, 1, T("steel", -1))))
    p.box((x0, y, z), (x0 + w, y + h, z + t), jaw, up=flat("steel", -2), down=flat("steel", 1), rot=("x", lean, (x0, y + h, z + t / 2)))


def base(m, era, heavy=False):
    b = m.part("base")
    k = "charcoal" if era != "early" else "cast"
    a, c = (1, 31) if heavy else (3, 29)
    b.box((a, 0, a), (c, 2, c), flat("steel", -3), up=flat(k, -1))
    b.box((a + 1, 2, a + 1), (c - 1, 4, c - 1), flat(k, 0), up=flat(k, 0) + bolts(2, "steel"))
    drum(b, (16, 4, 16), 9 if heavy else 8, 6, flat(k, 0) + seam_h(-2, d=-2), n=12)
    if not heavy:
        for ax in ((5, 4, 15, 27, 9, 17), (15, 4, 5, 17, 9, 27)):
            b.box(ax[:3], ax[3:], flat(k, -1))                                  # foot gussets
    disc(b, (16, 10, 16), 11 if heavy else 10, 2, flat("steel", -2), side=ribbed("steel", (0, -3), -1), n=12, under=False)
    return b


def orange(era):
    return flat("orange") + (rivet_row(1, 5, 2, 1) if era == "early" else NOTHING)


def boom_paint(era, n, L, seam=12):
    """Sides of a boom: a pressed web, hoses clipped along it, bands near the head."""
    def fn(f, flip):
        for x in range(f.w):
            if f.h > 4:
                f.step(x, 1, -1), f.step(x, f.h - 2, -1)
        for i in range(n):
            x = 6 + 4 * i
            f.rect(x if not flip else f.w - 2 - x, 0, 2, f.h, T("stencil", -1))
    def web(f):                                                         # pressed web, doubler plates, clipped hose
        if f.h >= 5:
            for x in range(2, f.w - 2):
                f.step(x, 2, -2), f.step(x, f.h - 3, 1)
                for y in range(3, f.h - 3):
                    f.step(x, y, -1)
            for x in range(4, f.w - 2, 7):
                f.set(x, f.h // 2, T("rubber", 1)), f.set(x + 1, f.h // 2, T("rubber", 1))
    b = orange(era) + Paint(web)
    return dict(west=b + Paint(lambda f: fn(f, False)), east=b + Paint(lambda f: fn(f, True)),
                up=b + Paint(lambda f: [f.rect(0, 6 + 4 * i, f.w, 2, T("stencil", -1)) for i in range(n)]))


def handler(name, era="early", tier=1):
    m = Plant(name, (1, 1), era, pose={"arm_rot": .12})
    m.attach = {"rest_ext": 1, "hand": {"part": "arm", "pos": [16, 13, -16]}}
    base(m, era)
    t = m.part("arm", anim=anim("swing", (16, 0, 16), (0, -1, 0), "arm_rot", scale=360))
    k = "cast" if era == "early" else "charcoal"
    skin, dark = orange(era), flat(k)
    disc(t, (16, 12, 16), 9, 2, flat(k, 1), n=8, under=False)
    if era == "early":                                                              # winch deck and slab counterweight
        t.box((8, 14, 17), (24, 22, 26), dark, east=dark + louvre(2, 2, 6, 5), west=dark + louvre(1, 2, 6, 5), up=dark + panel(3, 2, 10, 6, False))
        t.box((7, 13, 25), (25, 23, 30), flat(k, -1), south=flat(k, -1) + rivet_row(1, 5) + bars(tier, x=None, y=3, w=2, h=5), up=flat(k, 0) + bars(tier, x=None, y=1, w=2, h=3))
    else:                                                                           # hydraulic pack in a louvred hood
        t.box((7, 14, 17), (25, 27, 30), dark, east=dark + louvre(2, 3, 9, 8), west=dark + louvre(2, 3, 9, 8), south=dark + panel(2, 2, 14, 9, False) + lit(-3, 3, "go"), up=dark + mesh(3, 5, 12, 6) + bars(tier, x=3, y=1, w=2, h=3))
        t.box((7, 14, 29), (25, 17, 31), flat("safety", -1))
    cheek = seam_h(10, d=-2) + rib_v(1, w=1) + rib_v(-2, w=1) + px(None, -3, "stencil", -2, 5, 1)
    for x in (10, 19):                                                              # king-post cheeks
        t.box((x, 14, 9), (x + 3, 30, 20), skin, east=skin + cheek + px(-4, 4, "steel", 0, 3, 3) + px(-5, 5, "steel", 1, 1, 1), west=skin + cheek + px(3, 4, "steel", 0, 3, 3) + px(4, 5, "steel", 1, 1, 1))
    with t.rotated("x", 28, (16, 25, 15)):                                          # boom: deep at the root, tapering
        t.box((13, 21, -4), (19, 29, 19), skin, **boom_paint(era, 0, 23))
        t.box((13, 23, -15), (19, 28, -4), skin, **boom_paint(era, tier, 11))
        t.box((14, 30, -10), (16, 32, 8), flat("steel", 1), up=flat(k, 1) + px(0, 0, "steel", 2, 2, 7), east=flat(k, 0) + px(-1, 0, "steel", 1, 7, 2), west=flat(k, 0) + px(0, 0, "steel", 1, 7, 2))   # stick ram
        t.box((17, 29, -12), (18, 30, 14), flat("rubber", 1))                       # hose
        t.box((12, 24, -14), (20, 27, -11), flat("steel", -1))                      # elbow pin
    with t.rotated("x", 20, (16, 38, -11)):                                         # stick
        t.box((14, 21, -13), (18, 43, -9), skin + seam_v(None, d=-2) + (px(0, -1, "steel", 1, 4, 6) if era != "early" else px(0, -1, "steel", -1, 4, 2)))
    if era == "early":
        ram(t, (9, 15), (0, 30), 15, 3)
    else:
        ram(t, (8, 15), (-2, 31), 11, 2), ram(t, (8, 15), (-2, 31), 19, 2)
    t.box((13, 20, -19), (19, 23, -13), flat(k, 1))                                 # grab head, jaws
    t.box((12, 18, -20), (20, 20, -12), flat("steel", -2))
    claw(t, -21, 10, 8, 12, 8), claw(t, -13, 10, 8, 12, -8)
    return m


def long_reach():
    m = Plant("long-handed-inserter", (1, 1), "early", pose={"arm_rot": .12})
    m.attach = {"rest_ext": 1, "hand": {"part": "arm", "pos": [16, 13, -48]}}
    base(m, "early")
    t = m.part("arm", anim=anim("swing", (16, 0, 16), (0, -1, 0), "arm_rot", scale=360))
    skin, dark = orange("early"), flat("cast")
    disc(t, (16, 12, 16), 9, 2, flat("cast", 1), n=12, under=False)
    t.box((8, 14, 12), (24, 24, 28), dark, east=dark + louvre(4, 3, 9, 6), west=dark + louvre(4, 3, 9, 6), up=dark + panel(3, 3, 10, 9, False))
    t.box((6, 14, 27), (26, 28, 32), flat("cast", -1), south=flat("cast", -1) + rivet_row(1, 5) + bars(1, x=None, y=4, w=2, h=6), up=flat("cast", 0) + bars(1, x=None, y=1, w=2, h=3))
    side = lattice("orange", 0, 9)
    L = 62
    with t.rotated("x", 30, (16, 22, 14)):                                          # lattice jib
        t.box((13, 19, 14 - L), (19, 26, 16), skin, east=turned(side), west=turned(side), up=lattice("orange", 0, 8), down=lattice("orange", -1, 8), solid=False)
        t.box((12, 19, 8), (20, 26, 17), skin)
        t.box((12, 20, 12 - L), (20, 26, 16 - L), skin, up=skin + px(0, 1, "stencil", -1, 8, 2))
    ez, ey = 14 - L * math.cos(math.radians(30)), 22 + L * math.sin(math.radians(30))
    for x in (9, 21):                                                               # A-frame and pendants
        with t.rotated("x", 14, (16, 24, 22)):
            t.box((x, 24, 21), (x + 2, 47, 23), skin)
    t.box((9, 45, 26), (23, 47, 29), flat("steel", -2))
    ty, tz = 46, 27
    dz, dy = ez - tz, ey - ty
    ln = round(math.hypot(dz, dy))
    for x in (11, 20):
        t.box((x, ty, tz - ln), (x + 1, ty + 1, tz), flat("steel", 0), only=("up", "east", "west", "down"), rot=("x", math.degrees(math.atan2(dy, -dz)), (x, ty, tz)))
    ez, ey = round(ez), round(ey)
    with t.rotated("x", 14, (16, ey, ez)):                                          # stick
        t.box((14, 20, ez - 2), (18, ey + 3, ez + 2), skin)
    t.box((13, 19, -51), (19, 23, -45), flat("cast", 1))
    t.box((12, 18, -52), (20, 20, -44), flat("steel", -2))
    claw(t, -53, 10, 8, 12, 8), claw(t, -45, 10, 8, 12, -8)
    return m


def bulk():
    m = Plant("bulk-inserter", (1, 1), "late", pose={"arm_rot": .12})
    m.attach = {"rest_ext": 1, "hand": {"part": "arm", "pos": [16, 13, -16]}}
    base(m, "late", True)
    t = m.part("arm", anim=anim("swing", (16, 0, 16), (0, -1, 0), "arm_rot", scale=360))
    skin, dark = flat("orange"), flat("graphite")
    disc(t, (16, 12, 16), 11, 2, stainless(0), n=16, under=False)
    t.box((5, 14, 14), (27, 25, 30), dark, east=dark + seam_v(8) + louvre(2, 3, 5, 6), west=dark + seam_v(8), south=dark + mesh(3, 3, 16, 5, "graphite") + lit(-2, 1, "go"), up=dark + bars(3, x=None, y=-2, w=2, h=5))
    t.box((5, 14, 29), (27, 17, 31), stainless(0, True))
    for x in (7, 21):                                                               # twin booms, one each side of the ram
        t.box((x, 14, 8), (x + 4, 32, 19), skin, east=skin + px(-4, 4, "steel", 1, 4, 4), west=skin + px(3, 4, "steel", 1, 4, 4))
    with t.rotated("x", 30, (16, 27, 14)):
        for x in (8, 20):
            t.box((x, 23, -15), (x + 4, 31, 18), skin, **boom_paint("late", 3 if x == 8 else 3, 33))
        t.box((12, 25, -14), (20, 30, -9), dark), t.box((12, 25, -2), (20, 28, 1), dark)
    ram(t, (7, 15), (-3, 33), 14, 4, .5, "graphite")
    with t.rotated("x", 16, (16, 41, -12)):
        t.box((12, 25, -15), (20, 46, -9), skin, south=skin + px(None, 3, "graphite", 0, 4, 14), north=skin + px(None, 3, "graphite", 0, 4, 14))
        t.box((11, 24, -16), (21, 27, -8), stainless(0))
    drum(t, (16, 21, -16), 6, 4, flat("graphite", 1), n=8, cap=flat("graphite", 1))
    for a in range(4):                                                              # orange-peel grab, four tines
        jaw = flat("steel", -2) + rib_v(None, w=1) + Paint(lambda f: f.rect(0, f.h - 2, f.w, 2, T("steel", 1)))
        with t.rotated("y", 90 * a + 45, (16, 0, -16)):
            t.box((13, 15, -9), (19, 23, -7), jaw)
            t.box((14, 10, -11), (18, 16, -9), jaw)
    return m


def models():
    return [handler("inserter"), handler("fast-inserter", "middle", 2), long_reach(), bulk()]
