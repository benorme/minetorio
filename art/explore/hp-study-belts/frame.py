"""The shared skeleton of every belt in the study.

A design is an object of plain functions that give one texel each:

    belt(lat, s, m)    the running surface; s is fixed to the frame, m moves
    cap(lat, s)        everything seen from straight above that does not move
    wall(s, y, right)  the outer side
    foot(s, y)         the recessed plane under the wall (if `under` > 0)
    end(lat, y)        the cross-section at an open end

`lat` runs 0 to 32 across the whole tile from the left-hand edge, `s` 0 to 32
along the direction of travel. The straight and both curves are drawn from the
same functions, so a bend is one ring-shaped cut-out quad and five flat facets
instead of a staircase of boxes.
"""
import math
from kit import Model
from kit.paint import Paint, hash_, solid

R, LO, HI = 32, 4, 28           # items ride in lanes 4 to 12 and 20 to 28
Y, CAP = 8, 9                   # carrying surface; top of the frame. 9 px is under Minecraft's step height.
TONE = {1: 2, 2: 2, 3: 2, 4: 1}      # ember is the loudest of the four, so it is used a tone down
TIERS = {1: "", 2: "fast-", 3: "express-", 4: "turbo-"}


def T(m, t=3):
    return m, max(0, t)


def grain(a, b, seed=0, n=9):
    """-1, 0 or 1: sparse, for one-tone material grain."""
    h = hash_(int(a), int(b), seed) % (2 * n)
    return 1 if h == 0 else -1 if h == 1 else 0


def polar(x, z, curve):
    a, b = (x if curve == 1 else R - 1 - x) + .5, z + .5
    r = math.hypot(a, b)
    return (r if curve == 1 else R - r), math.atan2(a, b) / (math.pi / 2) * R


def side(fn, right, s0=0, s1=R, y0=0):
    """Paint for an outer side whose along-belt span is s0 to s1. `right` is
    also the way the face's columns run: forward on the right, back on the left."""
    def go(f):
        for i in range(f.w):
            u = (i + .5) / f.w
            s = s0 + (u if right else 1 - u) * (s1 - s0)
            for j in range(f.h):
                f.set(i, j, fn(int(s), y0 + f.h - 1 - j))
    return Paint(go)


class Design:
    """Defaults; the four designs override them."""
    key, label, under, wings, sleepers = "", "", 0, False, ()
    curve_sleepers = ()

    def __init__(self, tier):
        self.t = tier

    def tick(self, lat, s, right=True, at=15, w=2):
        """The tier mark on the right-hand rail: one short bar per tier."""
        if lat < 28 or not right:
            return None
        k = s - at + (self.t * (w + 2) - 2) // 2
        if 0 <= k < self.t * (w + 2) - 2 and k % (w + 2) < w:
            return T("t%d" % self.t, TONE[self.t] - (k % (w + 2) == 0))

    def plate(self, s, y, y0, at=24, h=3):
        """The same count on the side: bars on a small dark plate."""
        n = self.t * 2 + 1
        k = s - at + n // 2
        if 0 <= k < n and y0 <= y < y0 + h:
            return T("t%d" % self.t, TONE[self.t]) if k % 2 else ("ink", 0)


def strip(m, d, key, curve=0, ring=None):
    def frame(f, k):
        off = k * R / 16
        for z in range(R):
            for x in range(R):
                lat, s = polar(x, z, curve) if curve else (x + .5, R - .5 - z)
                if ring and not ring(lat):                  # the frame's top shares the raised quad with the wings
                    f.set(x, z, cap_at(d, x, z, curve))
                    continue
                if not d.inset <= lat < R - d.inset:
                    continue
                if not LO <= lat < HI:                      # dark under the frame, seen through the step beside the belt
                    f.set(x, z, ("shadow", 0))
                    continue
                f.set(x, z, d.belt(lat, s % R, (s - off) % R))
    m.strip(key, frame)


def wing(lat):
    return LO <= lat < LO + 3 or HI - 3 <= lat < HI


UP = dict(paint=None, up=solid("shadow", 0), solid=False)


