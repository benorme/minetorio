"""Assembling machines: a press in three generations, marked with one, two and three bars."""
from kit import anim, Model
from kit.paint import at, Paint
from painters import (
    add, bars, bolts, box, brushed, canvas, castings, chequer, door, fill, frame, hazard, hseam, light, louvre, mesh, planks, plate, pocket,
    recess, ribs, riveted, run, shade, slots, smudge, T, text, vseam, wheel)
from shapes import bolt_heads, crate, handrail, hcyl, ladder_at, lamp, lug, pipe, skid, slope, strut, vcyl


# ==== assembling-machine-1 ==== from bw-field/assembler1.py
# Assembling machine 1: a mechanical straight-side press, belt-driven from a
# single-cylinder oil engine. Cast iron, riveted blue plate, open wheel.

ROLL = slots((.9, .3, -.6, -2.2))


def table(b, z0, z1, end):
    """Feed table: a roller bed on an angle-iron frame."""
    apron = fill("iron", .1) + bolts(y=2, pitch=9, start=3)
    b.box((24, 24, z0), (62, 30, z1), apron, up=fill("steel", -.9) + ROLL + box(0, 0, 2, z1 - z0, "iron", .3) + box(-1, 0, 2, z1 - z0, "iron", .3))
    z = z1 - 5 if end == "south" else z0 + 1
    for x in (25, 57):
        b.box((x, 4, z), (x + 4, 24, z + 4), fill("iron", -.2))
        b.box((x - 1, 4, z - 1), (x + 5, 5, z + 5), fill("iron", .2))
    b.box((29, 10, z + 1), (57, 12, z + 3), fill("iron", -.4))


