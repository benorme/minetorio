"""Beacon A: a transportable microwave relay station. A steel equipment shelter
stands on four screw jacks; a short bolted lattice tower on its roof carries two
rings of shrouded drum antennas, one drum of each ring to every side. The four
sides are one side turned, and nothing on the tower moves."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import NOTHING, T, add, bolts, box, brushed, door, fan, fill, frame, grate, hazard, hseam, lattice, light, louvre, pocket, shade, text, vseam
from shapes import lamp, lug, round_cap, skid

SIDES = ("south", "east", "north", "west")
FLAT = ("north", "south", "east", "west")
EYE = 48


def turned(side, lo, hi):
    """A box given for the south side, turned about the middle to another side."""
    k = SIDES.index(side)
    a, b = [(lo[0] - EYE, lo[2] - EYE), (hi[0] - EYE, hi[2] - EYE)]
    for _ in range(k):                                   # south to east to north to west
        a, b = (a[1], -a[0]), (b[1], -b[0])
    x, z = sorted((a[0], b[0])), sorted((a[1], b[1]))
    return (x[0] + EYE, lo[1], z[0] + EYE), (x[1] + EYE, hi[1], z[1] + EYE)


def antenna(p, side, y, r, near, depth):
    """A shrouded drum of twelve flats: rolled pale shroud, clamp bands, and a
    stretched membrane over the mouth. `near` is its back, from the tower's middle."""
    axis = "x" if side in ("east", "west") else "z"
    out = side in ("south", "east")
    a0, a1 = (EYE + near, EYE + near + depth) if out else (EYE - near - depth, EYE - near)
    h = round(r * math.tan(math.pi / 12))

    def tone(k):
        k = k if out else depth - 1 - k                  # 0 at the back
        return 1.5 if k == depth - 1 else -1.3 if k == depth - 3 else 1.2 if k == depth - 2 else -1.2 if k == 3 else -.2 if k < 3 else .8

    def lay(d):
        def fn(f):
            for j in range(f.h):
                for i in range(f.w):
                    if axis == "x":
                        k = depth - 1 - i if d == "north" else i
                    else:
                        k = j if d == "up" else depth - 1 - j if d == "down" else depth - 1 - i if d == "east" else i
                    f.set(i, j, T("white", tone(k)))
        return Paint(fn)
    for a in (0, 30, -30):
        rot = (axis, a, (a0, y, EYE) if axis == "x" else (EYE, y, a0))
        for dy, dq, fs in ((r, h, ("up", "down")), (h, r, ("south", "north") if axis == "x" else ("east", "west"))):
            lo, hi = ((a0, y - dy, EYE - dq), (a1, y + dy, EYE + dq)) if axis == "x" else ((EYE - dq, y - dy, a0), (EYE + dq, y + dy, a1))
            b = p.box(lo, hi, NOTHING, only=fs, solid=False, rot=rot, **{d: lay(d) for d in fs})
            b.facet, b.plain = "tb" if axis == "x" or dy != r else "lr", True

    def mouth(f):
        c = f.w / 2
        for j in range(f.h):
            for i in range(f.w):
                q = math.hypot(i + .5 - c, j + .5 - c)
                a = math.atan2(j + .5 - c, i + .5 - c) / math.tau * 12
                if q > r - 1.7:                          # clamp ring and its clips
                    f.set(i, j, T("stainless", -.9 if abs(a - round(a)) > .13 else .4))
                else:
                    f.set(i, j, T("white", 1.9 - (.8 if q > r - 3 else 0) - .5 * (j > c + r * .35)))

    def back(f):
        fill("white", -1.6)(f)
        c = f.w / 2
        for j in range(f.h):
            for i in range(f.w):
                if abs(i + .5 - c) < 1 or abs(j + .5 - c) < 1:
                    add(f, i, j, -1.2)
    other = SIDES[(SIDES.index(side) + 2) % 4]
    for name, paint, at in ((side, mouth, a1 - 1 if out else a0), (other, back, a0 if out else a1 - 1)):
        lo, hi = ((at, y - r, EYE - r), (at + 1, y + r, EYE + r)) if axis == "x" else ((EYE - r, y - r, at), (EYE + r, y + r, at + 1))
        p.box(lo, hi, None, solid=False, only=(name,), **{name: round_cap(Paint(paint), r, 12)}).facet = "lrtb"
    # an unseen core, so the tower and roof are shaded by the drum
    q = round(r * .7)
    lo, hi = ((a0 + 1, y - q, EYE - q), (a1 - 1, y + q, EYE + q)) if axis == "x" else ((EYE - q, y - q, a0 + 1), (EYE + q, y + q, a1 - 1))
    p.box(lo, hi, None)


