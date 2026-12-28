"""Biology: damson enamel, white plant, and something alive."""
import math
from kit import anim, Model
from kit.paint import at, emit, Face, Paint, solid
from painters import (
    add, arrow, bolts, box, brushed, castings, chequer, door, fan, fill, frame, grate, h01, hazard, hseam, lattice, light, louvre, noise, pane,
    pocket, readout, recess, shade, slots, smudge, T, text, vseam)
from shapes import annulus, bar, boom, cone, handrail, hcyl, ladder_at, lamp, lug, pipe, ring_, round_cap, sheet, skid, vcyl


# ==== biochamber ==== from fp-biochamber/biochamber.py
# Biochamber: a stirred-tank bioreactor with a round glass vessel.
#
# A steel bowl and a glass dome are clamped between a ring and a crown, and held
# at the waist by four enamelled columns. The columns are the four pipe
# connections: the two at the north take feed and send it over in goosenecks to
# the crown; the two at the south draw the harvest from the foot of the bowl.
# Inside, a bracket fungus has grown round the stirrer and turns with it.

C = (48, 48)                    # the vessel's axis
LEVEL = 74                      # top of the culture broth
w = lambda d=.3: fill("white", d + .5)                     # noqa: E731
dm = lambda d=.3: fill("damson", d)                        # noqa: E731


def raw(q):
    q.raw = True
    return q


# ---- the vessel ----------------------------------------------------------------------
def glaze(rib, wet=False, seed=0):
    """One gore of the glass: broth below row `wet`, clear above, a glint; every
    fourth gore carries a clamp rod down its middle."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                glint = seed % 16 in (1, 2, 14) and 7 <= (x + y * .55 + seed * 5) % 26 < 9
                f.set(x, y, ("broth", 6 if glint else 3) if wet and y >= wet else ("pane", 1 if glint or (wet and y == wet - 1) else 0))
        if rib:
            m = f.w // 2
            for y in range(f.h):
                for x, d in ((m - 2, 5), (m - 1, 4), (m, 3), (m + 1, 1)):
                    f.set(x, y, ("damson", d))
    return Paint(fn)


def murk(i):
    """The far side of the broth, lit by amber tubes on the baffles."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                near = 1 - min(1, abs(x + .5 - f.w / 2) / (f.w * .5))
                k = .7 + 2.4 * near * near + 1.5 * (noise(x + i * 24, y * 1.4, 7, 3) - .5) - 1.1 * y / f.h
                f.set(x, y, ("murk", max(0, min(5, round(k))), 1))
        for y in range(2, f.h - 3):
            m = f.w // 2
            f.rect(m - 1, y, 2, 1, ("sodium", 1, 1) if y % 8 else ("murk", 3, 1))
    return Paint(fn)


def corbel(b, c0, r0, y0, c1, r1, y1, paint, only):
    """Gores between two eight-sided rings that need not share an axis: the
    underside of a bracket, running back into the trunk."""
    tn = math.tan(math.pi / 8)
    for k in only:
        a = math.tau * k / 8
        e, t = (math.sin(a), 0, math.cos(a)), (math.cos(a), 0, -math.sin(a))
        lo = [c0[0] + e[0] * r0, y0, c0[1] + e[2] * r0]
        hi = [c1[0] + e[0] * r1, y1, c1[1] + e[2] * r1]
        v = [q - p for p, q in zip(lo, hi)]
        sh = v[0] * t[0] + v[2] * t[2]                      # how far the gore leans sideways
        v = [v[i] - sh * t[i] for i in range(3)]
        L = math.sqrt(sum(i * i for i in v))
        u = tuple(i / L for i in v)
        W, H = math.ceil(max(2 * r1 * tn, 2 * r0 * tn, abs(sh) + (r0 + r1) * tn) + .8), max(1, round(L + .4))

        def cut(f):
            paint(f)
            for y in range(f.h):
                q = (f.h - y - .5) / f.h
                mid, half = (q - .5) * sh, (r0 + (r1 - r0) * q) * tn + .55
                for x in range(f.w):
                    if abs(x + .5 - f.w / 2 - mid) > half:
                        f.set(x, y, None)
        sheet(b, [(p + q) / 2 for p, q in zip(lo, hi)], t, u, W, H, Paint(cut), raw=True)


