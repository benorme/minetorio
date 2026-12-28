"""Gun turret: a twin 25 mm light anti-aircraft gun on a ring mount. Two finned
barrels, box magazines standing on the breeches, a faceted splinter shield open
in the middle, all turning on a pedestal bolted to a steel cross with four jacks.
A ready locker of loaded magazines on every side: the base has no front."""
import palette
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import NOTHING, T, add, bars, bolts, box, chequer, fill, frame, h01, hseam, louvre, plate, recess, run, shade, slots, text, vseam
from shapes import FACES, cone, hcyl, jack, lug, round_cap, vcyl

PAINTS = {"drab": "#6b6149"}                  # field drab: greyer than the drills' ochre, browner than the power olive
painters.PALETTE = palette.make(PAINTS)       # the painters look tones up here
painters.PAINT.add("drab")
painters.ERA["gun-turret"] = painters.MIDDLE   # an early machine, but armour is kept painted

C = (32, 32)
D = fill("drab")
DK = fill("char", .2)
FLAT = ("north", "south", "east", "west")


def rounds(across=True, pitch=5, w=4):
    """A row of loaded magazines seen from above: steel lips, a brass round in each."""
    def fn(f):
        fill("ink", 0)(f)
        L, W = (f.w, f.h) if across else (f.h, f.w)
        for k in range((L + 1) // pitch):
            for a in range(w):
                for b in range(1, W - 1):
                    x, y = (k * pitch + a, b) if across else (b, k * pitch + a)
                    brass = 0 < a < w - 1 and (2 < b < W - 3 if W > 8 else 1 < b < W - 1)
                    f.set(x, y, T("yellow", 1.1 if a == 1 else .1) if brass else T("char", 1.4 if a == 0 else .5))
    return Paint(fn)


def cases(f):
    """Spent cases heaped in the bin, lying every way."""
    fill("ink", 1)(f)
    for y in range(f.h):
        for x in range(f.w):
            c = h01(x // 4, y // 2, 5)
            a = x % 4 if c > .4 else (x + 2) % 4
            f.set(x, y, T("yellow", (1 if c > .6 else .1) if a < 3 else -1) if y % 2 or c > .7 else T("yellow", -2.1))


def locker(b, side):
    """A steel locker of ready magazines, lid folded away, on two bearers."""
    lo, hi = {"south": ((20, 53), (44, 63)), "north": ((20, 1), (44, 11)), "east": ((53, 20), (63, 44)), "west": ((1, 20), (11, 44))}[side]
    ns = side in ("north", "south")
    face = D + frame("drab", .3, 1) + box(2, 3, 20, 5, "drab", -.9) + text("25", 4, 3) + box(-4, 3, 2, 4, "steel", 0) + shade(0, -2, 24, 2, -1.4)
    end = D + frame("drab", .3, 1) + box(None, 3, 4, 2, "ink")

    def well(f):
        inner = painters.Face(f.w - 4, f.h - 4, pal=f.pal)
        rounds(ns)(inner)
        frame("drab", .7, 2)(f)
        for j, row in enumerate(inner.px):
            f.px[2 + j][2:f.w - 2] = row
    b.box((lo[0], 1, lo[1]), (hi[0], 13, hi[1]), D, up=Paint(well), only=FACES,
          **{s: face if (s in ("north", "south")) == ns else end for s in FLAT})


def base(b):
    beam = DK + shade(0, 0, 80, 1, .9) + shade(0, 1, 80, 1, -1.2) + shade(0, -1, 80, 1, .5)
    top = fill("char", .5) + bolts(x=1, pitch=7) + bolts(x=-2, pitch=7)
    for k, a in enumerate((45, -45)):
        b.box((28, 5, -4), (36, 13 - k, 68), beam, up=top, only=FACES, rot=("y", a, (32, 5, 32)), solid=False)
    for x in (8, 56):
        for z in (8, 56):
            b.box((x - 6, 0, z - 6), (x + 6, 2, z + 6), fill("char", .3), up=fill("char", .7) + bolts(y=1, pitch=8) + bolts(y=-3, pitch=8), only=FACES)
            b.box((x - 2, 2, z - 2), (x + 2, 17, z + 2), fill("steel", -.8) + slots((.5, -1.2)), up=fill("steel", -.5), only=FACES)
            b.box((x - 4, 5, z - 4), (x + 4, 14, z + 4), D + hseam(2) + shade(0, -2, 8, 2, -.8), up=fill("drab", .6), only=FACES)
    for s in FLAT:
        locker(b, s)
    cone(b, C, 19, 14, 6, 19, D + bolts(y=-3, pitch=4) + bolts(y=1, pitch=4) + shade(0, -1, 20, 1, .5), n=8)
    b.box((23, 6, 23), (41, 19, 41), fill("char", -1), only=FLAT, solid=False).raw = True   # dark behind the joints
    vcyl(b, C, 17, 19, 24, fill("steel", -.4) + slots((.8, -1.6), "v"), fill("char", 0), n=8, rim=False)


def shield(t):
    def wing(i):
        q = D + frame("drab", .4, 1) + bolts(y=2, pitch=5) + bolts(y=-4, pitch=5) + shade(0, 13, 40, 1, -1.3) + shade(0, 14, 40, 1, .5)
        return q + (text("25", 8, 6) if i == 3 else text("2T", 7, 19))
    inside = fill("drab", -.6) + frame("drab", -.2, 1) + box(None, 8, 40, 2, "char", .3) + box(None, 20, 40, 2, "char", .3)
    cone(t, C, 25, 19, 27, 55, wing, n=8, inside=inside, only=(3, 5))
    cone(t, C, 25, 22, 27, 41, lambda i: D + frame("drab", .4, 1) + bolts(y=2, pitch=5) + bolts(y=-3, pitch=5), n=8, inside=inside, only=(4,))


def turret(m):
    t = m.part("turret", anim=anim("swing", (32, 0, 32), (0, -1, 0), "aim", scale=360))
    vcyl(t, C, 22, 24, 27, fill("char", .4) + shade(0, 0, 200, 1, .9), fill("char", .6) + chequer() + frame("drab", .3, 2), n=8, down=("char", -1))
    # cheeks and trunnions
    for x0, x1, o, bx in ((16, 20, "west", 14), (44, 48, "east", 48)):
        ch = D + bolts(x=1, pitch=5) + bolts(x=-2, pitch=5)
        t.box((x0, 27, 22), (x1, 39, 43), D, east=ch, west=ch, only=FACES)
        t.box((x0, 39, 25), (x1, 53, 39), D, east=ch, west=ch, only=FACES)
        lug(t, x0 + 1, 53, 36, "z", "drab", .6)
        hcyl(t, "x", (47, 32), 4, bx, bx + 2, lambda k: ("steel", -.3), (fill("steel", .3) + box(None, None, 2, 2, "char", 0),) * 2, n=8)
    shield(t)
    # spent-case bin behind, a counterweight as it fills
    t.box((21, 27, 45), (43, 38, 58), D + frame("drab", .3, 1) + vseam(6) + recess(8, 4, 4, 3), only=FACES, south=D + frame("drab", .3, 1) + louvre(4, 4, 14, 4, 2), up=Paint(lambda f: (cases(f), [f.set(x, y, T("drab", .9)) for y in range(f.h) for x in range(f.w) if min(x, y, f.w - 1 - x, f.h - 1 - y) < 1])))
    # ready rack one side, traverse motor the other
    t.box((47 + 1, 27, 25), (55, 37, 40), D + frame("drab", .3, 1) + hseam(4) + box(3, 3, 2, 3, "steel", -.4) + box(-3, 3, 2, 3, "steel", -.4), up=rounds(False), only=FACES)
    t.box((9, 27, 27), (16, 36, 40), DK + slots((.5, -1)), up=DK + bolts(y=1, pitch=4), only=FACES)
    # sight: a hooded lens looking over the shield
    t.box((13, 50, 26), (18, 56, 32), DK, only=FLAT)
    t.box((11, 56, 22), (20, 62, 34), D, up=fill("drab", .5) + bolts(y=1, pitch=6), north=fill("ink", 0) + frame("drab", .4, 1) + box(2, 2, 5, 2, "glass", 0) + box(3, 2, 2, 1, "glass", 2))
    return t


def guns(m):
    g = m.part("guns", parent="turret", anim=anim("swing", (32, 47, 32), (1, 0, 0), "aim", scale=0, offset=6))
    g.box((21, 39, 14), (43, 43, 42), DK + bolts(y=1, pitch=5))
    for x in (26, 38):
        side = fill("char", .7) + hseam(3) + box(4, 5, 9, 2, "ink") + bolts(y=1, pitch=6)
        g.box((x - 4, 43, 23), (x + 4, 52, 50), side, up=fill("char", 1) + vseam(1, -3) + box(2, 18, 4, 2, "steel", 0), south=fill("char", .3) + box(2, 2, 4, 4, "steel", .2))
        hcyl(g, "z", (47, x), 4, 5, 23, lambda k: ("char", .9 if k % 3 == 0 else -1.3 if k % 3 == 1 else -.2), (fill("char", .4), None), n=8)
        # the magazine, curved forward as the rounds taper
        mag = fill("char", .9) + shade(1, 0, 1, 40, -.9) + shade(-2, 0, 1, 40, -.9)
        flank = fill("char", .9) + slots((0, 0, -1.1, .5), "h")
        g.box((x - 3, 52, 28), (x + 3, 60, 38), mag, east=flank, west=flank, only=FLAT)
        with g.rotated("x", -12, (x, 60, 38)):
            g.box((x - 3, 60, 28), (x + 3, 68, 38), mag, east=flank, west=flank, only=FACES, up=D + frame("drab", .5, 1))
    r = m.part("barrels", parent="guns", anim=anim("slide", (0, 0, 0), (0, 0, 1), "work", scale=5, rate=4, wave="tri"))
    for x in (26, 38):
        hcyl(r, "z", (47, x), 2, -16, 8, lambda k: ("steel", -1), (None, None), n=8)
        hcyl(r, "z", (47, x), 3, -21, -16, lambda k: ("char", .9 if k in (0, 4) else -1.6 if k == 2 else -.2), (fill("char", .6) + box(None, None, 2, 2, "ink"), fill("char", 0)), n=8)


def gun_turret():
    m = Model("gun-turret", (2, 2), "none", res=32, contact=0, pose={"aim": .08, "work": 0})
    base(m.part("body"))
    turret(m)
    guns(m)
    return m


def models():
    return [gun_turret()]
