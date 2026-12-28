"""Heating tower: a vertical tube-wall refuse burner. Four corner hoppers feed
one tall fire; its wall is a cage of upright tubes with the fire showing between
them, white at the grate and red under the hood. The tubes give their heat to a
ring main hung round the top, and four lagged downcomers stand clear of the
wall and bring it to a copper terminal in the middle of each side."""
import math
from kit import Model, anim
from kit.paint import Face, Paint
from painters import (T, add, bolts, box, chequer, fill, frame, h01, hseam, ladder, light, noise, planks, pocket, run, shade, slots, smudge, text)
from shapes import annulus, bar, cone, lug, ring_, round_cap, skid, vcyl

W, C = 96, (48, 48)
SIDES = ("south", "east", "north", "west")
ol = lambda d=.1: fill("kiosk", d)                               # noqa: E731
ch = lambda d=.3: fill("char", d)                                # noqa: E731


# ---- one side drawn, four built ------------------------------------------------------
def turned(paint, k):
    """A top face drawn for the south side, laid on side k."""
    def fn(f):
        w, h = (f.w, f.h) if k % 2 == 0 else (f.h, f.w)
        g = Face(w, h, pal=f.pal)
        paint(g)
        for j in range(h):
            for i in range(w):
                x, y = [(i, j), (j, w - 1 - i), (w - 1 - i, h - 1 - j), (h - 1 - j, i)][k]
                f.set(x, y, g.px[j][i])
    return Paint(fn)


def put(p, k, lo, hi, paint, up=None, only=None, **kw):
    """A box given for the south side, a quarter turn about the middle for each k."""
    pts = []
    for x, z in ((lo[0], lo[2]), (hi[0], hi[2])):
        pts.append([(x, z), (z, W - x), (W - x, W - z), (W - z, x)][k])
    (a, b), (c, d) = pts
    turn = lambda s: SIDES[(SIDES.index(s) + k) % 4] if s in SIDES else s          # noqa: E731
    sides = {turn(s): kw.pop(s) for s in SIDES if s in kw}
    return p.box((min(a, c), lo[1], min(b, d)), (max(a, c), hi[1], max(b, d)), paint, up=turned(up, k) if up else None,
                 only=[turn(s) for s in only] if only else None, **sides, **kw)


# ---- surfaces ------------------------------------------------------------------------
Y0, YG, YH = 6, 32, 88                       # deck, foot of the fire cage, foot of the hood