def assembler():
    m = Model("assembling-machine-1", (3, 3), "none", res=32, contact=0, pose={"work": .3, "progress": .3})
    b = m.part("body")
    skid(b, (2, 4), (94, 92), 0, 4, "iron", up=planks(-.9, "v", 7) + frame("iron", .3, 3) + smudge(80, 45, 22, 30, -1.6, "oil"), ns=pocket(20, -31, y=1, h=2, w=14, c="blue"))
    for x in (12, 72):                                           # towing eyes on the runners
        for z in (1, 92):
            b.box((x, 0, z), (x + 8, 4, z + 3), fill("iron", .5) + box(3, 1, 2, 2, "ink"))
    crate(b, 3, 4, 73, 19, 15, 16, text("07-B", 2, 5, "ink", .3))
    b.box((4, 19, 75), (20, 21, 86), canvas(.2, 7), up=canvas(.6, 7))
    for x, z in ((13, 31), (13, 63), (73, 31), (73, 63)):
        lug(b, x, 88, z, "z", "iron", 1.4)
    # bed: one casting, ribbed, on a bolted flange
    b.box((10, 4, 26), (76, 8, 70), fill("iron", .1), up=fill("iron", .2) + bolts(y=2, pitch=10, start=3, d=2) + bolts(y=-3, pitch=10, start=3, d=2))
    bed = fill("iron", -.1) + ribs(16, 3, .6, start=7) + hseam(3)
    b.box((14, 8, 30), (72, 32, 66), bed, south=bed + recess(24, 8, 11, 12) + plate(46, 6),
          east=fill("iron", -.1) + ribs(12, 3, .6, start=4) + smudge(20, 14, 9, 14, -1.6, "oil"), up=fill("iron", 0) + smudge(29, 18, 24, 14, -1.2, "oil"))
    table(b, 66, 92, "south"), table(b, 4, 30, "north")
    # bolster and lower die
    b.box((28, 32, 34), (58, 36, 62), fill("steel", -.9), south=fill("steel", -.9) + hazard(0, 1, 30, 3), up=fill("steel", -.3) + slots((0, 0, 0, 0, -1.5, 0), "v"))
    b.box((35, 36, 40), (51, 40, 56), fill("steel", -.2), up=fill("steel", .7))
    # uprights: riveted box columns
    up = fill("blue", .1) + riveted(5)
    for x in (14, 58):
        b.box((x, 32, 32), (x + 14, 68, 64), up, south=up + run(3, 6, 16) + run(10, 20, 14),
              east=fill("blue", 0) + riveted(5) + vseam(16) + door(4, 12, 11, 17) + run(22, 4, 22, w=2))
        b.box((x - 2, 32, 30), (x + 16, 36, 66), fill("iron", .3) + bolts(y=1, pitch=5, d=1.6))
    # crown
    crown = fill("blue", .1) + riveted(5)
    b.box((10, 68, 28), (76, 88, 68), crown,
          south=crown + vseam(20, 45) + bars(1, 5, 6) + text("07", 11, 7) + text("11.5T", 46, 12) + recess(26, 6, 14, 9, "iron") + bolts(y=8, pitch=11, start=28) + run(24, 3, 14) + run(47, 3, 11),
          east=crown + smudge(20, 12, 13, 12, -1.8, "oil"),
          up=fill("blue", .1) + riveted(5) + vseam(20, 45) + bars(1, 5, -6) + smudge(46, 18, 18, 14, -.9), down=fill("blue", -.8))
    b.box((9, 66, 27), (77, 69, 69), fill("iron", .2) + bolts(y=0, pitch=6, d=1.4))
    bolt_heads(b, [(23, 34), (23, 62), (67, 34), (67, 62)], 88, 3, h=4)
    b.box((28, 88, 38), (60, 95, 58), fill("iron", .1) + bolts(y=5, pitch=6), up=fill("blue", .2) + hseam(10) + bolts(y=1, pitch=6))     # crank cover
    b.box((41, 95, 46), (45, 98, 50), fill("steel", -.8))             # oil cup
    lamp(b, (36, 65, 64), (50, 66, 66))
    # wheel shaft and outboard bearing
    hcyl(b, "x", (78, 48), 5, 76, 80, lambda a: ("steel", -.6), n=8)
    # oil engine on its own plinth
    b.box((78, 4, 34), (94, 12, 64), fill("concrete", -.5))
    case = fill("iron", 0)
    b.box((80, 12, 38), (92, 30, 60), case + bolts(y=2, pitch=5) + hseam(9), east=case + door(5, 3, 11, 11) + hseam(1) + run(14, 13, 5, "oil"))
    b.box((82, 30, 40), (91, 42, 52), fill("iron", .4) + slots((.5, -1.9)), up=fill("iron", .2) + bolts(y=1, pitch=3))     # finned barrel
    vcyl(b, (87, 28), 3, 12, 102, fill("rust", -.9) + smudge(12, 0, 40, 50, -2), cap=fill("oil", -1), n=8)               # exhaust
    b.box((84, 34, 28), (90, 38, 41), fill("rust", -.3))
    b.box((83, 101, 23), (91, 102, 32), fill("char", .3), rot=("x", 32, (87, 102, 23)))                                  # rain flap
    hcyl(b, "x", (13, 16), 7, 79, 93, lambda a: ("char", .3 if a in (2, 11) else -.2), (None, fill("char", 0) + bars(1, 6, 4, 2, 5)), n=8)   # fuel drum
    b.box((80, 4, 11), (92, 7, 21), fill("iron", 0))
    pipe(b, [(86, 20, 16), (86, 24, 16), (86, 24, 38)], 2, "copper", -1)
    # flat belt, engine pulley to wheel
    belt = fill("rubber", 1.1)
    strut(b, "x", (81, 85), (22, 57), (76, 67), belt, 1)
    # ram and slides
    b.box((28, 40, 44), (30, 66, 52), fill("steel", .2)), b.box((56, 40, 44), (58, 66, 52), fill("steel", .2))
    r = m.part("ram", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-10, rate=2, wave="tri"))
    r.box((31, 56, 38), (55, 70, 58), fill("iron", .5) + bolts(y=3, pitch=6, d=1.6) + hseam(9), down=fill("iron", -.5))
    r.box((36, 50, 42), (50, 56, 54), fill("steel", .2))
    w = m.part("wheel", anim=anim("spin", (83, 78, 48), (1, 0, 0), "work", scale=60))
    face = wheel("iron", 5, 5, 6, .5)
    hcyl(w, "x", (78, 48), 20, 81, 86, lambda a: ("iron", 1.6 if a in (1, 2, 3) else .3), n=16)
    for d, x in (("west", 81), ("east", 85)):
        w.box((x, 58, 28), (x + 1, 98, 68), None, solid=False, **{d: face}).facet = "lrtb"
    hcyl(w, "x", (78, 48), 3, 80, 89, lambda a: ("steel", 0), (None, fill("steel", .8)), n=8)
    return m


