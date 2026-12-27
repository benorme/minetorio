"""Belts, inserters, the chest, the wall and the pipe: the cheap, numerous things."""
from kit import Model, anim, belt
from kit.paint import solid
import painters as P

SIDES4 = ("north", "south", "east", "west")
SIDES5 = ("up",) + SIDES4


# ---- belts ---------------------------------------------------------------------------
def conveyor(name, tier):
    """A rubber belt between two stringers. Tier shows as the dash on the rails:
    its colour and its length. The late build has flush skirts and a steel lip."""
    late = tier == 3
    m = Model(name, (1, 1), "belt")
    w, h = (3, 6) if late else (2, 5)                # stringer width and height
    lo, hi = w, 16 - w
    belt.strips(m, P.belt_texel(hi - lo, late), lo, hi)
    belt.surface(m, y=4, lo=lo, hi=hi)
    side = P.rail_side(tier)
    p = m.part("rails", shapes=[0])
    p.box((0, 0, 0), (w, h, 16), side, up=P.rail_top(tier, True), only=("up", "east", "west"))
    p.box((16 - w, 0, 0), (16, h, 16), side, up=P.rail_top(tier, False), only=("up", "east", "west"))
    p.box((lo, 0, 0), (hi, 3, 16), solid("iron", P.PIT), only=("north", "south"))      # closes the bed at a belt's end

    outer = [(13, 0, 16, 6), (12, 6, 15, 9), (9, 9, 13, 13), (6, 12, 9, 15), (0, 13, 6, 16)] if late else \
            [(14, 0, 16, 6), (13, 6, 15, 10), (10, 10, 14, 14), (6, 13, 10, 15), (0, 14, 6, 16)]

    def bend(mm, code):
        q = mm.part("rails")
        for i, (x0, z0, x1, z1) in enumerate(outer + [(0, 0, w, w)]):
            if code == 2:
                x0, x1 = 16 - x1, 16 - x0
            q.box((x0, 0, z0), (x1, h, z1), side, up=P.rail_block_top(tier, i == 2), only=SIDES5)
    m.by_shape((1, 2), bend)
    return m


# ---- inserters -----------------------------------------------------------------------
def inserter(name, tier):
    """A slewing jib: sole plate and slew ring; on the turret a kingpost with its
    weight at the heel, an upper arm, an elbow, a forearm, and tongs hanging plumb.
    Authored reaching north; `arm_rot` slews it."""
    fast = tier == 2
    m = Model(name, (1, 1), "none", pose={"arm_rot": .12})
    m.attach = {"rest_ext": 1, "hand": {"part": "arm", "pos": [8, 6, -9]}}
    base = m.part("base")
    base.box((2, 0, 2), (14, 2, 14), P.iron(P.IRON, tier, seam=0), up=P.ins_base_top(tier))
    base.round((4, 2, 4), (12, 4, 12), P.octagon(8), P.sheet("iron", P.SHADE), cap=solid("iron", P.SHADE))
    arm = m.part("arm", anim=anim("swing", (8, 0, 8), (0, -1, 0), "arm_rot", scale=360))
    arm.box((5, 4, 2), (11, 5, 14), solid("iron", P.EDGE), up=solid("iron", P.IRON))  # turret deck
    arm.box((6, 5, 6), (10, 13, 10), P.ins_post(tier))                               # kingpost
    arm.box((5, 5, 10), (11, 10, 14), P.ins_heel(tier), up=P.iron_top(P.SHADE, tier, seam=0))   # counterweight, or hydraulic pack
    arm.box((7, 5, 2), (9, 10, 4), P.sheet("iron", P.IRON))                          # strut foot, or ram barrel
    arm.box((7, 10, 2), (9, 15, 4), P.ins_rod(tier))                                 # strut, or polished ram rod
    with arm.rotated("x", 45, (8, 12, 7)):
        arm.box((6, 10, -4), (10, 13, 7), P.ins_upper(tier))                         # upper arm, with the tier band
    arm.box((6, 18, -3), (10, 21, 1), P.ins_elbow(tier), up=P.ins_elbow_top(tier))   # elbow; the tier lamp sits on top
    with arm.rotated("x", -45, (8, 19, -1)):
        arm.box((7, 18, -12), (9, 20, -1), P.ins_fore(tier))                         # forearm
    arm.box((6, 11, -10), (10, 12, -8), P.sheet("iron", P.IRON))                     # tong head
    if fast:                                                                          # parallel jaws
        arm.box((6, 7, -10), (7, 11, -8), solid("steel", 0))
        arm.box((9, 7, -10), (10, 11, -8), solid("steel", 0))
    else:                                                                             # tongs
        arm.box((6, 7, -10), (7, 11, -9), solid("iron", P.EDGE))
        arm.box((9, 7, -10), (10, 11, -9), solid("iron", P.EDGE))
    return m