def culture(m):
    """Bracket fungus on the stirrer shaft. It turns with the shaft; its crown breathes."""
    p = m.part("culture", anim=anim("spin", (C[0], 0, C[1]), (0, 1, 0), "work", scale=22))

    def bark(f):                                            # folds running up the trunk
        for y in range(f.h):
            for x in range(f.w):
                r = noise(x * 2.4 + 2 * noise(x, y, 5, 2), y * .45, 4, f.h)
                f.set(x, y, ("gill", 1 + 4 * r) if r < .45 else ("flesh", .6 + 4 * r))
    cone(p, C, 15, 8, 46, 56, Paint(bark), n=8, raw=True)
    cone(p, C, 8, 6, 56, 80, Paint(bark), n=8, raw=True)
    raw(p.box((46, 78, 46), (50, 100, 50), None, side=fill("stainless", .6)))

    def top(cx, cz, R, seed):                               # growth bands about the trunk, a pale growing edge
        def fn(f):
            for y in range(f.h):
                for x in range(f.w):
                    px, pz = cx - R + x + .5 - C[0], cz - R + y + .5 - C[1]
                    rr = math.hypot(px, pz) + 1.5 * math.sin(math.atan2(px, pz) * 7 + seed) + 2 * noise(x, y, 4, seed)
                    e = math.hypot(x + .5 - R, y + .5 - R)
                    k = 2.7 + 1.0 * math.sin(rr * .95) + .9 * (h01(x, y, seed) - .5)
                    f.set(x, y, ("flesh", 6) if e > R - 1.4 else ("flesh", 4.6) if e > R - 3 else ("gill" if k < 2.2 else "flesh", max(1, k)))
        return round_cap(Paint(fn), R, 8)

    def lip(f):
        for x in range(f.w):                                # a thick pale edge, hanging unevenly, and threads below it
            n = 5 - round(2.2 * noise(x + f.w, 1, 3, f.w))
            t = n + 3 + round(6 * h01(x, f.w, 6)) if h01(x, round(f.h + f.w * 3), 5) > .82 else n
            for y in range(f.h):
                f.set(x, y, ("flesh", 6 if y == 0 else 5 if y < n - 1 else 3) if y < n else ("flesh", max(1, 4 - (y - n) // 2)) if y < t else None)

    def pores(f):                                           # the underside: pale at the lip, dark and pitted by the trunk
        for y in range(f.h):
            for x in range(f.w):
                k = 4 - 3.6 * y / f.h + .8 * (noise(x * 2, y * .4, 3, f.w) - .5) - (.8 if h01(x, y, f.w) > .86 else 0)
                f.set(x, y, ("flesh", max(1, k)) if k > 1.6 else ("gill", max(1, k + 1)))
    #      eighth of a turn, height, reach, radius, depth
    for i, (k, y, d, R, h) in enumerate(((0, 56, 13, 11, 8), (3, 59, 14, 10, 9), (6, 62, 12, 12, 9), (1, 66, 13, 10, 9), (4, 69, 11, 11, 9),
                                         (7, 73, 11, 9, 8), (2, 78, 9, 9, 8), (5, 83, 8, 8, 7), (5, 57, 13, 8, 7), (2, 56, 14, 8, 7))):
        a = math.tau * k / 8
        cx, cz = round(C[0] + d * math.sin(a)), round(C[1] + d * math.cos(a))
        out = [(k + q) % 8 for q in (-2, -1, 0, 1, 2)]
        cone(p, (cx, cz), R, R, y - 13, y, Paint(lip), n=8, only=out, raw=True)
        corbel(p, (C[0] + 4 * math.sin(a), C[1] + 4 * math.cos(a)), 4, y - 4 - h, (cx, cz), R - .6, y - 2, Paint(pores), out)
        raw(p.box((cx - R, y - 1, cz - R), (cx + R, y, cz + R), None, up=top(cx, cz, R, i), solid=False))
    q = m.part("crown", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=3, rate=.25, wave="tri"), parent="culture")

    def antler(s):                                          # upright fruiting horns, cut from crossed sheets
        def fn(f):
            c = f.w / 2
            for x0, lean, tip, wide in ((c, .10 * s, 0, 3), (c - 3, -.38, 5, 2), (c + 3, .34, 3, 3), (c + 1, -.12, 8, 2)):
                for y in range(tip, f.h):
                    x = x0 + lean * (f.h - y) + 1.2 * math.sin(y * .6 + s)
                    for i in range(wide):
                        f.set(int(x) + i - 1, y, ("flesh", 6 if y < tip + 3 else 4 if i == 0 else 3) if i < 2 or y > f.h // 2 else ("gill", 3))
        return Paint(fn)
    for k, a in enumerate((35, 125)):
        raw(q.box((37, 78, 47), (59, 95, 48), antler(k), only=("north", "south"), solid=False, rot=("y", a, (48, 77, 48))))


def vessel(m, b):
    # bowl, foot
    vcyl(b, C, 7, 8, 24, brushed(.1) + hseam(6), n=8)
    cone(b, C, 14, 33, 22, 45, brushed(.5) + Paint(lambda f: [add(f, x, y, -1.3) for x in range(f.w) for y in (4, f.h - 7)] and None) + bolts(y=2, pitch=3, d=.8))
    vcyl(b, C, 34, 44, 50, dm(.4) + bolts(y=2, pitch=5, start=2, d=2.2), n=16, down=("damson", -1.4))
    q = b.box((13, 50, 13), (83, 51, 83), None, solid=False, up=ring_(round_cap(dm(.3) + ring_marks(35, 34), 34.4, 16), 32))
    q.facet = "lrtb"

    def bed(f):                                             # what grows on the floor of the bowl
        for y in range(f.h):
            for x in range(f.w):
                r, a = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2), math.atan2(y - f.h / 2, x - f.w / 2)
                v = noise(r * .8, a * 9, 3, 4) - r / 60
                f.set(x, y, ("flesh", round(2.5 + 3 * v)) if v > .28 else ("murk", 2 if noise(x, y, 6, 9) > .5 else 1, 1))
    raw(b.box((17, 46, 17), (79, 47, 79), None, up=round_cap(Paint(bed), 31, 16), solid=False))
    cone(b, C, 29.5, 29.5, 47, LEVEL, None, n=8, inside=murk, raw=True)
    rib = lambda i: i % 4 == 1                              # noqa: E731
    cone(b, C, 32, 32, 49, 76, lambda i: glaze(rib(i), 2, i), raw=True)
    cone(b, C, 32, 28, 76, 88, lambda i: glaze(rib(i), False, i + 1), raw=True)
    cone(b, C, 28, 16.5, 88, 98, lambda i: glaze(rib(i), False, i + 2), raw=True)

    def top(f):                                             # the broth's own surface: a skin, foam at the wall
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2)
                foam = .8 * noise(x, y, 4, 8) + (r - 24) * .07
                f.set(x, y, ("flesh", 5 if foam > 1 else 4) if foam > .86 else ("broth", 4 if noise(x, y, 7, 2) > .5 else 3))

    def under(f):                                           # from below, the surface throws the vessel's own light back
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2)
                f.set(x, y, ("murk", max(1, min(4, round(1 + r / 14 + 1.6 * (noise(x, y, 8, 5) - .5)))), 1))
    raw(b.box((17, LEVEL - 1, 17), (79, LEVEL, 79), None, up=round_cap(Paint(top), 31, 16), down=round_cap(Paint(under), 31, 16), solid=False))


def ring_marks(c, r, n=24):
    """Bolt heads round a flange, seen from above."""
    return Paint(lambda f: [f.set(int(c + (r - 1) * math.sin(math.tau * k / n)), int(c + (r - 1) * math.cos(math.tau * k / n)), T("steel", 1.6)) for k in range(n)] and None)


def crown(m, b):
    cone(b, C, 18, 18, 97, 102, dm(.4) + bolts(y=2, pitch=4, start=1, d=2.2))
    q = b.box((30, 101, 30), (66, 102, 66), None, solid=False, up=round_cap(dm(.3) + ring_marks(18, 17, 20), 17.8, 16), down=round_cap(dm(-1), 17.8, 16))
    q.facet = "lrtb"
    cone(b, C, 15, 10, 102, 107, brushed(.6), n=8)
    b.box((40, 106, 40), (56, 120, 56), w(.2) + hseam(3) + bolts(y=1, pitch=4), up=w(.4) + frame("white", -.4, 1) + box(5, 5, 6, 6, "steel", .4))
    hcyl(b, "x", (114, 48), 7, 56, 75, lambda a: ("graphite", 1.6 if a % 2 else .2) if 3 < a < 14 else ("damson", .3), n=8)
    q = b.box((74, 107, 41), (75, 121, 55), None, solid=False, east=round_cap(dm(-.6) + box(3, 3, 8, 8, "ink"), 7, 8))
    q.facet = "lrtb"
    r = m.part("fan", anim=anim("spin", (75, 114, 48), (1, 0, 0), "work", scale=420))
    r.box((75, 108, 42), (76, 120, 54), fan("stainless", -.6), only=("east",), solid=False)
    cone(b, (38, 59), 5, 5, 101, 124, w(.3) + hseam(4, 16) + shade(0, 5, 60, 1, -.6), n=8)       # exhaust filter
    b.box((33, 123, 54), (43, 124, 64), None, up=round_cap(dm(.2) + box(3, 3, 4, 4, "steel", .8), 5, 8), solid=False).facet = "lrtb"
    for z in (34, 60):
        lug(b, 50 if z < 48 else 54, 102, z, "x", "stainless", .3)
    lamp(b, (47, 120, 47), (49, 123, 49), "amber", 0)


# ---- the four columns ------------------------------------------------------------------
def port(b, x, z0, north):
    """A flange for the round pipe, 24 across, bore 20, centred 12 px up."""
    a, c = (1, 4) if north else (92, 95)
    hcyl(b, "z", (12, x), 12, a, c, lambda k: ("stainless", .4), n=8, under=False)
    s0, s1 = (4, 11) if north else (85, 92)
    hcyl(b, "z", (12, x), 9, s0, s1, lambda k: ("stainless", -.5), n=8, under=False)

    def face(f):
        fill("stainless", .2)(f)
        for y in range(f.h):
            for i in range(f.w):
                r = math.hypot(i + .5 - 12, y + .5 - 12)
                if r < 10:                                  # a butterfly valve, shut until a pipe is there
                    f.set(i, y, T("rubber", .4) if r > 8.4 else T("stainless", .9) if abs(i + .5 - 12) < 1.5 else T("char", .9 if i < 12 else .2))
        for k in range(8):
            a = math.tau * (k + .5) / 8
            f.set(int(12 + 11 * math.sin(a)), int(12 + 11 * math.cos(a)), T("steel", 2))
    z = 0 if north else 95
    q = b.box((x - 12, 0, z), (x + 12, 24, z + 1), None, solid=False, **{"north" if north else "south": round_cap(Paint(face), 12, 8)})
    q.facet = "lrtb"
    q = b.box((x - 12, 0, c - 1 if north else a), (x + 12, 24, c if north else a + 1), None, solid=False, **{"south" if north else "north": round_cap(fill("stainless", -.4), 12, 8)})
    q.facet = "lrtb"


