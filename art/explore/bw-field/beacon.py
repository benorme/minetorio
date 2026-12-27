"""Beacon: a portable tuning unit. An open copper loading coil on a former, a
spoked capacity hat over it, guyed down to a steel cross on four jacks. The same
from every side, and from above a wheel: rows of them read as rows of wheels."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bars, bolts, box, brushed, fill, frame, h01, hseam, light, louvre, porcelain, rack, shade, slots, text
from shapes import annulus, bar, cone, lamp, ring_, round_cap, vcyl

C = (48, 48)


def winding(f):
    """Copper tube wound on the former: one turn every six texels, climbing as it goes round."""
    for y in range(f.h):
        for x in range(f.w):
            k = (y + 6 * x / f.w) % 6
            f.set(x, y, T("copper", 1.9 if k < 1 else 1.1 if k < 2 else .2 if k < 3 else -.9 if k < 4 else -2.6))


def wheel(m, d, r1, r0, hub, spokes=8):
    """A flat wheel: broad rim, spokes, a second ring half way in."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x + .5 - c, y + .5 - c
                r = max(abs(dx * math.cos(a) + dy * math.sin(a)) for a in [math.pi * k / 8 for k in range(8)])
                sp = min(abs(dx * math.sin(math.pi * k / 4) - dy * math.cos(math.pi * k / 4)) for k in range(4)) < 1.1
                if r > r1:
                    f.set(x, y, None)
                elif r >= r0:
                    seam = min(abs(dx * math.sin(q) - dy * math.cos(q)) for q in [math.pi * (k + .5) / 4 for k in range(4)]) < .6
                    f.set(x, y, T(m, d + (.8 if r > r1 - 1.2 else -.9 if r < r0 + 1.2 else 0) - 1.3 * seam))
                elif r < hub or sp or 22 < r < 24.2:
                    f.set(x, y, T("stainless", (.2 if sp else -.3) + d))
                else:
                    f.set(x, y, None)
    return Paint(fn)


def beacon():
    m = Model("beacon", (3, 3), "none", res=32, contact=0, pose={"work": .4})
    b = m.part("body")
    gr = fill("graphite", 1)
    # base: a steel cross to the corners, a jack under each arm
    for a in (45, -45):
        b.box((44, 4, -9), (52, 11, 105), gr + shade(0, 1, 120, 5, -.8), up=gr + bolts(x=1, pitch=8) + bolts(x=-2, pitch=8), solid=False, rot=("y", a, (48, 4, 48)))
    for x in (9, 87):
        for z in (9, 87):
            b.box((x - 7, 0, z - 7), (x + 7, 3, z + 7), fill("char", .3), up=fill("char", .7) + bolts(y=2, pitch=9, start=2) + bolts(y=-3, pitch=9, start=2))
            b.box((x - 3, 3, z - 3), (x + 3, 14, z + 3), fill("stainless", -.6) + slots((.4, -1)), up=fill("stainless", .4))
    # tuner drum: radome grey, one module drawer on every side, a line of light over them
    r = fill("radome", .1)
    vcyl(b, C, 30, 3, 9, fill("graphite", .4), n=8)
    vcyl(b, C, 27, 9, 30, r + hseam(3) + slots((0,) * 21 + (-1.4,), "v") + box(0, 4, 200, 2, "graphite", 1), None, n=8)
    vcyl(b, C, 29, 30, 33, brushed(-.3, "h"), r + frame("radome", .5, 2) + bolts(y=3, pitch=6), n=8, down=("graphite", 0))
    def inset(f):
        """Four module cards on edge in their cage, each with its lamp."""
        fill("radome", .5)(f)
        f.rect(2, 2, f.w - 4, f.h - 4, T("graphite", -1))
        for k in range(4):
            x = 3 + k * 4
            f.rect(x, 3, 3, f.h - 6, T("stainless", -.4)), f.rect(x, 3, 1, f.h - 6, T("stainless", .8))
            f.rect(x, 5, 3, 2, ("cold", 5 if k != 2 else 3, 1)), f.rect(x + 1, f.h - 7, 1, 2, T("graphite", 1))
    door = Paint(inset)
    for lo, hi, s in (((37, 7, 74), (58, 27, 84), "south"), ((38, 7, 12), (59, 27, 22), "north"), ((74, 7, 38), (84, 27, 59), "east"), ((12, 7, 37), (22, 27, 58), "west")):
        b.box(lo, hi, r, **{s: door}, up=r + light(None, None, 8 if s in ("south", "north") else 2, 2 if s in ("south", "north") else 8, "cold", 6), down=gr)
    # former, coil, collars
    vcyl(b, C, 10, 33, 38, Paint(lambda f: f.rect(0, 0, f.w, f.h, ("cold", 6, 1))), n=8)
    vcyl(b, C, 20, 38, 42, fill("graphite", 1.5), fill("graphite", 1), down=("graphite", 0))
    vcyl(b, C, 17, 42, 78, Paint(winding))
    vcyl(b, C, 20, 78, 82, fill("graphite", 1.5), fill("graphite", 1.4) + bolts(y=4, pitch=5), down=("graphite", 0))
    for x, z in ((48, 67), (48, 29), (67, 48), (29, 48)):        # porcelain stand-offs outside the turns
        b.box((x - 2, 42, z - 2), (x + 2, 78, z + 2), porcelain(), only=("north", "south", "east", "west"))
    vcyl(b, C, 8, 82, 94, porcelain(), n=8)
    # capacity hat
    hat = wheel("radome", .5, 45, 33, 11)
    q = b.box((3, 97, 3), (93, 98, 93), None, up=hat, down=wheel("radome", -.6, 45, 33, 11), solid=False)
    q.facet = "lrtb"
    cone(b, C, 45, 45, 94, 98, fill("radome", .6) + shade(0, 0, 30, 1, .6))
    cone(b, C, 34, 34, 94, 97, None, inside=fill("radome", -.8))
    annulus(b, C, 45, 33, 94, down=fill("radome", -1))
    vcyl(b, C, 11, 94, 100, brushed(0, "h"), brushed(.4), n=8)
    for a in range(45, 360, 90):                                 # stays, rim to coil foot
        x, z = math.sin(math.radians(a)), math.cos(math.radians(a))
        bar(b, (48 + 19 * x, 81, 48 + 19 * z), (48 + 38 * x, 95, 48 + 38 * z), fill("stainless", .2), 2)
        bar(b, (48 + 40 * x, 95, 48 + 40 * z), (48 + 53 * x, 12, 48 + 53 * z), fill("graphite", 2.4), 1)
    s = m.part("slug", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=8, rate=2, wave="tri"))
    vcyl(s, C, 4, 90, 108, Paint(lambda f: [f.rect(0, 0, f.w, f.h, T("stainless", .8)), f.rect(0, 3, f.w, 3, ("cold", 6, 1))] and None), Paint(lambda f: f.rect(0, 0, f.w, f.h, ("cold", 6, 1))), n=8)
    return m


def models():
    return [beacon()]