# ==== assembling-machine-2 ==== from bw-field/assembler2.py
# Assembling machine 2: a hydraulic press on a steel deck. Welded box
# columns, one big cylinder, a power pack, guards, a ladder: plant with a safety officer.


def table_2(b, z0, z1, end):
    apron = fill("char", .1) + hseam(2)
    b.box((22, 26, z0), (68, 34, z1), apron + louvre(16, 4, 14, 3), up=fill("steel", -.7) + ROLL + box(0, 0, 3, z1 - z0, "char", .5) + box(-1, 0, 3, z1 - z0, "char", .5))
    z = z1 - 6 if end == "south" else z0 + 2
    for x in (24, 61):
        b.box((x, 6, z), (x + 5, 26, z + 4), fill("char", -.2))
    b.box((36, 14, z - 2), (52, 26, z + 6), fill("char", .1) + slots((.4, -1)))     # table drive


def assembler_2():
    m = Model("assembling-machine-2", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    # skid: channel frame and tread plate
    skid(b, (2, 2), (94, 94), 0, 7, "char", up=fill("char", .1) + chequer() + vseam(30, 62) + frame("char", .7, 3), ns=pocket(20, -31, y=2, w=12, c="blue"), ew=pocket(20, -31, y=2, w=12, c="blue"))
    for x, z in ((12, 26), (78, 26), (12, 70), (59, 70)):
        lug(b, x, 100, z, "x", "char", 1.4, 8)
    bed = fill("char", .3) + hseam(4)
    b.box((12, 7, 26), (78, 38, 70), bed + vseam(22, 44), south=bed + vseam(22, 44) + door(3, 8, 16, 19, vent=6) + door(47, 8, 16, 19) + plate(50, 1),
          east=bed + door(6, 8, 14, 19) + door(24, 8, 14, 19, vent=9) + run(12, 2, 10), up=fill("char", 0) + smudge(33, 22, 26, 18, -1.3, "oil"))
    table_2(b, 70, 93, "south"), table_2(b, 3, 26, "north")
    b.box((30, 38, 34), (60, 42, 62), fill("steel", -.7), south=fill("steel", -.7) + hazard(0, 0, 30, 4), up=fill("steel", -.2) + slots((0, 0, 0, 0, -1.6, 0), "v"))
    b.box((36, 42, 39), (54, 46, 57), fill("steel", .2), up=fill("steel", 1))
    col = fill("blue", .1)
    for x in (12, 62):
        s = col + vseam(3, 11) + shade(5, 6, 6, 22, -.8) + bolts(x=1, pitch=6)
        b.box((x, 38, 30), (x + 16, 76, 66), s, south=s + run(9, 28, 9), east=col + ribs(12, 2, .7, start=6) + hseam(18) + box(8, 22, 6, 6, "steel", -.5) + run(9, 28, 10),
              west=col + ribs(12, 2, .7, start=6) + hseam(18))
        b.box((x - 2, 38, 28), (x + 18, 41, 68), fill("char", .6) + bolts(y=1, pitch=5, d=1.5))
    cr = fill("blue", .1) + hseam(5)
    b.box((8, 76, 22), (82, 100, 74), cr,
          south=cr + vseam(24, 50) + bars(2, 5, 9, 3, 11) + louvre(28, 9, 19, 9) + text("14", 58, 6) + text("19T", 56, 13) + run(26, 6, 15) + run(70, 5, 18, w=2),
          east=cr + vseam(17, 35) + door(20, 7, 12, 15) + run(18, 6, 12), west=cr + vseam(17, 35) + louvre(20, 9, 12, 9), north=cr + vseam(24, 50),
          up=fill("blue", .1) + chequer(2, 2, 70, 48) + bars(2, 5, -5) + vseam(37), down=fill("blue", -1))
    b.box((7, 74, 21), (83, 77, 75), fill("char", .5) + bolts(y=1, pitch=6, d=1.5))
    # on the crown: cylinder, side cylinders, tank, pump
    vcyl(b, (42, 50), 15, 100, 112, fill("char", .3) + bolts(y=9, pitch=6, d=1.5) + hseam(3), fill("char", .5) + bolts(y=3, pitch=6, start=9), n=16)
    vcyl(b, (42, 50), 10, 112, 120, fill("steel", -.6) + hseam(4), fill("steel", -.2) + smudge(10, 10, 5, 5, -2), n=16)
    b.box((56, 100, 26), (80, 112, 42), fill("blue", 0) + hseam(3) + vseam(12), up=fill("blue", .3) + box(4, 5, 5, 5, "steel", -.6) + run(9, 7, 6, "oil"))
    hcyl(b, "x", (106, 62), 5, 60, 80, lambda a: ("char", (.7, -1.1)[a % 2] if 3 < a < 17 else .2), (fill("char", .4), fill("char", .4)), n=8)
    b.box((62, 100, 58), (78, 102, 67), fill("char", 0))
    pipe(b, [(62, 107, 40), (62, 107, 47), (54, 107, 47)], 3, "steel", -.3)
    pipe(b, [(66, 106, 58), (66, 106, 41)], 3, "steel", -.6)
    for z in (30, 39):
        vcyl(b, (16, z), 3, 100, 116, fill("steel", -.4) + shade(0, 0, 40, 3, -1), fill("steel", 0), n=8)          # accumulators
    # people: ladder, rail, console, guard
    ladder_at(b, (83, 7, 26), (84, 116, 36))
    for y in (52, 88):
        b.box((82, y, 27), (83, y + 1, 35), fill("char", 0))
    handrail(b, (9, 100, 23), (82, 116, 24)), handrail(b, (9, 100, 24), (10, 116, 73)), handrail(b, (9, 100, 72), (56, 116, 73))
    cab = fill("char", .3)
    b.box((79, 7, 72), (92, 40, 86), cab + hseam(2), south=cab + door(1, 3, 11, 27) + light(3, 1, 2, 1, "go", 0) + light(8, 1, 2, 1, "amber", 0),
          east=cab + door(2, 3, 11, 27, vent=9), up=cab)
    pipe(b, [(86, 40, 78), (86, 86, 78), (82, 86, 78)][:2] , 2, "galv", -.4)
    pipe(b, [(86, 87, 78), (86, 87, 70), (82, 87, 70)], 2, "galv", -.4)
    b.box((29, 60, 68), (61, 76, 69), mesh("safety", 0), only=("north", "south"), solid=False)
    lamp(b, (34, 73, 62), (56, 74, 65))
    b.box((28, 46, 44), (31, 74, 52), fill("steel", .4)), b.box((59, 46, 44), (62, 74, 52), fill("steel", .4))
    r = m.part("ram", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-10, rate=2, wave="tri"))
    vcyl(r, (45, 48), 7, 66, 84, fill("steel", 1.4), n=8)
    r.box((32, 58, 37), (58, 68, 59), fill("char", .6) + bolts(y=2, pitch=6) + hazard(0, 8, 26, 2))
    return m


