"""Radar: a trailer-mounted surveillance set. The trailer is jacked clear of
its tyres on two outrigger beams; the operators' shelter rides on it and the
antenna turns on the shelter's roof: a wide mesh reflector, curved both ways,
lit by a horn on a boom. The whole sweep stays inside the footprint."""
import math
from kit import Model, anim
from kit.paint import Paint
import painters
import palette
from painters import (T, add, bolts, box, chequer, door, fan, fill, frame, hazard, hseam, light, louvre, plate, planks, pocket, readout,
                      ribs, run, shade, slots, text, vseam)
from shapes import _cross, bar, boom, hcyl, jack, ladder_at, lamp, lug, pipe, round_cap, sheet, vcyl

PAINTS = {"drab": "#625a44"}                # field drab: paler and greyer than the drills' ochre, browner than the power olive
palette.PALETTE.ramps.setdefault("drab", palette.make(PAINTS).ramps["drab"])       # Field Plant's painters look tones up there
painters.PAINT.add("drab")                  # it chips and rusts like the other paints

d_ = lambda d=.1: fill("drab", d)           # noqa: E731

# ---- the reflector: x across, y up from its middle, z back from the vertex --------------
A, B, P = 47, 28, 2.7                       # half width, half height, how square the outline is
F4 = 128                                    # four times the focal length
MID_, BACK, TILT = 98, 63, math.radians(12)


def dish(x, y):
    """A point of the reflector, tipped back a little to look above the horizon."""
    z = -(x * x + y * y) / F4
    c, s = math.cos(TILT), math.sin(TILT)
    return 48 + x, MID_ + y * c - z * s, BACK + y * s + z * c


def net(cx, cy, w, h, front):
    """Woven mesh inside a tube rim, cut to the outline."""
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                x = cx + ((f.w / 2 - i - .5) if front else (i + .5 - f.w / 2))
                y = cy + f.h / 2 - j - .5
                v = (abs(x) / A) ** P + (abs(y) / B) ** P
                g = math.hypot(P * (abs(x) / A) ** (P - 1) / A, P * (abs(y) / B) ** (P - 1) / B) + 1e-6
                e = (1 - v) / g
                if e < 0:
                    f.set(i, j, None)
                elif e < 2.3:
                    f.set(i, j, T("drab", 2.3 if front else 1.1))
                elif round(y) % 3 == 0 or round(x) % 4 == 0:
                    f.set(i, j, T("galv", 1.4 if front else -.2))
                else:
                    f.set(i, j, None)
    return Paint(fn)


def reflector(h):
    cols, rows = 9, 3
    xs = [-A + 2 * A * k / cols for k in range(cols + 1)]
    ys = [-B + 2 * B * k / rows for k in range(rows + 1)]
    for x0, x1 in zip(xs, xs[1:]):
        for y0, y1 in zip(ys, ys[1:]):
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            a, b = dish(x0, cy), dish(x1, cy)
            t = [q - p for p, q in zip(a, b)]
            wide = math.hypot(*t)
            t = [k / wide for k in t]
            a, b = dish(cx, y0), dish(cx, y1)
            u = [q - p for p, q in zip(a, b)]
            high = math.hypot(*u)
            k = sum(p * q for p, q in zip(t, u))
            u = [q - k * p for p, q in zip(t, u)]
            n = math.hypot(*u)
            u = [q / n for q in u]
            c = [sum(q) / 4 for q in zip(dish(x0, cy), dish(x1, cy), dish(cx, y0), dish(cx, y1))]
            sheet(h, c, tuple(t), tuple(u), math.ceil(wide), math.ceil(high), net(cx, cy, wide, high, False), net(cx, cy, wide, high, True))


def back(x, y, off):
    p = dish(x, y)
    return p[0], p[1], p[2] + off


