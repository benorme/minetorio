"""Chest, wall, pipe, tank."""
from kit import Model, anim
import painters as P


# ---- Kit: a pressed-steel site box on skid runners -------------------------------------
def steel_chest():
    m = Model("steel-chest", (1, 1), "none")
    b = m.part("body")
    for x in (2, 12):
        b.box((x, 0, 2), (x + 2, 2, 14), P.plain("iron", 1))
    angles = P.rect(0, 0, 1, 99, "iron", 1) + P.rect(-1, 0, 1, 99, "iron", 1) + P.px(0, 1, "iron", 3) + P.px(-1, 1, "iron", 3)
    b.box((2, 2, 2), (14, 10, 14), P.pressed("drab", 12, bolts=False) + angles)
    lid = P.plain("drab", 1) + P.rect(0, 6, 99, 1, "drab", 2) + P.rect(0, 7, 99, 1, "drab", 0) + P.tier(3, "kit", -1, -1, bar=(1, 3), gap=1)
    b.box((1, 10, 1), (15, 13, 15), P.sheet("drab", 1), up=lid)
    b.box((7, 7, 14), (9, 11, 15), P.plain("zinc", 2))              # hasp
    return m


# ---- One poured section: kicker, stem, arris. The node is the same section. -------------
def stone_wall():
    m = Model("stone-wall", (1, 1), "pipe")
    c = P.plain("concrete", 1)                                      # wear.py lays the board marks by world position
    top = P.plain("concrete", 3)
    n = m.part("node")
    n.box((2, 0, 2), (14, 4, 14), c, up=P.plain("concrete", 2))
    n.box((3, 4, 3), (13, 19, 13), c, up=P.plain("concrete", 2))
    n.box((4, 19, 4), (12, 20, 12), P.plain("concrete", 2), up=top)
    arms = {
        "north": (((2, 0, 0), (14, 4, 2)), ((3, 4, 0), (13, 19, 3)), ((4, 19, 0), (12, 20, 4))),
        "south": (((2, 0, 14), (14, 4, 16)), ((3, 4, 13), (13, 19, 16)), ((4, 19, 12), (12, 20, 16))),
        "west": (((0, 0, 2), (2, 4, 14)), ((0, 4, 3), (3, 19, 13)), ((0, 19, 4), (4, 20, 12))),
        "east": (((14, 0, 2), (16, 4, 14)), ((13, 4, 3), (16, 19, 13)), ((12, 19, 4), (16, 20, 12))),
    }

    def arm(p, side):
        k, s, a = arms[side]
        p.box(*k, c, up=P.plain("concrete", 2))
        p.box(*s, c, up=P.plain("concrete", 2))
        p.box(*a, P.plain("concrete", 2), up=top)
    m.connect(None, arm)
    return m


# ---- Kit: flanged zinc pipe on concrete saddles -----------------------------------------
def pipe():
    m = Model("pipe", (1, 1), "pipe")
    ends = {"north": ((5, 2, 0), (11, 8, 4)), "south": ((5, 2, 12), (11, 8, 16)), "west": ((0, 2, 5), (4, 8, 11)), "east": ((12, 2, 5), (16, 8, 11))}

    def arm(p, side):
        ns = side in ("north", "south")
        p.box(*ends[side], P.pipe_side(), up=P.pipe_top(ns), **{side: P.pipe_end()})
    m.connect(None, arm)
    r = m.part("run_ns", shapes=[5])
    r.box((5, 2, 4), (11, 8, 12), P.pipe_side(), up=P.pipe_top(True))
    r.box((4, 1, 7), (12, 9, 9), P.flange(), up=P.plain("iron", 2))
    r.box((3, 0, 6), (13, 1, 10), P.plain("concrete", 1))
    r = m.part("run_ew", shapes=[10])
    r.box((4, 2, 5), (12, 8, 11), P.pipe_side(), up=P.pipe_top(False))
    r.box((7, 1, 4), (9, 9, 12), P.flange(), up=P.plain("iron", 2))
    r.box((6, 0, 3), (10, 1, 13), P.plain("concrete", 1))
    f = m.part("fitting", shapes=[c for c in range(16) if c not in (5, 10)])
    f.box((4, 1, 4), (12, 9, 12), P.flange(), up=P.plain("iron", 2) + P.rect(None, None, 4, 4, "iron", 1))      # a cast fitting
    f.box((3, 0, 3), (13, 1, 13), P.plain("concrete", 1))
    return m