def cap_at(d, x, z, curve=0):
    lat, s = polar(x, z, curve) if curve else (x + .5, R - .5 - z)
    if curve:                                               # reach out to the facets, which stand a hair proud of the arc
        a = R - d.inset if curve == 1 else d.inset
        if 0 <= (lat - a if curve == 1 else a - lat) < .7:
            lat = a - .01 if curve == 1 else a + .01
    return d.cap(lat, int(s)) if 0 <= lat < R and not (curve and LO <= lat < HI) else None


def capped(d, xs, zs, curve=0):
    """Paint for the part of the cap seen in this rectangle."""
    return Paint(lambda f: [f.set(i, j, cap_at(d, xs + i, zs + j, curve)) for j in range(f.h) for i in range(f.w)])


def cross(d, mirror=False):
    def go(f):
        for i in range(f.w):
            for j in range(f.h):
                lat, y = (R - 1 - i if mirror else i) + .5, f.h - 1 - j
                f.set(i, j, None if min(lat, R - lat) < d.inset or y < d.under and min(lat, R - lat) < d.inset + 3 else d.end(lat, y))
    return Paint(go)


def plane(p, lo, hi, face, paint, **kw):
    p.box(lo, hi, paint, only=(face,) if isinstance(face, str) else face, solid=False, **kw)


def sides(p, d, x0=0, x1=R, z0=0, z1=R, left=True, right=True):
    """Outer walls of a straight run whose frame is x0 to x1."""
    a, u = d.inset, d.under
    s0, s1 = R - z1, R - z0
    for on, face, rt, lo, hi, q in ((left, "west", False, x0 + a, x0 + a + 1, x0 + a + 3), (right, "east", True, x1 - a - 1, x1 - a, x1 - a - 3)):
        if not on:
            continue
        plane(p, (lo, u, z0), (hi, CAP, z1), face, side(lambda s, y, rt=rt: d.wall(s, y, rt), rt, s0, s1, u))
        if not d.wings:                                     # the step down from the frame to the belt
            i = x0 + LO if not rt else x1 - LO
            plane(p, (i - (not rt), Y, z0), (i + rt, CAP, z1), "east" if not rt else "west", solid(d.metal, 1))
        if u:
            plane(p, (min(q, q + (1 if rt else 0)) - (1 if rt else 0), 0, z0), (q + (0 if rt else 1), u, z1), face, side(d.foot, rt, s0, s1))


def sleeper(p, d, z0, z1, x0=0, x1=R):
    mat = d.tie
    p.box((x0, 0, z0), (x1, 2, z1), mat(False), up=mat(True), only=("up", "north", "south", "east", "west"), solid=False)


def straight(d, name):
    m = Model(name, (1, 1), "belt", res=32, contact=0)
    m.attach["item_y"] = Y
    curves(m, d)
    s = m.part("surface", strip="straight", shapes=[0])
    s.box((d.inset, Y - 1, 0), (R - d.inset, Y, R), **UP)
    if d.wings:
        for x in (LO, HI - 3):
            s.box((x, Y, 0), (x + 3, CAP, R), **UP)
    p = m.part("frame", shapes=[0])
    for x in (0, HI):
        plane(p, (x, CAP - 1, 0), (x + LO, CAP, R), "up", capped(d, x, 0))
    sides(p, d)
    for z0, z1 in d.sleepers:
        sleeper(p, d, z0, z1)
    plane(p, (0, 0, 0), (R, CAP, 1), "north", cross(d, True))
    plane(p, (0, 0, R - 1), (R, CAP, R), "south", cross(d))
    return m


