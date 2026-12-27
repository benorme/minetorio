"""D. Forge manipulator: the machine that feeds billets to a hammer. A squat
slewing carriage, a heavy square ram sliding between two dark side frames,
lift cylinders standing over it, tongs on the nose."""
from kit import anim
from arm import C, KINDS, OPEN, TIP, WRAP, body, cover, dark, drive, foundation, lifted, outer, skin, slew, start
from painters import flat, jaw, pad_face, px, rows

A = 21                                      # height of the ram's axis


def manipulator(kind):
    m = start("forge", kind)
    y = foundation(m, kind, 9, 3)
    long, wide = kind == "long", kind in ("bulk", "stack")
    t = slew(m)
    t.box((C - 10, y, C - 9), (C + 10, y + 5, C + 9), dark(kind), only=OPEN)                         # carriage
    b = 5 if wide else 4                                                                            # half the ram
    bolts = px(2, -4, "steel", 0) + px(-3, -4, "steel", 0) + px(2, 2, "steel", 0) + px(-3, 2, "steel", 0)
    for x, o in ((C - b - 4, "west"), (C + b, "east")):                                            # side frames
        t.box((x, y + 5, C - 7), (x + 4, A + 4, C + 7), cover(kind, 1), **{o: cover(kind, 1) + bolts}, only=OPEN)
        t.box((x, A + 4, C - 5), (x + 4, A + 7, C - 1), flat("steel"), only=WRAP)                                  # lift rods
    t.box((C - b - 4, A + 7, C - 6), (C + b + 4, A + 11, C), dark(kind, 1))                          # crosshead over the ram
    drive(t, kind, y + 5, C + 9, 16, 5)
    lift = lifted(m, (C, A, C + 2), 11)
    hz = C - 32 * m.reach
    q = 3 if long else b
    if long:                                                                                        # two-stage: sleeve, then a bright inner ram
        s = m.part("sleeve", parent="lift", anim=anim("slide", (C, 0, C), (0, 0, -1), "arm_ext", scale=16, offset=-32))
        s.box((C - 4, A - 4, -22), (C + 4, A + 4, C + 9), skin(kind))
        s.box((C - 5, A - 5, -25), (C + 5, A + 5, -21), dark(kind, 1))
    r = m.part("ram", parent="lift", anim=anim("slide", (C, 0, C), (0, 0, -1), "arm_ext", scale=32, offset=-32 * m.reach))
    if long:
        r.box((C - q, A - q, hz + 9), (C + q, A + q, -10), rows("steel", (1, 0, 0, 0, -1, -1)), up=flat("steel", 1), only=("up", "down", "east", "west"))
    elif kind == "fast":                                                                            # light nose section
        r.box((C - 4, A - 4, hz + 20), (C + 4, A + 4, C + 9), skin(kind))
        r.box((C - 3, A - 3, hz + 9), (C + 3, A + 3, hz + 20), outer(kind), only=("up", "down", "east", "west"))
    elif wide:
        for x in (C - 5, C + 2):                                                                    # twin rams
            r.box((x, A - 4, hz + 12), (x + 3, A + 4, C + 9), skin(kind), only=("up", "down", "east", "west", "south"))
        r.box((C - 2, A - 3, hz + 12), (C + 2, A + 2, C + 9), dark(kind, -1), only=("up", "down"))
    else:
        r.box((C - 4, A - 4, hz + 9), (C + 4, A + 4, C + 9), body(kind))
    tongs(r, kind, hz)
    m.attach = {"rest_ext": m.reach, "hand": {"part": "ram", "pos": [C, 14, hz]}}
    m.err = 0
    return m


def tongs(r, kind, z):
    """Side-closing tongs reaching past and below the ram."""
    s = skin(kind) if kind == "burner" else cover(kind, 1)
    jaws = WRAP + ("up", "down")
    if not kind in ("bulk", "stack"):
        w, th = (6, 1) if kind == "fast" else (7, 2)
        r.box((C - w - 1, A - 5, z + 6), (C + w + 1, A + 4, z + 10), s)                             # tong head
        for x, i in ((C - w, "east"), (C + w - th, "west")):
            r.box((x, TIP, z - 5), (x + th, A - 2, z + 6), jaw(), **{i: pad_face()}, only=jaws)
    elif kind == "bulk":
        r.box((C - 11, A - 6, z + 8), (C + 11, A + 5, z + 13), s)
        ribs = px(5, 0, "steel", -2, 1, 30) + px(-6, 0, "steel", -2, 1, 30)
        for x, i in ((C - 11, "east"), (C + 8, "west")):
            r.box((x, TIP, z - 7), (x + 3, A, z + 8), jaw() + ribs, **{i: pad_face()}, only=jaws)
    else:                                                                                           # platen clamp, long enough for a stack
        r.box((C - 11, A - 6, z + 8), (C + 11, A + 5, z + 13), flat("stainless", -1))
        for x, i in ((C - 10, "east"), (C + 8, "west")):
            r.box((x, TIP, z - 10), (x + 2, A + 3, z + 8), flat("stainless", -1) + px(0, -2, "stainless", 1, 20, 2), **{i: flat("rubber")}, only=jaws)


def models():
    return [manipulator(k) for k in KINDS]
