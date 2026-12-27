"""Belts, inserters, pipe, wall, pole, chest: the things that come in thousands."""
from kit import Model, anim, belt
from kit.paint import Paint, bevel, emit, rect, solid
from painters import CONC, ERA, louvre, mass, plinth, reveal, slots


# ---- belts ---------------------------------------------------------------------
def conveyor(name, era):
    """A black rubber lane in a kerbed concrete trough. Tier is in the kerbs:
    their concrete, and the dashes on top (one painted dash early, three lit late)."""
    ERA[name] = era
    m = Model(name, (1, 1), "belt")
    k = CONC[era]
    late = era == "l"

    def texel(lat, s):
        i, j = int(lat), int(s)
        if i in (0, 11):
            return ("rubber", 0)                        # the lane's shaded edges
        if j % 4 == 0:
            return ("rubber", 3)                        # cleat
        if late and j % 4 == 2:
            return ("rubber", 2)                        # a finer second cleat on the fast belt
        return ("rubber", 1)
    belt.strips(m, texel, lo=2, hi=14)
    belt.surface(m, y=3, lo=2, hi=14)

    def kerb_top(inner):
        """Kerb top, 2 wide. `inner` is the lane-side column."""
        if late:
            return solid(k, 3) + rect(inner, 0, 1, 16, k, 1) + emit(rect(inner, 1, 1, 4, "sodium", 1) + rect(inner, 6, 1, 4, "sodium", 1) + rect(inner, 11, 1, 4, "sodium", 1))
        return solid(k, 2) + rect(0, 6, 2, 3, "marking", 0)

    p = m.part("trough", shapes=[0])
    p.box((2, 0, 0), (14, 3, 16), solid("steel", 0), only=("north", "south"))
    p.box((0, 0, 0), (2, 5, 16), bevel(k, 2), up=kerb_top(1))
    p.box((14, 0, 0), (16, 5, 16), bevel(k, 2), up=kerb_top(0))

    def bend(mm, code):
        p = mm.part("trough")
        top = solid(k, 3 if late else 2)

        def bx(x0, x1, z0, z1, up=None, only=None):
            if code == 2:
                x0, x1 = 16 - x1, 16 - x0
            p.box((x0, 0, z0), (x1, 5, z1), bevel(k, 2), up=up or top, only=only)
        p.box((0, 0, 0), (16, 2, 16), None, up=solid(k, 1))       # slab, seen where the lane is not
        p.box((0, 0, 0), (16, 3, 16), bevel(k, 2), only=("north", "south", "east", "west"))
        bx(14, 16, 0, 16, kerb_top(0 if code == 1 else 1))      # outer kerb, east
        bx(0, 14, 14, 16)                                       # outer kerb, south
        bx(12, 14, 6, 14, only=("up", "north", "west", "east"))  # the outside of the bend, in three steps
        bx(9, 12, 10, 14, only=("up", "north", "west", "east"))
        bx(6, 9, 12, 14, only=("up", "north", "west", "east"))
        bx(0, 2, 0, 2)                                          # inner post
    m.by_shape((1, 2), bend)
    return m


