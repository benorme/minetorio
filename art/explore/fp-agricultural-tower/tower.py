"""Agricultural tower: a flat-top tower crane with a telescopic jib, carrying a
timber harvester's head on a rigid drop mast. It stands on a steel cross round
four glazed seedling frames, one to a side, so it is the same all round; the
crop is let go into the ring hopper at the mast's foot.

Everything above the slew ring is authored pointing north and turns as `arm`."""
import math
from kit import Model, anim
from kit.paint import Paint, at, emit, solid
import painters
from painters import (T, add, bolts, box, brushed, chequer, cloth, door, fan, fill, frame, h01, hazard, hseam, lattice, light, louvre, noise, plate,
                      pocket, rack, recess, run, shade, slots, text, vseam)
from shapes import annulus, bar, cone, ladder_at, lamp, lug, sheet, vcyl

painters.PAINT.add("damson")                                     # it wears as the other paints do
painters.ERA["agricultural-tower"] = painters.NEW                # late, but it works in dirt

C = (48, 48)
SIDE = ("south", "east", "north", "west")
w = lambda d=.2: fill("white", d + .3)                           # noqa: E731
dm = lambda d=.2: fill("damson", d)                              # noqa: E731
gr = lambda d=.6: fill("graphite", d)                            # noqa: E731
ch = lambda d=.2: fill("char", d)                                # noqa: E731


class Quarter:
    """Author for the south side in (u, y, r): along the side, up, out from the
    centre. Everything lands on the grid on side k, faces and all."""

    def __init__(self, b, k):
        self.b, self.k = b, k

    def at(self, u, r):
        for _ in range(self.k):
            u, r = r, -u
        return 48 + u, 48 + r

    def box(self, lo, hi, paint, **kw):
        a, c = self.at(lo[0], lo[2]), self.at(hi[0], hi[2])
        turn = {d: SIDE[(i + self.k) % 4] for i, d in enumerate(SIDE)}
        if "only" in kw:
            kw["only"] = tuple(turn.get(d, d) for d in kw["only"])
        kw = {turn.get(d, d): v for d, v in kw.items()}
        return self.b.box((min(a[0], c[0]), lo[1], min(a[1], c[1])), (max(a[0], c[0]), hi[1], max(a[1], c[1])), paint, **kw)

    def sheet(self, c, t, u, wide, high, out, **kw):
        x, z = self.at(c[0], c[2])
        turn = lambda v: (self.at(v[0], v[2])[0] - 48, v[1], self.at(v[0], v[2])[1] - 48)            # noqa: E731
        return sheet(self.b, (x, c[1], z), turn(t), turn(u), wide, high, out, **kw)


# ---- drawn things ------------------------------------------------------------------
def truss(m, d=0, panel=20, t=1.6):
    """Laced bracing for a girder whose length runs across the face."""
    def fn(f):
        for x in range(f.w):
            k = (x % panel) / panel
            if x // panel % 2:
                k = 1 - k
            for y in range(f.h):
                on = abs(y + .5 - k * f.h) < t or x % panel in (0, 1)
                f.set(x, y, T(m, d + (.5 if x % panel == 0 else 0)) if on else None)
    return Paint(fn)


def holes(m, d, r=3, pitch=14, start=9):
    """A folded box section with flanged lightening holes along it."""
    def fn(f):
        fill(m, d)(f)
        for x in range(f.w):
            add(f, x, 0, .8), add(f, x, f.h - 1, -.8)
            for y in range(f.h):
                q = math.hypot((x - start) % pitch - pitch / 2 + .5, y + .5 - f.h / 2)
                if q < r:
                    f.set(x, y, T("ink", 0))
                elif q < r + 1:
                    add(f, x, y, .8 if y > f.h / 2 else -.9)
    return Paint(fn)


