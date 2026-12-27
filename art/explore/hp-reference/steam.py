"""Steam: a packaged shell boiler with its firebox to the south, and a
horizontal mill engine driving a generator off a heavy flywheel."""
from rig import *
from chemical import bolt_ring, nozzle
from furnaces import blaze, soot


def boiler():
    m = Plant("boiler", (3, 2), "early")
    b = m.part("body")
    gr, iron = flat("kiosk"), flat("cast")
    slab(b, 1, 1, 95, 63, 4, joint=48)
    Y, Z = 36, 27
    for x in (30, 66):                                                              # cast cradles
        b.box((x, 4, Z - 16), (x + 6, 24, Z + 16), iron, east=iron + rib_v(8, 22, w=1), west=iron + rib_v(8, 22, w=1))
    shell = gr + rivet_row(3, 5) + rivet_row(-4, 5)
    drum(b, (24, Y, Z), 21, 56, shell, "x", n=20)
    disc(b, (23, Y, Z), 21, 1, gr, "x", n=20)
    for x in (36, 52, 68):
        disc(b, (x, Y, Z), 22, 2, flat("steel", -1), "x", n=20, under=False)          # lagging bands
    # smokebox and stack to the east
    drum(b, (80, Y, Z), 23, 11, iron, "x", n=20)
    disc(b, (91, Y, Z), 22, 2, flat("cast", 1) + bolt_ring(22) + px(None, 14, "steel", -2, 18, 2), "x", n=20)
    handwheel(b, (94, Y, Z), "x", 4, "steel")
    drum(b, (85, 56, Z), 8, 34, iron + rivet_col(0, 5) + soot(0, 12, 0, 99, 1), n=12)
    disc(b, (85, 72, Z), 9, 1, flat("cast", 1), n=12), disc(b, (85, 89, Z), 10, 3, flat("cast", 0), n=12)
    m.part("smoke").box((78, 92, Z - 7), (92, 93, Z + 7), round_cut(flat("rubber", -4), 0, 12), only=("up",), solid=False)
    # firebox at the west end: brick setting, twin iron doors, fire behind the bars
    b.box((3, 4, 5), (26, 16, 49), stonework(0, 11, 6), up=stonework(0))
    b.box((5, 16, 7), (24, 54, 47), gr, side=gr + rivet_row(2, 4) + rivet_row(-3, 4) + rivet_col(1, 4) + rivet_col(-2, 4), up=gr + rivet_row(1, 4) + bars(1, x=4, y=-5, w=3, h=9))
    fd = iron + rib_h(2, w=1) + rib_v(None, w=1) + nameplate(None, 3, 7, 4)
    b.box((7, 28, 47), (22, 42, 49), iron, south=fd)
    grate_ = Paint(lambda f: (blaze(13, 9).fn(f), [f.rect(x, 0, 1, f.h, T("cast", -3)) for x in range(1, f.w, 3)]))
    m.part("fire").box((8, 18, 47), (21, 27, 48), grate_, only=("south",), solid=False)
    b.box((6, 16, 47), (23, 18, 52), iron, up=flat("rust", -1)), b.box((6, 27, 47), (23, 28, 50), iron)
    m.part("fire2").box((4, 18, 18), (5, 27, 34), Paint(lambda f: (blaze(16, 9).fn(f), [f.rect(x, 0, 1, f.h, T("cast", -3)) for x in range(1, f.w, 3)])), only=("west",), solid=False)
    # coal bunker beside it
    b.box((30, 4, 46), (52, 13, 61), iron, up=flat("rubber", 0) + Paint(lambda f: [f.step(x, y, hash_(x // 2, y // 2) % 5 - 2) for y in range(f.h) for x in range(f.w)]))
    # steam dome, safety valves, steam main to the north port
    drum(b, (48, 55, Z), 9, 10, gr, n=12), disc(b, (48, 57, Z), 11, 2, flat("steel", -1), n=12)
    dome(b, (48, 65, Z), 9, gr, ((0, 2), (3, 2)))
    for x in (64, 70):
        drum(b, (x, 57, Z), 2, 8, flat("steel", 0), n=6, cap=flat("copper", 0))
    pipe(b, [(46, 69, Z - 2), (46, 73, Z - 2), (46, 73, 4), (46, 12, 4)], 5, galv())
    drum(b, (48, 12, 1), 5, 7, galv(), "z", n=8), disc(b, (48, 12, 1), 8, 3, flat("steel", 0) + bolt_ring(8), "z", n=8)
    handwheel(b, (48, 81, 14), "y", 4), b.box((47, 76, 13), (49, 81, 15), flat("steel", 0))
    # feedwater through from west to east at the south side
    drum(b, (1, 12, 48), 5, 94, galv(), "x", n=8)
    for x in (1, 92):
        disc(b, (x, 12, 48), 8, 3, flat("steel", 0) + bolt_ring(8), "x", n=8)
    pipe(b, [(58, 14, 47), (58, 34, 47)], 3, galv(-1), flat("steel", 0))
    # water gauge, pressure dial
    b.box((56, 34, 46), (64, 48, 49), iron, south=iron + px(2, 2, "glass", 2, 1, 10) + gauge(-1, 2))
    b.box((26, 57, Z + 6), (80, 58, Z + 15), grate("steel", -1), solid=False), rail(b, 26, Z + 14, 78, Z + 14, 58)
    rungs(b, 76, Z + 25, 4, 74, "south", 8)
    return m


def engine():
    m = Plant("steam-engine", (3, 5), "early", pose={"work": .3})
    b = m.part("body")
    gr, iron = flat("kiosk"), flat("cast")
    slab(b, 1, 1, 95, 159, 4, joint=53)
    b.box((14, 4, 18), (52, 14, 150), concrete(0), up=concrete(1))                  # engine plinth
    b.box((66, 4, 66), (92, 16, 128), concrete(0), up=concrete(1))
    CY, SZ = 36, 104                                                                # centre line, crank shaft
    # cylinder, lagged and banded, with a valve chest on its flank
    b.box((22, 14, 28), (44, 24, 66), iron, east=iron + rib_v(8, 26, w=2), west=iron + rib_v(8, 26, w=2))
    drum(b, (33, CY, 26), 14, 40, gr + rivet_row(3, 4) + rivet_row(-4, 4), "z", n=16)
    for z in (24, 65):
        disc(b, (33, CY, z), 16, 3, flat("steel", -2) + bolt_ring(16), "z", n=16)
    for z in (38, 52):
        disc(b, (33, CY, z), 15, 1, flat("steel", 0), "z", n=16, under=False)
    b.box((47, 27, 30), (57, 47, 62), iron, east=iron + bolts(2, "steel") + bolts(5) + nameplate(None, 7, 13, 6), up=flat("cast", 1))
    # steam in from the north port, exhaust away to the south one
    drum(b, (48, 12, 1), 5, 17, galv(), "z", n=8), disc(b, (48, 12, 1), 8, 3, flat("steel", 0) + bolt_ring(8), "z", n=8)
    pipe(b, [(46, 10, 16), (46, 60, 16), (46, 60, 46)], 5, galv()), b.box((46, 47, 44), (52, 61, 50), galv())
    handwheel(b, (48, 72, 30), "y", 5), b.box((47, 65, 29), (49, 72, 31), flat("steel", 0)), b.box((44, 59, 26), (53, 66, 35), iron)
    pipe(b, [(8, 24, 46), (8, 10, 46), (8, 10, 146), (46, 10, 146)], 5, galv()), pipe(b, [(8, 24, 44), (20, 24, 44)], 5, galv())
    drum(b, (48, 12, 144), 5, 15, galv(), "z", n=8), disc(b, (48, 12, 156), 8, 3, flat("steel", 0) + bolt_ring(8), "z", n=8)
    # crosshead guides: a trunk bed open at the sides
    b.box((24, 14, 66), (42, 22, 118), gr, east=gr + rib_h(1, w=1) + weld_v(16, 34), west=gr + rib_h(1, w=1), up=machined(-3))
    b.box((26, 28, 67), (40, 30, 90), gr, up=machined(-1)), b.box((26, 42, 67), (40, 45, 90), gr)
    for x in (26, 37):
        b.box((x, 22, 86), (x + 3, 45, 90), gr), b.box((x, 22, 67), (x + 3, 28, 71), gr)
    # main bearings, one each side of the crank web and an outer one past the wheel
    for x0, x1, y0 in ((18, 25, 14), (41, 49, 14), (72, 79, 16)):
        b.box((x0, y0, SZ - 11), (x1, 30, SZ + 11), gr, east=gr + rib_v(9, w=2)), b.box((x0, 30, SZ - 8), (x1, 43, SZ + 8), gr), b.box((x0 + 1, 43, SZ - 5), (x1 - 1, 46, SZ + 5), gr)
        b.box(((x0 + x1) // 2 - 1, 46, SZ - 1), ((x0 + x1) // 2 + 1, 50, SZ + 1), flat("copper", 0))
    # flywheel in its pit, crank, shaft
    w = m.part("wheel", anim=anim("spin", (33, CY, SZ), (1, 0, 0), "work", scale=360))
    drum(w, (15, CY, SZ), 4, 66, machined(0), "x", n=8, cap=flat("steel", -1))
    drum(w, (54, CY, SZ), 32, 10, machined(-2, m="cast"), "x", n=20)
    for x0, x1, d in ((54, 64, 1), (57, 61, -2)):
        w.box((x0, CY - 32, SZ - 32), (x1, CY + 32, SZ + 32), spokes("cast", d, 5, 7, 6, 2.6), only=("east", "west"), solid=False)
    w.box((27, CY - 6, SZ - 15), (30, CY + 6, SZ + 9), flat("steel", -1)), w.box((36, CY - 6, SZ - 15), (39, CY + 6, SZ + 9), flat("steel", -1))
    drum(w, (29, CY, SZ - 11), 3, 8, machined(1), "x", n=8)
    # piston rod and connecting rod
    r = m.part("rod", anim=anim("slide", (0, 0, 0), (0, 0, 1), "work", scale=10, offset=-5, wave="tri"))
    drum(r, (33, CY, 60), 2, 20, machined(2), "z", n=6)
    r.box((28, 30, 74), (38, 42, 84), flat("steel", 0), east=flat("steel", 0) + bolts(2))
    r.box((31, CY - 2, 82), (35, CY + 3, SZ + 2), machined(1))
    # condenser and air pump in the corner by the steam main
    drum(b, (76, 4, 30), 13, 4, flat("cast"), n=12), drum(b, (76, 8, 30), 12, 36, gr + rivet_row(4, 4) + rivet_row(-5, 4), n=16)
    disc(b, (76, 26, 30), 13, 1, flat("steel", -1), n=16), dome(b, (76, 44, 30), 12, gr, ((0, 2), (3, 2), (7, 1)))
    drum(b, (76, 49, 30), 3, 6, flat("steel", 0), n=8, cap=flat("copper", 0))
    pipe(b, [(57, 32, 40), (66, 32, 40), (66, 32, 32)], 4, galv(-1), flat("steel", 0)), pipe(b, [(74, 12, 42), (74, 12, 58), (57, 12, 58)], 4, galv(-1), flat("steel", 0))
    rungs(b, 89, 26, 4, 46, "east", 8)
    # generator on the outer block, exciter and brush cover
    motor_ = ribbed("kiosk", (1, 0, -2, -1))
    drum(b, (80, 38, SZ), 18, 12, motor_, "x", n=16)
    disc(b, (78, 38, SZ), 15, 2, flat("kiosk", 0), "x", n=16), disc(b, (92, 38, SZ), 15, 2, flat("kiosk", 1) + bolt_ring(15) + Paint(lambda f: [f.set(x, y, T("ink")) for x in range(f.w) for y in range(f.h) if 6 < math.hypot(x - 14.5, y - 14.5) < 10 and (x + y) % 3]), "x", n=16)
    b.box((80, 16, SZ - 14), (92, 24, SZ + 14), gr), b.box((82, 55, SZ - 7), (91, 62, SZ + 7), gr, up=gr + bars(1, x=3, y=3))
    # governor
    g = m.part("governor", anim=anim("spin", (33, 0, 58), (0, 1, 0), "work", scale=720))
    b.box((31, 50, 56), (35, 58, 60), iron)
    g.box((32, 58, 57), (34, 70, 59), flat("steel", 0)), g.box((26, 61, 57), (40, 62, 59), flat("steel", -1)), g.box((24, 59, 56), (28, 63, 60), flat("cast", 1)), g.box((38, 59, 56), (42, 63, 60), flat("cast", 1))
    # wheel guard rails, lubricator, bars
    rail(b, 50, 68, 68, 68, 4), rail(b, 50, 141, 68, 141, 4), rail(b, 16, 124, 16, 150, 14), rail(b, 17, 149, 50, 149, 14)
    b.box((20, 14, 126), (46, 30, 146), gr, up=gr + bars(1, x=4, y=4, w=3, h=10) + panel(11, 3, 12, 14), east=gr + louvre(4, 4, 12, 9), south=gr + panel(3, 3, 20, 11))
    return m


def models():
    return [boiler(), engine()]