# ---- inserters -----------------------------------------------------------------
def inserter(name, era):
    """A pedestal arm: concrete pedestal, slewing house with a counterweight,
    shoulder, upper arm, elbow, forearm, gripper. It slews from the pickup
    (north) to the drop (south) and folds its arm in as it turns."""
    ERA[name] = era
    fast = era == "m"
    n = 2 if fast else 1
    m = Model(name, (1, 1), "none", pose={"arm_rot": .5})
    m.attach = {"rest_ext": 1}
    c = CONC[era]
    b = m.part("base")
    plinth(b, (3, 0, 3), (13, 2, 13), c)
    ped = bevel(c, 2)
    if fast:                                                            # a leaner, stepped pedestal
        b.box((4, 2, 4), (12, 4, 12), bevel(c, 2), up=solid(c, 2))
        b.box((5, 4, 5), (11, 7, 11), ped, up=solid(c, 2))
    else:
        b.box((4, 2, 4), (12, 7, 12), ped, up=solid(c, 2))
    mass(b, (5, 7, 5), (11, 8, 11), "steel", 1)                         # slew ring
    t = m.part("turret", anim=anim("swing", (8, 0, 8), (0, -1, 0), "arm_rot", scale=360))
    side = bevel("orange", 1) + louvre(-2, 2, 3, 2)
    t.box((5, 8, 5), (11, 13, 12), bevel("orange", 1), east=side, west=side,
          up=solid("orange", 1) + rect(None, -2, 2, 3, "steel", 1))     # machinery house
    back = solid("steel", 0) + slots(n, None, None, w=1, h=4, gap=1, across=False, tone=0)     # status bars, one per tier
    t.box((5, 8, 12), (11, 12, 14), solid("steel", 0), up=solid("steel", 1), south=back)       # counterweight
    pin = solid("galv", 1) + rect(None, None, 1, 1, "steel", 0)
    t.box((4, 10, 6), (12, 13, 8), bevel("steel", 1), east=pin, west=pin)    # shoulder
    S, E, W = (8, 12, 7), (8, 19, 1), (8, 10, -7)
    arm = bevel("orange", 1)
    up = m.part("upper", parent="turret", anim=anim("swing", S, (1, 0, 0), "arm_rot", scale=28, rate=2, wave="tri"))
    if fast:                                                            # twin plates
        for x in (5, 10):
            up.box((x, 11, 6), (x + 1, 22, 9), arm, rot=("x", -40.6, S))
    else:
        up.box((6, 11, 6), (10, 22, 8), arm, rot=("x", -40.6, S))
    fo = m.part("fore", parent="upper", anim=anim("swing", E, (1, 0, 0), "arm_rot", scale=-55, rate=2, wave="tri"))
    fo.box((7, 7, 0), (9, 20, 2), bevel("galv", 1) if fast else arm, rot=("x", 41.63, E))    # forearm: bright steel on the fast one
    fo.box((5, 18, 0), (11, 20, 2), bevel("steel", 1), east=pin, west=pin)                    # elbow
    g = m.part("grip", parent="fore", anim=anim("swing", W, (1, 0, 0), "arm_rot", scale=27, rate=2, wave="tri"))
    g.box((6, 8, -9), (10, 11, -5), bevel("steel", 1), up=solid("steel", 2))                  # wrist
    jaw = Paint(lambda f: (f.rect(0, 0, f.w, f.h, ("steel", 2)), f.rect(0, f.h - 1, f.w, 1, ("galv", 1))))
    g.box((6, 4, -9), (7, 8, -5), jaw)
    g.box((9, 4, -9), (10, 8, -5), jaw)
    return m


# ---- pipe ----------------------------------------------------------------------
def pipe():
    """Aluminium-painted tube on concrete sleepers; thrust blocks at bends."""
    ERA["pipe"] = "e"
    m = Model("pipe", (1, 1), "pipe")
    TOP, SHO = solid("galv", 3), solid("galv", 2)
    SIDE = Paint(lambda f: (f.rect(0, 0, f.w, f.h, ("galv", 1)), f.rect(0, 0, f.w, 1, ("galv", 2)), f.rect(0, f.h - 1, f.w, 1, ("galv", 0))))

    def tube(p, axis, a0, a1, caps=()):
        """Round tube, 6 across, from a0 to a1 along x or z."""
        if axis == "z":
            p.box((5, 4, a0), (11, 8, a1), SIDE, up=SHO, only=("up", "east", "west", *caps))
            p.box((6, 3, a0), (10, 9, a1), SIDE, up=TOP, only=("up", "east", "west", *caps))
        else:
            p.box((a0, 4, 5), (a1, 8, 11), SIDE, up=SHO, only=("up", "north", "south", *caps))
            p.box((a0, 3, 6), (a1, 9, 10), SIDE, up=TOP, only=("up", "north", "south", *caps))

    def build(mm, c):
        p = mm.part("pipe")
        N, E, S, W = c & 1, c & 2, c & 4, c & 8
        n = bin(c).count("1")
        dark = bevel("steel", 1)
        if c == 5:
            tube(p, "z", 0, 16)
        elif c == 10:
            tube(p, "x", 0, 16)
        else:
            if N or S:
                tube(p, "z", 0 if N else 5, 16 if S else 11, caps=(() if N else ("north",)) + (() if S else ("south",)))
            if E or W or not (N or S):
                tube(p, "x", 0 if W else 5, 16 if E else 11, caps=(() if W else ("west",)) + (() if E else ("east",)))
        # a flange collar at each tile joint
        if N:
            p.box((4, 2, 0), (12, 10, 1), dark, only=("up", "east", "west", "north", "south"))
        if S:
            p.box((4, 2, 15), (12, 10, 16), dark, only=("up", "east", "west", "north", "south"))
        if W:
            p.box((0, 2, 4), (1, 10, 12), dark, only=("up", "east", "west", "north", "south"))
        if E:
            p.box((15, 2, 4), (16, 10, 12), dark, only=("up", "east", "west", "north", "south"))
        # what it sits on
        if c in (5, 1, 4):
            mass(p, (3, 0, 6), (13, 4, 10), "board")
        elif c in (10, 2, 8):
            mass(p, (6, 0, 3), (10, 4, 13), "board")
        elif n == 2:                                    # a bend: thrust block outside it
            x0 = 2 if E else 6
            z0 = 2 if S else 6
            mass(p, (x0, 0, z0), (x0 + 8, 6, z0 + 8), "board")
        else:
            mass(p, (3, 0, 3), (13, 4, 13), "board")
    m.by_shape(range(16), build)
    return m


