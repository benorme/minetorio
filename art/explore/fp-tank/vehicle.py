"""Tank: an armoured engineering vehicle, the kind that clears the road for
others. A push-blade, a short fat demolition gun in a turret bolted from flat
plate, a recovery winch, and an unditching beam carried along one side.

Every plate is a whole rectangle, so no armour edge is a cut-out stair. The
track round each end wheel is a full ring of sixteen links that simply turns;
the straight runs between are strips that scroll."""
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import T, bolts, box, canvas, chequer, door, fan, fill, frame, h01, hazard, hseam, light, louvre, recess, shade, slots, smudge, text, vseam
from shapes import FACES, hcyl, sheet, vcyl

painters.PAINT.add("drab")
painters.ERA["tank"] = painters.NEW            # works in dirt, but armour is kept painted: few chips, little rust

D, DK = fill("drab"), fill("char", .1)
IDLER, SPROCKET, AXLE, R = 22, 82, 14, 10                  # end wheels: z, z, height, radius over the links
ROAD = (36, 47, 58, 69)
TRACKS = {"l": (3, 17, "west"), "r": (47, 61, "east")}
TC, RING = (32, 50), 40                                    # turret centre (x, z), underside
GUN = (46, 32)                                             # trunnion (y, z)


# ---- tracks -------------------------------------------------------------------------
LINK = (1, 0, -1, -3)                                      # grouser, pad, pad, the gap before the next link


def link(x, k, w=14):
    """One texel of a 25 cm cast link: x across, k along."""
    if k == 3:
        return "ink", 0
    if k == 0:
        return ("steel", 2) if 1 <= x < w - 1 else ("char", 3)
    return ("char", 1) if x in (4, w - 5) else ("char", 3 + LINK[k] + (k == 1 and x % 5 == 2))


def tracks(m, b):
    # one pixel a frame: four links in sixteen frames
    m.strip("left", lambda f, n: [f.set(x, z, link(x - 3, (z + n) % 4)) for z in range(32) for x in range(3, 17)] and None)
    m.strip("right", lambda f, n: [f.set(x, z, link(x - 15, (z + n) % 4)) for z in range(32) for x in range(15, 29)] and None)
    ends = Paint(lambda f: [f.set(x, y, ("ink", 0) if x % 4 == 0 else ("char", 4 - (y > 0) - (x % 4 == 1))) for y in range(f.h) for x in range(f.w)] and None)
    for s, (x0, x1, out) in TRACKS.items():
        xo = x1 - 2 if out == "east" else x0 + 1
        xi, inn = (x0 + 1, "west") if out == "east" else (x1 - 2, "east")
        for name, cz, a in (("idler", IDLER, -157.5), ("sprocket", SPROCKET, 157.5)):
            w = m.part("%s_%s" % (name, s), anim=anim("spin", (32, AXLE, cz), (1, 0, 0), "travel", scale=-225))
            for k in range(16):
                q = w.box((x0, AXLE + R - 2, cz - 2), (x1, AXLE + R, cz + 2), None, solid=False, rot=("x", k * 22.5, (x0, AXLE, cz)),
                          up=Paint(lambda f: [f.set(x, j, link(x, j)) for j in range(4) for x in range(f.w)] and None), **{out: ends})
                q.raw = True
            xe = x1 - 1 if out == "east" else x0
            w.box((xe, AXLE - 8, cz - 8), (xe + 1, AXLE + 8, cz + 8), None, solid=False, **{out: Paint(idler if name == "idler" else sprocket)}).facet = "lrtb"
            w.box((xi, AXLE - 9, cz - 9), (xi + 1, AXLE + 9, cz + 9), None, solid=False, **{inn: Paint(lambda f: disc(f, ((7, "char", -1.5), (9.4, "char", -.4))))}).facet = "lrtb"
            lo, hi = (cz - 12, cz + 2) if a < 0 else (cz - 2, cz + 12)
            run_ = m.part("%s_run_%s" % (name, s), strip="left" if s == "l" else "right")
            run_.box((x0, AXLE + R - 2, lo), (x1, AXLE + R, hi), None, up=D, solid=False, rot=("x", a, (x0, AXLE, cz)))
            b.box((x0, AXLE + R - 2, lo), (x1, AXLE + R, hi), None, down=fill("char", -2), solid=False, rot=("x", a, (x0, AXLE, cz)), **{out: ends}).raw = True
        b.box((x0, 0, 30), (x1, 2, 74), None, up=fill("char", -2), solid=False, **{out: ends}).raw = True
        for i, z in enumerate(ROAD):
            w = m.part("road_%s%d" % (s, i), anim=anim("spin", (32, 7, z), (1, 0, 0), "travel", scale=-458))
            w.box((xo, 2, z - 5), (xo + 1, 12, z + 5), None, solid=False, **{out: Paint(road)}).facet = "lrtb"
        b.box((x0 + 4, 3, 25), (x1 - 4, 10, 79), fill("char", -2), only=(out, inn, "north", "south"), solid=False).raw = True


