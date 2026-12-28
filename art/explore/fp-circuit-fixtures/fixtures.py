"""Four small fixtures wired into control circuits: a caged jar lamp, an air-break
switch, a four-horn loudspeaker and a hooded status display.

The small three share one finish, cream enamel over graphite castings; the switch
is power plant and wears olive. States by shape code: lamp 0 lit, 1 dark; switch
0 open, 1 closed. Everything else about them is the same in both."""
import math
import painters
from kit import Model
from kit.paint import Paint, flip
from painters import (T, bolts, box, chequer, door, fill, frame, grate, hazard, hseam, light, louvre, pocket, porcelain, run, shade, slots, text, vseam)
from shapes import _cross, bar, lug, round_cap, sheet, skid, strut, vcyl
from shapes import pipe as run_pipe

C, SIDES = (16, 16), ("north", "south", "east", "west")
CREAM = lambda d=0: fill("cream", d)                             # noqa: E731
GRAPH = lambda d=.6: fill("graphite", d)                         # noqa: E731
CHAR = lambda d=0: fill("char", d)                               # noqa: E731
KIOSK = lambda d=.1: fill("kiosk", d)                            # noqa: E731


def cutout(rows_fn, paint):
    """Keep only the texels where rows_fn(x, y, w, h) is true."""
    def fn(f):
        paint(f)
        for y in range(f.h):
            for x in range(f.w):
                if not rows_fn(x, y, f.w, f.h):
                    f.set(x, y, None)
    return Paint(fn)