def wall(f):
    """The shell unrolled, ten px to a flat, south at 80. Three flats in four
    are bare tubes with the fire between them; the fourth is a bolted casing."""
    for y in range(f.h):
        h = Y0 + f.h - 1 - y                 # height above the ground
        for x in range(f.w):
            q = (x + 5) % 40                 # 0 to 9: the casing, 10 to 39: the cage
            if q < 10 or h < YG or h >= YH:
                f.set(x, y, T("kiosk", .5 if h >= YH else (.5 if q == 0 else -.9 if q == 9 else .1) if h >= YG else -.4))
                continue
            t = (h - YG) / (YH - YG)
            if x % 10 in (1, 2, 7, 8):       # between two tubes
                mid = 1 - abs(q - 24.5) / 15
                k = 3.4 - 3.4 * t + .9 * mid + 1.6 * (noise(x // 2 * 7, y, 9, 4) - .5)
                f.set(x, y, ("fire", max(0, min(4, int(k))), 1))
            else:
                lit = {0: -.2, 9: -.2, 3: -.7, 6: -.7, 4: .8, 5: .4}[x % 10]
                f.set(x, y, T("iron", lit + .5 * (noise(x // 5 * 9, y, 9, 2) - .5)))


def pad(f):
    """The contact a heat pipe is bolted against: a copper block, deeply grooved,
    in a steel flange; the heat shows only down in the middle grooves."""
    fill("char", .5)(f)
    for x in (1, f.w - 3):
        for y in (1, f.h // 2 - 1, f.h - 3):
            f.rect(x, y, 2, 2, T("steel", .4)), f.rect(x, y + 1, 2, 1, T("steel", -1))
    for y in range(3, f.h - 3):
        for x in range(4, f.w - 4):
            g = (x - 4) % 4
            if g == 3 or y in (3, f.h - 4):
                mid = abs(x + .5 - f.w / 2) < 4 and 5 < y < f.h - 6
                f.set(x, y, ("fire", 1 if 6 < y < f.h - 7 else 0, 1) if mid and g == 3 else T("ink", 0))
            else:
                f.set(x, y, T("busbar", (.9, .3, -.5)[g] + .5 * (noise(x, y, 5, 3) - .5)))


def coal(f):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("rubber", 2.8 * (h01(x // 2, y // 2, 4) - .4)))


def rubbish(seed):
    """What people throw in: coal, offcuts, ash."""
    def fn(f):
        coal(f)
        for n in range(9):
            x, y = int(h01(n, seed, 61) * f.w), int(h01(n, seed, 62) * f.h)
            m = ("crate", "canvas", "timber")[int(h01(n, seed, 63) * 2.9)]
            w, h = (7, 2) if h01(n, seed, 64) > .5 else (2, 7)
            f.rect(x, y, w, h, T(m, -.9)), f.rect(x, y, w if w == 7 else 1, 1 if w == 7 else h, T(m, .1))
    return Paint(fn)


YR, YS = 84, 178                             # middle of the ring main, top of the stack


def tower():
    m = Model("heating-tower", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    pk = pocket(9, -20, y=1, h=3, c="kiosk")
    skid(b, (2, 2), (94, 94), 0, 6, "char", up=ch(.2) + chequer() + smudge(46, 46, 44, 44, -1.2), ns=pk, ew=pk)

    # the burner: shell, three buckstays girdling it
    neck = bolts(y=5, pitch=5) + bolts(y=13, pitch=5) + hseam(8)
    vcyl(b, C, 25, Y0, 104, Paint(wall) + neck)
    for y in (YG - 3, 48, 67):
        vcyl(b, C, 27, y, y + 3, ch(.5) + bolts(y=1, pitch=5))
        annulus(b, C, 27, 24, y + 2, up=ch(.8)), annulus(b, C, 27, 24, y, down=ch(-1))

    # hood, stack
    vcyl(b, C, 27, 101, 107, ol(.2) + box(0, 0, 200, 3, "char", .4) + bolts(y=1, pitch=5))
    annulus(b, C, 27, 24, 101, down=ol(-1.4))
    n0 = len(b.boxes)
    cone(b, C, 27, 12, 107, 127, lambda i: ol(.5 - .3 * (i % 3 == 1)) + bolts(y=2, pitch=4) + bolts(y=-3, pitch=4) + smudge(6, 0, 8, 12, -1) + run(4 + i % 3, 3, 9 + 3 * (i % 4)))
    for q in b.boxes[n0:]:                   # its stains are drawn here, running down from the stack
        q.clean = True
    vcyl(b, C, 14, 126, 129, ch(.5) + bolts(y=1, pitch=4), ch(.6), n=8, down=("char", -1), rim=False)
    st = fill("iron", .4) + hseam(17, 34) + smudge(40, 0, 80, 18, -2) + run(12, 4, 18) + run(52, 18, 12) + run(70, 5, 22) + run(33, 35, 12)
    vcyl(b, C, 12, 129, YS, st, n=8)
    vcyl(b, C, 14, YS - 4, YS, ch(.5) + bolts(y=1, pitch=4), n=8, down=("char", -1))
    annulus(b, C, 14, 9, YS - 1, up=ch(.5) + smudge(14, 14, 16, 16, -1.4), n=8)
    cone(b, C, 11, 11, YS - 11, YS, None, n=8, inside=Paint(lambda f: f.rect(0, 0, f.w, f.h, T("oil", -1)) or f.rect(0, 6, f.w, 5, ("fire", 0, 1))))
    b.box((37, YS - 11, 37), (59, YS - 10, 59), None, up=round_cap(Paint(lambda f: f.rect(0, 0, f.w, f.h, ("fire", 1, 1))), 11, 8), solid=False)

    # ring main: eight mitred lengths of the same pipe as the downcomers
    weld = Paint(lambda f: [add(f, x, y, v) for y in range(f.h) for x, v in ((0, .9), (1, -1), (f.w - 1, .5))] and None)
    y = YR
    cone(b, C, 40, 43, y - 5, y - 2, ol(-.5) + weld, n=8)
    cone(b, C, 43, 43, y - 2, y + 2, ol(.4) + weld, n=8)
    cone(b, C, 43, 40, y + 2, y + 5, ol(.9) + weld, n=8)
    annulus(b, C, 40, 36, y + 4, up=ol(1), n=8), annulus(b, C, 40, 34, y - 5, down=ol(-1), n=8)
    cone(b, C, 35, 37, y - 5, y + 5, None, n=8, inside=ol(-.5))
    for a in (45, 135, 225, 315):            # the tubes' four risers into it
        b.box((44, y - 4, 70), (52, y + 4, 84), ol(-.1), up=ol(.4), down=ol(-1.2), only=("up", "down", "east", "west"), solid=False, rot=("y", a, (48, 0, 48)))
        s, c = math.sin(math.radians(a)), math.cos(math.radians(a))
        bar(b, (48 + 12 * s, YS - 14, 48 + 12 * c), (48 + 38 * s, y + 4, 48 + 38 * c), fill("steel", -1), 1, 1)

    for k in range(4):
        # downcomer, its guide, and the terminal
        x, z = [(48, 86), (86, 48), (48, 10), (10, 48)][k]
        lag = fill("alu", -.9) + hseam(17, 30, 52) + slots((0,) * 4 + (-.5,), "v") + box(0, 7, 40, 3, "char", .4)
        vcyl(b, (x, z), 5, 20, YR - 3, lag, n=8)
        b.box((x - 4, 20, z - 4), (x + 4, YR - 3, z + 4), None, side=ch(-1), only=SIDES, solid=False).raw = True      # shows in the joints between the flats
        put(b, k, (41, 54, 79), (55, 57, 93), ch(.5) + bolts(y=1, pitch=4), up=ch(.9), down=ch(-1))
        put(b, k, (45, 54, 73), (51, 56, 79), ch(.2), up=ch(.5), down=ch(-1), only=("up", "down", "east", "west"))
        put(b, k, (39, 6, 78), (57, 22, 90), ol(.1) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5), up=ol(.5) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5))
        put(b, k, (40, 5, 90), (56, 19, 93), fill("busbar", -.3) + slots((.8, -1.2, .2), "v"), up=fill("busbar", .4), only=("up", "east", "west"))
        put(b, k, (37, 3, 93), (59, 21, 96), ch(.6), up=ch(.9) + bolts(y=1, pitch=5), south=Paint(pad))
        # hopper
        cx, cz = [(79, 79), (79, 17), (17, 17), (17, 79)][k]
        b.box((41, 8, 68), (55, 25, 84), ol(-.2) + hseam(6), up=ol(.2), only=("up", "east", "west"), solid=False, rot=("y", 45 + 90 * k, (48, 0, 48)))
        ash = ch(.2) + box(None, 3, 12, 4, "ink") + light(None, 4, 10, 2, "fire", 1) + bolts(y=1, pitch=5)
        put(b, k, (69, 6, 69), (89, 15, 89), ch(.1), south=ash, east=ash)
        face = ol(.3) + bolts(y=2, pitch=4) + Paint(lambda f: [add(f, x + i, y, v) for x in (f.w // 2 - 8, f.w // 2 + 6) for y in range(f.h) for i, v in ((0, .8), (1, -1.1))] and None)
        cone(b, (cx, cz), 9, 14, 15, 33, lambda i: face + (text("H1", 11, 8) if i in (0, 2) else text("22T", 9, 8)), n=4)
        for sx, sz in ((1, 1), (1, -1), (-1, 1), (-1, -1)):      # angle iron down the corners a player can see
            if (cx + 9 * sx - 48) ** 2 + (cz + 9 * sz - 48) ** 2 > 1300:
                bar(b, (cx + 9 * sx, 15, cz + 9 * sz), (cx + 14 * sx, 33, cz + 14 * sz), ch(.8), 3, 1)
        b.box((cx - 15, 32, cz - 15), (cx + 15, 36, cz + 15), ch(.5) + bolts(y=1, pitch=5), up=ch(.9) + Paint(lambda f: f.rect(3, 3, 24, 24, None)), down=ch(-1.2), solid=False)
        cone(b, (cx, cz), 12, 13, 31, 36, None, n=4, inside=ch(-.8))
        b.box((cx - 12, 32, cz - 12), (cx + 12, 33, cz + 12), None, up=rubbish(k), solid=False)
        a, dx, dz = 360 * h01(k, 0, 5), round(8 * h01(k, 0, 6)) - 4, round(8 * h01(k, 0, 7)) - 4      # one end standing out of the heap
        b.box((cx + dx - 2, 31, cz + dz - 7), (cx + dx + 2, 36, cz + dz + 7), planks(-1.4), only=("up", "north", "south", "east", "west"), solid=False, rot=("y", a, (cx + dx, 31, cz + dz)))
        x, z = [(48, 72), (72, 48), (48, 24), (24, 48)][k]
        lug(b, x, 102, z - 1, "x" if k % 2 == 0 else "z", "char", 1.4, 8)

    for z, d in ((93, "south"), (3, "north")):                   # rungs, deck to ring main and hood to stack head
        b.box((55, 6, z), (63, YR + 6, z + 1), ladder("safety", -.8), only=("north", "south"), solid=False)
    b.box((62, 121, 45), (63, YS - 2, 51), ladder("safety", -.8), only=("east", "west"), solid=False)

    # the draught cap: one lid on a hinge, held open by its counterweight, nodding with the draught
    p = m.part("cap", anim=anim("swing", (48, YS + 2, 34), (1, 0, 0), "work", scale=-9, offset=-50, wave="tri", rate=2))
    vcyl(p, C, 14, YS, YS + 2, ch(.7), ch(.7) + frame("char", 1, 2) + box(None, None, 5, 28, "char", 1.2), n=8, rim=False)
    p.box((34, YS, 34), (62, YS + 1, 62), None, down=round_cap(ch(.4) + frame("char", .9, 2) + box(None, None, 3, 28, "char", 1) + smudge(14, 14, 13, 13, -1.4), 14.9, 8), solid=False)
    for x in (43, 50):
        p.box((x, YS + 1, 21), (x + 3, YS + 4, 50), fill("steel", -1))
    p.box((41, YS - 2, 15), (55, YS + 6, 22), fill("iron", .6) + bolts(y=1, pitch=5))
    return m


def models():
    return [tower()]
