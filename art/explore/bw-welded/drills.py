"""Mining. The electric drill is a rotary blast-hole rig: a portal of two box
columns, a rotary head, a turning string and a dust hood over the hole, with the
machine house across the back and the ore belt running out of the front. The big
drill is a blind-shaft boring machine: four legs round one great turning cutter."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bolts, box, brushed, chequer, clad, dial, door, embers, fill, grate, h01, hazard, hseam, light, louvre, noise,
                      plate, recess, ribbon, ribs, rock, run, shade, slots, smudge, text, tray, vseam)
from shapes import (FACES, bolt_heads, caged, cone, fence, handrail, hcyl, ladder_at, lamp, pipe, polar, ringmain, slope, strut, swanneck, turned, vcyl)


def flight(pitch=16, m="steel"):
    """A screw flight wound round the stem: bright edge, dark hollow."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = (y + x * pitch / f.w) % pitch
                f.set(x, y, T(m, 1.8 if k < 1.6 else .4 if k < pitch * .3 else -.8 if k < pitch * .45 else -2.2 if k < pitch * .8 else -1.3))
    return Paint(fn)


def ore_belt(f):
    """A rubber belt carrying broken ore, running north."""
    rock("dirt", .8, 3)(f)
    for y in range(f.h):
        for x in range(f.w):
            e = min(x, f.w - 1 - x)
            if e < 2 + 2 * noise(x, y, 4, 7):
                f.set(x, y, T("rubber", 1 if e else 0))


def drill():
    m = Model("electric-mining-drill", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    y_ = fill("yellow", .2)
    C = (48, 42)
    # skid: two rolled beams, a tread-plate deck open round the hole
    b.box((3, 0, 3), (93, 8, 93), fill("char", 0) + shade(0, 1, 92, 5, -1) + bolts(y=3, pitch=10, d=1.8), up=fill("char", .1) + chequer() + vseam(44) + smudge(45, 39, 40, 36, -1.6, "dirt"))
    # machine house: one long sheet-clad box across the back
    s = clad("yellow", .2, 4, (17,))
    b.box((5, 8, 66), (91, 36, 92), s, south=s + louvre(6, 8, 26, 18) + door(60, 0, 15, 27) + bars(2, 48, 6, 3, 9) + run(36, 18, 12),
          east=s + louvre(4, 8, 18, 16), west=s + louvre(4, 8, 18, 16), north=s)
    b.box((4, 8, 65), (92, 12, 93), fill("char", .2) + bolts(y=1, pitch=8))
    b.box((3, 36, 64), (93, 40, 94), fill("yellow", .3) + shade(0, 2, 99, 2, -.8), up=fill("yellow", .5) + vseam(29, 59) + bars(2, 5, -5, 3, 9))
    b.box((64, 40, 70), (86, 45, 88), fill("char", .4) + slots((.4, -1.2)), up=fill("char", .3) + slots((.8, -1.4)))
    vcyl(b, (54, 86), 3, 40, 66, fill("rust", -.5) + smudge(12, 0, 40, 18, -2), fill("oil", -1), n=8)
    # portal: two welded box columns and a deep head beam
    for x, e in ((9, "east"), (73, "west")):
        q = y_ + vseam(4, 13) + shade(6, 8, 6, 84, -.5)
        b.box((x, 8, 33), (x + 14, 112, 51), q, south=y_ + hseam(22, 60) + run(9, 5, 30) + bolts(x=2, pitch=8) + bolts(x=-3, pitch=8), north=y_ + hseam(22, 60) + bolts(x=2, pitch=8) + bolts(x=-3, pitch=8) + run(4, 22, 30),
              **{e: q + box(None, 0, 4, 104, "steel", .3)})
        b.box((x - 2, 8, 31), (x + 16, 14, 53), fill("char", .4) + bolts(y=2, pitch=5, d=1.6))
        strut(b, "x", (x + 4, x + 10), (38, 72), (92, 51), y_ + bolts(x=2, pitch=10), 6)
    h = y_ + hseam(3) + bolts(y=-4, pitch=7)
    b.box((5, 104, 29), (91, 119, 55), h, south=h + text("03", 8, 5) + vseam(30, 56), north=h + bars(2, 6, 4, 3, 8) + hazard(30, 3, 26, 9), up=fill("yellow", .5) + vseam(29, 57) + bolts(y=2, pitch=7) + bolts(y=-4, pitch=7), down=fill("yellow", -.4))
    hcyl(b, "x", (120, 42), 8, 30, 66, lambda a: ("char", .8) if a in (0, 1, 34, 35) else ("steel", (.4, -1.2)[a % 2]), (fill("char", .4), fill("char", .4)), n=8, under=False)      # winch on the head
    for x in (20, 70):
        lamp(b, (x, 101, 24), (x + 6, 104, 29))
    # dust hood over the hole
    cone(b, C, 25, 17, 11, 25, lambda i: fill("yellow", .5) + hseam(2) + vseam(5) + smudge(5, 14, 7, 7, -.8), n=8, inside=fill("char", -1))
    vcyl(b, C, 26, 8, 12, fill("char", .4) + bolts(y=1, pitch=5), n=8)
    vcyl(b, C, 18, 24, 27, fill("char", .5), Paint(lambda f: [f.set(x, y, T("oil", -1) if math.hypot(x - 17.5, y - 17.5) < 14 else T("char", .8)) for y in range(f.h) for x in range(f.w)] and None), n=8, rim=False)
    # the ore belt out of the front: rock on rubber between striped cheeks
    b.box((36, 8, 1), (60, 15, 20), fill("char", 0), up=Paint(ore_belt), north=rock("dirt", .5, 6))
    for x in (32, 60):
        b.box((x, 8, 0), (x + 4, 21, 22), hazard(0, 0, 40, 40), up=hazard(0, 0, 4, 22))
    swanneck(b, 8, 8, 6, 34, (1, 0))
    b.box((78, 8, 8), (90, 32, 18), fill("char", .5), north=fill("char", .5) + door(0, 0, 12, 24, False) + dial(3, 4, 2, 2), east=fill("char", .5) + louvre(2, 5, 6, 8), up=fill("char", .7))
    head = m.part("head", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-24, rate=1, wave="tri"))
    head.box((24, 86, 30), (72, 102, 54), fill("char", .6) + hseam(6) + bolts(y=2, pitch=6, d=1.6), south=fill("char", .6) + hseam(6) + bolts(y=2, pitch=6) + louvre(14, 9, 20, 6), up=fill("char", .8))
    a = m.part("string", parent="head", anim=anim("spin", (48, 0, 42), (0, 1, 0), "work", scale=720))
    vcyl(a, C, 10, 10, 74, flight(), fill("steel", 0), n=8, rim=False)
    vcyl(a, C, 14, 74, 81, fill("steel", .2) + slots((.6, .6, .6, -1.8, -1.8), "v"), fill("steel", .4) + bolts(y=4, pitch=5), n=8, rim=False, down=("steel", -1))
    vcyl(a, C, 5, 80, 87, fill("steel", 1), n=8)
    return m


