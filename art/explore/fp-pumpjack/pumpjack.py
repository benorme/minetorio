"""Pumpjack: a beam pumping unit on one skid, pulled up to a wellhead that
stands on bare ground in front of it. One line, front to back: well, horsehead,
A-frame, cranks and gearbox, motor. Crude leaves by the flowline, north at x 80.

The linkage is true to within a pixel: the beam swings TH either way, the rod
moves R * TH and the pitmans T * sin TH, all on the same stroke."""
import math
from kit import Model, anim
from kit.paint import Paint, at
from painters import (T, add, arrow, bars, bolts, box, chequer, door, fill, frame, h01, hazard, hseam, light, louvre, noise, plate, pocket, readout,
                      ribs, run, shade, slots, smudge, text, vseam, wheel)
from shapes import bar, boom, handrail, hcyl, ladder_at, lamp, lug, skid, strut, vcyl

PY, PZ = 92, 45             # saddle bearing
R, TZ, TH = 32, 29, 16      # horsehead radius, tail arm, swing
SY, SZ, WR = 35, 74, 22     # crank shaft, counterweight radius
WELL = (48, 13)
ARC = (-27, -8, 11, 30)     # the horsehead's face plates
RATE = .25                  # strokes a second


def y_(d=.1):
    return fill("yellow", d)


def ground(f):
    """Oily, trodden earth round the well."""
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot((x + .5 - f.w / 2) / 1.25, y + .5 - 12)
            if r > 15 + 5 * noise(x, y, 5, 6):
                f.set(x, y, None)
            else:
                f.set(x, y, T("oil", .4) if r < 9 + 4 * noise(x, y, 4, 2) else T("dirt", -1 + 2.4 * (noise(x, y, 4, 3) - .5)))


def cut(paint, keep):
    def fn(f):
        paint(f)
        for j in range(f.h):
            for i in range(f.w):
                if not keep(i + .5, j + .5):
                    f.set(i, j, None)
    return Paint(fn)


def within(y, z, r, angles):
    """Inside the flats drawn at these angles (0 is level, positive up)."""
    return max(z * math.cos(math.radians(a)) + y * math.sin(math.radians(a)) for a in angles) <= r + .6


def flip(fn_, w):
    return lambda i, j: fn_(w - i, j)


