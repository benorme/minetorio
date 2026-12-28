"""Heat exchanger: a horizontal shell-and-tube steam generator, skid-mounted.

The heat pipe's copper comes in at the middle of the south side, turns up and
over into a bolted nozzle. Water enters one channel head and leaves the other.
Steam rises through a row of five risers into a header and falls to the north."""
import math
import sys
from pathlib import Path
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, arrow, bars, bolts, box, door, fan, fill, frame, h01, hseam, light, noise, plate, pocket, readout, ribs, shade, text, vseam
from shapes import _cross, _dot, hcyl, ladder_at, lug, round_cap, sheet, vcyl

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "fp-pipe-c"))
import pipe as fluid                                             # noqa: E402  the approved round pipe, for its clamps
import heatpipe as heat                                          # noqa: E402

painters.ERA["heat-exchanger"] = painters.LATE
CY, CZ = 36, 33


class Shift:
    """Draws a one-tile drawing's boxes somewhere else in a larger model."""

    def __init__(self, p, dx, dz):
        self.p, self.d = p, (dx, 0, dz)

    def box(self, lo, hi, paint, rot=None, **kw):
        mv = lambda q: tuple(a + b for a, b in zip(q, self.d))   # noqa: E731
        return self.p.box(mv(lo), mv(hi), paint, rot=rot and (rot[0], rot[1], mv(rot[2])), **kw)


def disc(b, x, r, d, paint):
    """A flat round face across the shell's axis, one quad."""
    q = b.box((x, CY - r, CZ - r), (x + 1, CY + r, CZ + r), None, solid=False, **{d: round_cap(paint, r + .6, 16)})
    q.facet = "lrtb"


def bolt_ring(n, r, d=1.6):
    def fn(f):
        for k in range(n):
            a = math.tau * (k + .5) / n
            x, y = int(f.w / 2 + r * math.cos(a)), int(f.h / 2 + r * math.sin(a))
            add(f, x, y, d), add(f, x, y + 1, -1.2)
    return Paint(fn)


def circle_line(r, d=-1.2, w=1):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2)
                if r - w <= q < r:
                    add(f, x, y, d)
    return Paint(fn)


def elbow(b, x, c, rad, r, tone, segs=3):
    """An eight-sided pipe bend in the north-south plane, from level (coming
    from the south) to hanging. `c` is the turning point (y, z)."""
    step = math.pi / 2 / segs
    w = round(2 * r * math.tan(math.pi / 8) + .2)
    for i in range(segs):
        th = (i + .5) * step
        e, t = (0, math.cos(th), -math.sin(th)), (0, -math.sin(th), -math.cos(th))      # outward, and along the pipe
        C = [x, c[0] + e[1] * rad, c[1] + e[2] * rad]
        for k in range(8):
            ph = math.pi * k / 4
            n = [e[q] * math.cos(ph) + (math.sin(ph) if q == 0 else 0) for q in range(3)]
            u = _cross(n, t)
            half = lambda v: (rad + r * math.cos(ph) + v * _dot(u, e)) * math.tan(step / 2)      # noqa: E731, B023

            def fn(f, half=half, i=i):
                for j in range(f.h):
                    h = half(f.h / 2 - j - .5)
                    for q in range(f.w):
                        a = q + .5 - f.w / 2
                        if abs(a) <= h + .95:
                            f.set(q, j, T(*tone(a, i)))
            L = max(1, math.ceil(2 * max(half(-w / 2), half(w / 2)) + 1.6))
            sheet(b, [C[q] + n[q] * (r - .5) for q in range(3)], t, u, L, w, Paint(fn))
    b.box((x - 4, c[0] + rad - 6, c[1] - rad - 4), (x + 4, c[0] + rad + 3, c[1]), None)


