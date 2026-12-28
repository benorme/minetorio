"""Biochamber: a stirred-tank bioreactor with a round glass vessel.

A steel bowl and a glass dome are clamped between a ring and a crown, and held
at the waist by four enamelled columns. The columns are the four pipe
connections: the two at the north take feed and send it over in goosenecks to
the crown; the two at the south draw the harvest from the foot of the bowl.
Inside, a bracket fungus has grown round the stirrer and turns with it."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint, at
from painters import (T, add, bolts, box, brushed, door, fan, fill, frame, grate, h01, hazard, hseam, light, louvre, noise, pocket, readout,
                      shade, text, vseam)
from shapes import boom, cone, handrail, hcyl, ladder_at, lamp, lug, pipe, ring_, round_cap, sheet, skid, vcyl

painters.PAINT.add("damson")
painters.ERA["biochamber"] = painters.LATE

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


def models():
    return [chamber()]