def scanner(m):
    h = m.part("scanner", anim=anim("spin", (48, 0, 48), (0, 1, 0), "work", scale=360))
    vcyl(h, (48, 48), 12, 60, 65, fill("char", .5) + bolts(y=1, pitch=4), fill("char", .3), n=8)
    g = d_() + hseam(5) + bolts(y=2, pitch=4)
    h.box((42, 65, 41), (54, 79, 58), g, up=d_(.3) + bolts(y=2, pitch=4), north=g + box(2, 7, 8, 5, "char", 0))
    h.box((44, 66, 58), (52, 108, 65), d_(-.1) + bolts(x=1, pitch=6), up=d_(.4))                        # spine
    s = d_() + hseam(3) + louvre(3, 6, 14, 9)
    h.box((37, 70, 65), (59, 88, 76), d_() + hseam(3), south=s + text("HV", -9, 13, "safety", .5), up=d_(.4) + frame("drab", .5, 1))      # transmitter, and the counterweight
    reflector(h)
    rib = d_(-.2) + bolts(y=3, pitch=8)
    for y in (-11, 11):                                          # two back beams each side, and the ribs they carry
        for sx in (-1, 1):
            boom(h, back(sx * 3, y, 4), back(sx * 40, y * .8, 2.5), 3, 4, rib)
    for x in (-34, -18, 18, 34):
        k = 24 if abs(x) < 20 else 19
        for a, b in ((-k, 0), (0, k)):
            bar(h, back(x, a, 1.5), back(x, b, 1.5), d_(-.4), 2, 2)
    for sx in (-1, 1):
        bar(h, (48 + sx * 6, 68, 56), back(sx * 33, -9, 3), fill("char", .8), 2)
    # feed: a boom under the beam, the horn looking back into the reflector
    boom(h, (48, 71, 42), (48, 81, 21), 4, 5, d_(.1), d_(-.1) + bolts(x=2, pitch=6))
    h.box((42, 80, 17), (54, 91, 24), fill("char", .6) + hseam(3), south=fill("char", .8) + box(2, 2, 8, 7, "ink"), up=fill("char", .8))
    h.box((45, 82, 12), (51, 88, 17), fill("copper", -.2))
    for sx in (-1, 1):
        bar(h, (48 + sx * 5, 82, 20), dish(sx * 27, -20), fill("char", .8), 1)
    top = dish(0, B)
    y, z = round(top[1]), round(top[2])
    h.box((46, y - 1, z - 1), (50, y + 1, z + 3), fill("char", .4))
    m.part("lamp", parent="scanner").box((47, y + 1, z), (49, y + 4, z + 2), Paint(lambda f: f.rect(0, 0, f.w, f.h, ("red", 0))), glow=True)