# ==== assembling-machine-3 ==== from bw-field/assembler3.py
# Assembling machine 3: a servo press sealed in its own cell. Graphite below,
# flat blue shell above, white light on the work; no rail, no rust, no fuel.


def cell(f):
    """The lit back wall of the work cell: tool racks and a light bar."""
    for y in range(f.h):
        for x in range(f.w):
            k = 4 - 3.4 * y / f.h + (.8 if 10 < x < f.w - 10 else 0)
            f.set(x, y, ("cold", max(1, min(5, int(k))), 1))
    f.rect(3, 1, f.w - 6, 2, ("cold", 6, 1))
    for x in range(2, f.w, 8):
        f.rect(x, 0, 1, f.h, ("graphite", 2))
    for x, y, w, h in ((4, 18, 5, 9), (12, 21, 3, 6), (f.w - 14, 17, 6, 10), (f.w - 6, 22, 3, 5)):
        f.rect(x, y, w, h, ("graphite", 1))
    f.rect(0, 27, f.w, 1, ("graphite", 4))


def cut(x, y, w, h):
    """Press parts seen dark against the light through the side window, and a raking reflection."""
    def fn(f):
        f.rect(x + 12, y, 12, 13, T("stainless", 0)), f.rect(x + 9, y + 13, 18, 4, T("stainless", -1.2)), f.rect(x + 6, y + 21, 24, 4, T("graphite", 1))
        for j in range(h):
            for i in range(w):
                if (i + j) % 29 in (3, 4, 5, 8):
                    q = f.get(x + i, y + j)
                    if len(q) > 2:
                        f.set(x + i, y + j, (q[0], min(6, q[1] + 1), 1))
    return Paint(fn)


