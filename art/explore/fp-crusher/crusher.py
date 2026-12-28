"""Crusher: a jaw crusher sealed for vacuum. Two spoked flywheels turn on one
eccentric shaft through a finned black barrel; the barrel swings a toothed jaw
against a fixed one, seen through a window in each side and the glazed lid of
the hopper. Rock goes in at the top (south), gravel leaves by the tray (north).

z along the machine: tray 0-14, motor 6-20, shaft 30, jaws 54-87, wall 90."""
import math
from kit import Model, anim
from kit.model import _share
from kit.paint import Paint, at
import painters
from painters import (T, add, bolts, box, brushed, door, fill, h01, hazard, hseam, light, louvre, noise, pane, readout, recess, shade, slots,
                      text)
from shapes import bar, cone, hcyl, lamp, round_cap

painters.ERA["crusher"] = painters.LATE           # clean: no air, no rust, no mud

SY, SZ = 52, 30                                    # the shaft
R, RI = 25, 20                                     # flywheel rim, outer and inner
MY, MZ = 27, 13                                    # motor and pinions


# ---- surfaces ----------------------------------------------------------------------
def tiles(s=8, ox=0, oy=0, seed=0, d=1.25):
    """White thermal tiles: thin dark gaps, each tile its own shade, a few newer ones."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a, b = x + ox, y + oy
                c = h01(a // s, b // s, 11 + seed)
                f.set(x, y, T("white", d - 1.7) if a % s == 0 or b % s == 0 else T("white", d + .7 * (c - .5) - (1.3 if c > .94 else 0)))
    return Paint(fn)


def crinkle(d=0, seed=0, s=8):
    """Thermal blanket: crumpled foil, each facet tipped its own way, a glint along the lit creases."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                near = []
                for i in range(x // s - 1, x // s + 2):
                    for j in range(y // s - 1, y // s + 2):
                        dx, dy = x + .5 - (i + .1 + .8 * h01(i, j, 70 + seed)) * s, y + .5 - (j + .1 + .8 * h01(i, j, 80 + seed)) * s
                        near.append((math.hypot(dx, dy * 1.25), h01(i, j, 90 + seed) * math.tau, dx, dy))
                near.sort()
                r, a, dx, dy = near[0]
                t = 2 * (dx * math.cos(a) + dy * math.sin(a)) / s
                crease = near[1][0] - r < 1.1
                f.set(x, y, T("foil", d + 1.3 * t + (0 if not crease else 1.3 if t > 0 else -.7)))
    return Paint(fn)


def pockets(p=10):
    """Machined plate: pockets milled out to save weight, a rib left between."""
    def fn(f):
        fill("alu", .1)(f)
        n = (f.w - 4) // p
        x0 = (f.w - n * p) // 2 + 1
        for k in range(n):
            recess(x0 + k * p, 2, p - 2, f.h - 4, d=-1.5)(f)
    return Paint(fn)


def teeth(d=0):
    """Jaw plate: upright ridges, worn bright toward the nip."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("steel", d + (1.0, .3, -1.6, -.8)[x % 4] + .9 * y / f.h + .5 * (h01(x, y, 3) - .5)))
    return Paint(fn)


def gravel(d=0, m="stone"):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T(m, d + 2.6 * (noise(x, y, 2.4, 9) - .5) + (1.2 if h01(x // 2, y // 2, 4) > .85 else 0)))
    return Paint(fn)


def bezel(x, y, w, h, m="alu", d=.3, b=2):
    """A bolted frame round an opening."""
    def fn(f):
        for j in range(y - b, y + h + b):
            for i in range(x - b, x + w + b):
                if not (x <= i < x + w and y <= j < y + h):
                    f.set(i, j, T(m, d + (.5 if j == y - b else -.5 if j == y + h + b - 1 else 0)))
        for i in range(x - 1, x + w + 1, 5):
            for j in (y - 1, y + h):
                f.set(i, j, T(m, d - 1.4))
    return Paint(fn)


def grapple(cx, cy):
    """A robot arm's grapple fixture: base plate, three guide ramps, the pin; a target beside it."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x + .5 - cx, y + .5 - cy)
                if r < 6.3:
                    a = (math.degrees(math.atan2(y + .5 - cy, x + .5 - cx)) + 90) % 120
                    f.set(x, y, T("stainless", 1.4 if r < 1.3 else -1.8 if r < 2.4 else .9 if (a < 26 or a > 94) and r < 5 else -.5 if r < 5.2 else .5))
    return Paint(fn)


# ---- flywheel ----------------------------------------------------------------------
def rim_face(f):
    """One bar of eight across the wheel: only its two ends are drawn, cut to meet their neighbours."""
    for y in range(f.h):
        for x in range(f.w):
            c, r = sorted((abs(x + .5 - f.w / 2), abs(y + .5 - f.h / 2)))
            on = r >= RI and c <= r * math.tan(math.pi / 16) + .5
            f.set(x, y, T("stainless", 1.1 if r > R - 1 else -.9 if r < RI + 1 else -1.2 if c < 1 and RI + 2 < r < RI + 4 else .3) if on else None)


def web_face(f):
    """Six spokes and a hub; one bay is filled by the counterweight, so the turning shows."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - c, y + .5 - c
            r, a = math.hypot(dx, dy), math.degrees(math.atan2(dy, dx)) % 360
            if r > RI + .6:
                f.set(x, y, None)
                continue
            k = min(abs(r * math.sin(math.radians(a - s))) if math.cos(math.radians(a - s)) > 0 else 99 for s in range(0, 360, 60))
            if r < 7:
                f.set(x, y, T("alu", .9 if r > 5.8 else -.4))
            elif k < 2.3:
                f.set(x, y, T("alu", .9 if k < 1.2 else -.3))
            elif 0 < a < 60 and r > 11:
                f.set(x, y, T("steel", -1 if r > 12.2 and 4 < a < 56 else -2.6))
                if 14.5 < r < 17.5 and abs(a - 30) < 7:
                    f.set(x, y, ("stencil", 2))
            else:
                f.set(x, y, None)


def flywheel(p, x0, x1, out, inn, hub):
    tread = Paint(lambda f: [f.set(x, y, T("stainless", 1.0 if x in (0, f.w - 1) else .2 if (x < 4) == (out == "west") else -.8 if x == (3 if out == "east" else 4) else (.7, .4, -.9)[y % 3]))
                             for y in range(f.h) for x in range(f.w)] and None)
    flat = Paint(lambda f: [f.set(x, y, T("stainless", 1.0 if y in (0, f.h - 1) else .2)) for y in range(f.h) for x in range(f.w)] and None)
    face = Paint(lambda f: [f.set(x, y, T("stainless", (.6, -1.5)[(x if f.w > f.h else y) // 2 % 2])) for y in range(f.h) for x in range(f.w)] and None)
    inner = fill("char", -.2)
    for a in (0, 22.5, 45, -22.5):
        rot = ("x", a, (x0, SY, SZ))
        kw = dict(solid=False, rot=rot)
        for lo, hi, fs in (((x0, SY - R, SZ - 5), (x1, SY + R, SZ + 5), ("up", "down")), ((x0, SY - 5, SZ - R), (x1, SY + 5, SZ + R), ("north", "south"))):
            p.box(lo, hi, tread, only=fs, **kw).facet = "lrtb"
            p.box(lo, hi, None, **{out: Paint(rim_face), inn: Paint(rim_face)}, **kw).facet = "lrtb"
        for lo, hi, d in (((SY + RI, SZ - 4), (SY + RI + 1, SZ + 4), "down"), ((SY - RI - 1, SZ - 4), (SY - RI, SZ + 4), "up"),
                          ((SY - 4, SZ + RI), (SY + 4, SZ + RI + 1), "north"), ((SY - 4, SZ - RI - 1), (SY + 4, SZ - RI), "south")):
            p.box((x0, *lo), (x1, *hi), inner, only=(d,), **kw).facet = "lrtb"
    p.box((x0 + 3, SY - R, SZ - R), (x1 - 3, SY + R, SZ + R), None, **{out: Paint(web_face), inn: Paint(web_face)}, solid=False).facet = "lrtb"
    e = brushed(.6) + bolts(y=2, pitch=3, start=3, d=-1.6) + bolts(y=7, pitch=3, start=3, d=-1.6)
    hcyl(p, "x", (SY, SZ), 5, *hub, lambda k: ("steel", .2), (e, None) if out == "west" else (None, e), n=8)


# ---- the machine -------------------------------------------------------------------
def frame_wall(b, lo, hi, axis, hole, paint, back):
    """A wall with a real opening: four pieces that share one drawing. `hole` is (a0, y0, a1, y1)."""
    a0, y0, a1, y1 = hole
    k = 2 if axis == "x" else 0                    # the wall's long axis
    out, inn = (("east", "west") if axis == "x" else ("south", "north"))
    for p, q, r, s in ((lo[k], hi[k], lo[1], y0), (lo[k], hi[k], y1, hi[1]), (lo[k], a0, y0, y1), (a1, hi[k], y0, y1)):
        l, h = list(lo), list(hi)
        l[k], h[k], l[1], h[1] = p, q, r, s
        b.box(l, h, fill("alu", -.3), **{d: _share(paint if d == back[0] else back[1], lo, hi, l, h, d) for d in (out, inn)})


def crusher():
    m = Model("crusher", (2, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    # deck frame on four latches
    b.box((5, 4, 12), (59, 12, 92), pockets(), up=fill("alu", 0) + hseam(38, 78) + bolts(x=2, pitch=6) + bolts(x=-4, pitch=6), down=fill("graphite", 0))
    for x in (4, 48):
        for z in (14, 81):
            b.box((x, 0, z), (x + 12, 7, z + 12), fill("graphite", 1), up=fill("graphite", 1.6) + box(3, 3, 6, 6, "steel", .4), side=fill("graphite", 1) + hazard(0, 0, 12, 2, 2))
    # saddle and barrel
    side = tiles(8, 4, 2, 1) + box(0, -1, 40, 3, "alu", .2)
    b.box((13, 12, 14), (51, 40, 50), side, north=tiles(8, 5, 2, 2))
    fins = lambda a: ("alu", .6) if a < 2 or a > 33 else ("alu", .1) if a in (11, 24) else ("white", 1.1 if a != 18 else -.4) if 11 < a < 24 else ("graphite", (2, .2, -.8)[a % 3])   # noqa: E731
    end = Paint(lambda f: [f.set(x, y, T("alu", .3 if math.hypot(x + .5 - 20, y + .5 - 20) > 17 else -.9 if math.hypot(x + .5 - 20, y + .5 - 20) > 11 else -2)) for y in range(f.h) for x in range(f.w)] and None)
    hcyl(b, "x", (SY, SZ), 20, 14, 50, fins, n=16)
    b.box((14, SY - 20, SZ - 20), (50, SY + 20, SZ + 20), None, east=round_cap(end, 20.2), west=round_cap(end, 20.2), solid=False).facet = "lrtb"
    b.box((26, SY + 18, 24), (38, SY + 22, 36), fill("alu", 0), up=fill("alu", .4) + grapple(6, 6))
    # motor in its blanket, and the discharge tray under it
    n0 = len(b.boxes)
    hcyl(b, "x", (MY, MZ), 7, 16, 48, lambda a: ("foil", 0), (fill("alu", .2), fill("alu", .2)), n=8)
    for i, q in enumerate(b.boxes[n0:]):            # the kit's cylinder knows only bands; lay the blanket on each stave
        for d in ("up", "down", "north", "south"):
            if q.paint.get(d) and q.solid is False and q.hi[0] - q.lo[0] == 32:
                q.paint[d] = crinkle(.2, i) + box(0, 0, 2, 14, "alu", .5) + box(-1, 0, 2, 14, "alu", .5) + box(15, 0, 2, 14, "alu", .5)
    b.box((10, MY - 2, MZ - 2), (54, MY + 2, MZ + 2), fill("steel", 0))
    b.box((18, 4, 1), (46, 6, 14), fill("stainless", -.4), up=gravel(1.2))
    for x in (17, 45):
        b.box((x, 4, 1), (x + 2, 12, 14), brushed(0, "h"), side=brushed(0, "h"))
    b.box((19, 6, 12), (45, 12, 14), None, north=fill("ink") + light(2, 0, 22, 1, "amber", 0))
    # crushing chamber: walls with windows
    wall = tiles(8, 5, 4, 3) + box(0, 0, 3, 60, "alu", .3) + box(-1, 0, 3, 60, "alu", .3) + bolts(x=1, pitch=5, d=-1.4) + bolts(x=-2, pitch=5, d=-1.4) + box(0, -1, 60, 3, "alu", .1)
    inner = fill("char", .8) + slots((.3, 0, 0, -.8), "v")
    win = (57, 20, 86, 54)
    for x, s in ((48, "east"), (13, "west")):
        u = 90 - win[2] if s == "east" else win[0] - 50
        frame_wall(b, (x, 12, 50), (x + 3, 60, 90), "x", win, wall + bezel(u, 60 - win[3], win[2] - win[0], win[3] - win[1]), (s, inner))
        q = x + 2 if s == "east" else x
        b.box((q, win[1], win[0]), (q + 1, win[3], win[2]), None, **{s: pane(26)}, solid=False)
    glow = Paint(lambda f: [f.set(x, y, ("cold", 3 if x % 9 == 0 else 5 if y < f.h * .6 else 4, 1)) for y in range(f.h) for x in range(f.w)] and None)
    for x, d in ((15, "east"), (48, "west")):      # the chamber is lit: what is seen past the jaws is its bright far side
        b.box((x, win[1], win[0]), (x + 1, win[3], win[2]), None, **{d: glow}, solid=False)
    edge = fill("alu", .1) + bolts(x=1, pitch=5, d=-1.4)
    b.box((13, 12, 87), (51, 60, 90), inner, east=edge, west=edge, south=wall + box(5, 14, 14, 27, "white", 1.2) + box(5, 5, 14, 7, "white", 1.4) + door(5, 14, 14, 26) + box(22, 14, 11, 9, "alu", .2) + box(23, 15, 9, 7, "ink") + at(24, 16, 7, 5, readout(2)) + louvre(22, 26, 11, 9) + text("CR2", 6, 6, "ink") + text("9T", 23, 6, "ink") + light(23, 37, 2, 1, "go", 0) + light(26, 37, 2, 1, "amber", 0))
    b.box((13, 12, 50), (51, 60, 54), inner, south=glow, east=edge, west=edge, up=fill("alu", 0), north=tiles(8, 5, 4, 3))
    b.box((16, 12, 54), (48, 14, 87), None, up=gravel(1.6))
    lamp(b, (16, 56, 84), (48, 58, 87), "cold", 5), lamp(b, (16, 56, 54), (48, 58, 56), "cold", 5)
    # hopper
    C = (32, 71)
    cone(b, C, 18.6, 23.4, 60, 74, crinkle(.2) + box(0, 0, 60, 2, "alu", .4) + box(0, -1, 60, 2, "alu", .2) + box(24, 0, 2, 20, "alu", .3), n=4, inside=fill("steel", -.6) + slots((.2, 0, 0, 0, -.7), "v"))
    for x in (-1, 1):
        for z in (-1, 1):
            bar(b, (32 + 18.4 * x, 60, 71 + 18.4 * z), (32 + 23 * x, 74, 71 + 23 * z), fill("alu", .3), 2)
    ring = fill("alu", .3) + bolts(y=1, pitch=6, d=-1.5)
    for lo, hi in (((8, 47), (56, 52)), ((8, 90), (56, 95)), ((8, 52), (13, 90)), ((51, 52), (56, 90))):
        b.box((lo[0], 74, lo[1]), (hi[0], 78, hi[1]), ring, up=fill("alu", .6) + (bolts(y=2, pitch=6, d=-1.5) if hi[0] - lo[0] > 9 else bolts(x=2, pitch=6, d=-1.5)))
    b.box((13, 76, 52), (51, 77, 90), None, up=pane(60), solid=False)
    b.box((30, 76, 52), (34, 79, 90), fill("alu", 0), up=hazard(0, 0, 4, 38, 3))
    for x in (9, 50):                              # lid hinges
        for z in (57, 79):
            b.box((x, 78, z), (x + 5, 80, z + 6), fill("graphite", 1.4), up=fill("graphite", 2) + slots((0, 0, -1.2)))
    for x in (14, 47):                             # a spacewalker's handrails
        b.box((x, 24, 90), (x + 1, 52, 93), None, east=Paint(lambda f: [f.set(i, j, T("safety", .8)) if j in (0, f.h - 1) or i == 0 else None for j in range(f.h) for i in range(f.w)] and None),
              west=Paint(lambda f: [f.set(i, j, T("safety", .8)) if j in (0, f.h - 1) or i == f.w - 1 else None for j in range(f.h) for i in range(f.w)] and None), south=fill("safety", .9), solid=False)
    fixed = m.part("fixed")
    cheek = lambda k: fill("graphite", 0) + box(k, 0, 2, 60, "steel", 1.6) + bolts(x=2, pitch=9, start=5, d=2)   # noqa: E731
    fixed.box((16, 14, 80), (48, 56, 85), fill("steel", -.6), north=teeth(.7), up=fill("steel", .9), east=cheek(-1), west=cheek(0))
    # moving parts
    for k, (x0, x1, o, i, hub) in enumerate(((54, 62, "east", "west", (50, 64)), (2, 10, "west", "east", (0, 14)))):
        w = m.part("flywheel%d" % k, anim=anim("spin", (32, SY, SZ), (1, 0, 0), "work", scale=360))
        flywheel(w, x0, x1, o, i, hub)
        g = m.part("pinion%d" % k, anim=anim("spin", (32, MY, MZ), (1, 0, 0), "work", scale=-1800))
        cap = Paint(lambda f: [f.set(x, y, T("steel", .8 if math.hypot(x - 4.5, y - 4.5) > 3.6 else -1.4 if math.hypot(x - 4.5, y - 4.5) > 1.5 else .4)) for y in range(f.h) for x in range(f.w)] and None)
        hcyl(g, "x", (MY, MZ), 5, x0, x1 - 1, lambda a: ("steel", .3), (cap, cap), n=8)
    j = m.part("jaw", anim=anim("slide", (0, 0, 0), (0, 0, 1), "work", scale=4, rate=2, wave="tri"))
    with j.rotated("x", -15, (32, 14, 72)):
        j.box((17, 14, 67), (47, 60, 72), fill("graphite", 0), south=teeth(.7), up=fill("steel", .9), east=cheek(0), west=cheek(-1))
        j.box((24, 16, 65), (40, 40, 67), fill("graphite", .4))
    r = m.part("load", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-4, rate=2, wave="tri"))
    rock = gravel(1.9)
    r.box((29, 38, 64), (44, 51, 78), rock, rot=((1, .6, .3), 35, (36, 45, 71)))
    r.box((20, 29, 70), (31, 38, 80), rock, rot=((.3, 1, .5), 40, (25, 33, 75)))
    return m


def models():
    return [crusher()]
