"""C. Parallel-linkage palletising arm: an upright lower arm between two drive
housings, a long level forearm with its motor on the tail, tie rods that hold
the head level."""
from arm import C, KINDS, LONG, OPEN, WRAP, body, cover, dark, drive, foundation, grab, joint, lifted, link, outer, skin, slew, start
from knuckle import Up
from painters import bright, flat, pin, px

W = 30


def palletiser(kind):
    m = start("pallet", kind)
    y = foundation(m, kind, 9, 3)
    long, wide = kind == "long", kind in ("bulk", "stack")
    S = (17, 18)
    L1, L2 = (32, 56) if long else (25, 34)
    A, B, D, m.err = link(S, L1, L2, W, m.reach)
    t = slew(m)
    t.box((C - 9, y, C - 8), (C + 9, y + 3, C + 13), dark(kind), only=OPEN)
    drive(t, kind, y + 3, 24 if wide else 25, 16, 6)
    hw = 5 if wide else 4
    for x0, x1, o in ((C - hw - 6, C - hw, "west"), (C + hw, C + hw + 6, "east")):     # shoulder drives on the cross shaft
        t.box((x0, y + 3, S[1] - 6), (x1, y + 14, S[1] + 6), cover(kind, 1), **{o: cover(kind, 1) + pin(6, 5, 3)}, only=OPEN)
    lift = lifted(m, (C, S[0], S[1]), 8)
    a = joint(m, "lower", "lift", (C, S[0], S[1]), A)
    ze = S[1] - L1
    a.box((C - hw + 1, S[0] - 3, ze - 3), (C + hw - 1, S[0] + 4, S[1] + 3), body(kind), only=LONG)
    a.box((C - 1, S[0] + 7, ze), (C + 1, S[0] + 9, S[1] - 1), flat("steel", 1), only=LONG)              # tie rod behind
    u = joint(m, "forearm", "lower", (C, S[0], ze), B)
    zw = ze - L2
    tail = 10 if long else 6
    if wide:                                                                                            # twin girders
        for x in (C - 6, C + 4):
            u.box((x, S[0] - 3, zw - 2), (x + 2, S[0] + 3, ze + tail), skin(kind))
        u.box((C - 4, S[0] - 3, ze + 2), (C + 4, S[0] + 5, ze + tail + 1), cover(kind, 1))
        if kind == "stack":
            u.box((C - 7, S[0] - 4, ze - 5), (C + 7, S[0] + 4, ze + 4), flat("stainless", -1))           # sealed elbow
    else:
        u.box((C - 5, S[0] - 4, ze - 6), (C + 5, S[0] + 4, ze + tail), skin(kind) + px(0, 0, "orange", 0), west=skin(kind) + pin(6, 4), east=skin(kind) + pin(-6, 4))
        u.box((C - 3, S[0] - 2, zw - 2), (C + 3, S[0] + 3, ze - 6), outer(kind), only=("up", "down", "east", "west"))
        u.box((C - 4, S[0] - 3, ze + tail), (C + 4, S[0] + 5, ze + tail + 4), dark(kind, 1), only=("up", "down", "south", "east", "west"))
    u.box((C + 1, S[0] + 6, zw + 1), (C + 3, S[0] + 7, ze), flat("steel", 1), only=("up", "east", "west"))       # level rod above
    off = S[0] - W
    g = Up(joint(m, "head", "forearm", (C, S[0], zw), D), off)
    g.box((C - 4, W - 4, zw - 3), (C + 4, W + 6, zw + 3), cover(kind, 1))
    g.box((C - 2, 21, zw - 2), (C + 2, W - 4, zw + 2), bright(), only=WRAP)
    grab(g, kind, zw, 21)
    m.attach = {"rest_ext": m.reach, "hand": {"part": "head", "pos": [C, 14 + off, zw]}}
    return m


def models():
    return [palletiser(k) for k in KINDS]
