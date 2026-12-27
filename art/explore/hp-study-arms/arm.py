"""What the four designs share: the foundation, the drive units that make a
type (burner, motor, pack), the grabs, and the linkage arithmetic.

An arm is authored lying straight out to the north, along -z. The game gives
two inputs, arm_rot and arm_ext, and a part can follow only one, linearly. So
`link` fits each joint's angle to a straight line in arm_ext over the working
range; the wrist angle is minus the sum, which keeps the grab exactly upright.
A tri wave on arm_rot lifts the load over the middle of the swing.
"""
import math
from kit import Model, anim
from painters import (T, cols, flat, grain, jaw, lit, louvre, pad, pad_face, px, ringteeth, rivets, rows, studs, tag)

KINDS = ("burner", "basic", "long", "fast", "bulk", "stack")
NAME = {"burner": "burner-inserter", "basic": "inserter", "long": "long-handed-inserter", "fast": "fast-inserter",
        "bulk": "bulk-inserter", "stack": "stack-inserter"}
TIER = {"burner": 1, "basic": 1, "long": 1, "fast": 2, "bulk": 3, "stack": 4}
C = 16                                      # the slewing axis
TIP = 11                                    # height of the jaw tips


def start(design, kind):
    m = Model(design + "-" + NAME[kind], (1, 1), "none", res=32)
    m.reach = 2 if kind == "long" else 1
    m.kind = kind
    return m


def skin(kind, d=0):
    """Paint by era: riveted casting, welded plate, moulded panel."""
    if kind in ("burner", "basic", "long"):
        return grain("orange", d) + rivets()
    return grain("orange", d, 9, 23) if kind != "stack" else flat("orange", d)


def dark(kind, d=0):
    return grain("cast", d) if kind in ("burner", "basic", "long") else grain("charcoal", d, 8, 13)


def trim(kind, d=0):
    return flat("stainless", d) if kind == "stack" else flat("galv", d) if kind in ("fast", "bulk") else flat("cast", d + 1)


def foundation(m, kind, r=9, h=3):
    """Slab, bed plate, slew ring. Returns the height of the ring's top."""
    p = m.part("base")
    if kind in ("bulk", "stack"):
        p.box((1, 0, 1), (31, 2, 31), grain("concrete"), up=pad())
    else:
        p.box((2, 0, 2), (30, 2, 30), grain("concrete"), up=pad())
    p.box((5, 2, 5), (27, 4, 27), dark(kind, -1), up=dark(kind, -1) + studs())
    a, b = C - r, C + r
    p.box((a, 4, a), (b, 4 + h, b), ringteeth() if kind in ("burner", "basic", "long") else dark(kind), up=dark(kind, -1))
    return 4 + h


def slew(m, name="turret"):
    return m.part(name, anim=anim("swing", (C, 0, C), (0, -1, 0), "arm_rot", scale=360))


def lifted(m, pivot, deg):
    """Raise everything beyond by `deg` at the middle of the swing."""
    return m.part("lift", parent="turret", anim=anim("swing", pivot, (1, 0, 0), "arm_rot", scale=deg, rate=2, wave="tri"))


def link(S, L1, L2, wrist_y, reach, up=True):
    """Linear joint laws for a two-part arm. S = (y, z) of the shoulder.
    Returns (scale, offset) for lower, upper relative to lower, and wrist,
    and the largest error of the wrist's path in pixels."""
    lo, hi = (.85, 1.25) if reach == 1 else (1.75, 2.25)
    pts = []
    for i in range(21):
        e = lo + (hi - lo) * i / 20
        dx, dy = S[1] - (C - 32 * e), wrist_y - S[0]
        d = min(math.hypot(dx, dy), L1 + L2 - .01)
        a = math.atan2(dy, dx) + math.acos((L1 * L1 + d * d - L2 * L2) / (2 * L1 * d))
        ex, ey = L1 * math.cos(a), L1 * math.sin(a)
        b = math.atan2(dy - ey, dx - ex)
        pts.append((e, math.degrees(a), math.degrees(b - a)))

    def fit(k):
        n = len(pts)
        mx, my = sum(p[0] for p in pts) / n, sum(p[k] for p in pts) / n
        s = sum((p[0] - mx) * (p[k] - my) for p in pts) / sum((p[0] - mx) ** 2 for p in pts)
        return round(s, 3), round(my - s * mx, 3)
    A, B = fit(1), fit(2)
    err = 0
    for e, *_ in pts:
        a, b = math.radians(A[0] * e + A[1]), math.radians((A[0] + B[0]) * e + A[1] + B[1])
        x, y = L1 * math.cos(a) + L2 * math.cos(b), L1 * math.sin(a) + L2 * math.sin(b)
        err = max(err, math.hypot(x - (S[1] - C + 32 * e), y - (wrist_y - S[0])))
    W = (round(-A[0] - B[0], 3), round(-A[1] - B[1], 3))
    return A, B, W, err


