"""Steel furnace, variation C: a sawmill's plate refuse burner with a box stove's
doors. The stone furnace's steep pyramid remade in ribbed steel: one unbroken
taper from skid to throat with clean welded corners, a glazed stove door on
every side, the plate blued by its own heat toward the open top."""
import math
import painters
import palette
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bolts, chequer, fill, h01, hseam, noise, pocket, run, shade, smudge, text)
from shapes import cone, lug, sheet, skid

METALS = {"blacked": "#41474d", "blued": "#3b4757", "purpled": "#473c46", "strawed": "#5f5039"}
painters.METAL.update(METALS)
painters.PALETTE = palette.make(metals=METALS)  # so that its T() knows the tempered steels

C = (32, 32)
Y0, Y1, R0, R1 = 7, 78, 24.7, 12.7             # the taper: half widths at foot and throat


def half(y):
    return R0 + (R1 - R0) * (y - Y0) / (Y1 - Y0)


def turned(k, x, y, d):
    """A place on side k (south, east, north, west): x across as seen from
    outside, 32 in the middle; d out from the centre."""
    return ((x, y, 32 + d), (32 + d, y, 64 - x), (64 - x, y, 32 - d), (32 - d, y, x))[k]


SIDE = ("south", "east", "north", "west")


def put(p, k, lo, hi, paint, front=None, up=None, flank=None, **kw):
    a, b = turned(k, *lo), turned(k, *hi)
    f = {SIDE[k]: front or paint, SIDE[(k + 1) % 4]: flank or paint, SIDE[(k + 3) % 4]: flank or paint}
    return p.box(tuple(map(min, a, b)), tuple(map(max, a, b)), None, up=up or paint, **f, **kw)


def hide(f):
    """Rolled plate, blacked, and tempered by heat toward the throat: straw,
    purple, blue, then grey where it is hottest. Long soft vertical sheen, and
    one bright band where the plate catches the sky."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            t = 1 - y / f.h + .08 * (noise(x, y, 11, 4) - .5) + .03 * (h01(x, y, 6) - .5)
            m, d = ("steel", -.5) if t > .92 else ("blued", 1.0) if t > .82 else ("blued", .4) if t > .67 else \
                   ("purpled", .2) if t > .61 else ("strawed", -.3) if t > .56 else ("blacked", .6)
            d += 2.1 * (noise(x, y * .1, 5, 11) - .5) + 1.3 * max(0, 1 - abs(x + .5 - c + 3) / 4)
            f.set(x, y, T(m, d))


def flames(f):
    """Fire behind a mica pane: a white bed with dark coal on it, tongues above,
    soot in the upper corners, and the grille cast into the door."""
    for y in range(f.h):
        for x in range(f.w):
            tongue = noise(x, y * .35, 3, 15)
            v = y / (f.h - 1)
            k = .4 + 3.6 * v + 2.4 * (tongue - .5)
            if v > .72 and h01(x // 3, y // 2, 8) > .68:
                k -= 2
            if min(x, f.w - 1 - x) + y < 3:
                k = 0
            f.set(x, y, ("fire", max(0, min(4, int(k))), 1))
    for x in (5, 11):
        for y in range(f.h):
            f.set(x, y, T("char", -1))
    for x in range(f.w):
        f.set(x, 0, T("char", -2))


def draught(f):
    """A stove's spin draught: a turned disc with four air slots."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - c, y + .5 - c
            q = math.hypot(dx, dy)
            slot = 2 < q < c - 1.2 and min(abs(dx), abs(dy)) < 1
            f.set(x, y, None if q > c + .1 else T("ink", 0) if slot else T("steel", 1.4 if q < 1.5 else .7 if q > c - 1 and dy < 0 else -.4))