def curves(m, d):
    strip(m, d, "straight")
    for c, k in ((1, "curve_w"), (2, "curve_e")):
        strip(m, d, k, c)
        m.part("surface" + k[5:], strip=k, shapes=[c]).box((0, Y - 1, 0), (R, Y, R), **UP)
        if d.wings:
            strip(m, d, "wing" + k[5:], c, wing)
            m.part("wings" + k[5:], strip="wing" + k[5:], shapes=[c]).box((0, Y, 0), (R, CAP, R), **UP)
        p = m.part("frame" + k[5:], shapes=[c])
        if not d.wings:
            plane(p, (0, CAP - 1, 0), (R, CAP, R), "up", capped(d, 0, 0, c))
        cx, sg, rt = (0, 1, True) if c == 1 else (R, -1, False)

        def ring(r, y0, y1, fn):                            # five flat facets round the outside
            h = round(r * math.tan(math.radians(9)))
            for i in range(5):
                a = 9 + 18 * i
                plane(p, (cx - h, y0, r - 1), (cx + h, y1, r), "south", side(fn, rt, i * 6.4, i * 6.4 + 6.4, y0), rot=("y", sg * a, (cx, 0, 0)))
        ring(min(R - d.inset, R - 1), d.under, CAP, lambda s, y: d.wall(s, y, rt))
        if not d.wings:
            for i in range(5):
                plane(p, (cx - 4, Y, HI), (cx + 4, CAP, HI + 1), "north", solid(d.metal, 1), rot=("y", sg * (9 + 18 * i), (cx, 0, 0)))
        if d.under:
            ring(25, 0, d.under, d.foot)            # the radius at which five 8 px facets just close
        for a in d.curve_sleepers:
            w = 4 if len(d.curve_sleepers) == 1 else 3
            p.box((cx - w, 0, 6), (cx + w, 2, 33 if w == 4 else 31), d.tie(False, True), up=d.tie(True, True), only=("up", "south", "east", "west"), solid=False, rot=("y", sg * a, (cx, 0, 0)))
        plane(p, (0, 0, 0), (R, CAP, 1), "north", cross(d, True))
        x = 0 if c == 1 else R - 1
        plane(p, (x, 0, 0), (x + 1, CAP, R), "west" if c == 1 else "east", cross(d, c == 2))
        i = d.inset + 1                                     # the inside post
        x0, x1 = (0, LO) if c == 1 else (HI, R)
        plane(p, (x0, 0, 0), (x1, Y - 1, LO), ("south", "east" if c == 1 else "west"), solid("shadow", 1))


