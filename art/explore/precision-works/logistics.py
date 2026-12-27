"""Belts, inserters, pipe, wall, pole, chest. Logistics carries no family
colour: the only colour on a belt or an inserter is its tier."""
from kit import Model, anim, belt
from kit.paint import Paint, bolts, emit, flip, rect, solid
from painters import (NOP, TIER, cast, castdeck, deck, door, hline, label, lagged, lamp, louvre, matte, porcelain, poured,
                      px, round_, sheet, steel, timber, vline)
from parts import beam


# ---- belts ----------------------------------------------------------------------
def conveyor(name, tier):
    m = Model(name, (1, 1), "belt")
    late = tier == 3
    fr = "graphite" if late else "cast"
    mark = (TIER[tier], 1, 1) if late else (TIER[tier], 1)

    def texel(lat, s):
        a = abs(lat - 6)
        if lat < 1 or lat > 11:
            return ("rubber", 0)
        if late:
            if a < 2 and (s + a) % 8 < 1 or a < 2 and 3 <= (s + a) % 8 < 4:
                return ("rubber", 2)
            return ("rubber", 0 if int(s) % 4 == 0 else 1)
        return ("rubber", 2) if a < 3 and (s + a) % 8 < 2 else ("rubber", 1)
    belt.strips(m, texel, lo=2, hi=14)
    belt.surface(m, y=4, lo=2, hi=14)

    def top(inner):
        """Rail top, 2 texels across: frame-light outside, the tier line inside.
        `inner` is 'l', 'r' (a column) or 't' (the first row)."""
        def fn(f):
            f.rect(0, 0, f.w, f.h, (fr, 2))
            if inner == "t":
                f.rect(0, 0, f.w, 1, mark)
            else:
                f.rect(0 if inner == "l" else f.w - 1, 0, 1, f.h, mark)
        return Paint(fn)

    def outer():
        """Outside of a rail. Cast: foot arches and roller ends. Late: a clean floating rail."""
        def fn(f):
            f.rect(0, 0, f.w, f.h, (fr, 1))
            f.rect(0, 0, f.w, 1, (fr, 2))
            if late:
                f.rect(0, f.h - 1, f.w, 1, (fr, 0))
                return
            for i in range(f.w):
                if i % 8 in (2, 3, 4, 5):
                    f.rect(i, f.h - 2, 1, 2, (fr, 0))
                if i % 4 == 0:
                    f.set(i, 2, ("steel", 1))
        return Paint(fn)

    p = m.part("rails", shapes=[0])
    p.box((2, 0, 0), (14, 4, 16), matte(fr, 0), only=("north", "south"))
    p.box((0, 0, 0), (2, 6, 16), matte(fr), up=top("r"), west=outer())
    p.box((14, 0, 0), (16, 6, 16), matte(fr), up=top("l"), east=outer())

    def bend(m, code):
        w = code == 1                                   # fed from the west; the bend's centre is the north-west corner
        X = (lambda a, b: (a, b)) if w else (lambda a, b: (16 - b, 16 - a))
        p = m.part("rails")
        p.box((0, 0, 0), (16, 2, 16), solid(fr, 0), side=matte(fr, 1))            # gusset plate under the bend
        a, b = X(0, 2)
        p.box((a, 0, 0), (b, 6, 2), matte(fr), up=solid(fr, 2) + px(1 if w else 0, 1, *mark[:2]))
        a, b = X(14, 16)
        p.box((a, 0, 0), (b, 6, 7), matte(fr), up=top("l" if w else "r"), **{"east" if w else "west": outer()})
        a, b = X(0, 7)
        p.box((a, 0, 14), (b, 6, 16), matte(fr), up=top("t"), south=outer())
        a, b = X(5, 17)
        p.box((a, 0, 10), (b, 6, 12), matte(fr), up=top("t"), south=outer(), rot=("y", 45 if w else -45, None))
    m.by_shape((1, 2), bend)
    return m


