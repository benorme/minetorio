"""Electric furnace: a submerged-arc smelter. The stone furnace's belted stack
grown wide and clean: a mouth on every side, a ring main round the shell, and
three carbon electrodes sinking through a burning roof."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import bars, bolts, box, brushed, fill, h01, hseam, light, noise, recess, ribs, shade, smudge, vseam
from shapes import vcyl
from forms import cone, flat_ring
from cupola import fire

C = (48, 48)
E = [(48 + round(10 * math.sin(a)), 48 + round(10 * math.cos(a))) for a in (math.pi / 3, math.pi, -math.pi / 3)]


def bath(f):
    """The open bath: a bright ring round each electrode, crust between."""
    o = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            d = min(math.hypot(x + .5 - o - a + 48, y + .5 - o - b + 48) for a, b in E)
            k = 6.3 - .5 * d + 1.8 * (noise(x, y, 3, 4) - .5)
            f.set(x, y, ("fire", max(0, min(4, int(k))), 1))


def tap(b, d):
    """A launder on side d: iron-lipped, lined, with metal running in it."""
    s = 1 if d in ("south", "east") else -1

    def put(u0, u1, y0, y1, r0, r1, paint, **kw):
        a, c = sorted((s * r0, s * r1))
        lo, hi = ((48 + u0, y0, 48 + a), (48 + u1, y1, 48 + c)) if d in ("north", "south") else ((48 + a, y0, 48 + u0), (48 + c, y1, 48 + u1))
        return b.box(lo, hi, paint, **kw)
    g = fill("graphite", 2)
    put(-13, -8, 4, 27, 36, 44, g), put(8, 13, 4, 27, 36, 44, g)
    put(-13, 13, 27, 32, 36, 44, g + bolts(y=2, pitch=5), up=fill("stainless", -.4))
    put(-8, 8, 9, 27, 36, 41, None, **{d: Paint(fire)})
    put(-8, 8, 4, 9, 36, 46, g + shade(0, 0, 16, 1, 1), up=fill("graphite", 1) + smudge(8, 5, 8, 6, -1) + Paint(lambda f: [f.set(x, y, ("fire", 3 if 6 <= (x if f.w > f.h else y) - (0) < 10 else 1, 1)) for y in range(f.h) for x in range(f.w) if 4 <= (x if f.w > f.h else y) < 12] and None),
        **{d: g + light(4, 0, 8, 1, "fire", 2)})


def furnace():
    m = Model("electric-furnace", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    b.box((2, 0, 2), (94, 4, 94), fill("graphite", 1) + shade(0, -1, 92, 1, -1), up=fill("graphite", 1.4) + vseam(30, 61) + hseam(30, 61))
    # lined hearth, then the painted shell
    vcyl(b, C, 40, 4, 32, fill("graphite", 1.5) + vseam(*range(8, 256, 32)) + hseam(14))
    for d in ("north", "east", "south", "west"):
        tap(b, d)
    sh = fill("oxide", .3) + vseam(*range(0, 256, 32)) + hseam(3) + bars(3, 129, 6, 3, 9) + bars(3, 1, 6, 3, 9)
    vcyl(b, C, 40, 32, 52, sh)
    # ring main, clamped at eight points
    cone(b, C, 44, 44, 34, 40, brushed(.1, "h") + ribs(36, 4, -1.4, start=16), core=False)
    flat_ring(b, C, 44, 39, 40, up=brushed(.5)), flat_ring(b, C, 44, 39, 34, down=fill("stainless", -1.4))
    # water-cooled roof: sloping panels to a steel collar
    cone(b, C, 41, 23, 52, 66, fill("oxide", .5) + vseam(*range(8, 288, 18)) + shade(0, -4, 300, 4, -.9), core=True)
    flat_ring(b, C, 41, 39, 52, up=fill("oxide", .5), down=fill("graphite", 1))
    cone(b, C, 23, 23, 65, 70, brushed(0, "h"), core=False), flat_ring(b, C, 23, 20, 70, up=brushed(.5)), cone(b, C, 20, 20, 66, 70, fill("fire", .5), inside=True)
    flat_ring(b, C, 20, 0, 66, up=Paint(bath))
    # module cabinets fill the four corners
    for x in (4, 78):
        for z in (4, 78):
            c = fill("graphite", 2)
            face = c + recess(2, 3, 10, 20, "graphite") + sum_([light(4, 5 + 5 * k, 5, 2, "cold", 5 if k < 3 else 2) for k in range(4)]) + light(4, 28, 2, 1, "go", 0)
            out = {"west" if x < 48 else "east": face, "north" if z < 48 else "south": face}
            b.box((x, 4, z), (x + 14, 42, z + 14), c, up=fill("oxide", .4) + box(3, 3, 8, 8, "graphite", 1), **out)
    # electrodes: hoist post, clamp and carbon, three alike
    for i, (x, z) in enumerate(E):
        a = (math.pi / 3, math.pi, -math.pi / 3)[i]
        px, pz = 48 + round(27 * math.sin(a)), 48 + round(27 * math.cos(a))
        vcyl(b, (px, pz), 5, 58, 82, fill("graphite", 2) + hseam(6), fill("graphite", 2), n=8, rim=False)
        e = m.part("electrode%d" % i, anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=(5, -6, 7)[i], rate=(1, 2, 1.5)[i], wave="tri"))
        vcyl(e, (px, pz), 3, 76, 98, fill("stainless", 1), n=8)
        vcyl(e, (x, z), 5, 60, 114, fill("graphite", 1.6) + hseam(16, 34) + hot(), fill("graphite", 2.4) + box(None, None, 3, 3, "graphite", 0), n=8, rim=False)
        vcyl(e, (x, z), 7, 92, 101, fill("oxide", .5) + bolts(y=2, pitch=3) + shade(0, 7, 60, 2, -1), fill("oxide", .6), n=8, rim=False, down=("graphite", 0))
        lo, hi = (min(x, px) - 3, 94, min(z, pz) - 3), (max(x, px) + 3, 99, max(z, pz) + 3)
        if i == 1:
            e.box(lo, hi, fill("oxide", .3), up=fill("oxide", .6) + shade(2, 0, 2, 40, -1.2))
        else:
            q = e.box((x if px > x else x - 20, 94, z - 3), (x + 20 if px > x else x, 99, z + 3), fill("oxide", .3), up=fill("oxide", .6) + shade(0, 2, 40, 2, -1.2), rot=("y", -math.degrees(math.atan2(pz - z, abs(px - x))) * (1 if px > x else -1), (x, 94, z)))
            q.facet = ""
    return m


def hot():
    """Carbon glowing where it enters the bath."""
    return Paint(lambda f: [f.set(a, j, ("fire", (0, 0, 1, 1, 2, 3, 3, 3, 3, 3, 3, 3)[j - f.h + 14], 1)) for j in range(f.h - 14, f.h - 2) for a in range(f.w) if h01(a, j, 2) > (.5 if j < f.h - 12 else 0)] and None)


def sum_(ps):
    out = ps[0]
    for p in ps[1:]:
        out = out + p
    return out


def models():
    return [furnace()]
