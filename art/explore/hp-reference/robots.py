"""Logistics robots: a drone port. An offshore helideck on raking struts over a
hangar with roller doors, and a glazed control cab. Apron Cream, dark deck."""
from rig import *


def shutter(w, h, lift):
    """A roller door part open on a lit bay."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                if y < lift:
                    f.set(x, y, T("steel", (1, 0, -1)[y % 3]))
                elif y < lift + 2:
                    f.set(x, y, T("safety" if (x // 4) % 2 else "ink"))
                else:
                    d = min(x, f.w - 1 - x, y - lift - 2)
                    f.set(x, y, ("litglass", 0 if d < 2 or y > f.h - 5 else 1 if d < 5 else 2, 1))
        c = f.w // 2
        f.rect(c - 5, f.h - 8, 10, 4, T("graphite", -1)), f.rect(c - 8, f.h - 9, 4, 1, T("graphite", 0)), f.rect(c + 4, f.h - 9, 4, 1, T("graphite", 0)), f.rect(c - 1, f.h - 7, 2, 1, ("go", 1, 1))
    return Paint(fn)


def deck(f):
    """The landing deck from above: plates, a ring, four numbered pads."""
    chequer("graphite", 1).fn(f)
    seam_v(29, 58, 87, d=-2).fn(f), seam_h(29, 58, 87, d=-2).fn(f)
    c = (f.w - 1) / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x - c, y - c
            r = math.hypot(dx, dy)
            if 44 <= r < 47:
                f.set(x, y, T("safety", 0))
            for k, (px_, py_) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
                q = math.hypot(dx - 21 * px_, dy - 21 * py_)
                if q < 15:
                    f.set(x, y, T("charcoal", 1 if q < 12 else 0))
                if 12.2 <= q < 14:
                    f.set(x, y, T("stencil", -1))
                if 5 <= q < 6.6 and (abs(dx - 21 * px_) > 1.6 and abs(dy - 21 * py_) > 1.6):
                    f.set(x, y, ("go", 0, 1) if k != 1 else ("amber", 0, 1))
                if q < 2.6:
                    f.set(x, y, T("copper", 1))
            if abs(dx) < 1.5 and 30 < abs(dy) < 42 or abs(dy) < 1.5 and 30 < abs(dx) < 42:
                f.set(x, y, T("stencil", 0))


def models():
    m = Plant("roboport", (4, 4), "late", pose={"work": .3})
    b = m.part("body")
    cr, gr, ss = flat("cream"), flat("graphite"), stainless(0)
    slab(b, 1, 1, 127, 127, 3, joint=42)
    b.box((20, 3, 20), (108, 7, 108), flat("graphite", -3))
    S = 92
    wall_ = cr + seam_v(4, 45, 86, d=-2) + rib_h(1, w=1)
    side = wall_ + at(8, 7, 34, 31, shutter(34, 31, 11)) + at(50, 7, 34, 31, shutter(34, 31, 20))
    b.box((18, 7, 18), (18 + S, 48, 110), cr, south=side + text("BAY 1", 10, 1) + text("BAY 2", 52, 1), north=side, east=side + text("BAY 3", 10, 1) + text("BAY 4", 52, 1), west=side)
    b.box((16, 48, 16), (112, 52, 112), gr)
    for k in range(4):                                                             # raking struts to the deck edge
        with b.rotated("y", 90 * k, (64, 0, 64)):
            for z in (61,):
                b.box((109, 26, z), (113, 36, z + 6), gr, solid=False)
    for x, sx in ((110, 1), (18, -1)):
        for z in (61,):
            with b.rotated("z", -31 * sx, (x, 32, z)):
                b.box((x - 1, 32, z), (x + 2, 54, z + 6), ss)
            with b.rotated("x", 31 * sx, (z, 32, x)):
                b.box((z, 32, x - 1), (z + 6, 54, x + 2), ss)
    R = 58
    drum(b, (64, 53, 64), R, 5, flat("cream", 0) + px(0, 0, "cream", 1, 99, 1) + px(0, -1, "graphite", 0, 99, 2), n=8)
    b.box((64 - R, 57, 64 - R), (64 + R, 58, 64 + R), round_cut(Paint(deck), 0, 8), only=("up",), solid=False)
    b.box((64 - R, 53, 64 - R), (64 + R, 54, 64 + R), round_cut(flat("graphite", -1) + rib_v(29, 58, 87), 0, 8), only=("down",), solid=False)
    for k in range(8):                                                             # safety net round the edge, a light at each corner
        a = math.radians(45 * k)
        c = (64 + 60.5 * math.sin(a), 58, 64 + 60.5 * math.cos(a))
        net = Paint(lambda f: [f.set(x, y, T("safety", -1) if y == 0 else T("steel", -1) if (x + y) % 4 == 0 or (x - y) % 4 == 0 or x % 12 == 0 else None) for y in range(f.h) for x in range(f.w)])
        facet(b, c, (-math.sin(a) * .9, .8, -math.cos(a) * .9), 46, 8, net, both=True)
    lamps = m.part("lamps")
    for k in range(8):
        a = math.radians(45 * k + 22.5)
        x, z = round(64 + 58 * math.sin(a)), round(64 + 58 * math.cos(a))
        lamps.box((x - 1, 58, z - 1), (x + 1, 60, z + 1), flat("go", 0), glow=True)
    # control cab at the north-east corner, on the deck
    b.box((88, 58, 14), (108, 72, 34), cr, south=cr + bars(1, x=3, y=3, w=2, h=7) + text("RP", 8, 4), west=cr + seam_v(10, d=-2))
    gl = cr + window(1, 2, 20, 12, "litglass", 0, mull=7, light=True)
    b.box((87, 72, 13), (109, 87, 35), cr, side=gl), b.box((85, 87, 11), (111, 90, 37), gr, up=flat("cream", 1) + panel(4, 4, 18, 18))
    drum(b, (92, 90, 18), 1, 28, ss, n=6), drum(b, (102, 90, 28), 4, 5, flat("cream", 1), n=8, cap=flat("cream", 1))
    s = m.part("scanner", anim=anim("spin", (102, 0, 28), (0, 1, 0), "work", scale=360, rate=2))
    s.box((94, 96, 27), (110, 100, 29), gr, north=gr + px(0, 1, "stencil", 0, 16, 1))
    m.part("mastlamp").box((91, 118, 17), (93, 121, 19), flat("red"), glow=True)
    # power skid and stair on the ground
    cabinet(b, (113, 3, 40), (124, 33, 66), "cream", "east", 0)
    b.box((40, 3, 112), (62, 21, 123), gr, south=gr + louvre(3, 4, 16, 10), up=gr + mesh(4, 3, 14, 5, "graphite"))
    rungs(b, 72, 125, 3, 75, "south", 9), b.box((70, 58, 120), (83, 59, 125), gr, up=grate("steel", -1))
    return [m]