# ---- Kit: a bolted sectional tank --------------------------------------------------------
def zinc_panels():
    """Bolted sections: a seam every 8, two lap seams, bolts where they cross."""
    def fn(f):
        P.sheet("zinc", 2)(f)
        for y in (9, 18):
            f.rect(0, y, f.w, 1, ("zinc", 1))
        if f.w >= 10:
            n = round(f.w / 8)
            for i in range(1, n):
                x = i * f.w // n
                f.rect(x, 0, 1, f.h, ("zinc", 1))
                for y in (9, 18):
                    f.set(x, y, ("zinc", 0))
    return P.Paint(fn)


def tank_roof():
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("zinc", 2))
        f.rect(f.w // 2, 0, 1, f.h, ("zinc", 1)), f.rect(0, f.h // 2, f.w, 1, ("zinc", 1))
    return P.Paint(fn)


def storage_tank():
    m = Model("storage-tank", (3, 3), "none", pose={"progress": .6})
    b = m.part("tank")
    b.box((2, 0, 2), (46, 2, 46), P.CONCRETE, up=P.PAD)
    b.cyl((24, 2, 24), 21, 28, zinc_panels(), cap=tank_roof())
    b.cyl((24, 30, 24), 18, 2, P.plain("zinc", 1), cap=tank_roof())
    b.cyl((24, 32, 24), 10, 2, P.plain("zinc", 1), cap=tank_roof())
    b.box((21, 34, 21), (27, 36, 27), P.plain("iron", 1), up=P.plain("iron", 2) + P.rect(None, None, 2, 1, "zinc", 2))    # hatch
    b.box((23, 36, 23), (25, 39, 25), P.plain("zinc", 1))           # vent
    b.box((21, 2, 45), (25, 33, 46), P.ladder())
    b.box((18, 30, 42), (28, 31, 46), P.plain("zinc", 1), up=P.grating("zinc"))     # landing
    # ports: north at x 8, west at z 8, south at x 40, east at z 40
    ns, ew = P.pipe_top(True), P.pipe_top(False)
    b.box((5, 2, 0), (11, 8, 12), P.pipe_side(), up=ns, north=P.pipe_end())
    b.box((0, 2, 5), (12, 8, 11), P.pipe_side(), up=ew, west=P.pipe_end())
    b.box((37, 2, 36), (43, 8, 48), P.pipe_side(), up=ns, south=P.pipe_end())
    b.box((36, 2, 37), (48, 8, 43), P.pipe_side(), up=ew, east=P.pipe_end())
    for lo, hi in (((4, 1, 2), (12, 9, 4)), ((2, 1, 4), (4, 9, 12)), ((36, 1, 44), (44, 9, 46)), ((44, 1, 36), (46, 9, 44))):
        b.box(lo, hi, P.flange(), up=P.plain("iron", 2))
    ticks = P.plain("plate", 0) + P.stripes(("stencil", 0), ("plate", 0), 4) + P.rect(0, 0, 2, 99, "plate", 0)
    b.box((45, 5, 20), (46, 29, 25), P.plain("plate", 0), east=ticks)       # gauge board
    g = m.part("pointer", anim=anim("slide", (0, 0, 0), (0, 1, 0), "progress", scale=20))
    g.box((46, 7, 20), (47, 9, 25), P.plain("stencil", 0))
    return m


def models():
    return [steel_chest(), stone_wall(), pipe(), storage_tank()]
