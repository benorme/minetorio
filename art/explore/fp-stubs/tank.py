"""Bolted tank, as approved in Field Plant (`bw-field/utility.py`), with its four
connections refitted for the approved pipe. The two at each corner share a
mitred elbow, which backs onto the shell."""
import math
import fit
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bolts, box, fill, frame, grate, hseam, pocket, run, smudge, text, vseam
from shapes import handrail, ladder_at, lug, skid, vcyl


def mitre(side):
    """Where each flat of a corner's two barrels ends: on the mitre between them."""
    def start(k):
        l, e = fit.R * math.sin(math.pi * k / 8), math.ceil(2 * abs(math.cos(math.pi * k / 8)))
        if not k:                               # the two top flats share a plane: one stops at the other's edge
            l, e = {"north": (0, 2), "west": (-2, 0), "south": (0, 2), "east": (2, 0)}[side]
        l = round(l)
        return (fit.IN, 16 + l + e) if side in ("north", "west") else (16 + l - e, 32 - fit.IN)
    return start


def staves():
    """Bolted staves: a double flange down every joint, two rows of bolts."""
    def fn(f):
        for x in range(0, f.w, 18):
            for y in range(4, 46):
                add(f, x, y, -1.3), add(f, x + 1, y, .7), add(f, x + 2, y, .3)
                if y % 4 == 0:
                    add(f, x + 1, y, .9), add(f, x + 2, y + 1, -1)
        for y in (3, 17, 31, 45):
            for x in range(2, f.w, 4):
                add(f, x, y + 2, 1.1)
    return Paint(fn)


def tank():
    m = Model("storage-tank", (3, 3), "none", res=32, contact=0, pose={"progress": .6})
    b = m.part("body")
    skid(b, (1, 1), (95, 95), 0, 4, "char", up=fill("char", 0) + grate() + frame("alu", -.6, 4), ns=pocket(24, -35, y=1, h=2, c="alu"), ew=pocket(24, -35, y=1, h=2, c="alu"))
    # shell unrolled: 16 sheets of 18, south at 144
    sh = (fill("alu", -.6) + hseam(3, 17, 31, 45) + staves()
          + box(0, 46, 300, 14, "char", 0) + box(0, 0, 300, 2, "char", .5) + bolts(y=57, pitch=7) + text("T1", 167, 21) + sum_([run(x, y, n, w=1 + x % 2) for x, y, n in ((155, 4, 24), (170, 18, 20), (199, 4, 30), (212, 32, 13), (186, 32, 13), (130, 4, 22), (20, 4, 24), (70, 18, 25), (261, 4, 20))]))
    vcyl(b, (48, 48), 44, 4, 64, sh, fill("alu", -.4) + smudge(48, 48, 40, 40, .3))
    vcyl(b, (48, 48), 35, 64, 67, fill("alu", -.7), fill("alu", -.2) + sum_([vseam(17, 35, 53)]) + hseam(22, 46) + bolts(x=15, pitch=5) + bolts(x=51, pitch=5))
    for x, z in ((20, 48), (75, 48), (48, 20)):
        lug(b, x, 67, z, "z", "char", 1.4, 8)
    vcyl(b, (48, 48), 15, 67, 70, fill("char", .3) + bolts(y=1, pitch=4), fill("char", .6) + bolts(y=5, pitch=5, start=8))
    vcyl(b, (48, 48), 4, 70, 76, fill("char", .4), fill("char", .6), n=8)
    b.box((70, 67, 50), (80, 71, 60), fill("char", .4), up=fill("char", .6) + box(4, 2, 2, 6, "steel", 0))
    handrail(b, (30, 64, 88), (66, 81, 89))
    ladder_at(b, (36, 4, 93), (45, 80, 94))
    for y in (24, 50):
        b.box((37, y, 91), (38, y + 1, 93), fill("char")), b.box((43, y, 91), (44, y + 1, 93), fill("char"))
    gauge = fill("stencil", 0) + Paint(lambda f: [f.rect(1, y, 5 if y % 10 == 2 else 3, 1, T("ink")) for y in range(2, f.h, 5)] and None)
    b.box((54, 10, 92), (60, 58, 94), fill("char", 0), south=gauge)
    skin = fit.metal("steel", -.8, 3)
    for side, at in (("north", 16), ("west", 16), ("south", 80), ("east", 80)):
        fit.half(b, side, at, 96, skin, start=mitre(side))
    g = m.part("gauge", anim=anim("slide", (0, 0, 0), (0, 1, 0), "progress", scale=40))
    g.box((52, 11, 94), (62, 14, 95), fill("orange", 1))
    return m


def sum_(ps):
    out = ps[0]
    for p in ps[1:]:
        out = out + p
    return out


def models():
    return [tank()]