# ---- wall ----------------------------------------------------------------------
def wall():
    """One continuous pour: a stem on a toe. No units, no caps."""
    ERA["stone-wall"] = "e"
    m = Model("stone-wall", (1, 1), "pipe")

    def build(mm, c):
        p = mm.part("wall")
        N, E, S, W = c & 1, c & 2, c & 4, c & 8
        n = bin(c).count("1")

        def bars(half, y0, y1, reach, tone=2):
            """A cross of bars `half` either side of the axis, out to the joined edges
            (`reach` past centre where a side is free)."""
            lo, hi = 8 - half, 8 + half
            z0, z1 = (0 if N else 8 - reach), (16 if S else 8 + reach)
            x0, x1 = (0 if W else 8 - reach), (16 if E else 8 + reach)
            if N or S or not (E or W):
                mass(p, (lo, y0, z0), (hi, y1, z1), "board", tone)
            if E or W:
                mass(p, (x0, y0, lo), (x1, y1, hi), "board", tone)
        bars(6, 0, 3, 8 if n == 1 else 6)       # toe; under a free end it runs to the edge
        bars(4, 3, 16, 4)                       # stem
        if n == 1:                              # a free end steps down to the toe
            if N:
                mass(p, (4, 3, 12), (12, 10, 14), "board")
            if S:
                mass(p, (4, 3, 2), (12, 10, 4), "board")
            if W:
                mass(p, (12, 3, 4), (14, 10, 12), "board")
            if E:
                mass(p, (2, 3, 4), (4, 10, 12), "board")
    m.by_shape(range(16), build)
    return m


# ---- pole and chest ------------------------------------------------------------
def pole():
    ERA["small-electric-pole"] = "e"
    m = Model("small-electric-pole", (1, 1), "none")
    p = m.part("pole")
    plinth(p, (5, 0, 5), (11, 3, 11), "board")
    mass(p, (6, 3, 6), (10, 22, 10), "board")
    mass(p, (7, 22, 7), (9, 40, 9), "board")
    mass(p, (2, 36, 7), (14, 37, 9), "steel", 1)
    glassy = Paint(lambda f: (f.rect(0, 0, f.w, f.h, ("verdigris", 1)), f.rect(0, 0, f.w, 1, ("verdigris", 2))))
    for x in (2, 12):
        p.box((x, 37, 7), (x + 2, 40, 9), glassy, up=solid("verdigris", 2))
    p.box((7, 40, 7), (9, 43, 9), glassy, up=solid("verdigris", 2))
    return m


def chest():
    ERA["steel-chest"] = "m"
    m = Model("steel-chest", (1, 1), "none")
    p = m.part("chest")
    plinth(p, (1, 0, 1), (15, 2, 15), "precast")
    front = bevel("gunmetal", 1) + reveal(None, 1, 6, 2, "sodium", 1)
    p.box((2, 2, 2), (14, 11, 14), bevel("gunmetal", 1), south=front, north=front)
    mass(p, (1, 11, 1), (15, 14, 15), "gunmetal", 1)
    for x in (4, 10):
        mass(p, (x, 14, 1), (x + 2, 15, 15), "gunmetal", 2)
    return m


def models():
    return [conveyor("transport-belt", "e"), conveyor("express-transport-belt", "l"),
            inserter("inserter", "e"), inserter("fast-inserter", "m"), pipe(), wall(), pole(), chest()]