def modules(x, y):
    """The module bay: four cards on edge in a caged rack, each with its lamps."""
    def fn(f):
        f.rect(x, y, 27, 20, T("stainless", -.8))
        f.rect(x + 1, y + 1, 25, 18, T("graphite", -1.5))
        for k in range(4):
            i = x + 2 + k * 6
            f.rect(i, y + 2, 5, 16, T("graphite", 1.8)), f.rect(i, y + 2, 1, 16, T("stainless", .2))
            f.rect(i + 1, y + 3, 3, 5, ("cold", (5, 6, 5, 4)[k], 1))
            f.rect(i + 2, y + 10, 1, 4, T("graphite", -1.6))
            f.set(i + 2, y + 16, ("go", 0, 1))
    return Paint(fn)


def cables(f):
    """Three black feeders side by side, clipped twice."""
    for j in range(f.h):
        for i in range(f.w):
            f.set(i, j, T("steel", .2) if j in (0, 1, 13) else T("rubber", (2.8, .8)[i % 3]) if f.w < 3 or i % 3 < 2 else None)


def wall():
    r = fill("radome", .5) + vseam(17, 48) + hseam(-4)
    return (r + door(2, 3, 14, 26, d=.4) + louvre(5, 7, 8, 6) + modules(20, 5) + shade(20, 25, 27, 1, .6)
            + text("RS4", 51, 4, "ink", 1) + text("6T", 51, 11, "ink", 1)
            + box(51, 19, 10, 7, "graphite", 0) + box(52, 20, 3, 3, "steel", .4) + box(57, 20, 3, 3, "steel", .4) + box(52, 24, 8, 1, "graphite", 2))


def roof(f):
    fill("graphite", 1.2)(f)
    for j in range(f.h):
        for i in range(f.w):
            e = min(i, j, f.w - 1 - i, f.h - 1 - j)
            if e < 2:
                f.set(i, j, T("radome", .9 if e == 0 else .5))
            elif e == 2:
                f.set(i, j, T("graphite", -1))
            elif abs(i - f.w / 2 + .5) < 8 or abs(j - f.h / 2 + .5) < 8:         # tread to each side
                add(f, i, j, .5 if (i + j) % 3 == 0 else -.2)