def radar():
    m = Model("radar", (3, 3), "none", res=32, contact=0, pose={"work": .55})
    b = m.part("body")
    ch = fill("char", .2)
    # trailer: two rails, cross beams run out on jacks, timber under each foot
    for x in (32, 58):
        b.box((x, 12, 3), (x + 6, 18, 93), ch + bolts(y=1, pitch=8))
    b.box((30, 17, 64), (66, 19, 94), ch + bolts(y=0, pitch=6), up=fill("char", .4) + chequer())
    for z in (6, 84):
        o = d_() + shade(0, 0, 96, 1, .6) + shade(0, -1, 96, 1, -.7) + hazard(0, 0, 12, 7, 3) + hazard(-1, 0, 12, 7, 3) + box(26, 0, 2, 7, "char", .3) + box(-27, 0, 2, 7, "char", .3)
        b.box((3, 10, z), (93, 17, z + 6), o, east=d_(), west=d_())
        for x in (9, 87):
            b.box((x - 8, 0, z - 5), (x + 8, 3, z + 11), planks(-.4), up=planks(0))
            b.box((x - 5, 3, z - 2), (x + 5, 5, z + 8), fill("char", .3), up=fill("char", .5) + bolts(y=1, pitch=4))
            b.box((x - 2, 5, z + 1), (x + 2, 10, z + 5), fill("steel", .4) + slots((0, -1.6)))
            b.box((x - 4, 9, z - 1), (x + 4, 27, z + 7), d_(.1) + bolts(y=2, pitch=4) + hseam(6), up=d_(.3) + box(2, 2, 4, 4, "steel", .4))
    # drawbar and towing eye
    b.box((45, 12, 0), (51, 16, 8), ch)
    # one axle, its tyres hanging clear of the ground
    hcyl(b, "x", (13, 46), 3, 28, 68, lambda k: ("char", 0))
    for x0, x1, e in ((18, 28, 0), (68, 78, 1)):
        hub = fill("rubber", 1.2) + Paint(lambda f: [f.set(i, j, T("drab" if r > 2.4 else "steel", .5 if r > 5.6 else -.3 if r > 2.4 else .2)) for j in range(f.h) for i in range(f.w) for r in [math.hypot(i + .5 - f.w / 2, j + .5 - f.h / 2)] if r < 6.6] and None)
        hcyl(b, "x", (13, 46), 10, x0, x1, lambda k: ("rubber", 1.4 if k % 3 else -.4), (hub if not e else None, hub if e else None), n=16, under=False)
        k = x1 if not e else x0 - 1                              # the tyre's dark inner side
        b.box((k, 3, 36), (k + 1, 23, 56), None, solid=False, **{"west" if e else "east": round_cap(fill("rubber", -.6), 10, 16)})
        b.box((min(x0, 68), 24, 33), (max(x1, 28), 26, 59), d_(-.1), up=d_(.3))
    # shelter: ribbed walls, a door on the east, the operators' window
    w = d_() + ribs(9, 2, .5, start=6) + hseam(3) + bolts(y=1, pitch=5) + hseam(-4)
    b.box((28, 18, 12), (68, 52, 64), w,
          east=d_() + hseam(3) + bolts(y=1, pitch=5) + ribs(8, 2, .5, start=4) + box(31, 1, 20, 33, "drab", .2) + box(4, 17, 24, 8, "drab", .1) + text("SR-1", 8, 18, d=.4) + door(34, 3, 14, 29) + box(33, 2, 16, 1, "char", 0) + box(33, 2, 1, 32, "char", 0) + box(48, 2, 1, 32, "char", 0) + box(38, 8, 6, 6, "char", 0) + box(39, 9, 4, 4, "glass", 3) + box(7, 7, 18, 9, "char", .2) + _screen(9, 9, 14, 5) + run(27, 5, 14),
          west=w + box(6, 6, 24, 14, "drab", .2) + louvre(7, 7, 22, 12) + box(33, 6, 17, 16, "drab", .2) + text("SR-1", 34, 7, d=.4) + text("7.4T", 34, 15, d=.4),
          north=w + box(10, 6, 20, 17, "drab", .2) + text("SR-1", 13, 8, d=.4) + text("7.4T", 13, 16, d=.4) + plate(3, 24),
          south=w)
    b.box((26, 52, 10), (70, 54, 66), ch + bolts(y=0, pitch=6), up=fill("char", -.3) + chequer() + vseam(21) + frame("drab", 0, 2))      # a dark walkway roof, so the pale net reads from above
    for x in (30, 66):
        for z in (15, 60):
            lug(b, x, 54, z, "x", "char", 1.4)
    # shelter cooler on the roof, clear of the sweep
    b.box((37, 54, 14), (59, 61, 30), fill("char", .6) + louvre(2, 2, 18, 4), up=fill("char", .5) + frame("char", .8, 1))
    f = m.part("fan", anim=anim("spin", (48, 0, 22), (0, 1, 0), "work", scale=700))
    f.box((41, 62, 15), (55, 63, 29), None, up=fan("steel", -.4), solid=False)
    # turning gear
    vcyl(b, (48, 48), 15, 54, 57, ch + bolts(y=0, pitch=3), fill("char", .4) + bolts(y=2, pitch=4), rim=False)
    vcyl(b, (48, 48), 10, 57, 60, fill("steel", -.2) + slots((.6, -1.2), "v"), n=8)
    b.box((60, 54, 43), (67, 64, 52), d_() + slots((.4, -.6)), up=d_(.4)), b.box((58, 54, 45), (61, 59, 50), ch)       # its motor
    # steps to the door
    ladder_at(b, (69, 1, 17), (70, 19, 29), "safety", -.4)
    b.box((68, 18, 15), (76, 20, 31), ch, up=fill("char", .6) + chequer())
    # generator on the tail
    gw = d_(-.1) + hseam(3)
    b.box((31, 19, 69), (65, 42, 83), gw, south=gw + louvre(3, 6, 14, 12) + door(19, 5, 12, 16) + light(21, 7, 2, 1, "go", 0), east=gw + louvre(2, 6, 10, 12), west=gw + louvre(2, 6, 10, 12),
          up=d_(-.3) + frame("drab", .2, 1) + bolts(y=2, pitch=5))
    vcyl(b, (38, 76), 3, 42, 54, fill("rust", -.4) + shade(0, 0, 40, 3, -1.4), fill("oil", -1), n=8)
    # cable drum, on its stand beside the trailer, paid out to the shelter
    dz, dy = 70, 13
    fl = _flange()
    for x in (76, 88):
        hcyl(b, "x", (dy, dz), 10, x, x + 2, lambda k: ("crate", .5), (fl, fl), n=16)
    hcyl(b, "x", (dy, dz), 7, 78, 88, lambda k: ("rubber", 2.2 if k % 2 else .2), n=8)
    for x in (74, 90):
        b.box((x, 0, dz - 8), (x + 2, 3, dz + 8), ch), b.box((x, 3, dz - 2), (x + 2, 15, dz + 2), ch)
    pipe(b, [(83, 21, 66), (83, 21, 62), (70, 21, 62), (70, 34, 62)], 2, "rubber", 1.5)
    scanner(m)
    return m


def _screen(x, y, w, h):
    from kit.paint import Face
    def fn(f):
        for j, row in enumerate(readout(1)(Face(w, h, pal=f.pal)).px):
            f.px[y + j][x:x + w] = row
    return Paint(fn)


def _flange():
    """The drum's cheek: timber boards bolted round a steel hub."""
    def fn(f):
        planks(.4, "v", 4)(f)
        c = f.w / 2
        for j in range(f.h):
            for i in range(f.w):
                r = math.hypot(i + .5 - c, j + .5 - c)
                if r < 3:
                    f.set(i, j, T("steel", -.4 if r > 1.2 else -2))
                elif 5.4 < r < 6.4 and (i + j) % 4 == 0:
                    f.set(i, j, T("steel", .8))
    return Paint(fn)


def models():
    return [radar()]