# ---- inserters -----------------------------------------------------------------
def inserter(name, tier):
    m = Model(name, (1, 1), "none", pose={"arm_rot": .12})
    m.attach = {"rest_ext": 1}
    col = TIER[tier]
    base = m.part("base")
    t = m.part("arm", anim=anim("swing", (8, 0, 8), (0, -1, 0), "arm_rot", scale=360))
    if tier == 1:
        # cast pedestal, slew ring, cast turret with one enamel band; balanced boom with a tail weight
        base.box((3, 0, 3), (13, 2, 13), castdeck("cast") + bolts("steel", 1, 1), side=cast("cast"))
        base.box((4, 2, 4), (12, 3, 12), solid("steel", 1), side=solid("steel", 0))
        t.box((5, 3, 5), (11, 9, 11), castdeck("cast", 1), side=cast("cast", 2) + hline(2, col, 1) + hline(3, col, 0))
        t.box((6, 9, 6), (10, 11, 10), solid("cast", 2), side=solid("cast", 1))          # shoulder yoke
        arm = cast(col)
        with t.rotated("x", 35, (8, 10.5, 8)):
            t.box((7, 9, -1), (9, 12, 11), solid(col, 2), east=arm + rect(2, 0, 2, 3, "steel", 1), west=arm + rect(-3, 0, 2, 3, "steel", 1),
                  north=solid(col, 0), south=solid(col, 0))
            t.box((6, 8, 10), (10, 12, 13), cast("cast", 1), up=solid("cast", 2))                 # tail weight
        with t.rotated("x", -42, (8, 16, 1)):
            t.box((7, 15, -10), (9, 17, 2), solid(col, 2), east=arm + rect(0, 0, 2, 2, "steel", 1), west=arm + rect(-2, 0, 2, 2, "steel", 1),
                  north=solid(col, 0), south=solid(col, 0))
        t.box((6, 14, -1), (10, 17, 2), solid("cast", 2), side=cast("cast", 1) + px(None, None, "steel", 1))   # elbow knuckle
        hand, tip = "cast", "steel"
    else:
        # graphite foot, bellows, servo cabinet; box-section boom with an elbow motor
        base.box((3, 0, 3), (13, 2, 13), deck("graphite", 1, "graphite", 2), side=matte("graphite"))
        base.box((5, 2, 5), (11, 4, 11), solid("rubber", 1), side=louvre(0, 0, 6, 2, "rubber", 2, 0))
        cab = sheet("mgrey", seam=False) + louvre(1, 2, 4, 3, "mgrey", 1, 0)
        t.box((5, 4, 5), (11, 11, 11), deck("mgrey", 1, "mgrey", 2), side=cab, south=cab + emit(px(-2, 1, "status", 0)))
        arm = sheet(col, seam=False)
        with t.rotated("x", 35, (8, 12, 8)):
            t.box((6, 10, 0), (10, 13, 9), solid(col, 1), east=arm + hline(1, "graphite", 0, 2, 5), west=arm + hline(1, "graphite", 0, 2, 5),
                  north=solid(col, 0), south=solid(col, 0))
        t.box((5, 14, -1), (11, 18, 2), deck("mgrey", 1, "mgrey", 2), side=sheet("mgrey", seam=False) + hline(2, "mgrey", 0))   # elbow motor
        with t.rotated("x", -42, (8, 16, 1)):
            t.box((7, 15, -10), (9, 17, 1), solid(col, 1), east=arm, west=arm, north=solid(col, 0), south=solid(col, 0))
        hand, tip = "graphite", "steel"
    # wrist and two fingers, hanging plumb over the pickup
    t.box((6, 8, -10), (10, 10, -7), solid(hand, 2), side=matte(hand, 1))
    for x in (6, 9):
        t.box((x, 4, -9), (x + 1, 8, -8), solid(tip, 1), side=solid(tip, 1) + hline(-1, tip, 2))
    return m


# ---- pipe -----------------------------------------------------------------------
def pipe():
    m = Model("pipe", (1, 1), "pipe")
    along_z = dict(up=round_("galv", True, (1, 2, 2, 2, 2, 1)), side=lagged())
    along_x = dict(up=round_("galv", False, (1, 2, 2, 2, 2, 1)), side=lagged())
    hub = m.part("hub")
    hub.box((6, 0, 7), (10, 3, 9), matte("cast"), only=("north", "south", "east", "west"))
    m.part("run_z", shapes=[5]).box((5, 3, 5), (11, 9, 11), NOP, only=("up", "east", "west"), **along_z)
    m.part("run_x", shapes=[10]).box((5, 3, 5), (11, 9, 11), NOP, only=("up", "north", "south"), **along_x)
    bent = [c for c in range(16) if c not in (5, 10)]
    m.part("fitting", shapes=bent).box((4, 2, 4), (12, 10, 12), castdeck("cast", 1) + emit(rect(3, 3, 2, 1, "litglass", 2)), side=cast("cast", 1),
                                       only=("up", "north", "south", "east", "west"))
    tube = {"north": ((5, 3, 1), (11, 9, 5)), "south": ((5, 3, 11), (11, 9, 15)), "west": ((1, 3, 5), (5, 9, 11)), "east": ((11, 3, 5), (15, 9, 11))}
    flange = {"north": ((4, 2, 0), (12, 10, 1)), "south": ((4, 2, 15), (12, 10, 16)), "west": ((0, 2, 4), (1, 10, 12)), "east": ((15, 2, 4), (16, 10, 12))}
    fl = solid("graphite", 2) + bolts("steel", 1, 1)

    def arm(p, side):
        z = side in ("north", "south")
        p.box(*tube[side], NOP, only=("up", "east", "west") if z else ("up", "north", "south"), **(along_z if z else along_x))
        p.box(*flange[side], solid("graphite", 2), only=("up", "north", "south", "east", "west"), **{k: fl for k in (("north", "south") if z else ("west", "east"))})
    m.connect(None, arm)
    return m