# ---- chest ---------------------------------------------------------------------------
def chest():
    """A job-site strongbox: ribbed iron on skids, a galvanised lid."""
    m = Model("steel-chest", (1, 1), "none")
    p = m.part("body")
    p.box((2, 0, 2), (14, 2, 5), solid("iron", P.SHADE))                              # skids, a fork gap between
    p.box((2, 0, 11), (14, 2, 14), solid("iron", P.SHADE))
    p.box((2, 2, 2), (14, 11, 14), P.chest_side(), south=P.chest_side(True))
    p.box((1, 11, 1), (15, 13, 15), P.chest_lid_side(), up=P.chest_lid(), down=solid("iron", P.PIT))
    return m


# ---- wall and pipe: sixteen joined shapes ----------------------------------------------
def runs(mask, a, b):
    """Plan rectangles of a strip from a to b across, joining the masked sides
    (N 1, E 2, S 4, W 8), each with the faces lost against a neighbour."""
    N, E, S, W = mask & 1, mask & 2, mask & 4, mask & 8
    out = []
    if N or S or not (E or W):
        out.append((a, 0 if N else a, b, 16 if S else b, (["north"] if N else []) + (["south"] if S else [])))
        if E:
            out.append((b, a, 16, b, ["east"]))
        if W:
            out.append((0, a, a, b, ["west"]))
    else:
        out.append((0 if W else a, a, 16 if E else b, b, (["west"] if W else []) + (["east"] if E else [])))
    return out


def keep(omit, down=False):
    return tuple(d for d in SIDES5 + (("down",) if down else ()) if d not in omit)


def wall():
    """A poured concrete blast wall: a stem on a footing, one pour, no blocks,
    caps or piers. The formwork's marks are painted in world space (wear.py) so
    they run unbroken through every joint."""
    m = Model("stone-wall", (1, 1), "pipe", contact=0)

    def shape(mm, mask):
        p = mm.part("wall")
        for x0, z0, x1, z1, omit in runs(mask, 1, 15):                               # footing
            p.box((x0, 0, z0), (x1, 3, z1), P.concrete_foot(), up=P.concrete_foot_top(), only=keep(omit))
        for x0, z0, x1, z1, omit in runs(mask, 3, 13):                               # stem
            p.box((x0, 3, z0), (x1, 22, z1), P.concrete(), up=P.concrete_top(), only=keep(omit)).tag = "stem"
        if mask in (1, 2, 4, 8):                                                      # an end: starter bars stand out of the cut face
            for a, y in ((5, 10), (10, 15)):
                lo, hi = {1: ((a, y, 13), (a + 1, y + 1, 15)), 4: ((a, y, 1), (a + 1, y + 1, 3)),
                          2: ((1, y, a), (3, y + 1, a + 1)), 8: ((13, y, a), (15, y + 1, a + 1))}[mask]
                p.box(lo, hi, solid("rust", 1), up=solid("rust", 1), down=solid("rust", 0))
    m.by_shape(range(16), shape)
    return m


def pipe():
    """Flanged steel pipe: a tube painted round, half a bolted flange at every
    joined side, a cast fitting where it turns or branches, a saddle under it."""
    m = Model("pipe", (1, 1), "pipe")
    tube, collar = P.pipe_tube(), P.pipe_collar()

    def shape(mm, mask):
        p = mm.part("pipe")
        n = bin(mask).count("1")
        straight = mask in (5, 10)
        for x0, z0, x1, z1, omit in runs(mask, 5, 11):
            p.box((x0, 3, z0), (x1, 9, z1), tube, up=P.pipe_tube_top(x1 - x0 > z1 - z0), down=solid("iron", P.PIT),
                  only=keep(omit, down=True)).tag = "tube"
        if n >= 2 and not straight or n == 0:                                         # cast elbow, tee or cross; or a capped stub
            p.box((4, 2, 4), (12, 10, 12), P.pipe_fitting(), up=P.iron_top(P.IRON, 2, seam=0), down=solid("iron", P.PIT))
        if n == 1:                                                                    # blind flange on the free end
            lo, hi = {1: ((4, 2, 10), (12, 10, 11)), 4: ((4, 2, 5), (12, 10, 6)), 2: ((5, 2, 4), (6, 10, 12)), 8: ((10, 2, 4), (11, 10, 12))}[mask]
            p.box(lo, hi, collar, up=P.pipe_collar_top())
        for bit, lo, hi, omit in ((1, (4, 2, 0), (12, 10, 1), "north"), (4, (4, 2, 15), (12, 10, 16), "south"),
                                  (2, (15, 2, 4), (16, 10, 12), "east"), (8, (0, 2, 4), (1, 10, 12), "west")):
            if mask & bit:                                                            # half of a bolted flange pair
                p.box(lo, hi, collar, up=P.pipe_collar_top(), only=keep((omit,), down=True))
        if straight:                                                                  # saddle under mid-span
            p.box((6, 0, 7), (10, 3, 9), solid("iron", P.SHADE), only=SIDES4)
        else:
            p.box((6, 0, 6), (10, 2, 10), solid("iron", P.SHADE), only=SIDES4)
    m.by_shape(range(16), shape)
    return m


def models():
    return [conveyor("transport-belt", 1), conveyor("express-transport-belt", 3),
            inserter("inserter", 1), inserter("fast-inserter", 2), chest(), wall(), pipe()]