def gauge(x, lvl, h=20):
    """A sight glass with the feed standing in it."""
    return box(x, 12, 4, h + 2, "stainless", -1.2) + box(x + 1, 13, 2, h, "glass", 0) + light(x + 1, 13 + h - lvl, 2, lvl, "sodium", 0)


def column(m, b, x, z, name, feed):
    sx, sz = (1 if x < 48 else -1), (1 if z < 48 else -1)
    side = w(.3) + hseam(9) + at(0, 0, 64, 7, dm(.4) + bolts(y=3, pitch=4, d=2)) + at(0, 38, 64, 4, dm(.2))
    side = side + text(name, 0 if feed else 32, 15, "ink") + text(name, 16 if x < 48 else 48, 15, "ink") + gauge((10 if x < 48 else 58) if feed else (26 if x < 48 else 42), 13 if feed else 7)
    top = 52 if feed else 48
    vcyl(b, (x, z), 9, 7, top, side, dm(.1) + ring_marks(9, 8, 8) + box(6, 6, 6, 6, "stainless", .5), n=8, rim=False)
    # the shoe that carries the ring
    d = math.sqrt(.5)
    boom(b, (x + sx * 5, 45, z + sz * 5), (x + sx * 12, 45, z + sz * 12), 10, 7, dm(.6), dm(-.2))
    if feed:
        e = (sx * d, 0, sz * d)
        nrm = (-sz * d, 0, sx * d)
        path = [(0, 50), (0, 86), (3, 97), (10, 105), (20, 107), (29, 102)]
        pts = [(x + e[0] * s, y, z + e[2] * s) for s, y in path]

        def tube_(cl):
            def fn(f):
                for y in range(f.h):
                    for i in range(f.w):
                        f.set(i, y, T("damson", (-.5, .5, 1.2, .8, .1, -.8)[min(5, i * 6 // f.w)]))
                if cl:
                    for y in (0, 1, f.h - 2, f.h - 1):
                        for i in range(f.w):
                            f.set(i, y, T("stainless", 1 - .4 * abs(i - 2)))
            return Paint(fn)
        for i, (p, q) in enumerate(zip(pts, pts[1:])):
            v = [k - j for j, k in zip(p, q)]
            L = math.sqrt(sum(k * k for k in v))
            g = [k / L * (1.6 if i else 0) for k in v]
            boom(b, [p[k] - g[k] for k in range(3)], [q[k] + v[k] / L * (1.6 if i < 4 else 0) for k in range(3)], 6, 6, tube_(i == 0), tube_(i == 0), up=nrm)
    else:
        pipe(b, [(48, 13, 52), (48, 13, z), (x + sx * 8, 13, z)], 5, "stainless", -.4)


# ---- round about -------------------------------------------------------------------------
def lock(b, z0, z1, d):
    """The transfer lock: where solid feed goes in and the crop comes out."""
    f = w(.2) + hseam(3) + at(0, 24, 26, 4, hazard(0, 0, 26, 4)) + light(20, 6, 3, 1, "go", 0) + light(20, 9, 3, 1, "amber", 0) + box(20, 13, 4, 8, "stainless", -.6)
    b.box((35, 8, z0), (61, 36, z1), w(.1) + hseam(3), **{d: f}, up=w(.3) + frame("damson", .4, 2) + bolts(y=3, pitch=5))

    def disc(g):                                            # a round pressure door: dogs at the rim, a handwheel
        for y in range(g.h):
            for x in range(g.w):
                px, py = x + .5 - 9, y + .5 - 9
                r = math.hypot(px, py)
                if 4.6 <= r < 6 or r < 1.5 or (r < 5 and (abs(px) < .6 or abs(py) < .6)):
                    g.set(x, y, T("stainless", 1.6 if py < 0 else .8))
                else:
                    g.set(x, y, T("damson", 1.2 if r > 7.6 else -.4 if r > 6 else -1.4))
        for k in range(8):
            a = math.tau * (k + .5) / 8
            g.set(int(9 + 7.6 * math.sin(a)), int(9 + 7.6 * math.cos(a)), T("steel", 2.4))
    z = z1 if d == "south" else z0 - 2
    hcyl(b, "z", (22, 44), 9, z, z + 2, lambda k: ("damson", -.4), n=8, under=False)
    y = z + 1 if d == "south" else z
    q = b.box((35, 13, y), (53, 31, y + 1), None, solid=False, **{d: round_cap(Paint(disc), 9, 8)})
    q.facet = "lrtb"


def chamber():
    m = Model("biochamber", (3, 3), "none", res=32, contact=0, pose={"work": 1.2})
    b = m.part("body")
    deck = fill("graphite", 1.2) + frame("damson", .3, 4) + vseam(30, 62) + at(20, 20, 52, 52, round_cap(grate() + ring_(fill("graphite", 0), 24), 26, 16))
    skid(b, (2, 2), (94, 94), 0, 8, "graphite", up=deck, ns=pocket(34, -45, y=2, h=4, c="damson"), ew=pocket(16, -27, y=2, h=4, c="damson") + text("9.4 T", 36, 2), d=1)
    vessel(m, b)
    crown(m, b)
    for x in (16, 80):
        column(m, b, x, 18, "F%d" % (1 + (x > 48)), True), port(b, x, 0, True)
        column(m, b, x, 78, "H%d" % (1 + (x > 48)), False), port(b, x, 0, False)
    lock(b, 76, 92, "south"), lock(b, 4, 20, "north")
    # control cabinet, east
    cab = w(.2)
    b.box((80, 8, 36), (94, 40, 60), cab, up=w(.4), south=cab + louvre(3, 6, 8, 12),
          east=cab + at(3, 4, 12, 8, readout(2)) + light(18, 5, 3, 1, "go", 0) + light(18, 8, 3, 1, "amber", 0) + door(2, 14, 20, 17, handle=True) + box(7, 18, 8, 4, "safety", .6) + box(8, 19, 6, 1, "ink") + text("C1", 7, 24, "ink") + at(0, 0, 24, 2, dm(.4)))
    # ladder and landing, west
    ladder_at(b, (5, 8, 43), (9, 96, 53), "stainless", 0)
    b.box((3, 96, 38), (30, 98, 58), fill("graphite", 1), up=fill("graphite", 1.2) + grate() + frame("damson", .2, 1))
    handrail(b, (3, 98, 38), (28, 115, 39), "stainless", 0), handrail(b, (3, 98, 57), (28, 115, 58), "stainless", 0)
    culture(m)
    return m


# ==== agricultural-tower ==== from fp-agricultural-tower/tower.py
# Agricultural tower: a flat-top tower crane with a telescopic jib, carrying a
# timber harvester's head on a rigid drop mast. It stands on a steel cross round
# four glazed seedling frames, one to a side, so it is the same all round; the
# crop is let go into the ring hopper at the mast's foot.
#
# Everything above the slew ring is authored pointing north and turns as `arm`.

C_TOWER = (48, 48)
SIDE = ("south", "east", "north", "west")
w_tower = lambda d=.2: fill("white", d + .3)                           # noqa: E731
dm_tower = lambda d=.2: fill("damson", d)                              # noqa: E731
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
    wall = w_tower(-.1) + hseam(16)
    b.box((26, 20, 26), (70, 54, 70), wall, up=w_tower(.3) + frame("white", .5, 1) + bolts(y=2, pitch=6) + bolts(y=-4, pitch=6))
    b.box((26, 4, 26), (70, 20, 70), wall, only=SIDE)
    for k in range(4):
        frame_unit(Quarter(b, k), k)
    # ring hopper: whatever the head lets go of over the mast's foot falls in here
    cone(b, C_TOWER, 18, 29, 54, 66, lambda i: brushed(-.3) + vseam(0) + shade(0, 0, 40, 2, 1), n=8, inside=lambda i: fill("steel", -1.2) + shade(0, 0, 40, 3, 1.2))
    annulus(b, C_TOWER, 30, 27, 66, dm_tower(.5) + bolts(y=1, pitch=5), dm_tower(-.8), n=8)
    b.box((30, 54, 30), (66, 55, 66), None, up=fill("oil", -.6))


def frame_unit(q, k):
    """One seedling frame. Below the sill, the hatches an inserter works: seed in, crop out."""
    sill = w_tower(.2) + hseam(3) + recess(4, 5, 15, 10, "ink", 0) + recess(23, 5, 15, 10, "ink", 0)
    flaps = Paint(lambda f: [f.set(x, y, T("rubber", 1.2 - .8 * (x % 3 == 0))) for x0 in (5, 24) for x in range(x0, x0 + 13) for y in range(6, 11 if x0 == 5 else 8)] and None)
    crop = Paint(lambda f: [f.set(x, y, T("timber", 2.2 - 1.6 * (y == 12))) for x in range(25, 36) for y in range(11, 14) if h01(x // 3, y, 3) > .3] and None)
    q.box((-21, 4, 22), (21, 22, 45), w_tower(.1) + hseam(3), south=sill + flaps + crop + hazard(4, 15, 15, 2, 3) + hazard(23, 15, 15, 2, 3),
          east=w_tower(.1) + hseam(3) + text("AT-1", 4, 4, "ink", 0), west=w_tower(.1) + hseam(3) + text("18 T", 5, 4, "ink", 0))
    q.box((-22, 20, 22), (22, 23, 46), dm_tower(.1) + bolts(y=1, pitch=6), up=fill("stainless", -.2) + Paint(lambda f: at(2, 2, f.w - 4, f.h - 4, tray(3 + k))(f)), only=SIDE + ("up",))
    back = gr(1.2) + light(None, 1, 38, 1, "sodium", 1)
    q.box((-20, 22, 22), (20, 32, 33), back, up=tray(11 + k), only=("south", "up"))
    for r, y, h, s in ((41, 22, 11, 1), (37, 22, 13, 2), (28, 32, 15, 3)):
        q.box((-20, y, r), (20, y + h, r + 1), sprouts(s + 4 * k, h - 1), only=("south",), solid=False).raw = True
    # lit header on the core behind them
    q.box((-20, 48, 22), (20, 50, 24), w_tower(-.4), south=w_tower(-.4) + light(None, 0, 36, 1, "sodium", 1), down=emit(solid("sodium", 1)))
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
    leg = w_tower(.2) + bolts(x=1, pitch=8, start=5)
    for x in (36, 56):
        for z in (36, 56):
            p.box((x, y0, z), (x + 4, y1, z + 4), leg)
    for x in (37, 58):
        p.box((x, y0, 40), (x + 1, y1, 56), lattice("white", -.3, 21, 1.4), only=("east", "west"), solid=False)
    for z in (37, 58):
        p.box((40, y0, z), (56, y1, z + 1), lattice("white", -.3, 21, 1.4), only=("north", "south"), solid=False)
    joint = dm_tower(.2) + bolts(y=2, pitch=4) + bolts(y=6, pitch=4) + hseam(4)
    p.box((34, 94, 34), (62, 103, 62), joint, up=dm_tower(.2) + bolts(y=1, pitch=4), down=dm_tower(-.8))
    ladder_at(p, (44, y0, 48), (52, y1, 49), "steel", -.4)
    p.box((53, y0, 51), (56, y1, 54), fill("rubber", .8), only=SIDE)                       # the power and hydraulic riser
    p.box((33, 134, 33), (63, 139, 63), dm_tower(.1) + bolts(y=2, pitch=5), up=ch(.3), down=dm_tower(-1))
    vcyl(p, C_TOWER, 14, 139, 145, fill("steel", -.5) + slots((.7, -1.3), "v"), ch(.2), n=8, rim=False)


# ---- arm ----------------------------------------------------------------------------------
Y0, Y1 = 150, 170                                                # the jib, underside and top
TX = 71                                                          # the drop mast runs down the jib's east flank


def arm(m):
    a = m.part("arm", anim=anim("swing", (48, 0, 48), (0, -1, 0), "arm_rot", scale=360))
    a.box((34, 145, 32), (62, 150, 64), ch(.3) + bolts(y=2, pitch=5), up=ch(.4) + chequer(), down=ch(-.8))
    # jib: an open laced box, so the sections that slide inside it can be seen
    chord = w_tower(.3) + shade(0, 0, 120, 1, .4)
    for x in (37, 56):
        for y in (Y0, Y1 - 3):
            a.box((x, y, -44), (x + 3, y + 3, 56), chord)
    for x in (38, 57):
        a.box((x, Y0 + 3, -44), (x + 1, Y1 - 3, 56), truss("white", -.1, 20), only=("east", "west"), solid=False)
    a.box((40, Y1 - 2, -44), (56, Y1 - 1, 56), lattice("white", 0, 20, 1.4), only=("up", "down"), solid=False)
    end = dm_tower(.3) + bolts(y=1, pitch=4)                           # end portal, flush, so the carriage runs over it
    for lo, hi in (((37, Y0, -48), (59, Y0 + 3, -44)), ((37, Y1 - 3, -48), (59, Y1, -44)), ((37, Y0 + 3, -48), (40, Y1 - 3, -44)), ((56, Y0 + 3, -48), (59, Y1 - 3, -44))):
        a.box(lo, hi, end)
    # machinery house, and the weights behind it
    h = dm_tower(.1) + hseam(3) + bolts(y=1, pitch=5)
    a.box((35, 148, 56), (61, 174, 78), h, east=h + door(3, 6, 14, 18, vent=6) + light(18, 6, 2, 2, "go", 0), west=h + louvre(4, 6, 14, 12) + text("AT-1", 3, 20),
          up=dm_tower(.1) + frame("damson", .3, 1) + box(4, 3, 18, 16, "ink", 0))
    lug(a, 38, 174, 66, "z", "char", 1.4), lug(a, 57, 174, 66, "z", "char", 1.4)
    f = m.part("fan", parent="arm", anim=anim("spin", (48, 0, 67), (0, 1, 0), "work", scale=700))
    f.box((40, 175, 59), (56, 176, 75), None, up=fan("steel", -.2), solid=False)
    for i, z in enumerate((79, 84, 89)):
        s = gr(1.2 - .3 * (i % 2)) + bolts(x=2, pitch=9)
        a.box((33, 142, z), (63, 172 - 2 * i, z + 4), s, south=s + hazard(0, -1, 30, 5) + (text("3X1.6T", 4, 10) if i == 2 else shade(0, 0, 1, 1, 0)), up=gr(1.6) + hazard(0, 0, 5, 4, 2) + hazard(-1, 0, 5, 4, 2))
    a.box((44, 158, 77), (52, 162, 94), ch(.5))
    # driver's cab: it looks down the jib at the head
    cab = w_tower(.3) + hseam(-4)
    glass = lambda x, y, ww, hh: box(x - 1, y - 1, ww + 2, hh + 2, "graphite", .4) + Paint(lambda f: [f.set(x + i, y + j, ("glass", 2 + (j < 5) + ((i + j) % 13 < 3))) for i in range(ww) for j in range(hh)] and None)     # noqa: E731
    a.box((62, 142, 34), (76, 170, 54), cab, north=cab + glass(2, 3, 10, 19), east=cab + glass(9, 3, 9, 19) + door(1, 3, 7, 23, handle=False) + glass(2, 5, 5, 9), west=cab,
          south=cab + glass(3, 4, 8, 8), up=dm_tower(.2) + frame("damson", .8, 1), down=ch(0))
    a.box((62, 170, 32), (77, 172, 55), dm_tower(.3), up=dm_tower(.2) + bolts(y=2, pitch=5))
    a.box((60, 139, 34), (76, 142, 54), ch(.2))
    # sections that run out
    n = ("east", "west", "up", "down", "north")
    one = m.part("jib1", parent="arm", anim=anim("slide", (0, 0, 0), (0, 0, -1), "arm_ext", scale=86))
    one.box((41, Y0 + 4, -48), (55, Y1 - 4, 48), holes("damson", .3), up=dm_tower(.2) + bolts(x=1, pitch=8) + bolts(x=-2, pitch=8), down=dm_tower(-.6), only=n)
    one.box((37, Y0, -51), (59, Y1, -48), dm_tower(.1) + bolts(y=1, pitch=4), north=dm_tower(-.1) + frame("damson", .3, 2) + bolts(y=2, pitch=5))
    two = m.part("jib2", parent="jib1", anim=anim("slide", (0, 0, 0), (0, 0, -1), "arm_ext", scale=86))
    two.box((43, Y0 + 6, -52), (53, Y1 - 6, 44), fill("stainless", .2) + slots((.8, 0, 0, 0, 0, 0, 0, -1)), up=fill("stainless", .5) + shade(4, 0, 2, 200, -1.4), down=fill("stainless", -1), only=n)
    two.box((37, Y0, -55), (59, Y1, -52), dm_tower(.1) + bolts(y=1, pitch=4), north=dm_tower(-.1) + frame("damson", .3, 2) + bolts(y=2, pitch=5) + hazard(5, 7, 12, 6, 3))
    m.part("lamp", parent="jib2").box((47, Y1, -54), (49, Y1 + 3, -52), solid("red", 0), glow=True)
    # carriage: a frame round the jib, the drop mast on its flank; `travel` brings it home to the hopper
    zc = -43
    t = m.part("carriage", parent="jib2", anim=anim("slide", (0, 0, 0), (0, 0, 1), "travel", scale=70))
    p = ch(.5) + bolts(y=1, pitch=5)
    t.box((33, Y1 + 1, zc - 7), (66, Y1 + 4, zc + 7), p, up=ch(.7) + bolts(y=2, pitch=5) + bolts(y=-4, pitch=5))
    t.box((33, Y0 - 4, zc - 7), (66, Y0 - 1, zc + 7), p, down=ch(-.4))
    t.box((33, Y0 - 1, zc - 7), (36, Y1 + 1, zc + 7), p + bolts(y=-3, pitch=5) + hazard(4, 6, 6, 10, 3))
    t.box((60, Y0 - 1, zc - 7), (66, Y1 + 1, zc + 7), p)
    t.box((65, Y0 - 2, zc - 8), (78, Y0 + 5, zc + 8), dm_tower(.2) + bolts(y=2, pitch=4), up=dm_tower(.2), down=dm_tower(-.6))
    t.box((65, Y1 - 5, zc - 8), (78, Y1 + 2, zc + 8), dm_tower(.2) + bolts(y=2, pitch=4), up=dm_tower(.2), down=dm_tower(-.6))
    t.box((66, Y0 + 6, zc - 13), (76, Y0 + 13, zc - 5), ch(.6) + louvre(1, 1, 8, 5))                                     # the rack motor
    t.box((38, Y0 - 8, zc - 4), (46, Y0 - 4, zc + 4), ch(.3), down=emit(solid("sodium", 1)))                               # floodlight
    return zc


# ---- drop mast and head --------------------------------------------------------------------
def head(m, zc):
    X, top = TX, 134                                             # the head's yoke when fully raised
    z = m.part("drop", parent="carriage", anim=anim("slide", (0, 0, 0), (0, -1, 0), "progress", scale=42))
    teeth = Paint(lambda f: [f.set(x, y, T("steel", .8 if y % 3 else -1.6)) for y in range(f.h) for x in range(4, 7)] and None)
    z.box((X - 5, 140, zc - 5), (X + 5, 204, zc + 5), w_tower(.3) + teeth + bolts(x=1, pitch=8) + bolts(x=-2, pitch=8), west=w_tower(.3), up=dm_tower(.2) + frame("damson", .8, 2), down=ch(-1))
    z.box((X - 6, 138, zc - 6), (X + 6, 143, zc + 6), dm_tower(.3) + bolts(y=2, pitch=4), down=ch(-1))
    r = m.part("rod", parent="drop", anim=anim("slide", (0, 0, 0), (0, -1, 0), "progress", scale=38))
    r.box((X - 3, top, zc - 3), (X + 3, 192, zc + 3), fill("stainless", .8) + shade(1, 0, 1, 90, .9), only=SIDE)
    # rotator: it brings either face to the work, the claws or the planter
    r = m.part("head", parent="rod", anim=anim("spin", (X, 0, zc), (0, 1, 0), "aim", scale=360))
    vcyl(r, (X, zc), 6, top - 5, top, ch(.6) + slots((.5, -.9), "v"), ch(.5), n=8, rim=False)
    y = top - 5
    s = dm_tower(.1) + bolts(x=1, pitch=6) + bolts(x=-2, pitch=6)
    # spine: the frame a trunk is drawn against
    r.box((X - 8, y - 38, zc - 4), (X + 8, y, zc + 5), s, north=dm_tower(-.2) + box(6, 4, 4, 30, "steel", .6) + bolts(x=2, pitch=5), east=s + door(2, 7, 6, 12, handle=False), west=s + door(2, 7, 6, 12, handle=False),
          up=dm_tower(.2) + bolts(y=2, pitch=5), down=ch(-.6))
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
        q = (dm_tower(-.1) + bolts(y=1, pitch=4)) if i == 0 else fill("steel", -.7 + .2 * i)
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


# ==== captive-biter-spawner ==== from fp-captive-nest/nest.py
# Captive nest: a column-guided gasholder with something alive in place of the
# bell. Eight guide columns stand on a glazed tank; two rings of girders tie them;
# four beams cross the crown and hold it down. The nest swells between the
# columns, and through the grid, as the gas bell used to rise and sink.
#
# Everything is authored on the south side and turned about the middle, C.

NAME = "captive-biter-spawner"
C_NEST = (80, 80)
R = 61                                              # tank and rings, middle to flat
V = R / math.cos(math.pi / 8)                       # middle to corner, where the columns stand


# ---- turning -----------------------------------------------------------------------
NEXT = {"south": "east", "east": "north", "north": "west", "west": "south", "up": "up", "down": "down"}


def _turned(paint, k):
    """The same drawing on an up face, turned with the thing it is on."""
    if not k or paint is None:
        return paint

    def fn(f):
        g = paint(Face(f.w, f.h, pal=f.pal) if k == 2 else Face(f.h, f.w, pal=f.pal)).px
        for _ in range(k):
            g = [[g[j][i] for j in range(len(g))] for i in range(len(g[0]) - 1, -1, -1)]
        f.px = [list(r) for r in g]
    return Paint(fn)


def quarter(p, k, lo, hi, paint, **kw):
    """A box authored at the south side, turned k quarters toward the east."""
    x0, z0, x1, z1 = lo[0] - C_NEST[0], lo[2] - C_NEST[1], hi[0] - C_NEST[0], hi[2] - C_NEST[1]
    for _ in range(k):
        x0, z0, x1, z1 = z0, -x1, z1, -x0
    out = {}
    for d, v in kw.items():
        if d in NEXT:
            e = d
            for _ in range(k):
                e = NEXT[e]
            out[e] = _turned(v, k) if d in ("up", "down") else v
        elif d == "only":
            e = list(v)
            for _ in range(k):
                e = [NEXT[q] for q in e]
            out[d] = tuple(e)
        else:
            out[d] = v
    return p.box((x0 + C_NEST[0], lo[1], z0 + C_NEST[1]), (x1 + C_NEST[0], hi[1], z1 + C_NEST[1]), paint, **out)


def polar(p, deg, lo, hi, paint, **kw):
    """A box authored at the south side, turned any angle toward the east."""
    return p.box(lo, hi, paint, rot=("y", deg, (C_NEST[0], 0, C_NEST[1])), **kw)


def out(deg, r):
    a = math.radians(deg)
    return C_NEST[0] + r * math.sin(a), C_NEST[1] + r * math.cos(a)


# ---- the nest ----------------------------------------------------------------------
def cells(x, y, w, h, wrap, seed):
    """Distance to the nearest cell's middle and to its wall, and which cell."""
    u, v = x / w, y / h
    j = math.floor(v)
    best = []
    for b in range(j - 1, j + 2):
        s = .5 * (b % 2)
        i = math.floor(u - s)
        for a in range(i - 1, i + 2):
            q = a % wrap
            dx, dy = (a + s + .95 * h01(q, b, seed) - u) * w, (b + .95 * h01(q, b, seed + 9) - v) * h
            best.append((math.hypot(dx, dy * 1.1), dy, q, b))
    best.sort()
    return best[0], best[1][0] - best[0][0]


def comb(n=16, w=9, h=8, seed=1, lit=.16, d=0, top=0, foot=0):
    """Pitted flesh, like a morel: pale ribs round dark pits, a little amber deep
    in some of them. Painted round the whole body, gore by gore. `top` and `foot`
    darken so many texels at either end."""
    def gore(i):
        def fn(f):
            wrap = max(3, round(n * f.w / w))
            cw = n * f.w / wrap
            for y in range(f.h):
                for x in range(f.w):
                    u = i * f.w + x
                    (r, dy, a, b), wall = cells(u + .5 + 2.5 * (noise(u, y, 5, seed + 2) - .5), y + .5 + 2.5 * (noise(u, y, 5, seed + 3) - .5), cw, h * 1.4, wrap, seed)
                    fold = abs(noise(u, y * .35, 13, seed + 6) - .5) * 2       # long slack creases, top to bottom
                    k = d + 1.2 * (noise(u, y, 15, seed) - .5) - (1.5 * (1 - fold / .16) if fold < .16 else 0)
                    if top and y < top:
                        k -= 1.8 * (1 - y / top)
                    if foot and f.h - y <= foot:
                        k -= 1.8 * (1 - (f.h - y) / foot)
                    if wall < 1.5:                              # a rib, lit where it faces up
                        t = T("nestbone", k + (.2 if dy > 0 else -.9))
                    elif r < 1.8 and h01(a, b, seed + 3) < lit:
                        t = ("ichor", 4 if r < 1.1 else 2, 1)
                    else:                                       # the pit: black under its upper lip, wet at its lower
                        t = T("hide", k + max(-1.9, min(1.1, -.55 - .34 * dy)) + (.5 if wall < 2.6 and dy < 0 else 0))
                    f.set(x, y, t)
        return Paint(fn)
    return gore


def roots(n=16, seed=4, d=0, clutch=0):
    """The skirt behind the glass: strands running down, lit from between, and the
    eggs it sits on."""
    def gore(i):
        def fn(f):
            for y in range(f.h):
                for x in range(f.w):
                    u = i * f.w + x
                    q = u + 5 * (noise(u, y, 11, seed) - .5) + 2.5 * math.sin(y * .22 + h01(u // 7, 1, seed) * 6)
                    s = q % 7
                    if s < 3:
                        t = T("nestbone", d + (.4, -.1, -1)[int(s)] - .6 * y / f.h)
                    elif s < 5.2:
                        t = T("hide", d - 1)
                    else:
                        t = ("ichor", 2, 1) if y > f.h * .45 and h01(int(q // 7), y // 5, seed) > .45 else T("hide", d - 2.4)
                    f.set(x, y, t)
        return Paint(fn)
    return gore


def eggs(f):
    """A clutch behind the port: three dull amber eggs in murk."""
    f.rect(0, 0, f.w, f.h, T("hide", -2.6))
    for cx, cy, rx, ry, k in ((3.2, 4, 2.4, 3, 0), (8.6, 3.6, 2.2, 2.8, -1), (6, 8.4, 2.8, 3.2, 1)):
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot((x + .5 - cx) / rx, (y + .5 - cy) / ry)
                if q < 1:
                    f.set(x, y, ("ichor", 1 + k if q > .7 else 2 + k if q > .4 or x > cx else 3 + k, 1))


def lung(m, i, r, y, s, tall, swell):
    """A bulge pressed out between two columns: slack, widest below its middle.
    It fills and falls back; neighbours take turns."""
    a = math.tau * i / 8
    p = m.part("lung%d" % i, anim=anim("slide", (0, 0, 0), (round(math.sin(a), 4), 0, round(math.cos(a), 4)), "work", scale=swell, rate=.35, wave="tri"))
    c, seed, h = out(i * 45, r), 40 + 7 * i, s * tall
    near = [j for j in range(12) if math.cos(math.tau * j / 12 - a) > -.1]
    cone(p, c, s * .7, s, y - h, y - h * .5, comb(12, 10, 8, seed + 1, .1, -.9, foot=7), n=12, only=near)
    cone(p, c, s, s * .93, y - h * .5, y + h * .25, comb(12, 10, 8, seed, .16, 0), n=12, only=near)
    cone(p, c, s * .93, s * .55, y + h * .25, y + h, comb(12, 10, 8, seed + 2, .14, .5), n=12, only=near)


def vent(p, c, r, y0, y1, open_=False):
    """A chimney of flesh with a pale lip, amber far down its throat."""
    skin = Paint(lambda f: [f.set(x, y, T("nestbone", .8 - .6 * (x % 2)) if y < 2 else T("hide", .7 - 1.5 * y / f.h + (.8 if x % 3 == 0 else -.4))) for y in range(f.h) for x in range(f.w)] and None)
    inner = Paint(lambda f: [f.set(x, y, T("nestbone", -1) if y < 1 else T("hide", -1.8) if y < 3 else ("ichor", 0 if y < 5 else 1, 1)) for y in range(f.h) for x in range(f.w)] and None)
    mid = y0 + (y1 - y0) * .6
    cone(p, c, r * 1.4, r * .85, y0, mid, skin, n=8)
    cone(p, c, r * .85, r, mid, y1, skin, n=8, inside=inner if open_ else None)
    x, z = round(c[0]), round(c[1])
    k, y = (round(r * .9), round(mid)) if open_ else (round(r), y1 - 1)

    def throat(f):
        for v in range(f.h):
            for u in range(f.w):
                q = math.hypot(u + .5 - f.w / 2, v + .5 - f.h / 2) / k
                f.set(u, v, T("nestbone", .8) if q > .72 and not open_ else T("oil", -.5) if q > .4 or not open_ else ("ichor", 2, 1))
    p.box((x - k, y, z - k), (x + k, y + 1, z + k), None, up=round_cap(Paint(throat), k, 8), solid=False).raw = True


def creature(m):
    b = m.part("nest")
    # skirt pressed near the glass, trunk, shoulders: still, and pinned under the beams
    cone(b, C_NEST, 57, 51, 12, 34, roots(16, 4), n=16)
    cone(b, C_NEST, 51, 54, 34, 55, comb(16, 12, 10, 21, .3, -.3, top=9), n=16)
    cone(b, C_NEST, 46, 46, 62, 86, comb(16, 10, 9, 23, .1, -1.2), n=16)
    cone(b, C_NEST, 46, 25, 86, 108, comb(16, 10, 9, 25, .14, -.2), n=16)
    for r, y0, y1 in ((52, 13, 52), (44, 58, 86), (34, 86, 98), (26, 98, 104)):          # solid inside, so it shades the frame
        k = round(r * .7)
        b.box((C_NEST[0] - k, y0, C_NEST[1] - k), (C_NEST[0] + k, y1, C_NEST[1] + k), None)
    # eight lungs, no two alike, one to each gap between columns
    for i, (r, y, s, t) in enumerate(((38, 84, 26, .95), (42, 88, 20, 1.0), (36, 80, 27, .75), (40, 86, 23, 1.0), (37, 85, 26, .8), (41, 82, 22, .85), (39, 87, 24, .95), (41, 81, 22, .8))):
        lung(m, i, r, y, s, t, 3 if i % 2 else -3)
    # the crown, forced up through the middle of the grid and held by the neck
    c = m.part("crown", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=4, rate=.35, wave="tri"))
    cone(c, C_NEST, 21, 21, 100, 121, comb(12, 9, 8, 31, .1, -.9), n=12)
    cone(c, C_NEST, 21, 32, 121, 130, comb(12, 9, 8, 32, .1, -.7), n=12)
    cone(c, C_NEST, 32, 28, 130, 141, comb(12, 9, 8, 33, .24, .3), n=12)
    cone(c, C_NEST, 28, 9, 141, 151, comb(12, 9, 8, 35, .24, .7), n=12)
    vent(c, (77, 78), 8, 145, 170, True)
    vent(c, (97, 88), 5, 134, 153)
    vent(c, (66, 95), 5, 134, 149)
    vent(c, (89, 60), 5, 134, 157)


# ---- the frame ---------------------------------------------------------------------
def girder(d=0, label=False):
    """A box girder of the ring: damson, bolted at mid-span, with its flanges."""
    def fn(f):
        fill("damson", d + .3)(f)
        for x in range(f.w):
            add(f, x, 0, .9), add(f, x, 1, -.9), add(f, x, f.h - 1, .5), add(f, x, f.h - 2, -.9)
        c = f.w // 2
        if label:
            text("LIVE", c - 7, 3, "stencil", .6)(f)
            hazard(c - 19, 3, 9, 5, 3)(f), hazard(c + 11, 3, 9, 5, 3)(f)
            return
        f.rect(c - 5, 0, 10, f.h, T("damson", d + .7))
        f.rect(c, 0, 1, f.h, T("damson", d - 1.6))
        for y in range(2, f.h - 1, 3):
            for x in (c - 4, c - 2, c + 2, c + 4):
                f.set(x, y, T("stainless", .8))
    return Paint(fn)


def ring(b, y0, y1, r1, r0, label=False):
    cone(b, C_NEST, r1, r1, y0, y1, girder(0, label), n=8)
    cone(b, C_NEST, r0, r0, y0, y1, None, n=8, inside=fill("damson", -.9))
    top = fill("damson", .1) + slots((0,) * 15 + (-.8,)) + slots((0,) * 15 + (-.8,), "v")
    annulus(b, C_NEST, r1, r0, y1 - 1, up=top, down=None, n=8)
    b.boxes[-1].plain = True
    annulus(b, C_NEST, r1, r0, y0, down=fill("damson", -.6), n=8)


def machine(m):
    b = m.part("body")
    w = lambda d=.2: fill("white", d + .5)                       # noqa: E731
    # tank floor: an octagonal pan on its own feet, soil in it
    vcyl(b, C_NEST, R + 2, 2, 12, w(0) + hseam(3) + box(0, -3, 500, 3, "graphite", 1), n=8)
    def soil(f):
        for y in range(f.h):
            for x in range(f.w):
                u, v = abs(x + .5 - f.w / 2), abs(y + .5 - f.h / 2)
                q = max(u, v, (u + v) * .7071)
                f.set(x, y, T("stainless", .3) if q > 58 else T("dirt", -1.4 + 2 * (noise(x, y, 5, 3) - .5)) if noise(x * 1.5, y * 1.5, 6, 8) < .62 else T("nestbone", -.8))
    b.box((16, 11, 16), (144, 12, 144), None, up=round_cap(Paint(soil), 63.4, 8), solid=False).facet = "lrtb"
    # the glass, framed in stainless
    cone(b, C_NEST, R - 1, R - 1, 12, 54, pane(18, 14), n=8, raw=True)
    # one pane has been broken from inside, and plated over
    polar(b, 225, (81, 13, 140), (99, 50, 143), fill("steel", .1) + bolts(x=1, pitch=5) + bolts(x=-2, pitch=5) + hazard(3, 3, 12, 3, 3) + smudge(9, 20, 8, 10, -1), only=("south", "up", "east", "west"))
    # girders: one closes the tank, one ties the columns' heads
    ring(b, 54, 64, R, 50, True)
    ring(b, 102, 112, R, 50)
    # eight guide columns, each on a jack
    col = w(.3) + vseam(4) + bolts(x=1, pitch=8) + bolts(x=-2, pitch=8) + box(0, 25, 10, 2, "damson", .3) + box(0, 64, 10, 2, "damson", .3)
    fl = w(-.3) + box(2, 0, 4, 200, "graphite", .8) + shade(2, 0, 1, 200, -.8)
    for i in range(8):
        a = 22.5 + 45 * i
        z = round(C_NEST[1] + V) - 5
        polar(b, a, (74, 0, z - 2), (86, 3, z + 11), fill("graphite", 1.2), up=fill("graphite", 1.6) + bolts(y=1, pitch=8, start=1) + bolts(y=-2, pitch=8, start=1))
        polar(b, a, (75, 3, z), (85, 118, z + 8), fl, south=col, north=col, up=fill("damson", .8) + frame("damson", 1.3, 1))
    # four beams across the crown, bolted down on the ring
    for k in range(2):
        for s in (-1, 1):
            x = 80 + s * 25
            quarter(b, k, (x - 3, 112, 20), (x + 3, 119, 140), fill("damson", .1) + bolts(y=3, pitch=6), up=fill("damson", .25) + bolts(x=1, pitch=9) + bolts(x=-2, pitch=9), down=fill("damson", -1))
    # the neck clamp: a split stainless collar bolted down on the beams
    band = brushed(.6) + hseam(4) + bolts(y=2, pitch=3, start=1)
    cone(b, C_NEST, 25, 25, 118, 125, band, n=12, inside=fill("rubber", 0))
    annulus(b, C_NEST, 25, 21, 124, up=fill("stainless", .9) + slots((0,) * 6 + (-.9,)), n=12)
    for k in range(4):
        quarter(b, k, (75, 112, 102), (85, 127, 109), fill("damson", .3) + bolts(x=1, pitch=4) + bolts(x=-2, pitch=4), up=fill("damson", .7) + box(4, 2, 2, 3, "stainless", 1))
        hatch(b, k)
        lamps(b, 67.5 + 90 * k)
    for k in (1, 3):
        airlock(b, k)
    for k in (0, 2):
        feeder(b, k)
    # a ladder up one column, for whoever has to look
    ladder = Paint(lambda f: [f.set(x, y, T("stainless", .8 if y % 5 == 2 else .2) if x in (0, f.w - 1) or y % 5 == 2 else None) for y in range(f.h) for x in range(f.w)])
    polar(b, 22.5, (76, 6, 158), (84, 121, 159), ladder, only=("north", "south"), solid=False)


def lamps(b, deg):
    polar(b, deg, (77, 118, 146), (83, 119, 152), fill("graphite", 1.5))
    polar(b, deg, (78, 119, 147), (82, 123, 151), Paint(lambda f: [f.set(x, y, ("sodium", 0 if x in (0, f.w - 1) or y == f.h - 1 else 1)) for y in range(f.h) for x in range(f.w)] and None), glow=True, only=("up", "north", "south", "east", "west"))


def hatch(b, k):
    """A pass-through box in each side: food in on the left, eggs out on the right."""
    w = fill("white", .7)

    def face(f):
        (w + hseam(4) + hazard(0, -1, f.w, 3))(f)
        f.rect(3, 8, 18, 17, T("stainless", .3)), f.rect(4, 9, 16, 15, T("ink", 0))
        for x in range(4, 20):                                  # a curtain of rubber strips
            for y in range(9, 23 - (x // 3 % 2)):
                f.set(x, y, T("rubber", 1.8 if x % 3 == 0 else .9))
        at(24, 9, 14, 14, round_cap(fill("stainless", .4), 7, 8))(f)
        at(25, 10, 12, 12, round_cap(Paint(eggs), 6, 8))(f)
        arrow(9, 14, False)(f)
    quarter(b, k, (59, 0, 143), (101, 4, 158), fill("graphite", 1.2))
    quarter(b, k, (60, 4, 140), (100, 36, 157), w + louvre(4, 8, 8, 12), south=Paint(face), up=w + frame("damson", .5, 2))
    quarter(b, k, (64, 9, 157), (80, 11, 160), fill("stainless", -.4), up=fill("stainless", .6) + slots((0, -.9), "v"))
    quarter(b, k, (74, 36, 146), (86, 40, 154), fill("graphite", 1.4), south=fill("graphite", 1.4) + light(2, 1, 8, 2, "amber", 0), only=("south", "east", "west", "up"))


def airlock(b, k):
    """The keeper's way in: a changing cell on its own skid, two filters on its roof."""
    w = fill("white", .7)
    quarter(b, k, (125, 0, 125), (159, 6, 159), fill("graphite", 1.2) + pocket(4, -14, y=1, h=3, w=10, c="damson"), up=fill("graphite", 1.5))
    s = w + hseam(3) + vseam(7) + door(11, 6, 15, 32) + box(15, 11, 7, 8, "glass", 1) + light(14, 2, 9, 2, "go", 0)
    t = w + hseam(3) + text("BL-4", 5, 7, "ink") + louvre(5, 18, 14, 12) + vseam(24)
    quarter(b, k, (127, 6, 127), (157, 46, 157), w + hseam(3), south=s, east=t)
    quarter(b, k, (126, 46, 126), (158, 50, 158), fill("damson", .3) + castings("stainless", -.4, 4), up=fill("damson", .2) + frame("damson", .8, 1))
    for x, z in ((135, 149), (149, 135)):
        x, z = [(z, 160 - x), (160 - z, x)][k == 3]
        vcyl(b, (x, z), 7, 50, 60, w + shade(0, 7, 60, 2, -1.3), w + frame("white", -1.2, 1) + box(6, 2, 2, 10, "stainless", -1.4) + box(2, 6, 10, 2, "stainless", -1.4), n=8, rim=False)
    polar(b, 45 + 90 * k, (73, 12, 139), (87, 40, 147), fill("stainless", -.2) + slots((0, 0, -.9), "v"), only=("east", "west", "up"))
    # the hunger light: green, amber, red on a stalk
    tri = Paint(lambda f: [f.set(x, y, ("red", 0, 1) if y < 4 else ("amber", 0, 1) if 5 <= y < 8 else ("go", 0, 1) if 9 <= y < 12 else T("graphite", 1)) for y in range(f.h) for x in range(f.w)] and None)
    quarter(b, k, (152, 50, 152), (155, 70, 155), tri, only=("north", "south", "east", "west", "up"), up=solid("red", 0)).raw = True


def feeder(b, k):
    """Nutrient pump, low, so that the glass behind it stays in view."""
    quarter(b, k, (127, 0, 127), (157, 5, 157), fill("graphite", 1.2) + pocket(4, -14, y=1, h=2, w=8, c="damson"), up=fill("graphite", 1.5) + chequer())
    quarter(b, k, (131, 5, 141), (143, 21, 153), fill("white", .6) + hseam(4) + louvre(2, 7, 8, 6), up=fill("damson", .5) + frame("damson", 1, 1))
    c = [(149, 0, 147), (0, 0, 0), (11, 0, 13)][k]
    vcyl(b, (c[0], c[2]), 5, 5, 26, brushed(.6) + hseam(5) + box(0, 9, 60, 3, "damson", .4), fill("stainless", .8) + frame("stainless", -.4, 1), n=8, rim=False)
    quarter(b, k, (135, 9, 133), (139, 13, 141), fill("stainless", .3))
    quarter(b, k, (146, 14, 132), (149, 17, 142), fill("stainless", .3))
    quarter(b, k, (126, 14, 132), (146, 17, 135), fill("stainless", .3))


def captive_biter_spawner():
    m = Model(NAME, (5, 5), "none", res=32, contact=0, pose={"work": .3})
    machine(m)
    creature(m)
    return m


MODELS = {
    "biochamber": chamber,
    "agricultural-tower": tower,
    "captive-biter-spawner": captive_biter_spawner,
}