def heat_block(b, c):
    """The four bars turn up the shell's flank and over into the nozzle."""
    X0, X1, Z0, Z1, TOP = 48 - heat.HW, 48 + heat.HW, 46, 61, 50
    lo, hi = (X0, 5, Z0), (X1, TOP, Z1)
    seam = lambda z, y: 11 <= y < 13 and z >= 53 or 53 <= z < 55 and 11 <= y < 44 or 42 <= y < 44 and z < 55       # noqa: E731

    def side(z, y):
        if seam(z, y):
            return None
        near = seam(z, y - 1), seam(z, y + 1), seam(z + 1, y), seam(z - 1, y)
        d = .5 if near[0] else -1.2 if near[1] else -.6 if near[2] else .3 if near[3] else 0
        d += 1.2 if y == TOP - 1 else .9 if z == Z1 - 1 else 0
        return T(heat.CU, d - max(0, noise(z, y, 8, 4) - .5) * 1.4)
    q = b.box(lo, hi, None, solid=False, up=heat.plan(lo, lambda x, z: heat.bar_top(z, x - 48)),
              south=heat.wall(lo, hi, "south", lambda x, y: heat.bar_top(y, x + .5 - 48)),
              east=heat.wall(lo, hi, "east", side), west=heat.wall(lo, hi, "west", side))
    q.clean = True
    b.box((X0 + 2, 5, Z0), (X1 - 2, TOP - 3, Z1 - 3), None)
    lo, hi = (44, 19, Z1 - 3), (52, TOP - 1, Z1 - 2)
    c.box(lo, hi, None, south=heat.wall(lo, hi, "south", lambda x, y: heat.hot(y, x + .5 - 48)), solid=False, glow=True)
    lo, hi = (44, TOP - 3, Z0), (52, TOP - 2, Z1 - 1)
    c.box(lo, hi, None, up=heat.plan(lo, lambda x, z: heat.hot(z, x - 48)), solid=False, glow=True)
    lo, hi = (X0 + 1, 10, Z0), (X1 - 1, 45, Z1 - 1)
    glow = lambda z, y: heat.hot(y + z, 0 if seam(z, y) else 1.4, 1.2)             # noqa: E731
    c.box(lo, hi, None, east=heat.wall(lo, hi, "east", glow), west=heat.wall(lo, hi, "west", glow), solid=False, glow=True)
    for y in (23, 28, 33, 38):
        q = b.box((X0 - 3, y, 48), (X1 + 3, y + 2, 58), None, up=fill(heat.CU, .3), side=heat.FIN, solid=False)
        q.clean, q.facet = True, "lrtb"
    heat.splice(Shift(b, 32, 32), Shift(c, 32, 32), "z", False)