def disc(f, rings, holes=0, r0=0, r1=0, turn=0):
    """A dished wheel seen square on: `rings` lists (radius, material, tone)."""
    import math
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - c, y + .5 - c
            r = math.hypot(dx, dy)
            t = next(((m, d) for q, m, d in rings if r <= q), None)
            if holes and r0 < r < r1 and (math.degrees(math.atan2(dy, dx)) + turn) % (360 / holes) < 180 / holes:
                t = "ink", 0
            f.set(x, y, t and T(*t))


def road(f):
    disc(f, ((1.5, "steel", .4), (2.3, "char", -.8), (3.7, "drab", .5), (5.3, "rubber", .9)))


def idler(f):
    disc(f, ((1.6, "steel", .6), (3, "drab", .7), (6.6, "drab", 0), (8, "steel", -.9)), 6, 3, 6.4)


def sprocket(f):
    disc(f, ((2, "steel", .8), (4.2, "drab", .5), (6, "char", .6), (8, "steel", .1)), 12, 5.8, 9, 6)


# ---- hull ---------------------------------------------------------------------------
def visor(x, y, w=12):
    """A driver's flap: a hinged block with a slit and thick glass behind it."""
    return box(x, y, w, 6, "drab", .6) + shade(x, y + 5, w, 1, -1.4) + box(x + 2, y + 2, w - 4, 2, "ink", 0) + box(x + 3, y + 2, 3, 1, "glass", 1) + box(x + 1, y, 2, 1, "steel", .3) + box(x + w - 3, y, 2, 1, "steel", .3)


def rope(d=0):
    return Paint(lambda f: [f.set(x, y, T("steel", d - 1 + (.9 if (x + y) % 3 == 0 else -.7 if (x + y) % 3 == 1 else 0))) for y in range(f.h) for x in range(f.w)] and None)


def core(p, axis, c, a0, a1, m):
    """Dark metal behind the joints of an eight-sided vessel of radius 5."""
    for du, dv in ((4, 3), (3, 4)):
        if axis == "y":
            lo, hi, fs = (c[0] - du, a0, c[1] - dv), (c[0] + du, a1 - 1, c[1] + dv), ("east", "west") if du == 4 else ("north", "south")
        else:
            lo, hi, fs = (c[1] - du, c[0] - dv, a0), (c[1] + du, c[0] + dv, a1), ("east", "west") if du == 4 else ("up", "down")
        p.box(lo, hi, fill(m, -2), only=fs, solid=False).raw = True


def octagon(p, face, c, r, a, m, d=0):
    """The flat end of an eight-sided vessel, laid from four crossed strips, so
    its edge is eight straight lines and not a stair. `a` is the plane."""
    h = {4: 2, 5: 2, 7: 3}[r]
    flat = Paint(lambda f: f.rect(0, 0, f.w, f.h, T(m, d)))
    k = {"up": 1, "east": 0, "west": 0, "north": 2, "south": 2}[face]
    lo_a, hi_a = (a - 1, a) if face in ("up", "east", "south") else (a, a + 1)
    u, v = [i for i in range(3) if i != k]
    for turn in (0, 45):
        for du, dv in ((h, r), (r, h)):
            lo, hi, o = [0] * 3, [0] * 3, [0] * 3
            lo[k], hi[k], o[k] = lo_a, hi_a, a
            lo[u], hi[u], o[u] = c[0] - du, c[0] + du, c[0]
            lo[v], hi[v], o[v] = c[1] - dv, c[1] + dv, c[1]
            p.box(lo, hi, None, **{face: flat}, solid=False, rot=("xyz"[k], turn, o)).raw = True