def sprouts(seed, tall, pitch=8):
    """Tree seedlings in a cell tray: pale fleshy stems, a drooping crown, a few amber buds under it."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, None)
        for n, x in enumerate(range(pitch // 2, f.w - 2, pitch)):
            h = min(f.h - 1, round(tall * (.72 + .36 * h01(n, seed, 1))))
            top = f.h - 1 - h
            for y in range(top, f.h):
                f.set(x, y, T("cream", 1.6 - 1.1 * (y % 3 == 0)))
            for base, R in ((top, 4 if h > 8 else 3), (top + 5, 3)):
                if base + 3 >= f.h:
                    continue
                for i in range(-R, R + 1):
                    y = base + (0, 0, 1, 2, 3)[abs(i)]
                    for k in range(2 if abs(i) < R else 1):
                        if 0 <= x + i < f.w and y + k < f.h:
                            f.set(x + i, y + k, T("shoot", (2.4 if k == 0 else .6) - .8 * (h01(x + i, y, seed) > .7)))
            if h01(n, seed, 3) > .5:
                for i in (-2, 2):
                    if x + i < f.w and top + 3 < f.h:
                        f.set(x + i, top + 3, ("amber", 0, 1))
    return Paint(fn)


def tray(seed, pitch=7):
    """The same seedlings from above: rosettes in black cells."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("dirt", -1.6) if x % pitch and y % pitch else T("rubber", 1.6))
        for a in range(f.w // pitch + 1):
            for b in range(f.h // pitch + 1):
                cx, cy = a * pitch + 3.5, b * pitch + 3.5
                for y in range(f.h):
                    for x in range(f.w):
                        dx, dy = x + .5 - cx, y + .5 - cy
                        q = math.hypot(dx, dy)
                        if q < 3.6 and (min(abs(dx), abs(dy)) < 1 or q < 1.6) and h01(x, y, seed) > .12:
                            f.set(x, y, T("shoot", 2.1 - .6 * q))
                if h01(a, b, seed) > .6:
                    f.set(int(cx), int(cy), ("amber", 0, 1))
    return Paint(fn)


def breech(f):
    """The magazine's top plate: eight loaded tubes round a hub."""
    fill("char", .6)(f)
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - c, y + .5 - c
            a = round(math.atan2(dy, dx) / (math.pi / 4)) * math.pi / 4
            q = math.hypot(dx - 6.6 * math.cos(a), dy - 6.6 * math.sin(a))
            if q < 2.4:
                f.set(x, y, T("ink", 0) if q > 1.5 else T("shoot", 1.6))
            elif math.hypot(dx, dy) < 2.6:
                f.set(x, y, T("steel", .8))


def tips(f):
    """The seedlings' heads, just showing out of the tubes at either side."""
    f.rect(0, 0, f.w, f.h, None)
    for x in (2, f.w - 3):
        for i, j, d in ((0, 0, 2.2), (-1, 1, 1.4), (0, 1, 1.8), (1, 1, 1.0), (-2, 2, .8), (0, 2, .6), (2, 2, .6), (0, 3, .4)):
            if 0 <= x + i < f.w:
                f.set(x + i, j, T("shoot", d))


def glazing(bars_=(), cut=None):
    """See-through pane in a stainless frame; `cut(x, y)` trims it to a slope."""
    def fn(f):
        on = lambda x, y: 0 <= x < f.w and 0 <= y < f.h and not (cut and cut(x + .5, y + .5, f))    # noqa: E731
        for y in range(f.h):
            for x in range(f.w):
                if not on(x, y):
                    f.set(x, y, None)
                    continue
                e = not (on(x - 1, y) and on(x + 1, y) and on(x, y - 1) and on(x, y + 1))
                f.set(x, y, T("stainless", -.4) if e or x in bars_ else ("pane", 1 if (x + y) % 36 in (0, 1, 2, 5) else 0))
    return Paint(fn)


# ---- the ground works: cross, jacks, four seedling frames, ring hopper -------------------
def ground(b):
    for a in (45, -45):
        b.box((42, 3 if a > 0 else 4, -6), (54, 13 if a > 0 else 12, 102), gr(.7) + shade(0, 0, 120, 1, .9) + shade(0, 1, 120, 1, -1.2), up=gr(1.2) + hazard(0, 0, 12, 9, 3) + hazard(0, -1, 12, 9, 3),
              solid=False, only=("up", "east", "west", "north", "south"), rot=("y", a, (48, 3, 48)))
    for x in (9, 87):
        for z in (9, 87):
            b.box((x - 7, 0, z - 7), (x + 7, 2, z + 7), ch(.2), up=ch(.6) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5))
            b.box((x - 3, 2, z - 3), (x + 3, 8, z + 3), None, side=fill("steel", .4) + slots((0, -1.6)))
            b.box((x - 5, 8, z - 5), (x + 5, 25, z + 5), gr(.9) + hseam(4) + hazard(0, -1, 10, 5, 3) + bolts(y=2, pitch=6), up=gr(1.4) + box(3, 3, 4, 4, "steel", .5))
    # the service core, seen between the frames and behind the seedlings
    wall = w(-.1) + hseam(16)
    b.box((26, 20, 26), (70, 54, 70), wall, up=w(.3) + frame("white", .5, 1) + bolts(y=2, pitch=6) + bolts(y=-4, pitch=6))
    b.box((26, 4, 26), (70, 20, 70), wall, only=SIDE)
    for k in range(4):
        frame_unit(Quarter(b, k), k)
    # ring hopper: whatever the head lets go of over the mast's foot falls in here
    cone(b, C, 18, 29, 54, 66, lambda i: brushed(-.3) + vseam(0) + shade(0, 0, 40, 2, 1), n=8, inside=lambda i: fill("steel", -1.2) + shade(0, 0, 40, 3, 1.2))
    annulus(b, C, 30, 27, 66, dm(.5) + bolts(y=1, pitch=5), dm(-.8), n=8)
    b.box((30, 54, 30), (66, 55, 66), None, up=fill("oil", -.6))


def frame_unit(q, k):
    """One seedling frame. Below the sill, the hatches an inserter works: seed in, crop out."""
    sill = w(.2) + hseam(3) + recess(4, 5, 15, 10, "ink", 0) + recess(23, 5, 15, 10, "ink", 0)
    flaps = Paint(lambda f: [f.set(x, y, T("rubber", 1.2 - .8 * (x % 3 == 0))) for x0 in (5, 24) for x in range(x0, x0 + 13) for y in range(6, 11 if x0 == 5 else 8)] and None)
    crop = Paint(lambda f: [f.set(x, y, T("timber", 2.2 - 1.6 * (y == 12))) for x in range(25, 36) for y in range(11, 14) if h01(x // 3, y, 3) > .3] and None)
    q.box((-21, 4, 22), (21, 22, 45), w(.1) + hseam(3), south=sill + flaps + crop + hazard(4, 15, 15, 2, 3) + hazard(23, 15, 15, 2, 3),
          east=w(.1) + hseam(3) + text("AT-1", 4, 4, "ink", 0), west=w(.1) + hseam(3) + text("18 T", 5, 4, "ink", 0))
    q.box((-22, 20, 22), (22, 23, 46), dm(.1) + bolts(y=1, pitch=6), up=fill("stainless", -.2) + Paint(lambda f: at(2, 2, f.w - 4, f.h - 4, tray(3 + k))(f)), only=SIDE + ("up",))
    back = gr(1.2) + light(None, 1, 38, 1, "sodium", 1)
    q.box((-20, 22, 22), (20, 32, 33), back, up=tray(11 + k), only=("south", "up"))
    for r, y, h, s in ((41, 22, 11, 1), (37, 22, 13, 2), (28, 32, 15, 3)):
        q.box((-20, y, r), (20, y + h, r + 1), sprouts(s + 4 * k, h - 1), only=("south",), solid=False).raw = True
    # lit header on the core behind them
    q.box((-20, 48, 22), (20, 50, 24), w(-.4), south=w(-.4) + light(None, 0, 36, 1, "sodium", 1), down=emit(solid("sodium", 1)))
    # glass: a low front, two gables, a sloping light
    glass = glazing((13, 14, 27, 28))
    q.box((-21, 23, 44), (21, 37, 45), glass, only=("south",), solid=False).raw = True
    rise = lambda x: 23 + 14 + (45 - x) * 15 / 23                # noqa: E731, F841
    for d, u in (("east", 20), ("west", -21)):
        flip = d == "east"                                       # on its east face, the viewer's left is outward

        def cut(x, y, f, flip=flip):
            r = f.w - x if not flip else x                       # distance in from the outer edge
            return f.h - y > 14 + r * 15 / 23
        q.box((u, 23, 22), (u + 1, 52, 45), glazing((), cut), only=(d,), solid=False).raw = True
    L = math.hypot(23, 15)
    q.sheet((0, 44.5, 33.5), (1, 0, 0), (0, 15 / L, -23 / L), 42, round(L), glazing((13, 14, 27, 28))).raw = True


# ---- mast -------------------------------------------------------------------------------
def mast(p, y0=55, y1=138):
    leg = w(.2) + bolts(x=1, pitch=8, start=5)
    for x in (36, 56):
        for z in (36, 56):
            p.box((x, y0, z), (x + 4, y1, z + 4), leg)
    for x in (37, 58):
        p.box((x, y0, 40), (x + 1, y1, 56), lattice("white", -.3, 21, 1.4), only=("east", "west"), solid=False)
    for z in (37, 58):
        p.box((40, y0, z), (56, y1, z + 1), lattice("white", -.3, 21, 1.4), only=("north", "south"), solid=False)
    joint = dm(.2) + bolts(y=2, pitch=4) + bolts(y=6, pitch=4) + hseam(4)
    p.box((34, 94, 34), (62, 103, 62), joint, up=dm(.2) + bolts(y=1, pitch=4), down=dm(-.8))
    ladder_at(p, (44, y0, 48), (52, y1, 49), "steel", -.4)
    p.box((53, y0, 51), (56, y1, 54), fill("rubber", .8), only=SIDE)                       # the power and hydraulic riser
    p.box((33, 134, 33), (63, 139, 63), dm(.1) + bolts(y=2, pitch=5), up=ch(.3), down=dm(-1))
    vcyl(p, C, 14, 139, 145, fill("steel", -.5) + slots((.7, -1.3), "v"), ch(.2), n=8, rim=False)


# ---- arm ----------------------------------------------------------------------------------
Y0, Y1 = 150, 170                                                # the jib, underside and top
TX = 71                                                          # the drop mast runs down the jib's east flank


def arm(m):
    a = m.part("arm", anim=anim("swing", (48, 0, 48), (0, -1, 0), "arm_rot", scale=360))
    a.box((34, 145, 32), (62, 150, 64), ch(.3) + bolts(y=2, pitch=5), up=ch(.4) + chequer(), down=ch(-.8))
    # jib: an open laced box, so the sections that slide inside it can be seen
    chord = w(.3) + shade(0, 0, 120, 1, .4)
    for x in (37, 56):
        for y in (Y0, Y1 - 3):
            a.box((x, y, -44), (x + 3, y + 3, 56), chord)
    for x in (38, 57):
        a.box((x, Y0 + 3, -44), (x + 1, Y1 - 3, 56), truss("white", -.1, 20), only=("east", "west"), solid=False)
    a.box((40, Y1 - 2, -44), (56, Y1 - 1, 56), lattice("white", 0, 20, 1.4), only=("up", "down"), solid=False)
    end = dm(.3) + bolts(y=1, pitch=4)                           # end portal, flush, so the carriage runs over it
    for lo, hi in (((37, Y0, -48), (59, Y0 + 3, -44)), ((37, Y1 - 3, -48), (59, Y1, -44)), ((37, Y0 + 3, -48), (40, Y1 - 3, -44)), ((56, Y0 + 3, -48), (59, Y1 - 3, -44))):
        a.box(lo, hi, end)
    # machinery house, and the weights behind it
    h = dm(.1) + hseam(3) + bolts(y=1, pitch=5)
    a.box((35, 148, 56), (61, 174, 78), h, east=h + door(3, 6, 14, 18, vent=6) + light(18, 6, 2, 2, "go", 0), west=h + louvre(4, 6, 14, 12) + text("AT-1", 3, 20),
          up=dm(.1) + frame("damson", .3, 1) + box(4, 3, 18, 16, "ink", 0))
    lug(a, 38, 174, 66, "z", "char", 1.4), lug(a, 57, 174, 66, "z", "char", 1.4)
    f = m.part("fan", parent="arm", anim=anim("spin", (48, 0, 67), (0, 1, 0), "work", scale=700))
    f.box((40, 175, 59), (56, 176, 75), None, up=fan("steel", -.2), solid=False)
    for i, z in enumerate((79, 84, 89)):
        s = gr(1.2 - .3 * (i % 2)) + bolts(x=2, pitch=9)
        a.box((33, 142, z), (63, 172 - 2 * i, z + 4), s, south=s + hazard(0, -1, 30, 5) + (text("3X1.6T", 4, 10) if i == 2 else shade(0, 0, 1, 1, 0)), up=gr(1.6) + hazard(0, 0, 5, 4, 2) + hazard(-1, 0, 5, 4, 2))
    a.box((44, 158, 77), (52, 162, 94), ch(.5))
    # driver's cab: it looks down the jib at the head
    cab = w(.3) + hseam(-4)
    glass = lambda x, y, ww, hh: box(x - 1, y - 1, ww + 2, hh + 2, "graphite", .4) + Paint(lambda f: [f.set(x + i, y + j, ("glass", 2 + (j < 5) + ((i + j) % 13 < 3))) for i in range(ww) for j in range(hh)] and None)     # noqa: E731
    a.box((62, 142, 34), (76, 170, 54), cab, north=cab + glass(2, 3, 10, 19), east=cab + glass(9, 3, 9, 19) + door(1, 3, 7, 23, handle=False) + glass(2, 5, 5, 9), west=cab,
          south=cab + glass(3, 4, 8, 8), up=dm(.2) + frame("damson", .8, 1), down=ch(0))
    a.box((62, 170, 32), (77, 172, 55), dm(.3), up=dm(.2) + bolts(y=2, pitch=5))
    a.box((60, 139, 34), (76, 142, 54), ch(.2))
    # sections that run out
    n = ("east", "west", "up", "down", "north")
    one = m.part("jib1", parent="arm", anim=anim("slide", (0, 0, 0), (0, 0, -1), "arm_ext", scale=86))
    one.box((41, Y0 + 4, -48), (55, Y1 - 4, 48), holes("damson", .3), up=dm(.2) + bolts(x=1, pitch=8) + bolts(x=-2, pitch=8), down=dm(-.6), only=n)
    one.box((37, Y0, -51), (59, Y1, -48), dm(.1) + bolts(y=1, pitch=4), north=dm(-.1) + frame("damson", .3, 2) + bolts(y=2, pitch=5))
    two = m.part("jib2", parent="jib1", anim=anim("slide", (0, 0, 0), (0, 0, -1), "arm_ext", scale=86))
    two.box((43, Y0 + 6, -52), (53, Y1 - 6, 44), fill("stainless", .2) + slots((.8, 0, 0, 0, 0, 0, 0, -1)), up=fill("stainless", .5) + shade(4, 0, 2, 200, -1.4), down=fill("stainless", -1), only=n)
    two.box((37, Y0, -55), (59, Y1, -52), dm(.1) + bolts(y=1, pitch=4), north=dm(-.1) + frame("damson", .3, 2) + bolts(y=2, pitch=5) + hazard(5, 7, 12, 6, 3))
    m.part("lamp", parent="jib2").box((47, Y1, -54), (49, Y1 + 3, -52), solid("red", 0), glow=True)
    # carriage: a frame round the jib, the drop mast on its flank; `travel` brings it home to the hopper
    zc = -43
    t = m.part("carriage", parent="jib2", anim=anim("slide", (0, 0, 0), (0, 0, 1), "travel", scale=70))
    p = ch(.5) + bolts(y=1, pitch=5)
    t.box((33, Y1 + 1, zc - 7), (66, Y1 + 4, zc + 7), p, up=ch(.7) + bolts(y=2, pitch=5) + bolts(y=-4, pitch=5))
    t.box((33, Y0 - 4, zc - 7), (66, Y0 - 1, zc + 7), p, down=ch(-.4))
    t.box((33, Y0 - 1, zc - 7), (36, Y1 + 1, zc + 7), p + bolts(y=-3, pitch=5) + hazard(4, 6, 6, 10, 3))
    t.box((60, Y0 - 1, zc - 7), (66, Y1 + 1, zc + 7), p)
    t.box((65, Y0 - 2, zc - 8), (78, Y0 + 5, zc + 8), dm(.2) + bolts(y=2, pitch=4), up=dm(.2), down=dm(-.6))
    t.box((65, Y1 - 5, zc - 8), (78, Y1 + 2, zc + 8), dm(.2) + bolts(y=2, pitch=4), up=dm(.2), down=dm(-.6))
    t.box((66, Y0 + 6, zc - 13), (76, Y0 + 13, zc - 5), ch(.6) + louvre(1, 1, 8, 5))                                     # the rack motor
    t.box((38, Y0 - 8, zc - 4), (46, Y0 - 4, zc + 4), ch(.3), down=emit(solid("sodium", 1)))                               # floodlight
    return zc


# ---- drop mast and head --------------------------------------------------------------------
def head(m, zc):
    X, top = TX, 134                                             # the head's yoke when fully raised
    z = m.part("drop", parent="carriage", anim=anim("slide", (0, 0, 0), (0, -1, 0), "progress", scale=42))
    teeth = Paint(lambda f: [f.set(x, y, T("steel", .8 if y % 3 else -1.6)) for y in range(f.h) for x in range(4, 7)] and None)
    z.box((X - 5, 140, zc - 5), (X + 5, 204, zc + 5), w(.3) + teeth + bolts(x=1, pitch=8) + bolts(x=-2, pitch=8), west=w(.3), up=dm(.2) + frame("damson", .8, 2), down=ch(-1))
    z.box((X - 6, 138, zc - 6), (X + 6, 143, zc + 6), dm(.3) + bolts(y=2, pitch=4), down=ch(-1))
    r = m.part("rod", parent="drop", anim=anim("slide", (0, 0, 0), (0, -1, 0), "progress", scale=38))
    r.box((X - 3, top, zc - 3), (X + 3, 192, zc + 3), fill("stainless", .8) + shade(1, 0, 1, 90, .9), only=SIDE)
    # rotator: it brings either face to the work, the claws or the planter
    r = m.part("head", parent="rod", anim=anim("spin", (X, 0, zc), (0, 1, 0), "aim", scale=360))
    vcyl(r, (X, zc), 6, top - 5, top, ch(.6) + slots((.5, -.9), "v"), ch(.5), n=8, rim=False)
    y = top - 5
    s = dm(.1) + bolts(x=1, pitch=6) + bolts(x=-2, pitch=6)
    # spine: the frame a trunk is drawn against
    r.box((X - 8, y - 38, zc - 4), (X + 8, y, zc + 5), s, north=dm(-.2) + box(6, 4, 4, 30, "steel", .6) + bolts(x=2, pitch=5), east=s + door(2, 7, 6, 12, handle=False), west=s + door(2, 7, 6, 12, handle=False),
          up=dm(.2) + bolts(y=2, pitch=5), down=ch(-.6))
    # chainsaw box under it
    r.box((X - 10, y - 45, zc - 7), (X + 10, y - 38, zc + 6), ch(.4) + hazard(0, 0, 20, 3, 3), up=ch(.6), down=ch(-.8))
    # claws: one pivot each side carries a delimbing knife, a spiked feed roll and a grab
    spikes = Paint(lambda f: [f.set(i, j, T("steel", 1.6 if (i + j) % 4 == 0 and j % 2 else -1.2)) for j in range(f.h) for i in range(f.w)] and None)
    for sgn, nm in ((-1, "claw_l"), (1, "claw_r")):
        px, pz = X + sgn * 9, zc - 3
        c = m.part(nm, parent="head", anim=anim("swing", (px, 0, pz), (0, sgn, 0), "work", scale=-34, offset=6, wave="tri"))
        c.box((px - 2, y - 36, pz - 2), (px + 2, y - 2, pz + 2), fill("steel", -.4) + hseam(6, 20))
        claw(c, px, pz, sgn, y - 9, 7, 2)
        claw(c, px, pz, sgn, y - 36, 10, 3)
        rx, rz = px + sgn * 2, pz - 9                            # a spiked feed roll
        for k in (0, 45):
            c.box((rx - 3, y - 25, rz - 3), (rx + 3, y - 11, rz + 3), spikes, up=ch(.6), only=SIDE + ("up",) if not k else SIDE, solid=False, rot=("y", k, (rx, y, rz)))
    saw = m.part("saw", parent="head", anim=anim("swing", (X - 7, 0, zc - 4), (0, 1, 0), "work", scale=40, wave="tri"))
    saw.box((X - 9, y - 43, zc - 28), (X - 5, y - 41, zc - 4), fill("steel", 1) + slots((.6, -1), "v"), up=fill("steel", 1.2) + bolts(x=0, pitch=2, start=0, d=-1.6) + bolts(x=3, pitch=2, start=0, d=-1.6))
    # planter on its back: a drum of seedlings over a dibber tube
    dz = zc + 16
    r.box((X - 5, y - 28, zc + 5), (X + 5, y - 22, dz + 5), ch(.5))
    r.box((X - 3, y - 48, dz - 3), (X + 3, y - 28, dz + 3), fill("stainless", .3) + hseam(6))
    r.box((X - 2, y - 53, dz - 2), (X + 2, y - 48, dz + 2), fill("steel", -.6))
    d = m.part("drum", parent="head", anim=anim("spin", (X, 0, dz), (0, 1, 0), "work", scale=120))
    tubes = fill("stainless", .1) + slots((-2.2, .2, .9, -.3), "v") + box(0, 2, 100, 2, "damson", .3) + box(0, -3, 100, 2, "damson", 0)
    vcyl(d, (X, dz), 10, y - 22, y - 5, tubes, Paint(breech), n=8, rim=False, down=("char", -.6))
    for k in (0, 90):
        d.box((X - 9, y - 5, dz), (X + 9, y - 1, dz + 1), Paint(tips), only=("north", "south"), solid=False, rot=("y", k, (X, y - 5, dz))).raw = True
    # hoses, slack from the drop mast to the spine
    for dx in (-7, 7):
        bar(r, (X + dx, y - 3, zc + 5), (X + dx * .6, y + 14, zc + 5), fill("rubber", 1), 2, 1)


def claw(p, px, pz, s, y, h, n):
    """A hooked arm in tapering lengths, painted at the root, bare steel where it bites."""
    pts = ((0, 0), (8, -10), (6, -21), (-3, -27))[:n + 1]
    for i, ((x0, z0), (x1, z1), t) in enumerate(zip(pts, pts[1:], (6, 5, 4))):
        a = math.degrees(math.atan2(-(x1 - x0) * s, -(z1 - z0)))
        cx, cz = px + s * x0, pz + z0
        L = round(math.hypot(x1 - x0, z1 - z0)) + (2 if i < n - 1 else 0)
        back = 2 if i else 0                                     # each length laps the one before it
        lo = (round(cx) - t // 2, y + i, round(cz) - L)
        q = (dm(-.1) + bolts(y=1, pitch=4)) if i == 0 else fill("steel", -.7 + .2 * i)
        side = ("east", "west", "up", "down", "north")
        p.box(lo, (lo[0] + t, y + h - i, lo[2] + L + back), q + shade(0, -1, 40, 1, 1.6), solid=False, rot=("y", a, (cx, y, cz)), only=side)


def tower():
    m = Model("agricultural-tower", (3, 3), "none", res=32, contact=0, pose={"arm_rot": .085, "arm_ext": .09, "progress": .44, "work": .1, "aim": 0, "travel": 0})
    ground(m.part("body"))
    mast(m.part("mast"))
    head(m, arm(m))
    for p in m.parts:                                            # enamel stays clean; what works in the dirt does not
        for b in p.boxes:
            b.clean = p.name in ("mast", "arm", "jib1", "jib2", "carriage", "drop", "rod", "drum") or (p.name == "body" and b.lo[1] >= 20 and b.hi[1] - b.lo[1] != 3)
    return m


def models():
    return [tower()]