def ram(p, x, w, base, S, law, reach, at, drop):
    """A hydraulic ram from `base` (y, z) to a point `at` along the member that
    starts at S and `drop` below it: aimed at the rest pose. The rod slides
    into the member, so a few degrees of play never shows."""
    a = math.radians(law[0] * reach + law[1])
    ty, tz = S[0] + at * math.sin(a) - drop * math.cos(a), S[1] - at * math.cos(a) - drop * math.sin(a)
    dy, dz = ty - base[0], base[1] - tz
    L, deg = round(math.hypot(dy, dz)), math.degrees(math.atan2(dz, dy))
    y, z = base
    with p.rotated("x", -deg, (C, y, z)):
        p.box((x, y - 1, z - 2), (x + w, y + L * 3 // 5, z + 1), flat("graphite", 1), only=WRAP)
        p.box((x + (w > 2), y + L * 3 // 5, z - 1), (x + (2 if w > 2 else 1), y + L + 2, z), flat("steel", 2), only=WRAP)


def joint(m, name, parent, pivot, law):
    return m.part(name, parent=parent, anim=anim("swing", pivot, (1, 0, 0), "arm_ext", scale=law[0], offset=law[1]))


# ---- what drives it: this is what tells the types apart from above ----------------
OPEN = ("up", "north", "south", "east", "west")         # nothing sees the underside
WRAP = ("north", "south", "east", "west")
LONG = ("up", "down", "east", "west")                   # a member whose ends are buried


def body(kind, d=0):
    """The main member. The burner's is bare casting; it was never painted."""
    return grain("cast", d + 1) + rivets() if kind == "burner" else skin(kind, d)


def outer(kind, d=0):
    """The far member. On the fast arm it is galvanised, to save weight."""
    return flat("galv", d) if kind == "fast" else skin(kind, d)


def cover(kind, d=0):
    """Joint housings."""
    return flat("stainless", d - 1) if kind == "stack" else dark(kind, d)


def drive(t, kind, y, z0, w=16, h=8):
    """The unit on the tail of the turret: it is also the counterweight."""
    x0, x1 = C - w // 2, C + w // 2
    if kind == "burner":                                    # vertical boiler, chimney, coal bunker
        fire = lit(2, -6, "fire", 5, 3) + lit(3, -5, "fire", 3, 1, 1)
        t.box((x0, y, z0), (x0 + 8, y + h + 4, z0 + 8), grain("cast") + rivets(3), south=grain("cast") + rivets(3) + fire, up=grain("cast", -1), only=OPEN)
        t.box((x0 + 2, y + h + 4, z0 + 2), (x0 + 6, y + h + 14, z0 + 6), grain("cast", -1) + px(0, 0, "cast", 2, 4, 1),
              up=flat("cast", 1) + lit(1, 1, "fire", 2, 2, -1), only=OPEN)
        t.box((x1 - 7, y, z0), (x1, y + h - 1, z0 + 8), grain("cast", 1), up=flat("cast") + coal(), only=OPEN)
    elif kind in ("basic", "long"):                         # cast weight, bare finned motor beside it
        d = 8 if kind == "basic" else 9
        t.box((x0, y, z0), (x1, y + h - 2, z0 + d), dark(kind) + px(3, 2, "cast", -2, w - 6, 1), up=dark(kind) + tag(1, x=-6), only=OPEN)
        t.box((x0 + 1, y + h - 2, z0), (x0 + 8, y + h + 3, z0 + d - 1), rows("steel", (-2, -1)), up=cols("steel", (-1, -2)), only=OPEN)
    elif kind == "fast":                                    # welded hydraulic pack with louvres
        t.box((x0, y, z0), (x1, y + h + 2, z0 + 8), grain("charcoal", 1), side=grain("charcoal", 1) + louvre(2, 3, 4, 5),
              south=grain("charcoal", 1) + louvre(2, 3, 7, 5) + lit(-3, 3, "go"), up=grain("charcoal") + tag(2), only=OPEN)
    elif kind == "bulk":                                    # two packs, full width, the plate between them
        t.box((x0 - 2, y - 1, z0), (x1 + 2, y + h, z0 + 9), grain("charcoal"), south=grain("charcoal") + louvre(2, 3, 5, 5) + louvre(-7, 3, 5, 5), up=grain("charcoal") + tag(3), only=OPEN)
        for x in (x0 - 2, x1 - 2):
            t.box((x, y + h, z0 + 1), (x + 4, y + h + 5, z0 + 8), grain("steel", -1), up=rows("steel", (-2, 0)), only=OPEN)
    else:                                                   # sealed servo cabinet, flush, with a status strip
        s = flat("stainless", -1) + px(0, 3, "stainless", -3, 40, 1)
        t.box((x0 - 1, y - 1, z0), (x1 + 1, y + h + 4, z0 + 9), s, south=s + lit(3, 5, "led", w - 4, 1), up=flat("graphite", 1) + tag(4), only=OPEN)


def coal():
    from kit.paint import Paint, hash_
    return Paint(lambda f: [f.set(x, y, ("coal", hash_(x // 2, y // 2, 3) % 4)) for y in range(1, f.h - 1) for x in range(1, f.w - 1)])


# ---- the grabs -----------------------------------------------------------------------
def grab(g, kind, z, top):
    """Head and jaws hanging from `top` down to TIP, centred on z."""
    s, t4 = trim(kind), TIER[kind]
    if kind in ("burner", "basic", "long"):                 # two-jaw pinch
        g.box((C - 7, top - 4, z - 3), (C + 7, top, z + 3), dark(kind, 1), up=dark(kind))
        for x, inner in ((C - 7, "east"), (C + 5, "west")):
            g.box((x, TIP, z - 3), (x + 2, top - 4, z + 3), jaw(), **{inner: pad_face()}, only=("east", "west", "north", "south", "down"))
    elif kind == "fast":                                    # slim parallel gripper, bright fingers
        g.box((C - 7, top - 3, z - 2), (C + 7, top, z + 2), trim(kind), up=trim(kind, 1))
        for x, inner in ((C - 6, "east"), (C + 5, "west")):
            g.box((x, TIP, z - 2), (x + 1, top - 3, z + 2), jaw(), **{inner: pad_face()}, only=("east", "west", "north", "south", "down"))
    elif kind == "bulk":                                    # deep clamshell, as wide as the belt's rubber
        g.box((C - 9, top - 4, z - 5), (C + 9, top, z + 5), dark(kind, 1), up=dark(kind, 1) + studs())
        for z0 in (z - 7, z + 4):
            g.box((C - 9, TIP, z0), (C + 9, top - 4, z0 + 3), jaw() + px(5, 0, "steel", -2, 1, 30) + px(-6, 0, "steel", -2, 1, 30), up=flat("steel"))
    else:                                                   # tall platen clamp for a whole stack
        g.box((C - 10, top - 3, z - 6), (C + 10, top, z + 6), flat("stainless", -1), up=flat("stainless") + px(4, 0, "stainless", -2, 1, 12) + px(-5, 0, "stainless", -2, 1, 12))
        for x, inner in ((C - 10, "east"), (C + 8, "west")):
            g.box((x, TIP, z - 6), (x + 2, top - 3, z + 6), flat("stainless", -1) + px(0, -2, "stainless", 1, 12, 2), **{inner: flat("rubber")}, only=("east", "west", "north", "south", "down"))


def hand(m, part, z):
    m.attach = {"rest_ext": m.reach, "hand": {"part": part, "pos": [C, 14, z]}}