# ---- the lamp ----------------------------------------------------------------------
def lamp():
    m = Model("small-lamp", (1, 1), "lit", res=32, contact=0)
    b = m.part("body")
    # a cast ballast foot on four toes, cut from one box
    toe = cutout(lambda x, y, w, h: y < h - 3 or x < 6 or x >= w - 6, CHAR(.7) + shade(0, 0, 40, 1, .8) + shade(0, 1, 40, 1, -.8))
    b.box((5, 0, 5), (27, 6, 27), toe, up=CHAR(1) + frame("char", 1.3, 2) + bolts(y=3, pitch=15, start=3) + bolts(y=-5, pitch=15, start=3))
    b.box((11, 6, 11), (21, 15, 21), fill("galv", .9) + slots((.9, .3, -1.5)) + box(None, 4, 4, 5, "char", 2) + box(None, 5, 2, 2, "galv", 2), up=None)
    # enamelled pan, jar, guard
    vcyl(b, C, 12, 15, 17, CREAM(.9), CREAM(1.7) + shade(5, 5, 14, 14, .6), n=8, rim=False)
    plain = Paint(lambda f: f.rect(0, 0, f.w, f.h, ("lens", 3)))
    dark = fill("glass", 1) + Paint(lambda f: [f.set(x, y, T("glass", 2)) for y in range(f.h) for x in range(f.w) if f.w > 20 and x % 6 == 2] and None)
    for k, (p, glow) in enumerate(((plain, True), (dark, False))):
        q = m.part("lens@%d" % k, shapes=[k])
        vcyl(q, C, 6, 17, 30, p, p, n=8, rim=False)
        for x in q.boxes:
            x.glow = glow

    def rods(x, y, w, h):
        """Three hoops, and a rod wrapped round every other corner."""
        i, c = divmod(x, 6)
        return y in (0, h - 1, h // 2) or c == (0 if i % 2 else 5)
    ring = cutout(lambda x, y, w, h: math.hypot(x + .5 - 7, y + .5 - 7) > 5.6 or x in (6, 7) or y in (6, 7), fill("steel", .7))
    vcyl(b, C, 7, 17, 32, cutout(rods, fill("steel", .4)), ring, n=8, rim=False)
    return m


# ---- the loudspeaker ---------------------------------------------------------------
def sun(n):
    """(how light a face with this normal should be, how light the game draws it)."""
    a = [abs(c) for c in n]
    want = n[0] ** 2 * .6 + n[2] ** 2 * .8 + n[1] ** 2 * (1 if n[1] > 0 else .5)
    return want, (1 if n[1] > 0 else .5) if a[1] >= max(a[0], a[2]) - 1e-6 else .8 if a[2] >= a[0] - 1e-6 else .6


def bell(b, c, axis, r0, r1, a0, a1, out, inn, n=8):
    """A flared horn lying along `axis`, from radius r0 at a0 to r1 at a1 from c.
    `out` and `inn` give (material, tone) for a row, counted from the mouth. The gores
    meet in a texel's saw-tooth, so both sides of a joint are painted equally light."""
    up = (0, 1, 0)
    e1 = _cross(up, axis)
    L, k = math.hypot(a1 - a0, r1 - r0), math.tan(math.pi / n)
    w, h = math.ceil(2 * r1 * k + .4), round(L + .4)
    gores = []
    for i in range(n):
        a = math.tau * i / n
        e = [math.cos(a) * e1[j] + math.sin(a) * up[j] for j in range(3)]
        t = [-math.sin(a) * e1[j] + math.cos(a) * up[j] for j in range(3)]
        u = [(e[j] * (r1 - r0) + axis[j] * (a1 - a0)) / L for j in range(3)]
        gores.append((e, t, u, _cross(t, u)))
    for i, (e, t, u, nn) in enumerate(gores):
        rm = (r0 + r1) / 2
        mid = [c[j] + axis[j] * (a0 + a1) / 2 + e[j] * rm - nn[j] * .5 for j in range(3)]

        def cut(row, sign, i=i):
            lights = [sun([sign * v for v in gores[(i + d) % n][3]]) for d in (-1, 0, 1)]
            if sign < 0:                                         # from inside, the next gore lies to the left
                lights.reverse()
            want, got = lights[1]

            def fn(f):
                for y in range(f.h):
                    half = (rm + (f.h / 2 - y - .5) * (r1 - r0) / L) * k + (.2 if y < 2 else .6)
                    m, d = row(y)
                    for x in range(f.w):
                        q = x + .5 - f.w / 2
                        if abs(q) <= half:
                            goal = want if abs(q) < half - 1.7 else math.sqrt(want * lights[0 if q < 0 else 2][0])
                            f.set(x, y, T(m, d + math.log(goal / got) / math.log(1.24)))
            return Paint(fn)
        # two sheets back to back on one plane: seen edge on, a single thick one would show a gap
        sheet(b, mid, t, u, w, h, cut(out, 1), raw=True)
        sheet(b, [q + v for q, v in zip(mid, nn)], t, u, w, h, None, cut(inn, -1), raw=True)


def speaker():
    m = Model("programmable-speaker", (1, 1), "none", res=32, contact=0)
    b = m.part("body")
    # two crossed channel feet on the diagonals, and the plate gussets that stand on them
    foot = CHAR(.2) + shade(0, 0, 60, 1, .8)
    for a in (45, -45):
        b.box((-3, 0, 14), (35, 3, 18), foot, up=CHAR(.4) + box(0, 0, 5, 4, "cream", .6) + box(-1, 0, 5, 4, "cream", .6) + box(2, 1, 1, 2, "ink") + box(-3, 1, 1, 2, "ink"), only=("up", *SIDES), rot=("y", a, (16, 0, 16)))
        gus = cutout(lambda x, y, w, h: abs(abs(x + .5 - w / 2) - 2 - 13 * y / h) < 1.6 or (y == 12 and abs(x + .5 - w / 2) < 9), CHAR(.6))
        b.box((0, 3, 15), (32, 25, 16), None, north=gus, south=gus, solid=False, rot=("y", a, (16, 0, 16)))
    b.box((14, 3, 14), (18, 60, 18), fill("galv", -.6) + hseam(20, 44), only=SIDES)
    jb = GRAPH(1.2) + door(1, 1, 10, 12, handle=False)
    b.box((10, 16, 18), (22, 30, 24), jb, south=jb + text("PA", 3, 4, "cream", .5) + light(8, 11, 1, 1, "go", 0), up=CREAM(.4))

    out = lambda y: ("cream", 1.8 if y == 0 else .3 if y == 1 else 1.1 - .05 * y)                      # noqa: E731
    inn = lambda y: ("cream", .9) if y == 0 else ("char", -1.2 if y < 5 else -2)                       # noqa: E731
    throat = GRAPH(.6) + box(1, 1, 6, 6, "ink", 0) + box(3, 3, 2, 2, "steel", -.5)
    hub = GRAPH(1)
    for y, axes in ((41, ((0, 0, 1), (0, 0, -1))), (58, ((1, 0, 0), (-1, 0, 0)))):
        ends = ("north", "south") if axes[0][2] else ("east", "west")
        b.box((12, y - 4, 12), (20, y + 4, 20), hub, up=hub + frame("graphite", 1.6, 1) + box(None, None, 2, 2, "steel", 0), **{d: throat for d in ends})
        for ax in axes:
            bell(b, (16, y, 16), ax, 3, 9, 4, 15, out, inn)
    return m


# ---- the display --------------------------------------------------------------------
SCREEN = (6, 20, 26, 36)                                         # x0, y0, x1, y1 on the plane z = 21, facing south


def sample(f):
    """What the game might draw: an icon and a word."""
    icon = ("....#....", "...###...", "...#.#...", "..##.##..", "..##.##..", ".#######.", ".###.###.", "#########")
    for j, r in enumerate(icon):
        for i, c in enumerate(r):
            if c == "#":
                f.set(5 + i, 1 + j, ("amber", 0, 1))
    x = 2
    for c in "COAL":
        for j, r in enumerate(painters._G[c]):
            for i, q in enumerate(r):
                if q == "#":
                    f.set(x + i, 10 + j, ("cold", 6, 1))
        x += 4


def display():
    m = Model("display-panel", (1, 1), "none", res=32, contact=0)
    b = m.part("body")
    for x0 in (3, 24):
        b.box((x0, 0, 3), (x0 + 5, 3, 29), CHAR(.2) + shade(0, 0, 40, 1, .8), up=CHAR(.4) + bolts(y=1, pitch=30) + bolts(y=-3, pitch=30))
        b.box((x0 + 1, 3, 13), (x0 + 4, 16, 18), CHAR(.5))
        gus = cutout(lambda x, y, w, h: abs(abs(x + .5 - w / 2) - 1 - 9 * y / h) < 1.6, CHAR(.6))
        b.box((x0 + 2, 3, 5), (x0 + 3, 15, 27), None, east=gus, west=gus, solid=False)
    g = GRAPH(1)
    back = g + door(5, 4, 16, 17, vent=6) + text("D3", -9, 4, "cream", .3)
    b.box((2, 16, 11), (30, 40, 20), g, north=back, east=g + louvre(2, 5, 5, 12), west=g + louvre(2, 5, 5, 12))
    b.box((2, 16, 20), (30, 20, 24), CREAM(0) + shade(0, 0, 28, 1, .5) + box(4, 1, 2, 2, "valve", 0) + box(8, 1, 2, 2, "yellow", .5) + box(12, 1, 2, 2, "green", .5) + box(-4, 1, 6, 2, "char", 0), up=CREAM(-.2), down=CHAR(-1)).clean = True
    for x0, x1 in ((2, 6), (26, 30)):
        b.box((x0, 20, 20), (x1, 36, 24), CREAM(.3), south=CREAM(.3) + bolts(x=1, pitch=12, start=1)).clean = True
    b.box((1, 36, 20), (31, 40, 24), CREAM(.3)).clean = True
    b.box((1, 40, 10), (31, 42, 29), CREAM(.5), up=CREAM(.9) + hseam(10) + bolts(y=2, pitch=6) + bolts(y=-3, pitch=6), down=CHAR(-1))
    for x in (1, 29):                                            # the hood's cheeks
        b.box((x, 33, 24), (x + 2, 40, 28), CREAM(.2), down=CHAR(-.5)).clean = True
    lug(b, 7, 42, 14, "x", "char", 1.2), lug(b, 25, 42, 14, "x", "char", 1.2)
    run_pipe(b, [(16, 23, 9), (16, 2, 9)], 2, "rubber", 1.6)      # the control cable, down the back and off along the ground
    b.box((14, 21, 8), (19, 26, 11), fill("steel", -.8))
    x0, y0, x1, y1 = SCREEN
    m.part("screen").box((x0, y0, 20), (x1, y1, 21), None, south=Paint(lambda f: f.rect(0, 0, f.w, f.h, ("cold", 2))), glow=True)
    m.part("sample").box((x0, y0, 21), (x1, y1, 22), None, south=Paint(sample), solid=False)
    m.attach = {"screen": [x0, y0, 21]}
    return m


# ---- the switch ----------------------------------------------------------------------
HINGE = (50, 64)                                                 # x, y the blade turns about; its axis runs north and south
OPEN = 76


def stack(b, x, z, y0, h, sheds=3, r=5):
    """A post insulator with real sheds."""
    vcyl(b, (x, z), r, y0, y0 + h, fill("porcelain", -.4), None, n=8)
    for k in range(sheds):
        y = y0 + 2 + round(k * (h - 5) / max(1, sheds - 1))
        vcyl(b, (x, z), r + 2, y, y + 2, fill("porcelain", .8), fill("porcelain", 1.4), n=8, rim=False)
        b.box((x - r - 2, y, z - r - 2), (x + r + 2, y + 1, z + r + 2), None, down=round_cap(fill("porcelain", -.6), r + 2.2, 8), solid=False).facet = "lrtb"


def sheen(d=0, tones=(-.7, 1.3, 1.3, .3, -.5, -1.2)):
    """Copper bar: one bright streak along its length, dark at its edges."""
    def fn(f):
        n = min(f.w, f.h)
        for y in range(f.h):
            for x in range(f.w):
                k = x if f.w < f.h else y
                f.set(x, y, T("copper", d + tones[k * len(tones) // n]))
    return Paint(fn)


def glyph(s):
    """I or O on a plate, big enough to read across a yard."""
    def fn(f):
        on = s == "I"
        f.rect(0, 0, f.w, f.h, ("sodium", 1, 1) if on else T("ink", 0))
        t = T("ink", 0) if on else T("cream", 1)
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x + .5 - f.w / 2, y + .5 - f.h / 2
                if (abs(dx) < 1.1 and abs(dy) < 4.1) if on else 2.4 < math.hypot(dx, dy) < 4.3:
                    f.set(x, y, t)
                if min(x, y, f.w - 1 - x, f.h - 1 - y) == 0:
                    f.set(x, y, T("steel", -.6))
    return Paint(fn)


def switch():
    m = Model("power-switch", (2, 2), "closed", res=32, contact=0)
    m.attach = {"wire_west": [6, 78, 32], "wire_east": [58, 78, 32], "blade_pivot": [HINGE[0], HINGE[1], 32]}
    b = m.part("body")
    # two runners, an A-frame on each, a girder between the A-frames
    for x0 in (5, 47):
        skid(b, (x0, 3), (x0 + 12, 61), 0, 6, "char", up=CHAR(.3) + chequer() + hazard(0, 0, 12, 5) + hazard(0, -1, 12, 5), ew=pocket(14, -24, y=2, w=9, h=2, c="kiosk"))
        for z, s in ((12, 1), (52, -1)):
            strut(b, "x", (x0 + 3, x0 + 9), (5, z), (36, z + 16 * s), KIOSK() + bolts(y=2, pitch=3, start=1) + bolts(y=-4, pitch=3, start=1), 5)
        b.box((x0 + 4, 17, 17), (x0 + 8, 20, 47), KIOSK(-.3))
    beam = KIOSK() + shade(0, 0, 60, 1, .8) + shade(0, 1, 60, 1, -.9) + shade(0, -1, 60, 1, .4) + bolts(y=3, pitch=6)
    b.box((3, 35, 25), (61, 42, 39), beam, north=beam + run(12, 2, 5) + run(41, 2, 5), south=beam + run(20, 2, 5), up=KIOSK(.2) + bolts(y=1, pitch=6) + bolts(y=-3, pitch=6) + hseam(6), down=KIOSK(-.6))
    # the operating mechanism hangs in the middle, the same from north and south
    b.box((17, 3, 25), (47, 6, 39), CHAR(.2), up=grate())
    k = KIOSK(.3)
    face = k + door(1, 2, 16, 22) + text("6KV", 4, 16)
    b.box((17, 6, 23), (35, 33, 41), k, north=face, south=face, east=k + vseam(8), west=k + vseam(8), up=KIOSK(.5) + frame("kiosk", .7, 1))
    # a pipe runs up from the hand lever and turns the thin insulator, which lifts the blade
    b.box((38, 6, 31), (41, 35, 34), fill("galv", 0) + bolts(y=5, pitch=2, start=1))
    b.box((36, 24, 29), (43, 27, 36), KIOSK(.4)), b.box((34, 24, 31), (36, 27, 34), KIOSK(0))
    # insulators: the jaw's, the hinge's, and the thin one that turns to lift the blade
    stack(b, 13, 32, 42, 16), stack(b, 52, 32, 42, 16)
    vcyl(b, (39, 32), 3, 42, 57, porcelain(), n=8), b.box((36, 56, 29), (42, 58, 35), fill("alu", -.4))
    alu = fill("alu", -.2)
    b.box((3, 58, 28), (18, 61, 36), alu + bolts(y=1, pitch=4), up=alu)
    b.box((46, 58, 28), (61, 61, 36), alu + bolts(y=1, pitch=4), up=alu)
    for z in (27, 35):                                           # jaw fingers, hinge cheeks
        b.box((9, 61, z), (16, 68, z + 2), sheen(.4), up=fill("copper", 2)).clean = True
        b.box((46, 61, z), (54, 68, z + 2), alu, north=alu + box(3, 2, 3, 3, "steel", 1), south=alu + box(3, 2, 3, 3, "steel", 1))
    for x in (4, 56):                                            # the two networks' wires land here
        b.box((x, 61, 30), (x + 4, 78, 34), sheen(.7), up=fill("copper", 2.4)).clean = True
        b.box((x - 1, 72, 29), (x + 5, 75, 35), fill("steel", .6) + bolts(y=1, pitch=2, start=1), up=fill("steel", 1)).clean = True
    for x in (19, 45):
        lug(b, x, 42, 26), lug(b, x, 42, 36)
    cop = sheen(.8) + box(0, 0, 8, 5, "steel", .9) + box(11, 1, 1, 1, "steel", 1) + box(11, 3, 1, 1, "steel", 1) + box(22, 1, 1, 1, "steel", 1) + box(22, 3, 1, 1, "steel", 1)     # its tip is silvered
    for c, ang in ((0, OPEN), (1, 0)):
        q = m.part("blade@%d" % c, shapes=[c])
        with q.rotated("z", -ang, (HINGE[0], HINGE[1], 32)):
            for z in (29, 33):
                x = q.box((9, 62, z), (53, 67, z + 2), sheen(.8), north=flip(cop), south=cop, up=sheen(1.6) + box(0, 0, 8, 2, "steel", 1.4))
                x.clean = True
            q.box((8, 63, 31), (18, 66, 33), fill("steel", .8))
            q.box((30, 63, 31), (34, 66, 33), fill("steel", -.5))
        lit = c == 1
        f = m.part("flag@%d" % c, shapes=[c])
        gl = glyph("OI"[c])
        f.box((20, 20, 41), (32, 32, 42), None, south=gl), f.box((20, 20, 22), (32, 32, 23), None, north=gl)
        p1 = (46, 72, 32) if c == 0 else (39, 63, 32)            # the push rod, and the lever that works it
        bar(q, (39, 57, 32), p1, fill("steel", .2), 2)
        lo, hi = ((38, 17, 34), (41, 20, 48)) if c else ((41, 17, 31), (50, 20, 34))
        q.box(lo, hi, fill("valve", 1))
        for z in (26, 35):
            f.box((26, 42, z), (31, 47, z + 3), Paint(lambda f, t=("sodium", 1) if lit else ("glass", 1): f.rect(0, 0, f.w, f.h, t)), glow=lit)
    return m


def models():
    return [lamp(), switch(), speaker(), display()]