def pumpjack():
    m = Model("pumpjack", (3, 3), "none", res=32, contact=0, pose={"work": .45})
    b = m.part("body")
    # ---- one skid: two runners with turned-up noses, a deck, four jacks
    for x in (10, 72):
        skid(b, (x, 24), (x + 14, 90), 0, 8, "char", up=fill("char", .4), ew=pocket(14, 42, c="yellow"))
        for z, s in ((24, -1), (90, 1)):
            b.box((x, 1, min(z, z + s * 6)), (x + 14, 6, max(z, z + s * 6)), fill("char", .1), rot=("x", s * -28, (x, 1, z)))
    b.box((10, 6, 24), (86, 11, 92), fill("char", 0) + hazard(0, 0, 76, 3), up=fill("char", .2) + chequer(), down=fill("char", -1.5))
    for x in (8, 88):
        for z in (31, 87):
            b.box((x - 5, 0, z - 5), (x + 5, 2, z + 5), fill("char", .2), up=fill("char", .5))
            b.box((x - 4, 2, z - 4), (x + 4, 28, z + 4), fill("char", .4) + hazard(0, 0, 8, 6, 3) + bolts(y=9, pitch=4), up=fill("char", .5) + box(2, 2, 4, 4, "steel", .8))
    # ---- samson post: four box legs to one saddle, stayed on each side
    leg = y_(.2) + bolts(x=2, pitch=9)
    for sx in (-1, 1):
        for z, z1 in ((28, 41), (48, 47)):
            b.box((48 + sx * 27 - 5, 11, z - 5), (48 + sx * 27 + 5, 13, z + 5), fill("char", .5) + bolts(y=0, pitch=3))
            boom(b, (48 + sx * 27, 12, z), (48 + sx * 8, 82, z1), 6, 6, leg, leg + run(3, 30, 18))
        a = lambda t, z, z1: (48 + sx * (27 - 19 * t), 12 + 70 * t, z + (z1 - z) * t)      # noqa: E731
        for t, u in ((.33, .33), (.66, .66), (.03, .33), (.33, .66)):
            bar(b, a(t, 28, 41), a(u, 48, 47), y_(-.1), 3)
    for lo, hi in (((29, 34, 32), (67, 38, 35)), ((35, 56, 36), (61, 60, 39)), ((29, 34, 46), (67, 38, 49))):
        b.box(lo, hi, y_(.1) + bolts(y=1, pitch=6))
    ladder_at(b, (44, 11, 55), (52, 80, 56))
    b.box((35, 80, 36), (61, 85, 54), y_(.2) + bolts(y=1, pitch=5), up=fill("char", .4) + bolts(y=2, pitch=5) + bolts(y=-3, pitch=5), down=y_(-1))
    for x in (35, 56):
        b.box((x, 85, PZ - 6), (x + 5, PY + 1, PZ + 6), fill("char", .6) + bolts(y=1, pitch=8), up=fill("char", .6))
        b.box((x, PY + 1, PZ - 4), (x + 5, PY + 6, PZ + 4), fill("char", .8), up=fill("steel", 0))
    lamp(b, (42, 77, 54), (54, 80, 57))
    # ---- gearbox, belt guard, motor
    g = fill("char", .5) + hseam(13) + bolts(y=11, pitch=4) + bolts(y=16, pitch=4)
    b.box((38, 11, 60), (58, 15, 93), fill("char", .1) + bolts(y=1, pitch=5), up=fill("char", .3))
    b.box((41, 15, 61), (53, 46, 80), g, up=fill("char", .8) + frame("char", 1.2, 1) + plate(3, 6))
    b.box((44, 46, 67), (50, 49, 73), fill("steel", -.4))
    b.box((53, 15, 64), (57, 42, 93), fill("char", .3), east=fill("char", .3) + frame("char", .9, 1) + louvre(6, 5, 16, 15))
    hcyl(b, "x", (21, 87), 6, 35, 53, lambda k: ("yellow", .2) if k in (0, 1, 16, 17) else ("char", .9 if k % 2 else -.6), (fill("char", .3) + bolts(y=6, pitch=4), None))
    # ---- starter cabinet, on the side away from the outlet
    c = y_(.1) + hseam(3)
    b.box((10, 11, 61), (22, 43, 80), c, west=c + door(2, 6, 15, 24, vent=9) + text("PJ1", 4, 23), north=c + light(3, 7, 6, 4, "cold", 4), up=y_(.3) + frame("yellow", .6, 1))
    lamp(b, (14, 43, 74), (18, 47, 78), "amber", 0)
    for x in (24, 73):                                           # crank guards
        handrail(b, (x, 11, 58), (x + 1, 27, 92))
    lug(b, 16, 11, 40, "z"), lug(b, 80, 11, 40, "z")
    # ---- the well: casing head, tee, stuffing box
    b.box((14, 0, 0), (82, 1, 26), None, up=Paint(ground))
    st = fill("steel", -.5)
    vcyl(b, WELL, 7, 1, 5, st + bolts(y=1, pitch=3), fill("steel", -.1) + bolts(y=2, pitch=3), n=8)
    vcyl(b, WELL, 5, 5, 26, st + hseam(8), None, n=8)
    vcyl(b, WELL, 7, 19, 22, fill("steel", 0) + bolts(y=1, pitch=3), fill("steel", .2) + bolts(y=2, pitch=3), n=8, down=("steel", -1.5))
    vcyl(b, WELL, 4, 26, 34, fill("copper", 0) + hseam(3), fill("copper", .5), n=8)
    # ---- flowline: east to the corner, north to the edge, in the plant's own pipe
    alu = lambda k: ("alu", -.4 if k % 8 else -1.8)                                      # noqa: E731
    hcyl(b, "x", (12, 13), 6, 53, 74, alu)
    hcyl(b, "z", (12, 80), 6, 0, 7, lambda k: ("yellow", .4) if 2 <= k < 6 else ("alu", -.4))
    vcyl(b, (80, 13), 7, 4, 20, st + bolts(y=1, pitch=3) + bolts(y=12, pitch=3), fill("char", .3) + Paint(lambda f: [f.set(i, j, T("stencil", .6)) for j in range(2, 12) for i in range(14) if (abs(i - 6.5) < j - 1 if j < 7 else abs(i - 6.5) < 2)] and None), n=8)
    b.box((75, 0, 8), (85, 4, 18), fill("char", -.1))
    fl = st + bolts(y=1, pitch=6, start=2) + bolts(y=-3, pitch=6, start=2)
    b.box((72, 4, 0), (88, 20, 2), st, north=fl + box(4, 4, 8, 8, "oil"), south=fl).facet = "lrtb"
    b.box((61, 4, 5), (63, 20, 21), st, east=fl, west=fl).facet = "lrtb"
    b.box((61, 18, 12), (63, 25, 14), fill("steel", .4))
    b.box((56, 25, 7), (68, 26, 19), None, up=wheel("valve", 2, 2, 4, .4), down=wheel("valve", 2, 2, 4, -.4), solid=False)

    # ---- walking beam and horsehead
    w = m.part("beam", anim=anim("swing", (48, PY, PZ), (1, 0, 0), "work", scale=2 * TH, offset=-TH, rate=RATE, wave="tri"))
    web = y_(-.2) + ribs(13, 2, .7) + bolts(x=4, pitch=3)
    b0, b1 = PY + 2, PY + 14
    w.box((45, b0 + 2, 26), (51, b1 - 2, 86), web, east=web + text("PJ1", 25, 2), west=web + text("PJ1", 25, 2))
    w.box((42, b1 - 2, 26), (54, b1, 87), y_(.4) + bolts(y=0, pitch=5), up=y_(.4) + bolts(x=2, pitch=6) + bolts(x=-3, pitch=6) + hseam(18, 40) + hazard(0, 53, 12, 8), down=y_(-.8))
    w.box((42, b0, 26), (54, b0 + 2, 87), y_(.3), up=y_(0), down=y_(-.6))
    w.box((43, PY - 5, PZ - 7), (53, b0, PZ + 7), fill("char", .5) + bolts(y=1, pitch=4))
    hcyl(w, "x", (PY, PZ), 4, 34, 62, lambda k: ("steel", .3), (fill("steel", .6), fill("steel", .6)))
    lug(w, 48, b1, PZ - 1, "z")
    w.box((33, PY - 4, PZ + TZ - 4), (63, PY + 3, PZ + TZ + 4), fill("char", .6) + bolts(y=2, pitch=5), up=fill("char", .7))
    H0, H1, ZB = PY - 20, PY + 22, 37                            # the head's drawing: z from 13 to ZB

    def head(i, j):                                              # i from the front, j from the top
        z, y = PZ - R + i, H1 - j - PY
        back = 24 + (22 - y) * 1.6 if y > 14 else ZB if y > 2 else 23 + (y + 20) * .64
        return within(y, PZ - z, R, ARC) and y < 21 and z < back + 1
    cheek = y_(.2) + shade(6, 8, 15, 25, -.7) + shade(6, 8, 15, 1, -.8) + bolts(x=3, pitch=5, start=9) + hseam(20)
    n = ZB - (PZ - R)
    w.box((39, H0, PZ - R), (57, H1, ZB), None, west=cut(cheek, head), east=cut(cheek, flip(head, n)), solid=False).facet = "lrtb"
    track = y_(.4) + shade(4, 0, 3, 99, -2) + shade(11, 0, 3, 99, -2)
    for k, a in enumerate(ARC):                                  # the arc the bridle rolls on
        p = track + (hazard(0, 6, 18, 6, 3) if k == 0 else shade(0, 0, 18, 1, -1))
        q = w.box((39, PY - 6, PZ - R), (57, PY + 6, PZ - R + 1), None, north=p, solid=False, rot=("x", a, (48, PY, PZ)))
        q.facet = "lrtb"
    w.box((39, PY - 20, 19), (57, PY - 19, 24), None, down=y_(0), solid=False)
    strut(w, "x", (39, 57), (PY - 19, 24), (PY + 2, 37), y_(0), 1)
    w.box((39, PY + 20, 20), (57, PY + 21, 26), None, up=y_(.5) + hazard(0, 0, 18, 6, 3), south=y_(.3), solid=False)
    strut(w, "x", (39, 57), (PY + 14, 37), (PY + 21, 26), y_(.4), 1)
    # ---- bridle, carrier bar, polished rod
    s = R * math.radians(TH)
    rod = m.part("rod", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=round(2 * s, 2), offset=round(-s, 2), rate=RATE, wave="tri"))
    for x in (43, 51):
        rod.box((x, 47, 11), (x + 2, PY, 12), fill("steel", .8), only=("north", "south", "east", "west"))
    rod.box((40, 44, 10), (56, 47, 16), fill("char", .8), north=hazard(0, 0, 16, 3, 3))
    rod.box((47, 24, 12), (49, 53, 14), fill("steel", 2.4))
    rod.box((45, 47, 12), (51, 50, 15), fill("steel", .2))
    # ---- cranks and counterweights; pitmans inside them
    cr = m.part("crank", anim=anim("spin", (48, SY, SZ), (1, 0, 0), "work", scale=360 * RATE))
    hcyl(cr, "x", (SY, SZ), 4, 26, 70, lambda k: ("steel", .2), (fill("steel", .8), fill("steel", .8)))

    def lump(i, j):
        z, y = i - WR, WR - j
        return within(z, y, WR, (-36, 0, 36)) and y > 1 and abs(z) < 19 and y > abs(z) * .75 - 5
    face = y_(.3) + vseam(22) + bolts(y=5, pitch=7, start=9) + bolts(y=18, pitch=6, start=11) + shade(0, 0, 46, 3, .6) + text("2T", 13, 10) + text("2T", 27, 10)
    for x in (27, 62):
        cr.box((x, SY, SZ - WR), (x + 7, SY + WR, SZ + WR), None, west=cut(face, lump), east=cut(face, lump), solid=False).facet = "lrtb"
        for k in (-36, 0, 36):
            cr.box((x, SY + WR - 1, SZ - 8), (x + 7, SY + WR, SZ + 8), None, up=y_(.3) + hazard(0, 0, 7, 16, 4), solid=False, rot=("x", k, (x, SY, SZ))).facet = "lrtb"
        for k in (-1, 1):
            strut(cr, "x", (x, x + 7), (SY + 1, SZ + k * 7), (SY + 13, SZ + k * 18), y_(-.3), 1)
        cr.box((x + 1, SY - 8, SZ - 5), (x + 6, SY + 2, SZ + 5), fill("char", .7) + bolts(y=6, pitch=5))
    p = m.part("pitman", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-16, offset=8, rate=RATE, wave="tri"))
    for x in (35, 58):
        p.box((x, SY + 5, SZ - 2), (x + 3, PY - 3, SZ + 2), y_(.2))
        p.box((x, SY - 5, SZ - 6), (x + 3, SY + 5, SZ + 6), fill("char", .6) + bolts(y=2, pitch=7))
    return m


def models():
    return [pumpjack()]
