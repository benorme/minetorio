"""Big mining drill: a blind-shaft boring machine. A cutterhead six blocks
across turns in an open pit under a ring of drive motors on four leaning legs;
the ore leaves north on a wide conveyor under a lit portal."""
import math
from kit import Model, anim
from kit.paint import Paint
from mining import conveyor, pit
from painters import (T, add, bars, bolts, box, chequer, coat, door, fan, fill, h01, hazard, hseam, light, louvre, pool, ribs, run, shade, slots,
                      smudge, text, vseam, worn)
from shapes import beam, cone, handrail, hcyl, ladder_at, lamp, ring, ring_cap, vcyl

A = (80, 82)


def cutter(r):
    """Cutterhead from above: eight painted arms carrying disc cutters, open muck slots between."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x + .5 - c, y + .5 - c
                q, a = math.hypot(dx, dy), math.atan2(dy, dx)
                if q > r or q > r - 3 and math.sin(a * 24) < -.3:
                    f.set(x, y, None)
                    continue
                s = ((a / (math.tau / 8) + .5) % 1 - .5) * math.tau / 8 * q
                if q > r - 6:
                    t = T("steel", .9 if q > r - 3 else -.4)
                elif abs(s) < 5:
                    k = (q - 14) % 11
                    t = T("steel", 1.8 if 4 < k < 6 else .2) if q > 16 and 3 < k < 8 and abs(s) < 3 else T("yellow", .5 if s < 4 else -.6)
                elif abs(s) < 6.5:
                    t = T("char", -1.6)
                else:
                    t = T("dirt", 1.4 * h01(x // 2, y // 2, 6) - 1) if h01(x // 2, y // 2, 7) > .45 else T("oil", 0)
                f.set(x, y, t)
    return Paint(fn)


def glazed(lit=1):
    """Cab windows with the light on inside."""
    def fn(f):
        f.rect(2, 4, f.w - 4, 13, T("rubber", 0))
        for y in range(5, 16):
            for x in range(3, f.w - 3):
                if x % 11 != 2:
                    f.set(x, y, ("sodium", 1 if y < 8 else 0, 1) if (x + y) % 23 > 3 else ("sodium", 2, 1))
        f.rect(6, 11, 4, 5, T("rubber", 1))
    return Paint(fn)


def drill():
    m = Model("big-mining-drill", (5, 5), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    b.box((2, 0, 2), (158, 1, 158), None, up=fill("dirt", -.6) + Paint(lambda f: [add(f, x, y, 1.6 * (h01(x // 2, y // 2, 3) - .5)) for y in range(f.h) for x in range(f.w)] and None))
    b.box((28, 1, 30), (132, 2, 134), None, up=Paint(pit))
    ch = fill("char", -.1) + shade(0, 1, 160, 6, -.9) + bolts(y=4, pitch=12, d=1.8) + hseam(8)
    top = fill("char", .1) + chequer() + vseam(26, 78, 130) + hseam(26, 78, 130)
    for lo, hi in (((2, 0, 2), (24, 12, 158)), ((136, 0, 2), (158, 12, 158)), ((24, 0, 136), (136, 12, 158)), ((24, 0, 2), (56, 12, 24)), ((104, 0, 2), (136, 12, 24))):
        b.box(lo, hi, ch, up=top)
    ring(b, A, 56, 50, 6, 18, fill("char", .3) + bolts(y=2, pitch=6) + ribs(11, 2, .7), worn("yellow", .4, seed=2) + bolts(y=2, pitch=6) + pool(56, 6, 50, 1.2, 24) + pool(56, 106, 50, 1.1, 24), inner=fill("rust", -.4) + smudge(0, 12, 400, 9, -1.6))
    conveyor(b, 62, 98, 1, 32, 0, 18)
    # legs: black box girders, painted where they meet the ring
    leg = coat("yellow", .3, .2, seed=2, ragged=12) + bolts(x=1, pitch=9) + bolts(x=-2, pitch=9, start=6) + hseam(34, 66)
    F = lambda sx, sz, t: (80 + sx * (68 - 42 * t), 12 + 100 * t, 82 + sz * (66 - 40 * t))     # noqa: E731
    for sx in (-1, 1):
        for sz in (-1, 1):
            beam(b, F(sx, sz, 0), F(sx, sz, .97), 13, leg)
            x, _, z = F(sx, sz, 0)
            b.box((round(x) - 10, 12, round(z) - 10), (round(x) + 10, 17, round(z) + 10), fill("char", .6) + bolts(y=1, pitch=4), up=fill("char", .5) + bolts(y=2, pitch=5) + bolts(y=-3, pitch=5))
    for t in (.55,):
        for s in (-1, 1):
            beam(b, F(-1, s, t), F(1, s, t), 6, fill("char", .4) + bolts(x=1, pitch=8)), beam(b, F(s, -1, t), F(s, 1, t), 6, fill("char", .4) + bolts(x=1, pitch=8))
    for s in (-1, 1):
        beam(b, F(s, -1, .06), F(s, 1, .52), 3, fill("char", .6)), beam(b, F(s, 1, .06), F(s, -1, .52), 3, fill("char", .6))
    # torque ring and its eight drive motors
    side = coat("yellow", .7, .2, seed=7, ragged=6) + bolts(y=2, pitch=6) + bolts(y=12, pitch=6) + vseam(36, 108, 180, 252)
    ring(b, A, 45, 26, 108, 124, side, worn("yellow", .4, seed=8, k=.8) + bolts(y=2, pitch=6) + bars(3, 40, 85, 3, 5) + pool(45, 45, 47, 1.0), inner=fill("char", -.6), down=fill("char", -.8))
    for i in range(8):
        a = math.tau * (i + .5) / 8
        c = round(A[0] + 35 * math.sin(a)), round(A[1] + 35 * math.cos(a))
        vcyl(b, c, 7, 124, 141, fill("graphite", 1.6) + slots((.7, -1), "v") + box(0, 11, 99, 3, "yellow", .3), fill("graphite", 2) + box(4, 4, 6, 6, "steel", 0), n=8, rim=False)
    # crosshead over the string, four stays to the ring
    vcyl(b, A, 15, 135, 148, fill("char", .5) + bolts(y=2, pitch=5) + hseam(6), worn("yellow", .5, seed=3) + bolts(y=3, pitch=5) + pool(15, 15, 17, 1.2))
    for sx, sz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        beam(b, (A[0] + 42 * sx, 122, A[1] + 42 * sz), (A[0] + 13 * sx, 141, A[1] + 13 * sz), 6, fill("char", .6))
    vcyl(b, A, 7, 148, 158, fill("steel", -.6) + hseam(4), fill("steel", -.2), n=8, rim=False)
    lamp(m.part("lamp"), (78, 158, 80), (82, 161, 84), "red", 0)
    # portal over the discharge, floodlit
    for x in (50, 104):
        b.box((x, 12, 14), (x + 6, 54, 20), fill("char", .4) + bolts(x=1, pitch=7))
    b.box((48, 48, 12), (112, 58, 22), coat("yellow", 1, .3) + hazard(0, 0, 64, 10) , up=fill("yellow", .5), south=fill("yellow", .2), down=fill("char", -.5) + light(8, 3, 16, 4, "sodium", 1) + light(40, 3, 16, 4, "sodium", 1))
    lamp(b, (56, 44, 10), (72, 48, 16)), lamp(b, (88, 44, 10), (104, 48, 16))
    # power house across the south
    h = coat("yellow", .36, .2, seed=5, ragged=12) + hseam(5)
    b.box((36, 12, 130), (124, 48, 157), h, south=h + vseam(22, 44, 66) + louvre(4, 12, 15, 18) + door(27, 6, 15, 29) + louvre(48, 12, 15, 18) + louvre(70, 12, 15, 18) + run(45, 6, 18),
          up=worn("yellow", .4, seed=6) + vseam(22, 44, 66) + bolts(y=2, pitch=7) + bars(3, 4, 8, 3, 9) + pool(44, 13, 46, 1.1, 18))
    for x in (62, 90):
        b.box((x, 48, 134), (x + 22, 54, 154), fill("char", .3) + louvre(1, 1, 20, 4), up=fill("char", -.9))
    for x in (44, 53):
        vcyl(b, (x, 146), 4, 48, 74, fill("rust", -.8) + smudge(10, 0, 40, 14, -2), fill("oil", -.6), n=8)
    lamp(b, (42, 34, 157), (54, 36, 159)), lamp(b, (104, 34, 157), (116, 36, 159))
    # operator's cab on the west beam
    b.box((3, 12, 58), (23, 32, 88), fill("char", .1) + bolts(y=2, pitch=6) + door(4, 3, 10, 16))
    b.box((2, 32, 56), (24, 52, 90), fill("char", .4) + Paint(glazed()), up=fill("yellow", .4))
    b.box((1, 52, 55), (25, 55, 91), fill("yellow", 0), up=worn("yellow", .5, seed=9) + bolts(y=2, pitch=6) + pool(12, 18, 24, 1.1))
    handrail(b, (156, 12, 40), (157, 29, 120)), handrail(b, (2, 12, 92), (3, 29, 122))
    ladder_at(b, (108, 20, 135), (116, 48, 136)) if False else None
    k = m.part("cutter", anim=anim("spin", (A[0], 0, A[1]), (0, 1, 0), "work", scale=90))
    k.box((A[0] - 47, 23, A[1] - 47), (A[0] + 47, 24, A[1] + 47), cutter(46.5), only=("up", "down"), solid=False)
    vcyl(k, A, 45, 5, 22, Paint(lambda f: [f.set(x, y, T("steel", 1.2 if (x + y) % 12 < 2 else -.6 if (x + y) % 12 < 6 else -2.2)) for y in range(f.h) for x in range(f.w)] and None))
    cone(k, A, 20, 10, 24, 44, fill("char", .5) + vseam(*range(0, 160, 20)) + bolts(y=16, pitch=5), 8)
    vcyl(k, A, 10, 42, 135, Paint(lambda f: [f.set(x, y, T("steel", (.9 if x % 8 < 2 else -.4) - (1.8 if y % 24 < 2 else 0)) if (y + x) % 48 > 6 else T("yellow", .2)) for y in range(f.h) for x in range(f.w)] and None), n=8, rim=False)
    return m


def models():
    return [drill()]
