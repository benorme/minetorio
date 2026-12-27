"""B. Pillar jib: a slewing beam on a post, a trolley that runs along it, and a
rigid mast that raises and lowers the grab. Foundry floor and machine shop."""
import math
from kit import anim
from arm import C, KINDS, LONG, OPEN, WRAP, body, cover, dark, drive, foundation, grab, outer, skin, slew, start, trim
from painters import bright, flat, grain, lattice, px, sub

Y = 35                                      # underside of the beam


def jib(kind):
    m = start("jib", kind)
    y = foundation(m, kind, 8, 2)
    long, wide = kind == "long", kind in ("bulk", "stack")
    base = m.parts[0]
    r = 6 if wide else 5
    base.box((C - r, y, C - r), (C + r, Y - 7, C + r), skin(kind, -1) + px(0, -4, "cast", 0, 20, 4), only=WRAP)
    base.box((C - r - 1, Y - 7, C - r - 1), (C + r + 1, Y - 4, C + r + 1), dark(kind))
    t = slew(m)
    tip = C - 32 * m.reach - 11
    t.box((C - 7, Y - 4, C - 7), (C + 7, Y, C + 8), cover(kind, 1))
    if wide:                                # twin girders with the crab running between
        for x in (C - 7, C + 4):
            t.box((x, Y, tip), (x + 3, Y + 7, C + 8), skin(kind), only=("up", "down", "east", "west"))
        t.box((C - 7, Y, tip - 2), (C + 7, Y + 7, tip), cover(kind))
    elif long:                              # latticed beam hung from a king post
        t.box((C - 3, Y, tip), (C + 3, Y + 8, C - 6), lattice(), up=grain("orange"), down=grain("orange", -1), north=grain("orange"))
        t.box((C - 3, Y, C - 6), (C + 3, Y + 9, C + 8), skin(kind))
        t.box((C - 2, Y + 9, C - 2), (C + 2, Y + 19, C + 2), skin(kind, -1), only=OPEN)
        run, rise = C - (tip + 14), 10
        ang, L = math.degrees(math.atan2(rise, run)), round(math.hypot(run, rise))
        with t.rotated("x", -ang, (C, Y + 18, C)):
            t.box((C - 1, Y + 17, C - L), (C + 1, Y + 18, C), flat("steel"), only=("up", "east", "west"))
    else:                                   # rolled I-beam: flanges proud of a shaded web
        web = body(kind) + sub(0, 2, 90, 4, body(kind, -2))
        t.box((C - 3, Y, tip), (C + 3, Y + 8, C + 8), web, up=body(kind), down=body(kind, -2))
    drive(t, kind, Y - 1, C + 8, 14, 7)
    hz = C - 32 * m.reach
    tr = m.part("trolley", parent="turret", anim=anim("slide", (C, 0, C), (0, 0, -1), "arm_ext", scale=32, offset=-32 * m.reach))
    if wide:
        tr.box((C - 4, Y + 1, hz - 5), (C + 4, Y + 9, hz + 5), trim(kind, -1), up=trim(kind, -1) + px(0, 2, "graphite", 0, 8, 1) + px(0, 7, "graphite", 0, 8, 1))
    else:                                   # an underslung carriage, its motor on the far side
        c = outer(kind) if kind in ("burner", "fast") else dark(kind, 1)
        tr.box((C - 5, Y - 4, hz - 5), (C + 5, Y - 1, hz + 5), c)
        for x, o in ((C - 5, "west"), (C + 3, "east")):
            tr.box((x, Y - 1, hz - 4), (x + 2, Y + 3, hz + 4), c, only=("up", "north", "south", o))
    h = m.part("hoist", parent="trolley", anim=anim("slide", (C, 0, C), (0, 1, 0), "arm_rot", scale=9, rate=2, wave="tri"))
    top = 23
    if wide:
        h.box((C - 2, top, hz - 2), (C + 2, Y + 11, hz + 2), bright(), up=flat("steel", 1), only=OPEN)
    else:
        h.box((C - 2, top, hz - 2), (C + 2, Y, hz + 2), bright(), only=WRAP)
    grab(h, kind, hz, top)
    m.attach = {"rest_ext": m.reach, "hand": {"part": "hoist", "pos": [C, 14, hz]}}
    m.err = 0
    return m


def models():
    return [jib(k) for k in KINDS]
