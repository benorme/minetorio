"""Design A, Cleanroom. A semiconductor process bay: glazed hall on a louvred
raised floor, air handled through a full roof of fan units and big return ducts.
Beacon: a naval phased-array mast. Assembler: an enclosed machining centre."""
from kit import Model, anim
from kit.paint import Paint, at, emit, solid
from painters import (T, bars, brushed, cabinet, cols, door, flat, framed, hatch, hazard, lines, lit, louvre, mesh, panels, px, radial, readout, rotor, rows, turned)
from shapes import cyl, elbow, glaze, pad, rail


def room(d=0, seed=0):
    """A lit clean wall: pale panels under a lamp strip, with a darker skirting."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("room", 3 + d, 1))
        f.rect(0, 0, f.w, 2, ("room", 5, 1))
        f.rect(0, f.h - 4, f.w, 4, ("room", 1 + d, 1))
        for x in range(13, f.w, 14):
            f.rect(x, 2, 1, f.h - 6, ("room", 2 + d, 1))
    return Paint(fn)


def lab():
    m = Model("lab-cleanroom", (3, 3), "none", res=32, pose={"work": .3})
    b = m.part("body")
    pad(b, drain=(74, 90))
    # raised floor: a dark return-air plenum, louvred all round
    plen = flat("charcoal")
    grille = Paint(lambda f: [at(x, 1, min(18, f.w - x - 1), f.h - 1, louvre("charcoal"))(f) for x in range(2, f.w - 8, 20)])
    b.box((5, 3, 8), (74, 10, 90), plen, south=plen + grille, west=plen + grille, north=plen + grille)
    b.box((3, 10, 6), (77, 13, 92), flat("stainless"), up=mesh("room", -1))            # floor deck
    # hall: solid at the back, open glazed bay in front
    wall = panels("white", 23, 0)
    b.box((3, 13, 6), (77, 58, 66), wall, south=emit(room()))
    b.box((3, 52, 66), (77, 58, 92), wall, south=wall + lit(4, 4, "led", 0, 48, 1), down=emit(solid("room", 4)))
    b.box((3, 13, 89), (6, 52, 92), flat("white"))                                       # corner post
    # gowning lock, a separate white box with its own door
    b.box((55, 13, 66), (77, 52, 92), flat("white") + lines("white", (2, 19)), south=flat("white") + at(3, 4, 16, 35, door()), west=emit(room()))
    glaze(b, (6, 13, 90), (55, 52, 91), mull=16, trans=28)
    b.box((3, 13, 66), (6, 52, 89), flat("white"), east=emit(room()))
    # tools in the bay: lithography track under amber light, two process racks, an overhead wafer rail
    b.box((7, 13, 68), (25, 38, 82), flat("white", 1), south=flat("white", 1) + at(2, 3, 14, 11, emit(solid("litho", 1))) + at(3, 8, 12, 6, cols("graphite", (0, 2))) + at(2, 17, 14, 6, hatch("white", 0)),
          west=flat("white", 1) + at(2, 3, 12, 11, emit(solid("litho", 1))))
    b.box((28, 13, 67), (40, 44, 80), flat("graphite", 1), south=cabinet(seed=1))
    b.box((42, 13, 68), (53, 34, 84), flat("white"), south=cabinet("white", 0, seed=4), up=flat("white", 1))
    b.box((44, 34, 70), (51, 40, 78), brushed(), south=flat("stainless") + at(1, 1, 5, 4, readout(2)))
    b.box((7, 47, 78), (55, 49, 80), brushed("stainless", 0, True))
    shuttle = m.part("shuttle", anim=anim("slide", (0, 0, 0), (1, 0, 0), "work", scale=26, wave="tri"))
    shuttle.box((12, 41, 76), (19, 47, 82), flat("white", 1), south=flat("white", 1) + lit(2, 2, "led", 0, 3, 1))
    # steps and landing at the lock
    b.box((57, 3, 92), (75, 8, 94), flat("galv"), up=mesh("galv"))
    # roof: parapet, ceiling filter units with fans, two air handlers
    b.box((2, 58, 5), (78, 60, 93), flat("stainless", 1), up=panels("white", 25, 29, 0))
    for i, z in enumerate((49, 71)):
        for j, x in enumerate((6, 29)):
            b.box((x, 60, z), (x + 20, 64, z + 19), flat("white"), up=framed("white", 1, flat("graphite", -1), 2))
            r = m.part("fan%d%d" % (i, j), anim=anim("spin", (x + 10, 0, z + 9.5), (0, 1, 0), "work", scale=300))
            r.box((x + 2, 64, z + 2), (x + 18, 65, z + 17), rotor("stainless", -2), only=("up",))
    ahu = panels("white", 18, 0, 0, fix=True)
    b.box((8, 60, 9), (62, 82, 28), ahu, south=ahu + at(3, 4, 12, 14, louvre("galv")) + at(39, 4, 12, 14, louvre("galv")), west=framed("white", 0, louvre("galv"), 3),
          up=panels("white", 18, 0, 0))
    b.box((8, 60, 32), (40, 72, 45), ahu, south=ahu + at(18, 3, 12, 7, hatch("white")), up=flat("white") + at(3, 3, 26, 7, louvre("galv")))
    for x in (8, 60):
        b.box((x, 82, 9), (x + 2, 83, 28), flat("stainless"))
    # the return ducts: up out of the roof, over the east side and down into the plenum
    tube = turned("galv", 2, 12)
    for z in (14, 38, 62):
        cyl(b, (86, 10, z), 6, 62, tube, cap=flat("galv"))
        x0 = 62 if z == 14 else 60
        cyl(b, (x0, 76, z), 6, 84 - x0, tube, axis="x", cap=flat("galv", 1))
        elbow(b, (86, 76, z), 6, turned("galv", 2))
        if z != 14:
            elbow(b, (60, 76, z), 6, turned("galv", 2), 45)
            cyl(b, (60, 60, z), 6, 14, tube, cap=flat("galv"))
            b.box((52, 60, z - 8), (68, 64, z + 8), flat("galv", 1))
        for y in (24, 46, 66):
            cyl(b, (86, y, z), 7, 2, flat("stainless"))
        cyl(b, (72, 76, z), 7, 2, flat("stainless"), axis="x")
        b.box((79, 3, z - 7), (93, 10, z + 7), flat("charcoal", 1), up=flat("charcoal", 1))
    b.box((40, 61, 33), (52, 71, 44), flat("galv", 1), up=flat("galv", 1))
    # gas panel by the lock
    b.box((77, 16, 70), (81, 44, 86), flat("white"), east=flat("white") + at(1, 1, 14, 26, hatch("white")) + px(3, 4, "safety", 0, 3, 3) + lit(10, 4, "go", 0, 1, 1))
    for z in (72, 76, 80):
        b.box((78, 3, z), (80, 16, z + 1), flat("stainless", 1))
    return m


def beacon():
    m = Model("beacon-cleanroom", (3, 3), "none", res=32, pose={"work": 1.5})
    b = m.part("body")
    pad(b)
    b.box((4, 3, 4), (92, 9, 92), panels("charcoal", 22), up=panels("charcoal", 29, 29, 0) + at(37, 74, 14, 8, mesh("galv")))
    # tower: straight equipment storey, then a pylon whose faces lean in
    st = panels("radome", 19, 0)
    b.box((20, 9, 20), (76, 38, 76), st, south=st + at(20, 0, 16, 29, door("radome", 0)) + at(3, 6, 13, 16, louvre("radome")), east=st + at(4, 6, 14, 16, louvre("radome")) + at(24, 6, 28, 18, hatch("radome")),
          up=flat("radome", -1))
    b.box((18, 38, 18), (78, 41, 78), brushed("stainless", 0, True), up=flat("charcoal", 1))
    for i, (r, y0, y1) in enumerate(((21, 41, 60), (17, 60, 78), (13, 78, 96))):
        b.box((48 - r, y0, 48 - r), (48 + r, y1, 48 + r), flat("radome", -1))
    def array(f):
        f.rect(0, 0, f.w, f.h, T("radome", 0))
        for y in range(3, f.h - 3):
            for x in range(3, f.w - 3):
                edge = x in (3, f.w - 4) or y in (3, f.h - 4)
                f.set(x, y, T("graphite", -1) if edge else T("graphite", 1 if (x % 4 < 3 and y % 4 < 3) else -1))
        for x in range(6, f.w - 6, 4):
            f.set(x, 1, (*T("led", 0), 1))
    face = Paint(array)
    side = flat("radome", 0)
    for ax, ang, lo, hi, piv, d in (("x", -12, (28, 42, 71), (68, 92, 74), (48, 42, 72), "south"), ("x", 12, (28, 42, 22), (68, 92, 25), (48, 42, 24), "north"),
                                    ("z", 12, (71, 42, 28), (74, 92, 68), (72, 42, 48), "east"), ("z", -12, (22, 42, 28), (25, 92, 68), (24, 42, 48), "west")):
        b.box(lo, hi, side, rot=(ax, ang, piv), **{d: face})
    b.box((33, 94, 33), (63, 100, 63), panels("radome", 15), up=panels("radome", 15, 15, 0), south=panels("radome", 15) + Paint(lambda f: f.rect(3, 3, f.w - 6, 1, (*T("led", 1), 1))),
          east=panels("radome", 15) + Paint(lambda f: f.rect(3, 3, f.w - 6, 1, (*T("led", 1), 1))))
    b.box((37, 100, 37), (59, 104, 59), flat("orange"), up=flat("obswhite") + at(6, 6, 10, 10, flat("orange")))
    rail(b, 19, 77, 76, 77, 41, 17), rail(b, 19, 77, 19, 20, 41, 17), rail(b, 76, 77, 19, 77, 41, 17), rail(b, 19, 20, 19, 77, 41, 17)
    sp = m.part("esm", anim=anim("spin", (48, 0, 48), (0, 1, 0), "work", scale=60))
    sp.box((46, 104, 46), (50, 110, 50), flat("stainless"))
    sp.box((38, 110, 46), (58, 114, 50), flat("radome", 1), south=flat("radome", 1) + px(2, 1, "orange", 0, 16, 2))
    m.part("lamp").box((57, 104, 57), (59, 108, 59), flat("red"), glow=True)
    for x, z in ((8, 8), (76, 8), (8, 74)):                                              # cooling skids at the corners
        b.box((x, 9, z), (x + 12, 25, z + 14), flat("graphite", 1), south=cabinet(screen=False, seed=x), east=flat("graphite", 1) + at(2, 3, 10, 10, louvre("graphite", 1)), up=framed("graphite", 1, mesh(), 2))
    for z in (24, 64):
        b.box((10, 9, z), (20, 13, z + 6), flat("stainless", -1))
    return m


def assembler():
    m = Model("assembling-machine-3-cleanroom", (3, 3), "none", res=32, pose={"work": .3})
    b = m.part("body")
    pad(b, d=-1)
    b.box((4, 3, 10), (92, 9, 88), flat("charcoal", -1))
    base = panels("charcoal", 22, 0, 1)
    b.box((3, 9, 9), (93, 26, 89), base, south=base + at(4, 3, 18, 11, hatch("charcoal", 1)) + at(66, 3, 20, 11, louvre("charcoal", 1)), up=brushed("stainless", -1))
    # rear machine room and roof beam, front enclosure open behind glass
    blue = panels("blue", 22, 0, 0, fix=True)
    b.box((3, 26, 9), (93, 100, 42), blue, south=blue + at(3, 4, 84, 9, louvre("blue")) + at(0, 32, 90, 42, panels("room", 18, 0, -2) + Paint(lambda f: f.rect(0, 0, f.w, 2, ("led", 2, 1)))))
    b.box((3, 68, 42), (93, 84, 86), blue, south=blue + bars(3, 4, 3) + at(60, 4, 24, 8, louvre("blue")), down=emit(solid("room", 4)))
    b.box((3, 26, 42), (9, 68, 86), flat("blue"))
    b.box((73, 26, 42), (93, 68, 86), blue, south=flat("blue") + at(3, 6, 14, 12, framed("graphite", 0, readout(1), 1)) + at(3, 20, 14, 5, cols("graphite", (1, -1))) + lit(5, 28, "amber", 0, 2, 2) + lit(11, 28, "go", 0, 2, 2),
          east=blue + at(3, 6, 22, 36, hatch("blue")))
    cyl(b, (93, 58, 26), 14, 2, flat("stainless"), axis="x", cap=radial("blue", 1, 18, -1, (5, 9)))          # tool magazine drum, let into the side
    glaze(b, (9, 26, 84), (73, 68, 85), mull=32, trans=0, m="blue", d=0, edge=2)
    b.box((38, 40, 85), (39, 54, 87), flat("stainless", 1)), b.box((43, 40, 85), (44, 54, 87), flat("stainless", 1))    # door pulls
    b.box((3, 66, 86), (93, 68, 88), brushed("stainless", 1, True))
    # inside: trunnion table, workpiece, tall spindle
    b.box((14, 26, 52), (22, 44, 70), flat("white")), b.box((58, 26, 52), (66, 44, 70), flat("white"))
    t = m.part("table", anim=anim("spin", (0, 38, 61), (1, 0, 0), "work", scale=40, offset=-14, wave="tri"))
    t.box((22, 34, 48), (58, 38, 74), brushed("stainless"), up=rows("steel", (0, 0, 0, -2)))
    t.box((33, 38, 55), (47, 45, 67), flat("steel", 1), up=framed("steel", 2, flat("steel", -1), 2))
    s = m.part("spindle", anim=anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=6, wave="tri"))
    s.box((31, 56, 48), (49, 80, 66), flat("white"), south=flat("white") + lines("white", (5, 12)) + lit(7, 18, "led", 1, 4, 1))
    cyl(s, (40, 49, 58), 3, 7, flat("steel", 1))
    # roof: fan units, mist extractor and its duct, tool carousel on the east
    b.box((2, 84, 42), (94, 86, 87), brushed("stainless", 0, True), up=panels("blue", 23, 0, 0) + bars(3, 4, -4))
    b.box((2, 100, 8), (94, 102, 43), brushed("stainless", 0, True), up=panels("blue", 23, 0, 0))
    for i, x in enumerate((8, 34)):
        b.box((x, 86, 50), (x + 22, 92, 74), flat("white"), up=framed("white", 0, flat("graphite", -1), 2))
        r = m.part("fan%d" % i, anim=anim("spin", (x + 11, 0, 62), (0, 1, 0), "work", scale=300))
        r.box((x + 2, 92, 53), (x + 20, 93, 71), rotor("stainless", -2), only=("up",))
    b.box((8, 102, 12), (42, 116, 38), panels("white", 17, 0), south=panels("white", 17, 0) + at(4, 3, 10, 8, louvre("galv")), up=flat("white") + at(4, 4, 26, 18, louvre("galv")))
    tube = turned("galv", 2, 10)
    cyl(b, (42, 109, 25), 5, 22, tube, axis="x", cap=flat("galv"))
    elbow(b, (66, 109, 25), 5, turned("galv", 2))
    cyl(b, (66, 102, 25), 5, 6, tube, cap=flat("galv", 1))
    for i in range(3):                                                                   # status stack
        m.part("st%d" % i).box((84, 90 + i * 4, 78), (88, 94 + i * 4, 82), flat(("red", "amber", "go")[i]) if i == 2 else flat("orange" if i == 0 else "litho", -1), glow=i == 2)
    b.box((85, 86, 79), (87, 90, 81), flat("stainless"))
    # part ports north and south at table height
    for z0, z1 in ((89, 95), (2, 9)):
        b.box((28, 3, z0), (54, 22, z1), flat("charcoal", 1), up=rows("steel", (1, 0, -1)))
        b.box((26, 22, z0), (28, 30, z1), flat("stainless")), b.box((54, 22, z0), (56, 30, z1), flat("stainless"))
    return m


def models():
    return [lab(), beacon(), assembler()]