def coals(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = max(abs(x + .5 - c), abs(y + .5 - c)) / c
            k = 4.2 - 1.9 * r + 2.6 * (noise(x, y, 4, 8) - .5)
            f.set(x, y, ("fire", max(0, min(4, int(k))), 1))


def mirror(p):
    def fn(f):
        p(f)
        for r in f.px:
            r.reverse()
    return Paint(fn)


def fin(b, p, q, out, w, paint):
    """A plate w wide standing on the line p to q, pointing out."""
    d = [k - j for j, k in zip(p, q)]
    L = math.sqrt(sum(k * k for k in d))
    u = [k / L for k in d]
    e = sum(j * k for j, k in zip(out, u))
    t = [j - e * k for j, k in zip(out, u)]
    l = math.sqrt(sum(k * k for k in t))
    t = [k / l for k in t]
    M = [(p[k] + q[k]) / 2 + t[k] * w / 2 for k in range(3)]
    sheet(b, M, t, u, w, round(L), paint, mirror(paint))


def trimmed(f):
    """The shell's slanting borders are cut in whole texels: draw them back
    under the corner straps, whose edges are straight."""
    for y in range(f.h):
        e = R1 + (R0 - R1) * (y + .5) / f.h - 1.2
        for x in range(f.w):
            if abs(x + .5 - f.w / 2) > e:
                f.set(x, y, None)


def strap(b, k, s, w=4):
    """A flush welded strap down one border of side k: with its neighbour round
    the corner it closes the shell in one straight line."""
    p, q = (turned(k, 32 + s * (half(y) + .3), y, half(y) + .3) for y in (Y0, Y1))
    d = [j - i for i, j in zip(p, q)]
    L = math.sqrt(sum(i * i for i in d))
    u = [i / L for i in d]
    a = [i - j for i, j in zip(turned(k, 33, 0, 0), turned(k, 32, 0, 0))]     # across the side
    g = sum(i * j for i, j in zip(a, u))
    t = [i - g * j for i, j in zip(a, u)]
    l = math.sqrt(sum(i * i for i in t))
    t = [i / l for i in t]
    n = t[1] * u[2] - t[2] * u[1], t[2] * u[0] - t[0] * u[2], t[0] * u[1] - t[1] * u[0]
    sheet(b, [(p[i] + q[i]) / 2 - s * t[i] * w / 2 - n[i] * .5 for i in range(3)], t, u, w, round(L), Paint(hide))


def hoop(b, y, h, over, paint, up):
    r = round(half(y)) + over
    b.box((32 - r, y, 32 - r), (32 + r, y + h, 32 + r), paint, up=up, down=fill("char", -1.2))
    return r


def models():
    m = Model("steel-furnace", (2, 2), "none", res=32, contact=0, pose={"work": .4})
    b = m.part("body")
    ox = lambda d=.2: fill("oxide", d)                           # noqa: E731
    mark = pocket(7, -18, w=11, c="oxide")
    skid(b, (2, 2), (62, 62), 0, 7, "char", up=fill("char", .2) + chequer(),
         ns=mark, ew=mark)
    # the shell
    cone(b, C, R0, R1, Y0, Y1, lambda i: Paint(hide) + Paint(trimmed) + hseam(-49) + bars(2, 24, 25, 2, 7, 2), n=4)
    for y in range(Y0, Y1, 6):
        r = int(half(y + 6)) - 1
        b.box((32 - r, y, 32 - r), (32 + r, min(Y1, y + 6), 32 + r), None)
    # bolted joints between its sections
    hoop(b, 43, 3, 2, ox(0) + bolts(y=1, pitch=5), ox(0))
    hoop(b, 60, 3, 1, fill("char", .7) + bolts(y=1, pitch=5), fill("char", .8))
    for k in range(4):
        strap(b, k, -1), strap(b, k, 1)
        # stiffeners up the hood
        for s in (-1, 1):
            o = [a - c for a, c in zip(turned(k, 32, 0, 1), turned(k, 32, 0, 0))]
            fin(b, turned(k, 32 + s * 8, 44, half(44) - .3), turned(k, 32 + s * 5, Y1 - 1, half(Y1 - 1) - .3), o, 3, fill("blued", .9))
        # the stove front: ash box, one glazed door on its hinges, a canopy to keep the plate off it
        body = Paint(lambda f: [f.set(x, y, T("blacked", .2 + 1.8 * (noise(x, y * .15, 5, 23) - .5))) for y in range(f.h) for x in range(f.w)] and None)
        put(b, k, (19, 7, 14), (45, 39, 27), body, front=body + bolts(x=1, pitch=6) + bolts(x=-2, pitch=6) + text("9T", 0, 24, d=-.8), up=body)
        put(b, k, (17, 39, 14), (47, 42, 30), fill("blacked", .8) + bolts(y=1, pitch=5) + shade(0, 0, 60, 1, 1.2), up=fill("blacked", .5) + bolts(y=2, pitch=6) + bolts(y=-3, pitch=6), down=fill("char", -1))
        put(b, k, (23, 22, 26), (41, 36, 28), None, front=Paint(flames))
        rim = fill("steel", .3)
        for lo, hi in (((21, 36, 27), (43, 38, 30)), ((21, 20, 27), (43, 22, 30)), ((21, 22, 27), (23, 36, 30)), ((41, 22, 27), (43, 36, 30))):
            put(b, k, lo, hi, rim)
        put(b, k, (43, 26, 28), (45, 33, 31), fill("steel", 1.4))                                   # latch bar
        for y in (22, 33):
            put(b, k, (19, y, 27), (21, y + 3, 30), fill("char", .8))
        put(b, k, (18, 7, 27), (46, 8, 31), fill("steel", -.7), up=fill("steel", -.3) + smudge(14, 2, 10, 4, -1))
        dr = m.part("draught-%d" % k, anim=anim("spin", turned(k, 32, 14, 29), (0, 0, 1) if k % 2 == 0 else (1, 0, 0), "work", scale=225))
        put(dr, k, (27, 9, 28), (37, 19, 29), None, front=Paint(draught), solid=False)
    # throat
    c0, c1 = Y1, 88
    hoop(b, Y1 - 2, 3, 3, fill("char", .6) + bolts(y=1, pitch=4), fill("char", .7))
    glow = Paint(lambda f: [f.set(x, y, ("fire", 0 if y < 3 + 2 * h01(x // 2, 1, 3) else 1 if y < 6 else 2, 1)) for y in range(f.h) for x in range(f.w)] and None)
    for k in range(4):
        put(b, k, (19, c0, 10), (45, c1, 13), fill("blued", .6) + shade(0, 0, 40, 2, .5), **{SIDE[(k + 2) % 4]: glow})
    lip = Paint(lambda f: [f.rect(5, 5, f.w - 10, f.h - 10, T("steel", -.2)), f.rect(6, 6, f.w - 12, f.h - 12, None)] and None)
    b.box((16, c1 - 3, 16), (48, c1, 48), ox(.1) + bolts(y=1, pitch=4), solid=False, down=fill("char", -1),
          up=ox(-.1) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5) + bolts(x=1, pitch=5) + bolts(x=-2, pitch=5) + smudge(16, 16, 20, 20, -1) + lip)
    m.part("fire", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=1, rate=1, wave="tri")).box((20, 81, 20), (44, 82, 44), None, up=Paint(coals), solid=False)
    for x in (4, 58):
        for z in (4, 58):
            lug(b, x + (2 if x < 32 else -2), 7, z, "x", "char", 1.6)
    return [m]