def exchanger():
    m = Model("heat-exchanger", (3, 2), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    ol = lambda d=.1: fill("kiosk", d)                           # noqa: E731
    gr = lambda d=.6: fill("graphite", d)                        # noqa: E731
    # skid: a graphite bed with two bays; the heat pipe comes in between them
    def web(f):
        fill("graphite", .9)(f)
        for x in range(f.w):
            add(f, x, 0, 1.2), add(f, x, 1, -.8), add(f, x, f.h - 1, .5)
    web = Paint(web)
    deck = gr(1.0) + frame("graphite", 1.6, 1)
    b.box((14, 0, 8), (82, 8, 44), web, up=deck, north=web + pocket(6, -17, y=2, h=4, c="kiosk"))
    for x in (14, 60):
        b.box((x, 0, 44), (x + 22, 8, 60), web, up=deck, south=web + pocket(5, y=2, h=4, c="kiosk"))
    for x in (22, 68):                                           # saddles
        b.box((x, 8, 16), (x + 6, 27, 50), gr(1.2) + ribs(10, 2, .7), east=gr(1.2) + ribs(10, 2, .7), west=gr(1.2) + ribs(10, 2, .7))
    # shell: clad in sheet, strapped every block
    def clad(a):
        k = a % 16
        return ("stainless", -1.7) if k in (0, 1) else ("kiosk", -.7 if k == 2 else .3)
    hcyl(b, "x", (CY, CZ), 20, 16, 80, clad, n=16)
    # channel heads: body flange, channel, bolted cover; the water main bolts on below
    for s in (0, 1):
        at = lambda a, z: (a, z) if s == 0 else (96 - z, 96 - a)                   # noqa: E731
        out, inn = ("west", "east") if s == 0 else ("east", "west")
        hcyl(b, "x", (CY, CZ), 25, *at(12, 16), lambda a: ("char", 1.4 if a in (0, 3) else -.4 if a in (1, 2) else .8), n=16)
        fl = fill("char", .9) + bolt_ring(24, 22.5)
        disc(b, at(12, 13)[0], 25, out, fl), disc(b, at(15, 16)[0], 25, inn, fl)
        hcyl(b, "x", (CY, CZ), 20, *at(5, 12), lambda a: ("kiosk", .3), n=16)
        cover = ol(.25) + circle_line(20.4, .8) + bolt_ring(16, 17.5) + circle_line(14.5) + circle_line(13.5, .5)
        cover += text("HX", 16, 13) + text("21T", 14, 21) if s else text("HX", 16, 13) + text("21T", 14, 21)
        disc(b, at(5, 6)[0], 20, out, cover)
        cast = ol(.1) + bolts(y=2, pitch=5) + bolts(x=1, pitch=5, start=6) + bolts(x=-2, pitch=5, start=6)
        lo, hi = at(3, 14)
        b.box((lo, 0, 37), (hi, 27, 59), cast, up=ol(.5) + bolts(y=-3, pitch=4),
              south=ol(.1) + shade(2, 3, 7, 19, -.5) + text("H", 4, 4) + text("2", 4, 10) + text("O", 4, 16))
        fluid.clamp(Shift(b, 64 * s, 32), "x", *((0, 3) if s == 0 else (29, 32)), (-1,) if s == 0 else (1,), (4, 2))
    # steam: five risers, the header, the main down the north side
    st = lambda d=-.6: fill("stainless", d)                      # noqa: E731
    for x in (24, 36, 48, 60, 72):
        vcyl(b, (x, CZ), 5, 54, 72, st(-.8) + hseam(4), n=8)
        b.box((x - 7, 54, CZ - 7), (x + 7, 58, CZ + 7), fill("char", .9), up=fill("char", 1.2) + bolts(y=1, pitch=4), solid=False)
    hcyl(b, "x", (75, CZ), 7, 16, 80, lambda a: ("stainless", -1.6 if a % 16 in (0, 15) else -.2), n=8)
    for x, d in ((16, "west"), (79, "east")):
        b.box((x, 68, CZ - 7), (x + 1, 82, CZ + 7), None, solid=False, **{d: round_cap(st(-.6) + circle_line(5), 7, 8)}).facet = "lrtb"
    steam = lambda a, i=0: ("stainless", -.3 - .5 * (i == 1))       # noqa: E731
    hcyl(b, "z", (75, 48), 7, 20, 28, lambda a: ("stainless", -.3), n=8)
    elbow(b, 48, (64, 20), 11, 7, steam)
    vcyl(b, (48, 9), 7, 22, 64, st(-.4) + hseam(6, 28), n=8)
    b.box((38, 1, 3), (58, 23, 18), fill("char", .6) + bolts(y=1, pitch=4) + bolts(x=1, pitch=4) + bolts(x=-2, pitch=4), up=fill("char", .9))
    fluid.clamp(Shift(b, 32, 0), "z", 0, 3, (-1,), (4, 2))
    b.box((40, 42, 1), (56, 54, 17), fill("char", .8) + bolts(y=1, pitch=4) + bolts(y=-3, pitch=4), up=fill("char", 1.1))     # stop valve and its actuator
    b.box((56, 43, 4), (68, 53, 14), ol(.3) + frame("kiosk", .8, 1), north=ol(.3) + frame("kiosk", .8, 1) + light(2, 3, 2, 2, "go", 0), up=ol(.6))
    # heat
    b.box((33, 16, 44), (63, 55, 54), ol(.2) + bolts(y=1, pitch=4) + bolts(x=1, pitch=4) + bolts(x=-2, pitch=4), up=ol(.5) + bolts(y=-2, pitch=4))
    heat_block(b, m.part("core"))
    b.box((38, 72, 40), (57, 78, 41), None, south=text("STEAM", 0, 0, "ink", 0), solid=False).raw = True       # stencilled on the lagging
    # safety valves on the header, a ladder up the north side
    for x in (62, 72):
        b.box((x - 3, 81, CZ - 3), (x + 3, 87, CZ + 3), fill("char", .8) + bolts(y=1, pitch=3), up=fill("char", 1.1))
        b.box((x - 2, 87, CZ - 2), (x + 2, 93, CZ + 2), fill("steel", -.4) + hseam(2), up=fill("steel", .2))
    ladder_at(b, (18, 8, 8), (27, 60, 9), "char", 1.6)
    # local panel, level glass
    b.box((16, 8, 50), (32, 34, 60), ol(.2), south=ol(.2) + door(1, 1, 14, 24) + Paint(lambda f: [f.px[3 + j].__setitem__(slice(4, 12), r) for j, r in enumerate(readout(2)(painters.Face(8, 5, pal=f.pal)).px)] and None) + bars(2, -4, -4, 2, 6), up=ol(.6))
    b.box((65, 28, 50), (70, 54, 55), fill("char", .8), south=fill("char", .8) + light(2, 3, 1, 20, "cold", 5) + light(2, 3, 1, 8, "cold", 2), up=fill("char", 1.1))
    # circulating pump: a canned motor with its fan on top
    vcyl(b, (74, 55), 5, 8, 32, fill("char", .8) + painters.slots((.5, -.8), "v") + hseam(16), fill("char", .3), n=8)
    r = m.part("fan", anim=anim("spin", (74, 33, 55), (0, 1, 0), "work", scale=360))
    r.box((70, 33, 51), (78, 34, 59), None, up=fan("steel", 0, 4), solid=False)
    for x in (18, 76):
        lug(b, x, 56, CZ - 12, "z", "char", 1.4, 8), lug(b, x, 56, CZ + 12, "z", "char", 1.4, 8)
    return m


def models():
    return [exchanger()]