def assembler_3():
    m = Model("assembling-machine-3", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    g = fill("graphite", .2)
    kick = lambda w: shade(0, -1, w, 3, -1.6)                    # noqa: E731
    b.box((4, 0, 14), (92, 9, 82), g + kick(90) + pocket(14, -25, y=2, h=4, c="blue")), b.box((20, 0, 2), (76, 9, 94), g + kick(90) + pocket(8, -19, y=2, h=4, c="blue"))
    low = fill("graphite", 1)
    for x in (5, 85):                                            # carrying frame: four posts and their castings, so the cell lifts as one box
        for z in (17, 73):
            b.box((x, 9, z), (x + 6, 79, z + 6), brushed(-.8) + hseam(29) + bolts(y=26, pitch=3) + bolts(y=33, pitch=3))
    for x, z in ((14, 26), (82, 26), (14, 69), (82, 69)):
        lug(b, x, 109, z, "x", "stainless", 0, 8)
    b.box((9, 9, 21), (87, 38, 75), low + vseam(19, 39, 58) + hseam(7), east=low + vseam(17, 36) + hseam(7) + door(20, 9, 13, 18, vent=0),
          south=low + hseam(7) + vseam(12, 65) + light(4, 12, 4, 1, "cold", 5), up=fill("steel", -.4))
    b.box((8, 38, 20), (88, 41, 76), brushed(.1, "h"))
    # feed tables: sealed stainless troughs
    for z0, z1 in ((75, 94), (2, 21)):
        b.box((24, 9, z0), (72, 34, z1), low + hseam(5) + vseam(24), up=brushed(.2, "h") + box(0, 0, 4, 19, "graphite", 1) + box(-1, 0, 4, 19, "graphite", 1) + Paint(lambda f: [add(f, x, y, -1.4) for y in range(1, f.h, 5) for x in range(4, f.w - 4)] and None))
        for x in (24, 69):
            b.box((x, 34, z0 + (13 if z0 > 40 else 2)), (x + 3, 58, z0 + (16 if z0 > 40 else 5)), brushed(0), south=brushed(0) + light(1, 3, 1, 18, "amber", 0), north=brushed(0) + light(1, 3, 1, 18, "amber", 0))
    # shell towers and the lit cell between them
    t = fill("blue", .8)
    for x in (10, 66):
        b.box((x, 41, 22), (x + 20, 80, 74), t + vseam(10), south=t + vseam(10) + shade(0, -1, 20, 2, -.6),
              east=t + (box(6, 5, 40, 29, "stainless", -.6) + at(8, 7, 36, 25, Paint(cell)) + cut(8, 7, 36, 25) if x == 66 else vseam(17, 34)))
    b.box((30, 41, 46), (66, 80, 50), None, south=Paint(cell), north=Paint(cell))
    b.box((33, 41, 28), (63, 44, 68), brushed(0, "h"), up=brushed(.4, "h"))
    # crown: a deep flat-sided hood with sloping shoulders
    c = fill("blue", .8)
    b.box((6, 80, 17), (90, 101, 79), c, south=c + vseam(28, 56) + hseam(15) + bars(3, 11, 3, 3, 10) + castings("stainless", -.6, 7) + text("22 T", 60, 5) + light(30, 17, 24, 2, "cold", 6),
          east=c + vseam(20, 41) + hseam(15) + castings("stainless", -.6, 7) + louvre(24, 5, 14, 6), west=c + vseam(20, 41) + hseam(15) + castings("stainless", -.6, 7), north=c + vseam(28, 56) + hseam(15) + castings("stainless", -.6, 7) + light(30, 17, 24, 2, "cold", 6), down=fill("graphite", 0))
    b.box((5, 78, 16), (91, 80, 80), brushed(0, "h"), down=fill("graphite", 0))
    slope(b, (6, 17), (90, 79), 101, 9, (9, 9), fill("blue", .8))
    b.box((15, 109, 26), (81, 110, 70), None, up=fill("blue", .8) + vseam(33) + bars(3, -5, -4, 3, 7), south=None)
    for x in (32, 64):
        vcyl(b, (x, 48), 12, 110, 122, fill("graphite", 1) + slots((.6, .6, -1.6)), None, n=8)
        vcyl(b, (x, 48), 12, 122, 125, brushed(.4, "h"), fill("graphite", .8) + hseam(4, 18), n=8)
        vcyl(b, (x, 48), 7, 125, 126, Paint(lambda f: f.rect(0, 0, f.w, f.h, ("cold", 5, 1))), fill("graphite", 1) + slots((.6, -1)), n=8)
    b.box((16, 110, 27), (24, 116, 58), brushed(-.4), up=brushed(-.2) + slots((0, 0, -1.4)))       # chiller
    b.box((84, 9, 30), (91, 34, 44), brushed(-.8), up=brushed(0), east=brushed(-.8) + door(1, 2, 12, 21, vent=9) + light(3, 1, 3, 1, "go", 0))    # drive cabinet
    pipe(b, [(89, 34, 37), (89, 43, 37)], 3, "stainless", -.6)
    b.box((78, 9, 80), (90, 32, 90), low, up=low), b.box((78, 32, 80), (90, 42, 83), low, south=low + light(2, 2, 8, 6, "cold", 4) + light(3, 3, 5, 1, "cold", 6) + light(3, 5, 3, 1, "cold", 6))    # operator station
    b.box((17, 110, 62), (20, 118, 65), brushed(0))
    lamp(b, (17, 118, 62), (20, 121, 65), "go", 0), b.box((17, 121, 62), (20, 124, 65), fill("graphite", 1))
    lamp(b, (32, 77, 62), (64, 78, 65), "cold", 6), lamp(b, (32, 77, 31), (64, 78, 34), "cold", 6)
    for k, z in enumerate((57, 31)):
        r = m.part("ram%d" % k, anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-12, rate=2, wave="tri", offset=0))
        r.box((41, 62, z), (55, 90, z + 8), brushed(.9))
        r.box((37, 56, z - 2), (59, 62, z + 10), brushed(.2, "h") + shade(0, 4, 22, 2, -1.2))
    return m


MODELS = {
    "assembling-machine-1": assembler,
    "assembling-machine-2": assembler_2,
    "assembling-machine-3": assembler_3,
}