def eye(b, x, y, z):
    """A small welded lifting eye."""
    q = Paint(lambda f: (fill("drab", .5)(f), f.rect(1, 1, 2, 2, None)))
    b.box((x, y, z - 2), (x + 1, y + 4, z + 2), q, only=("east", "west"), solid=False)


def hull(m, b):
    dark = fill("char", -1.2)
    low = D + shade(0, -5, 60, 5, -.7)
    # the tub between the tracks, its nose and glacis
    b.box((18, 5, 15), (46, 19, 28), dark, north=low + bolts(y=1, pitch=5) + hseam(9), up=None)
    rear = D + hseam(9) + bolts(y=11, pitch=5) + recess(2, 12, 8, 7, None, -.6) + recess(18, 12, 8, 7, None, -.6) + shade(0, -3, 40, 3, -.9)
    b.box((18, 5, 28), (46, 27, 92), dark, south=rear, up=DK + chequer(), north=None)
    with b.rotated("x", -31.6, (18, 27, 28)):
        b.box((18, 25, 13), (46, 27, 28), D, up=D + bolts(x=1, pitch=4) + bolts(x=-2, pitch=4), only=("up", "north"))
        spare = Paint(lambda f: [f.set(x, y, T("ink", 0) if x % 5 == 4 else T("char", (1.2, .5, -.2, -.4)[x % 5] + (.5 if y == 0 else 0) - (1.4 if y in (4, 5) else 0))) for y in range(f.h) for x in range(f.w)] and None)
        b.box((23, 27, 15), (42, 29, 25), fill("char", .1), up=spare, only=("up", "north", "east", "west"))
    # guards over the tracks, rubber flaps behind
    for x0, x1, out in ((1, 18, "west"), (46, 63, "east")):
        edge = fill("drab", .3) + bolts(y=0, pitch=9)
        b.box((x0, 25, 18), (x1, 27, 89), D, up=fill("drab", -.5) + chequer() + hseam(10, 64), only=("up", "north", "south", out), **{out: edge})
        # skirt: four bolt-on plates a side
        sk = D + vseam(12, 24, 36) + bolts(y=1, pitch=6, start=3) + shade(0, -1, 60, 1, -.8)
        for k in range(4):
            sk += box(2 + 12 * k, -3, 3, 1, "ink") + box(8 + 12 * k, -3, 3, 1, "ink")
        sk += text("T-04", 27, 4) + text("38T", 3, 4) if out == "east" else text("T-04", 3, 4) + text("38T", 27, 4)
        X = 62 if out == "east" else 1
        b.box((X, 13, 30), (X + 1, 25, 78), sk, only=(out, "north", "south"))
    # the fighting compartment: one bolted box across both tracks
    side = D + bolts(y=1, pitch=6) + vseam(26) + shade(0, -2, 60, 2, -.5)
    front = D + bolts(y=1, pitch=6) + vseam(27)
    top = fill("drab", -.9) + chequer() + frame("drab", .3, 2) + box(3, 3, 14, 12, "drab", .1) + door(4, 4, 12, 10) + box(-3, 3, 14, 12, "drab", .1) + door(-4, 4, 12, 10) + smudge(27, 22, 27, 26, -.7)
    b.box((5, 27, 28), (59, 37, 82), side, north=front, south=D + louvre(4, 3, 13, 6) + louvre(-4, 3, 13, 6) + bolts(y=1, pitch=5), up=top)
    for x in (10, 42):                                     # visor blocks standing off the front plate
        b.box((x, 30, 26), (x + 12, 36, 28), fill("drab", .5), north=visor(0, 0), only=("up", "north", "east", "west"))
    # engine cover: two fans under a guard, lifting eyes at the corners
    ec = D + frame("drab", .5, 1) + bolts(y=1, pitch=6)
    for x in (4, 24):
        ec += recess(x, 1, 10, 9, "ink", 0)
    b.box((13, 37, 71), (51, 39, 82), D, up=ec + louvre(16, 2, 6, 7, 2))
    for i, x in enumerate((22, 42)):
        f = m.part("fan%d" % i, anim=anim("spin", (x, 0, 77), (0, 1, 0), "work", scale=400 if i else -400))
        f.box((x - 4, 39, 73), (x + 4, 40, 81), None, up=fan("steel", -2, 7), solid=False)
    # lamps on the guards, in armoured cans
    for x in (7, 50):
        face = fill("drab", .3) + box(1, 1, 5, 5, "ink", 0) + light(2, 2, 3, 3, "sodium", 1)
        b.box((x, 27, 19), (x + 7, 34, 24), D, north=face, only=FACES)
    # right side: the unditching beam. left side: tool chest and towing cable
    beam = Paint(lambda f: [f.set(x, y, T("crate", (.5 if y == 0 else -.2 if y < 3 else -.9) + 1.3 * (h01(y, x // 11, 4) - .5) - (h01(y, x // 3, 9) > .9))) for y in range(f.h) for x in range(f.w)] and None)
    strap = Paint(lambda f: [f.set(x, y, T("char", .6 if x in (9, 36) else -.4)) for x in (9, 10, 11, 36, 37, 38) for y in range(f.h)] and None)
    strapu = Paint(lambda f: [f.set(x, y, T("char", .9)) for y in (8, 9, 10, 35, 36, 37) for x in range(f.w)] and None)
    grain = fill("crate", .3) + box(None, None, 2, 2, "crate", -1.2) + frame("crate", -.4, 1)
    beamu = Paint(lambda f: [f.set(x, y, T("crate", .9 - .5 * (x == 3) + 1.3 * (h01(x, y // 11, 5) - .5) - (h01(x, y // 3, 9) > .9))) for y in range(f.h) for x in range(f.w)] and None)
    b.box((59, 27, 33), (63, 32, 80), None, east=beam + strap, up=beamu + strapu, north=grain, south=grain)
    chest = D + frame("drab", .4, 1) + hseam(2) + box(4, 2, 2, 2, "steel", 0) + box(-5, 2, 2, 2, "steel", 0)
    b.box((1, 27, 32), (5, 33, 50), chest, up=fill("drab", .4) + bolts(x=1, pitch=5), only=FACES)
    b.box((2, 27, 53), (5, 31, 79), rope(0), up=rope(.5), only=FACES)
    # behind: a recovery winch, its fairlead and hook, and two silencers
    wrap = lambda k: ("steel", (-.2, -1.6)[k % 2]) if 2 <= k < 20 else ("char", .9)      # noqa: E731
    cap = fill("char", .5) + box(None, None, 4, 4, "steel", 0)
    hcyl(b, "x", (32, 87), 5, 21, 43, wrap, (cap, cap), n=8)
    for x in (18, 43):
        b.box((x, 27, 83), (x + 3, 35, 91), DK, up=fill("char", .8), only=FACES)
    b.box((26, 20, 92), (38, 26, 95), fill("char", .4), south=fill("char", .5) + box(2, 1, 8, 4, "ink") + box(3, 1, 1, 4, "steel", .8) + box(8, 1, 1, 4, "steel", .8) + box(5, 2, 2, 2, "steel", -.6), only=FACES)
    b.box((30, 11, 92), (34, 15, 95), fill("steel", -.8), up=fill("steel", 0) + box(1, 1, 2, 1, "ink"), only=FACES)
    for x in (20, 41):
        b.box((x, 22, 92), (x + 3, 25, 93), fill("char", .3), south=fill("char", .3) + light(1, 1, 1, 1, "red", 0), only=FACES)
    for x in (10, 54):
        pipe_ = fill("rust", -.7) + hseam(2, 10) + smudge(20, 0, 60, 6, -1.8)
        vcyl(b, (x, 87), 5, 27, 38, pipe_, n=8)
        core(b, "y", (x, 87), 27, 38, "rust")
        octagon(b, "up", (x, 87), 5, 38, "rust", -.6)
        b.box((x - 2, 38, 85), (x + 2, 41, 89), fill("rust", -1), up=fill("rust", -.4) + box(1, 1, 2, 2, "ink", 0), only=FACES)
    for x, z in ((6, 32), (57, 32), (6, 78), (57, 78)):
        eye(b, x, 37, z)


# ---- blade --------------------------------------------------------------------------
def blade(m):
    """A push-blade carried high, on two arms and a lift ram."""
    p = m.part("blade", anim=anim("swing", (32, 11, 18), (1, 0, 0), "progress", scale=-14))
    worn = Paint(lambda f: [f.set(x, y, T("steel", 1.5 * (painters.noise(x, y * .35, 6, 6) - .5) + .7 * (h01(x, 0, 8) - .5) + .1 * y - .4)) for y in range(f.h) for x in range(f.w)] and None)   # scoured bright toward the edge
    back = fill("drab", -.4) + bolts(y=1, pitch=6)
    t = (-1, 0, 0)
    ends = hazard(0, 0, 9, 40, 4) + hazard(53, 0, 9, 40, 4)
    for (z0, y0), (z1, y1), front in (((6, 20), (2, 27), D + ends + bolts(y=1, pitch=6)), ((6, 11), (6, 20), D + ends + smudge(31, 9, 34, 7, -.2, "steel")), ((2, 4), (6, 11), worn)):
        dy, dz = y1 - y0, z1 - z0
        L = (dy * dy + dz * dz) ** .5
        sheet(p, (32, (y0 + y1) / 2, (z0 + z1) / 2 + .5), t, (0, dy / L, dz / L), 62, round(L) + 1, front, back)
    p.box((1, 2, 1), (63, 5, 3), fill("steel", .3), north=fill("steel", .8) + bolts(y=1, pitch=8, d=-2))
    p.box((1, 26, 1), (63, 28, 3), fill("drab", .5))
    for x in (0, 62):
        p.box((x + (x == 0), 4, 1), (x + 1 + (x == 0), 27, 8), D + bolts(y=2, pitch=3) + bolts(y=-4, pitch=3), only=("east", "west", "south"))
    p.box((4, 12, 7), (60, 17, 10), fill("drab", -.1) + bolts(y=1, pitch=7), only=("up", "south", "east", "west"))
    for x in (12, 49):
        p.box((x, 5, 6), (x + 3, 25, 9), fill("drab", 0), only=("up", "south", "east", "west"))
    for x in (21, 39):
        p.box((x, 9, 9), (x + 4, 14, 18), DK + bolts(y=1, pitch=4), only=("up", "east", "west"))
    for x in (27, 34):                                     # lift rams: a bright rod out of a dark barrel
        p.box((x, 20, 8), (x + 3, 23, 13), fill("steel", -.5), up=fill("steel", .3), only=("up", "east", "west"))
        p.box((x - 1, 19, 13), (x + 4, 24, 19), DK, up=fill("char", .7), only=("up", "north", "east", "west"))


# ---- turret -------------------------------------------------------------------------
def turret(m):
    t = m.part("turret", anim=anim("swing", (*TC[:1], 0, TC[1]), (0, -1, 0), "aim", scale=360))
    cx, cz = TC
    vcyl(t, TC, 17, 37, RING, fill("steel", -.9) + slots((.7, -1.4), "v"), n=8)
    lower = shade(0, -2, 60, 2, -.8)
    cheek = D + bolts(y=1, pitch=4) + bolts(y=-4, pitch=4) + lower
    for a in (45, -45):
        t.box((24, RING, 31), (40, 52, 42), D, north=cheek, up=fill("drab", .3) + bolts(y=1, pitch=4), only=("north", "up"), rot=("y", a, (cx, RING, cz)))
    t.box((24, RING, 31), (40, 53, 42), D, north=fill("drab", -.6), up=D + bolts(x=1, pitch=4) + bolts(x=-2, pitch=4) + smudge(8, 0, 9, 4, -.8), only=("north", "up", "east", "west"))
    num = D + bolts(y=1, pitch=6) + lower
    roof = D + vseam(18, y0=3) + door(3, 6, 12, 12) + text("04", 7, 20, d=0) + smudge(28, 14, 12, 12, -.7) + bolts(y=-3, pitch=6)
    t.box((13, RING, 42), (51, 53, 70), D, north=D, up=roof, south=num + vseam(18), only=FACES,
          east=num + text("04", 9, 5) + box(-3, 5, 5, 4, "drab", -1) + box(-4, 6, 3, 2, "steel", -.4),
          west=num + text("04", 11, 5) + box(3, 5, 5, 4, "drab", -1) + box(4, 6, 3, 2, "steel", -.4))
    # commander's cupola: a glass block in every face, a domed lid
    glass = Paint(lambda f: [f.set(x, y, ("glass", 2 + (y == 1) + (x % 6 == 2)) if 1 <= x % 6 < 5 else T("drab", -.6)) for y in (1, 2) for x in range(f.w)] and None)
    vcyl(t, (41, 56), 7, 53, 57, D + glass, n=8)
    octagon(t, "up", (41, 56), 7, 57, "drab", .8)
    t.box((37, 57, 52), (45, 58, 60), fill("drab", .4), up=fill("drab", .9) + shade(0, 6, 8, 1, -1), only=FACES).clean = True
    # searchlight over the gun, vent, eyes, aerial
    t.box((15, 53, 44), (21, 59, 49), D, north=D + frame("drab", .4, 1) + light(1, 1, 4, 4, "sodium", 1), only=FACES)
    t.box((29, 53, 62), (34, 56, 67), fill("drab", .2), up=fill("drab", .7) + box(None, None, 3, 3, "char", 0), only=FACES)
    for x, z in ((14, 60), (49, 47), (31, 34)):
        eye(t, x, 53, z)
    # stowage behind: a bin and a rolled sheet
    bn = D + frame("drab", .4, 1) + hseam(3) + box(4, 2, 2, 3, "steel", -.2) + box(-4, 2, 2, 3, "steel", -.2)
    t.box((14, 42, 70), (33, 51, 76), bn, up=fill("drab", .4) + bolts(y=1, pitch=5), only=FACES)
    t.box((34, 44, 70), (50, 50, 75), canvas(0, 8), up=canvas(.6, 8), only=FACES)
    t.box((34, 42, 70), (50, 43, 76), DK, only=FACES)
    t.box((15, 53, 66), (18, 56, 69), fill("char", .3), only=FACES)
    t.box((16, 56, 67), (17, 80, 68), fill("char", -.6), only=FACES[1:], solid=False)


def gun(m):
    y, z = GUN
    g = m.part("gun", parent="turret", anim=anim("swing", (32, y, z), (1, 0, 0), "aim", scale=0, offset=3))
    hcyl(g, "x", (y, z), 7, 22, 42, lambda k: ("drab", 1.3 if k in (2, 17) else .8 if k in (0, 19) else .1), n=8)
    for x, d in ((22, "west"), (42, "east")):                # flat ends, a trunnion boss on each
        octagon(g, d, (y, z), 7, x, "drab", -.2)
        x0 = x - 1 if d == "west" else x
        g.box((x0, y - 2, z - 2), (x0 + 1, y + 2, z + 2), fill("drab", .5), **{d: fill("drab", .5) + box(None, None, 2, 2, "char", 0)}, only=FACES)
    hcyl(g, "z", (y, 32), 5, 15, 26, lambda k: ("drab", (.8 if k in (0, 9) else -1.2 if k in (1, 8) else .1)), n=8)
    octagon(g, "north", (32, y), 5, 15, "drab", .3)
    core(g, "z", (y, 32), 15, 26, "drab")
    r = m.part("barrel", parent="gun", anim=anim("slide", (0, 0, 0), (0, 0, 1), "work", scale=7, rate=1, wave="tri"))
    hcyl(r, "z", (y, 32), 4, -2, 16, lambda k: ("char", .9 if k in (6, 7) else .3), n=8)
    octagon(r, "north", (32, y), 5, -7, "steel", 0)          # a bright worn lip round a very large bore
    bore = Paint(lambda f: disc(f, ((3.4, "ink", 0),)))
    r.box((29, y - 3, -8), (35, y + 3, -7), None, north=bore, solid=False).facet = "lrtb"
    hcyl(r, "z", (y, 32), 5, -7, -2, lambda k: ("char", 1.1 if k == 0 else -.9 if k == 4 else .4), n=8)
    octagon(r, "south", (32, y), 5, -2, "char", -.6)
    core(r, "z", (y, 32), -7, -2, "char")


def tank():
    m = Model("tank", (2, 3), "none", res=32, contact=0, pose={"aim": 0, "work": 0, "progress": 0})
    b = m.part("body")
    hull(m, b)
    tracks(m, b)
    blade(m)
    turret(m)
    gun(m)
    return m


def models():
    return [tank()]