# ---- underground -------------------------------------------------------------------
def underground(d, name):
    """Shape 0 goes down (hood at the north), 1 comes up (hood at the south).
    The hood is a side profile, front lip first: [(z, y), ...]."""
    m = Model(name, (1, 1), "underground", res=32, contact=0)
    m.attach["item_y"] = Y
    strip(m, d, "straight")
    prof = d.hood
    front, top = prof[0]
    for sh in (0, 1):
        def Z(a, b):
            return (a, b) if sh == 0 else (R - b, R - a)
        F, B = ("south", "north") if sh == 0 else ("north", "south")
        s = m.part("surface%d" % sh, strip="straight", shapes=[sh])
        a, b = Z(24, 32)
        s.box((LO - 1, Y - 1, a), (HI + 1, Y, b), **UP)
        a, b = Z(5, 24)
        s.box((LO - 1, Y - 1, a), (HI + 1, Y, b), rot=("x", -16 if sh == 0 else 16, (16, Y, 24 if sh == 0 else 8)), **UP)
        p = m.part("run%d" % sh, shapes=[sh])
        a, b = Z(front, 32)
        for x in (0, HI):
            plane(p, (x, CAP - 1, a), (x + LO, CAP, b), "up", capped(d, x, a))
        sides(p, d, z0=a, z1=b)
        if not d.inset:                                     # close the wall's end where the hood is a pixel narrower
            c0, c1 = Z(front, front + 1)
            for x in (0, R - 1):
                plane(p, (x, 0, c0), (x + 1, CAP, c1), B, solid(d.metal, 1))
        c0, c1 = Z(front, 32)
        plane(p, (LO - 1, 1, c0), (LO, CAP, c1), "east", d.cheek())
        plane(p, (HI, 1, c0), (HI + 1, CAP, c1), "west", d.cheek())
        a, b = Z(31, 32)
        plane(p, (0, 0, a), (R, CAP, b), F, cross(d, sh == 1))
        h = m.part("hood%d" % sh, shapes=[sh])
        a, b = Z(front - 1, front)
        plane(h, (1, 0, a), (R - 1, top, b), F, d.portal(top))      # the roof oversails the walls by a pixel
        for face, x in (("west", 1), ("east", 30)):
            a, b = Z(0, front)
            plane(h, (x, 0, a), (x + 1, max(y for _, y in prof), b), face, silhouette(prof, 0, front, (face == "west") == (sh == 0), d.hoodside(face == "east")))
        for i, ((z0, y0), (z1, y1)) in enumerate(zip(prof, prof[1:])):
            L = max(1, round(math.hypot(z0 - z1, y0 - y1)))
            if z0 == z1:
                a, b = Z(z1, z1 + 1)
                plane(h, (1, y1, a), (R - 1, y0, b), B, d.hoodback())
                continue
            ang = math.degrees(math.atan2(y0 - y1, z0 - z1))
            a, b = Z(z0 - L, z0)
            h.box((0, y0 - 1, a), (R, y0, b), solid(d.metal, 1), up=d.roof(i, sh == 0, L), only=("up", "east", "west"), solid=False, rot=("x", -ang if sh == 0 else ang, (16, y0, Z(z0, z0)[0])) if ang else None)
        if prof[-1][1] > 0:
            a, b = Z(prof[-1][0], prof[-1][0] + 1)
            plane(h, (1, 0, a), (R - 1, prof[-1][1], b), B, d.hoodback())
        back = max(3, front - 11)                           # the throat: black, and open to see into
        a, b = Z(back, front)
        for face, x, q in (("east", LO - 1, sh == 1), ("west", HI, sh == 0)):
            plane(h, (x, 0, a), (x + 1, top - 2, b), face, silhouette(prof, back, front, q, d.throat(q), 2))
        a, b = Z(back - 1, back)
        plane(h, (LO, 0, a), (HI, min(top - 3, int(height(prof, back)) - 1), b), F, solid("shadow", 0))
    return m


def height(prof, z):
    return max([y1 + (y0 - y1) * (z - z1) / (z0 - z1) for (z0, y0), (z1, y1) in zip(prof, prof[1:]) if z0 != z1 and z1 <= z <= z0] or [0])


def silhouette(prof, z0, z1, front_right, paint, drop=0):
    """A side wall from z0 to z1, cut to the hood's profile."""
    def go(f):
        paint(f)
        for i in range(f.w):
            h = height(prof, (z0 + i if front_right else z1 - 1 - i) + .5) - drop
            for j in range(f.h):
                if f.h - 1 - j + .5 > h:
                    f.set(i, j, None)
    return Paint(go)


# ---- splitter ------------------------------------------------------------------------
def splitter(d, name):
    m = Model(name, (2, 1), "none", res=32, contact=0)
    m.attach["item_y"] = Y
    strip(m, d, "straight")
    s = m.part("surface", strip="straight")
    for x in (0, R):
        s.box((x + (d.inset if x == 0 else 1), Y - 1, 0), (x + R - (d.inset if x else 1), Y, R), **UP)
        if d.wings:
            for q in (LO, HI - 3):
                s.box((x + q, Y, 0), (x + q + 3, CAP, R), **UP)
    p = m.part("frame")
    plane(p, (0, CAP - 1, 0), (LO, CAP, R), "up", capped(d, 0, 0))
    plane(p, (R + HI, CAP - 1, 0), (2 * R, CAP, R), "up", capped(d, HI, 0))
    plane(p, (HI, CAP - 1, 0), (R + LO, CAP, R), "up", d.spine())
    sides(p, d, 0, 2 * R)
    for x in (0, R):
        plane(p, (x, 0, 0), (x + R, CAP, 1), "north", cross(d, True))
        plane(p, (x, 0, R - 1), (x + R, CAP, R), "south", cross(d))
    for z0, z1 in d.sleepers:
        sleeper(p, d, z0, z1, 0, 2 * R)
    d.diverter(m.part("diverter"), m)
    return m
