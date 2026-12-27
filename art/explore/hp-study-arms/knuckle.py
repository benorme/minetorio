"""A. Pedestal knuckle-boom loader, from the timber wharf and the scrapyard:
a post, a rising main boom, a stick folding down from its head, a hanging grab."""
from arm import C, KINDS, LONG, OPEN, WRAP, body, cover, dark, drive, foundation, grab, joint, lifted, link, outer, ram, skin, slew, start
from painters import flat, pin, px

W = 25                                      # wrist height


class Up:
    """The shared grab, moved up to where a linkage authors its last joint."""

    def __init__(self, part, off):
        self.p, self.off = part, off

    def box(self, lo, hi, *a, **k):
        o = self.off
        self.p.box((lo[0], lo[1] + o, lo[2]), (hi[0], hi[1] + o, hi[2]), *a, **k)


def knuckle(kind):
    m = start("knuckle", kind)
    y = foundation(m, kind)
    long, wide = kind == "long", kind in ("bulk", "stack")
    S = (27, 19)
    L1, L2 = (44, 36) if long else (27, 23)
    A, B, D, m.err = link(S, L1, L2, W, m.reach)
    t = slew(m)
    t.box((C - 8, y, C - 7), (C + 8, y + 4, C + 13), dark(kind), only=OPEN)
    drive(t, kind, y + 4, 21)
    cw = 6 if wide else 4                   # half width between the cheeks
    for x, out in ((C - cw - 2, "west"), (C + cw, "east")):
        t.box((x, y + 4, 13), (x + 2, S[0] + 3, 21), cover(kind) if kind == "stack" else body(kind, -1),
              **{out: (cover(kind) if kind == "stack" else body(kind)) + pin(4, 3)}, only=OPEN)
    t.box((C - cw, y + 4, 14), (C + cw, S[0] - 6, 20), dark(kind, -1), only=("north", "up"))
    lift = lifted(m, (C, S[0], S[1]), 9)
    for x, w in (((C - 4, 2), (C + 2, 2)) if kind == "fast" else ((C - 1, 3),)):
        ram(lift, x, w, (y + 5, 11), S, A, m.reach, 19 if long else 15, 2 if wide else 4)
    b = joint(m, "boom", "lift", (C, S[0], S[1]), A)
    zb = S[1] - L1
    if wide:
        for x in (C - 5, C + 2):            # twin girders, a hose channel between
            b.box((x, S[0] - 4, zb - 1), (x + 3, S[0] + 3, S[1] + 2), skin(kind))
        b.box((C - 2, S[0] - 2, zb + 4), (C + 2, S[0] + 1, S[1] - 5), dark(kind, -1), up=dark(kind, -1) + px(1, 0, "graphite", 2, 2, 40), only=("up", "down"))
    else:                                   # deep at the heel, a lighter nose
        mid = zb + (L1 * 2) // 5
        b.box((C - 3, S[0] - 5, mid), (C + 3, S[0] + 3, S[1] + 2), body(kind))
        b.box((C - 2, S[0] - 3, zb - 2), (C + 2, S[0] + 2, mid), body(kind), only=LONG + ("north",))
        b.box((C - 1, S[0] + 3, zb + 7), (C + 1, S[0] + 5, S[1] - 5), flat("graphite", 1), up=flat("graphite", 1) + px(0, 0, "steel", 2, 2, 5), only=("up", "east", "west", "north"))
    s = joint(m, "stick", "boom", (C, S[0], zb), B)
    zs = zb - L2
    if wide:
        if kind == "stack":
            s.box((C - 6, S[0] - 4, zb - 4), (C + 6, S[0] + 4, zb + 4), flat("stainless", -1))         # sealed elbow
        s.box((C - 2, S[0] - 3, zs - 1), (C + 2, S[0] + 3, zb + 3), skin(kind, 1))
    else:
        for x, o in ((C - 4, "west"), (C + 2, "east")):     # stick plates straddle the boom's nose
            s.box((x, S[0] - 2, zs + 2), (x + 2, S[0] + 2, zb + 3), outer(kind), **{o: outer(kind) + (pin(3, 2) if o == "east" else pin(-3, 2))})
        s.box((C - 2, S[0] - 1, zs - 1), (C + 2, S[0] + 1, zb + 1), outer(kind, -1), only=("up", "down", "north"))
    off = S[0] - W                          # authored at the shoulder's height, drawn at the wrist's
    g = Up(joint(m, "grab", "stick", (C, S[0], zs), D), off)
    grab(g, kind, zs, W - 3)
    g.box((C - 1, W - 3, zs - 1), (C + 1, W + 1, zs + 1), flat("steel", -1), only=WRAP)
    m.attach = {"rest_ext": m.reach, "hand": {"part": "grab", "pos": [C, 14 + off, zs]}}
    return m


def models():
    return [knuckle(k) for k in KINDS]