def cutter(f):
    """The body of the cutter: helical muck ribs over dark steel."""
    for y in range(f.h):
        for x in range(f.w):
            k = (y * 1.1 + x) % 28
            f.set(x, y, T("steel", 1.8) if k < 2 else T("yellow", .8) if k < 9 else T("char", 0 if k < 24 else -1.5))


def big():
    m = Model("big-mining-drill", (5, 5), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    C = (80, 80)
    y_ = fill("yellow", .8)
    gr = fill("graphite", 1)
    # ring sill round the open pit
    b.box((3, 0, 3), (157, 3, 157), fill("graphite", .4), up=fill("dirt", -1) + smudge(77, 77, 70, 70, -1.8))
    for lo, hi in (((3, 3), (157, 25)), ((3, 135), (157, 157)), ((3, 25), (25, 135)), ((135, 25), (157, 135))):
        b.box((lo[0], 3, lo[1]), (hi[0], 13, hi[1]), gr + hseam(2) + bolts(y=6, pitch=12, d=1.4), up=fill("char", .4) + chequer() + box(0, 0, hi[0] - lo[0], 1, "yellow", .5))
    # four legs, raked in to the head
    for sx, sz in ((0, 0), (1, 0), (0, 1), (1, 1)):
        x, z = 7 + sx * 122, 7 + sz * 122
        b.box((x, 13, z), (x + 24, 19, z + 24), gr + bolts(y=2, pitch=6, d=1.6), up=gr)
        L = y_ + hseam(34, 78) + vseam(4, 14)
        b.box((x + 2, 19, z + 2), (x + 22, 112, z + 22), L, south=L + (bars(3, 5, 44, 2, 10) if sx else fill("yellow", .8) + hseam(34, 78) + vseam(4, 14)), east=L + light(9, 12, 2, 20, "cold", 5), west=L + light(9, 12, 2, 20, "cold", 5))
    # the head: a deep welded box, open at the front so the ore shows from above
    top = 112
    hb = y_ + hseam(5, 20)
    b.box((5, top, 34), (155, top + 26, 155), hb, south=hb + ribbon(26, 8, 98, 10, 14) + bars(3, 5, 8, 3, 10), north=hb,
          east=hb + vseam(41, 80) + louvre(14, 8, 40, 12) + text("B7", 66, 11), west=hb + vseam(41, 80) + louvre(66, 8, 40, 12),
          up=fill("yellow", 1) + vseam(37, 111) + hseam(82) + bars(3, 6, -6, 4, 12), down=fill("graphite", 0))
    for x in (5, 111):
        b.box((x, top, 5), (x + 44, top + 26, 34), hb, north=hb + bars(3, 5, 8, 3, 10), up=fill("yellow", 1) + hseam(27), down=fill("graphite", 0))
    b.box((49, top + 10, 33), (111, top + 22, 34), None, north=hazard(0, 0, 62, 12))
    for lo, hi in (((4, 33), (156, 156)), ((4, 4), (50, 33)), ((110, 4), (156, 33))):
        b.box((lo[0], top, lo[1]), (hi[0], top + 3, hi[1]), brushed(-.4, "h"), down=fill("graphite", 0))
    # drive ring: eight motors round a turning spindle
    D = top + 26
    vcyl(b, C, 45, D, D + 5, fill("graphite", 1.2) + bolts(y=2, pitch=6), fill("graphite", 1.6) + bolts(y=4, pitch=8), rim=False)
    for a in range(0, 360, 45):
        x, z = (round(v) for v in polar(C, 34, a + 22.5))
        vcyl(b, (x, z), 8, D + 5, D + 20, fill("yellow", .9) + slots((0, 0, -.9), "v"), fill("yellow", .6) + box(4, 4, 8, 8, "char", 0), n=8, rim=False)
    vcyl(b, C, 20, D + 5, D + 12, brushed(0), n=16)
    fence(b, 6, 6, 154, 154, D, sides="sew")
    # discharge: rock on rubber, the same striped cheeks as the smaller drill
    s = clad("yellow", .8, 4)
    b.box((58, 13, 1), (102, 26, 40), fill("char", 0), up=Paint(ore_belt), north=rock("dirt", .5, 6))
    for x in (50, 102):
        b.box((x, 13, 0), (x + 8, 40, 40), hazard(0, 0, 40, 40, 6), up=hazard(0, 0, 8, 40, 6))
        lamp(b, (x + 2, 40, 2), (x + 6, 44, 6), "cold", 6)
    # control cab at the south-east, glazed; ladder up the leg beside it
    c = y_ + hseam(3)
    b.box((112, 46, 112), (157, 78, 157), fill("graphite", 1), side=c + ribbon(4, 7, 37, 14, 12, seed=3), up=fill("yellow", 1.1) + louvre(6, 6, 20, 14), down=fill("graphite", 0))
    ladder_at(b, (134, 13, 156), (142, 46, 157))
    # pump house and hydraulic mains at the south-west and along the sides
    b.box((30, 13, 134), (84, 38, 156), s, south=s + door(4, 3, 14, 22) + louvre(24, 5, 24, 13), up=fill("yellow", 1.1) + vseam(27) + louvre(6, 5, 14, 12))
    for x in (5, 151):
        for y in (16, 21):
            b.box((x, y, 32), (x + 4, y + 4, 128), fill("alu", .3) + vseam(24, 48, 72), up=fill("alu", .6) + hseam(24, 48, 72), only=("up", "east", "west"))
    # the cutter
    t = m.part("cutter", anim=anim("spin", (80, 0, 80), (0, 1, 0), "work", scale=120))
    cone(t, C, 30, 46, 4, 24, lambda i: Paint(cutter) + bolts(y=6, pitch=5, start=2 + i % 3, d=2) + bolts(y=12, pitch=5, start=1 + i % 3, d=2))
    vcyl(t, C, 46, 23, 74, Paint(cutter))
    vcyl(t, C, 48, 72, 78, brushed(-.2, "h") + bolts(y=2, pitch=6), fill("char", .6) + bolts(y=6, pitch=8), down=("graphite", 0), rim=False)
    vcyl(t, C, 18, 78, top, brushed(.3) + vseam(0, 28, 56, 84), n=8)
    vcyl(t, C, 16, D + 12, D + 17, fill("yellow", 1.1) + slots((0,) * 6 + (-1.6,) * 2, "v"), Paint(lambda f: [f.set(x, y, T("yellow", 1.2) if abs(x - 15.5) < 3 or abs(y - 15.5) < 3 else T("graphite", 1.3)) for y in range(f.h) for x in range(f.w)] and None), n=16, rim=False)
    lamp(t, (78, D + 18, 78), (82, D + 21, 82), "amber", 0)
    return m


def models():
    return [drill(), big()]