def beacon():
    m = Model("beacon", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    gr = fill("graphite", 1)
    # four screw jacks, clamped to the shelter's corners
    for x in (8, 88):
        for z in (8, 88):
            b.box((x - 7, 0, z - 7), (x + 7, 2, z + 7), fill("char", .3), up=fill("char", .7) + bolts(y=1, pitch=10) + bolts(y=-2, pitch=10))
            b.box((x - 2, 2, z - 2), (x + 2, 9, z + 2), None, side=fill("stainless", .4) + Paint(lambda f: [add(f, i, j, -1.8) for j in range(0, f.h, 2) for i in range(f.w)] and None), only=FLAT)
            b.box((x - 3, 9, z - 3), (x + 3, 38, z + 3), brushed(-.3) + hazard(0, -1, 6, 6, 3) + hseam(5), up=fill("graphite", 1.6), down=gr)
            cx, cz = (x + 5 if x < 48 else x - 5), (z + 5 if z < 48 else z - 5)
            for y in (14, 29):
                b.box((cx - 6, y, cz - 6), (cx + 6, y + 4, cz + 6), gr, only=("up", *FLAT))
    # skid and shelter
    skid(b, (14, 14), (82, 82), 8, 7, "graphite", ns=pocket(12, -23, y=1, h=4), ew=pocket(12, -23, y=1, h=4), d=.8)
    b.box((14, 15, 14), (82, 45, 82), wall(), only=FLAT)
    b.box((12, 45, 12), (84, 49, 84), None, side=fill("radome", .8) + light(4, 2, 64, 1, "cold", 6), up=Paint(roof), down=fill("graphite", 0))
    for s in SIDES:                                       # feeder cables, from the entry plate to the ground
        lo, hi = turned(s, (65, 0, 82), (73, 24, 84))
        b.box(lo, hi, Paint(cables), solid=False, only=FLAT[:2] if s in FLAT[:2] else FLAT[2:]).clean = True
        b.box((lo[0], 23, lo[2]), (hi[0], 24, hi[2]), None, up=fill("graphite", 2), solid=False)
    for x, z in ((17, 17), (77, 17), (17, 77), (77, 77)):
        lug(b, x + 1, 49, z, "x", "stainless", 0, 8)
    # cooling fans in the roof corners
    for k, (x, z) in enumerate(((27, 27), (69, 27), (69, 69), (27, 69))):
        b.box((x - 7, 49, z - 7), (x + 7, 53, z + 7), fill("radome", .2), side=fill("radome", .2) + louvre(1, 1, 12, 3), up=fill("ink", 0) + frame("radome", .6, 1))
        q = m.part("fan%d" % k, anim=anim("spin", (x, 0, z), (0, 1, 0), "work", scale=90))
        q.box((x - 6, 53, z - 6), (x + 6, 54, z + 6), None, up=fan("stainless", -.8, 5), solid=False)
    # tower: four legs, laced panels, a flange where its two sections bolt together
    for x in (37, 56):
        for z in (37, 56):
            b.box((x, 49, z), (x + 3, 123, z + 3), fill("galv", 1.5), only=FLAT)
    lace = lattice("galv", 1.5, 18, 1.5)
    for k in (38, 57):
        b.box((40, 49, k), (56, 123, k + 1), lace, only=("north", "south"), solid=False)
        b.box((k, 49, 40), (k + 1, 123, 56), lace, only=("east", "west"), solid=False)
    b.box((35, 49, 35), (61, 51, 61), gr, up=gr)
    b.box((35, 83, 35), (61, 86, 61), fill("galv", .8) + bolts(y=0, pitch=5), up=grate(), down=fill("char", -.5))
    b.box((45, 49, 45), (51, 123, 51), None, side=Paint(lambda f: [f.set(i, j, T("rubber", (1.8, .2)[i % 2] + 1.2 * (j % 16 == 0))) for j in range(f.h) for i in range(f.w)] and None), only=FLAT)
    for s in SIDES:
        for y, r, n, d in ((66, 15, 16, 16), (103, 11, 15, 12)):
            lo, hi = turned(s, (45, y - 3, 52), (51, y + 3, EYE + n))
            b.box(lo, hi, gr, only=("up", "down", *FLAT))
            antenna(b, s, y, r, n, d)
    # head plate, spike and obstruction lamp
    b.box((35, 123, 35), (61, 127, 61), fill("radome", .8), side=fill("radome", .8) + light(3, 2, 20, 1, "cold", 6), up=grate() + frame("radome", 1, 3) + box(8, 8, 10, 10, "radome", .8), down=gr)
    b.box((44, 127, 44), (52, 130, 52), brushed(-.2, "h"), up=gr)
    b.box((47, 130, 47), (49, 137, 49), fill("galv", .4), only=FLAT)
    lamp(b, (46, 137, 46), (50, 140, 50), "red", 0)
    return m


def models():
    return [beacon()]