# ---- wall -------------------------------------------------------------------------
def wall():
    """One poured section: T footing, plain level stem. No capitals, no coping,
    no joints, no blocks. Lift lines and tie holes run through neighbours."""
    m = Model("stone-wall", (1, 1), "pipe")

    def stem(part, lo, hi):
        x0, z0, x1, z1 = lo[0], lo[2], hi[0], hi[2]
        part.box(lo, hi, solid("concrete", 2),
                 south=poured(hi[1], x0, along=8), north=poured(hi[1], x1 - 1, along=8, step=-1),
                 west=poured(hi[1], z0, along=8), east=poured(hi[1], z1 - 1, along=8, step=-1))

    def foot(part, lo, hi):
        part.box(lo, hi, solid("concrete", 1), side=matte("concrete", 1))
    hub = m.part("hub")
    foot(hub, (2, 0, 2), (14, 3, 14))
    stem(hub, (4, 3, 4), (12, 19, 12))
    feet = {"north": ((2, 0, 0), (14, 3, 2)), "south": ((2, 0, 14), (14, 3, 16)), "west": ((0, 0, 2), (2, 3, 14)), "east": ((14, 0, 2), (16, 3, 14))}
    stems = {"north": ((4, 3, 0), (12, 19, 4)), "south": ((4, 3, 12), (12, 19, 16)), "west": ((0, 3, 4), (4, 19, 12)), "east": ((12, 3, 4), (16, 19, 12))}

    def arm(p, side):
        foot(p, *feet[side])
        stem(p, *stems[side])
    m.connect(None, arm)
    return m


# ---- small pole ---------------------------------------------------------------------
def pole():
    m = Model("small-electric-pole", (1, 1), "none")
    p = m.part("pole")
    p.box((5, 0, 5), (11, 2, 11), solid("concrete", 2), side=matte("concrete", 1))
    post = timber() + hline(9, "galv", 1) + hline(29, "galv", 1)
    p.box((6, 2, 6), (10, 40, 10), NOP, side=post, south=post + rect(1, 22, 2, 2, "ivory", 2) + vline(3, "galv", 0, 18, 20))
    p.box((1, 40, 7), (15, 42, 9), solid("pebble", 2), side=matte("pebble", 1) + px(0, 0, "pebble", 0) + px(-1, 0, "pebble", 0))
    p.box((6, 40, 6), (10, 43, 10), solid("galv", 2), side=matte("galv", 1))                  # arm clamp and rain cap
    beam(p, (8, 33, 8), (3, 40, 8), 1, 1, solid("galv", 0))
    beam(p, (8, 33, 8), (13, 40, 8), 1, 1, solid("galv", 0))
    for x in (1, 13):
        p.box((x, 42, 7), (x + 2, 46, 9), solid("porcelain", 1), side=porcelain())
    p.box((5, 22, 10), (11, 29, 12), solid("pebble", 2), side=matte("pebble", 1), south=sheet("pebble", seam=False) + door(0, 0, 6, 7, "pebble", 0, None) + label(1, 1, 4, 2, 0) + px(-2, -2, "steel", 2))
    return m


# ---- steel chest --------------------------------------------------------------------
def chest():
    m = Model("steel-chest", (1, 1), "none")
    p = m.part("box")
    for x in (2, 12):
        for z in (2, 12):
            p.box((x, 0, z), (x + 2, 1, z + 2), solid("graphite", 0))
    swage = vline(3, "gunmetal", 0, 1) + vline(4, "gunmetal", 2, 1) + vline(-4, "gunmetal", 0, 1) + vline(-5, "gunmetal", 2, 1)
    side = sheet("gunmetal", seam=False) + swage
    grip = rect(None, 2, 4, 2, "gunmetal", 0)
    p.box((2, 1, 2), (14, 10, 14), solid("gunmetal", 0), side=side, south=side + label(None, 2, 4, 3), east=side + grip, west=side + grip)
    lid = matte("gunmetal", 1) + hline(-1, "gunmetal", 0)
    p.box((1, 10, 1), (15, 13, 15), deck("gunmetal", 1, "gunmetal", 2) + label(2, 8, 5, 3), side=lid)
    for x in (4, 10):
        p.box((x, 8, 14), (x + 2, 10, 15), solid("steel", 1), south=solid("steel", 2) + hline(-1, "steel", 0))
    return m


def models():
    return [conveyor("transport-belt", 1), conveyor("express-transport-belt", 3), inserter("inserter", 1), inserter("fast-inserter", 2),
            pipe(), wall(), pole(), chest()]
