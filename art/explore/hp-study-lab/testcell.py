"""Design D, Test cell. A thermal-vacuum chamber with its great round door run
aside on rails, the experiment lit inside, a glazed control room above.
Beacon: a Helmholtz coil pair. Assembler: a robot cell under a gantry."""
import math
from kit import Model, anim
from kit.paint import Paint, at, emit, solid
from painters import (T, bars, brushed, cabinet, cols, door, flat, framed, hatch, hazard, ladder, lines, lit, louvre, mesh, panels, px, radial, readout, rotor, rows, turned)
from shapes import cyl, disc, glaze, hoop, pad, plate, rail, shell, strut, tube
from cleanroom import room
from containment import port


def mirrored(part, w=96):
    """A part whose boxes are laid out left for right."""
    make, swap = part.box, {"east": "west", "west": "east"}

    def box(lo, hi, paint, rot=None, only=None, **kw):
        lo, hi = (w - hi[0], *lo[1:]), (w - lo[0], *hi[1:])
        if rot:
            v = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[rot[0]] if isinstance(rot[0], str) else rot[0]
            rot = (v[0], -v[1], -v[2]), rot[1], (w - rot[2][0], *rot[2][1:])
        return make(lo, hi, paint, rot=rot, only=only and [swap.get(k, k) for k in only], **{swap.get(k, k): v for k, v in kw.items()})
    part.box = box
    return part


def lab():
    m = Model("lab-testcell", (3, 3), "none", res=32, pose={"work": .3})
    m.part = lambda name, make=m.part, **kw: mirrored(make(name, **kw))     # laid out with the chamber west, built with it east
    b = m.part("body")
    pad(b, drain=(74, 90))
    c = (30, 38)
    # vessel on saddles
    for z in (12, 32, 50):
        b.box((8, 3, z), (52, 18, z + 6), flat("charcoal", 1), south=flat("charcoal", 1) + lines("charcoal", (14, 29), (), 0))
    b.box((6, 3, 6), (54, 6, 60), flat("charcoal", 0))
    skin = turned("white", 0, 0)
    shell(b, (30, 38, 0), "z", [(12, 3), (22, 6), (26, 12)], 24, flat("white"))           # domed rear head
    plate(b, (30, 38, 0), 12, 0, "z", 3, flat("stainless"), 0)
    cyl(b, (30, 38, 12), 26, 26, skin, axis="z", cap=flat("graphite"))
    # the open front length: outer skin, a black shroud, a lamp ring, the back wall
    shell(b, (30, 38, 0), "z", [(26, 38), (26, 58)], 24, skin, None)
    fins = Paint(lambda f: [f.rect(0, y, f.w, 1, T("graphite", 1 if y % 5 == 0 else -1)) for y in range(f.h)])
    shell(b, (30, 38, 0), "z", [(24, 36), (24, 60)], 24, None, fins)
    def back(f):
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2)
                f.set(x, y, ("led", 2, 1) if r < 5 else ("beam", 2, 1) if r < 7 else T("steel", 0) if r < 9 else ("beam", 0, 1) if 17 <= r < 18.5 else T("graphite", 1 if (x + y) % 6 else 0))
    plate(b, (30, 38, 0), 25, 0, "z", 39, Paint(back))
    for z in (14, 26, 38):                                                              # stiffening hoops
        tube(b, (30, 38, z), 28, 26, 3, "z", flat("white", 1), None, flat("white", 0))
    tube(b, (30, 38, 56), 30, 24, 5, "z", brushed("stainless", 1), flat("stainless", -1), radial("stainless", 1, 24, -2, (27,)))
    # the experiment on its trolley, half drawn out on rails
    for x in (22, 36):
        b.box((x, 3, 60), (x + 2, 5, 94), flat("steel"), up=flat("steel", 2))
        b.box((x, 14, 40), (x + 2, 18, 60), flat("steel"), up=flat("steel", 2))
    t = m.part("trolley", anim=anim("slide", (0, 0, 0), (0, 0, 1), "work", scale=10, wave="tri"))
    t.box((21, 5, 56), (39, 8, 72), flat("charcoal", 1), south=hazard(0, 0, 18, 3))
    for x in (23, 34):
        t.box((x, 8, 58), (x + 3, 18, 70), flat("stainless", 0))
    t.box((20, 18, 52), (40, 21, 74), flat("white", 1), up=mesh("graphite", 1))
    t.box((24, 21, 57), (36, 25, 69), flat("graphite", 1))
    t.box((23, 25, 56), (37, 31, 70), flat("steel", 1), side=panels("steel", 5, 0, 1))
    cells = framed("stainless", 1, Paint(lambda f: [f.set(x, y, T("glass", 1 if x % 4 and y % 4 else 2)) for y in range(f.h) for x in range(f.w)]))
    t.box((23, 31, 56), (37, 42, 70), brushed("stainless", 2), side=cells, up=flat("stainless", 2))
    t.box((25, 42, 58), (35, 46, 68), flat("graphite", 1), up=framed("stainless", 1, emit(solid("beam", 1)), 2))
    strut(t, (30, 46, 63), (30, 56, 63), flat("stainless", 1), 1)
    t.box((26, 54, 62), (34, 55, 64), flat("obswhite"))
    # the door, rolled aside in front of the plant room
    d = m.part("door")
    cyl(d, (69, 36, 66), 26, 5, brushed("stainless", 1), axis="z", cap=radial("stainless", 1, 12, -1, (25, 14)))
    shell(d, (69, 36, 0), "z", [(25, 71), (18, 76), (7, 79)], 24, flat("white", 1))
    plate(d, (69, 36, 0), 8, 0, "z", 80, port(1))
    d.box((50, 5, 65), (90, 13, 72), flat("charcoal", 1), south=flat("charcoal", 1) + hazard(0, 6, 40, 2))
    b.box((45, 3, 66), (94, 5, 71), flat("steel"), up=rows("steel", (2, -1, -1, 2, 0)))
    # plant room under the control room
    wall = panels("white", 18, 0)
    b.box((60, 3, 6), (93, 56, 60), wall, south=wall, east=wall + at(4, 17, 16, 35, door()) + at(28, 10, 20, 18, louvre("galv")))
    b.box((58, 3, 6), (93, 8, 61), flat("charcoal"))
    b.box((56, 20, 16), (60, 26, 46), flat("stainless"))
    # control room, glazed on three sides, looking down on the chamber mouth
    b.box((48, 56, 4), (95, 60, 78), panels("white", 24, 0, 1), up=mesh("room", 0), down=panels("white", 24, 24, -1))
    b.box((48, 60, 4), (95, 84, 30), panels("white", 23, 0), south=emit(room()))
    b.box((48, 60, 30), (51, 84, 36), flat("white")), b.box((92, 60, 30), (95, 84, 36), flat("white"))
    b.box((48, 60, 75), (51, 84, 78), flat("white", 1)), b.box((92, 60, 75), (95, 84, 78), flat("white", 1))
    glaze(b, (51, 60, 76), (92, 84, 77), mull=20)
    glaze(b, (93, 60, 36), (94, 84, 75), mull=20)
    glaze(b, (49, 60, 36), (50, 84, 75), mull=20)
    b.box((56, 60, 64), (88, 67, 72), flat("white", 1), up=flat("graphite", 1))
    for x, k in ((58, 0), (73, 1)):
        b.box((x, 67, 68), (x + 13, 76, 69), flat("graphite"), south=framed("graphite", 0, readout(k), 1), north=framed("graphite", 0, readout(k), 1))
    b.box((58, 60, 30), (86, 78, 36), flat("graphite", 1), south=at(0, 0, 14, 18, cabinet(seed=6)) + at(14, 0, 14, 18, cabinet(seed=9)))
    b.box((47, 84, 3), (96, 89, 79), panels("white", 24, 0, 1) + lit(1, 3, "led", 0, 47, 1), up=panels("white", 24, 25, 1), down=emit(solid("room", 5)))
    b.box((54, 89, 10), (80, 101, 32), panels("white", 13, 0), south=panels("white", 13, 0) + at(3, 3, 20, 6, louvre("galv")), up=framed("white", 1, flat("graphite", -1), 2))
    r = m.part("fan", anim=anim("spin", (29, 0, 21), (0, 1, 0), "work", scale=300))
    r.box((57, 101, 11), (77, 102, 31), rotor("stainless", -2), only=("up",))
    b.box((86, 89, 10), (88, 116, 12), flat("stainless", 1)), b.box((84, 108, 9), (90, 109, 13), flat("stainless"))
    # cryopumps standing on the vessel, and a vent line
    for z in (18, 31):
        cyl(b, (30, 63, z), 6, 11, turned("stainless", 1, 6), cap=radial("stainless", 1, 8, -2, (4,)))
        cyl(b, (30, 74, z), 3, 5, flat("graphite", 1), cap=flat("graphite", 2))
    cyl(b, (14, 52, 48), 4, 14, flat("stainless", 1), cap=flat("stainless", 1))
    b.box((36, 66, 17), (48, 69, 20), flat("stainless", 0))
    return m


def coil(b, x0, x1, c, ro, ri):
    """One ring of the pair: a radome-grey former, copper winding showing in the channel."""
    y, z = c
    tube(b, (x0, y, z), ro, ri, x1 - x0, "x", rows("copper", (0, 1, -1)), flat("radome", -1), radial("radome", 0, 12, -1, (ri + 2, ro - 1)))
    for x in (x0 - 1, x1 - 2):
        tube(b, (x, y, z), ro + 2, ro - 2, 3, "x", flat("radome", 1), None, radial("radome", 1, 24, -1))


def beacon():
    m = Model("beacon-testcell", (3, 3), "none", res=32, pose={"work": .3})
    b = m.part("body")
    pad(b)
    b.box((4, 3, 4), (92, 9, 92), panels("charcoal", 22), up=panels("charcoal", 29, 29))
    for x in (12, 68):
        coil(b, x, x + 16, (52, 48), 38, 28)
        b.box((x + 1, 9, 26), (x + 15, 22, 70), panels("radome", 0, 22, 0), south=flat("radome") + lines("radome", (6,)))
        b.box((x - 2, 9, 22), (x + 18, 12, 74), flat("steel", -1))
        m.part("led%d" % x).box((x + 6, 93, 46), (x + 10, 96, 50), flat("red"), glow=True)
        for z in (32, 60):
            b.box((x + 3, 86 - 2, z), (x + 13, 88 - 2, z + 4), flat("orange"))
    for y, z in ((79, 21), (79, 75), (25, 21), (25, 75)):                                 # tie bars hold the spacing
        cyl(b, (28, y, z), 2, 40, brushed("stainless", 1), axis="x")
    # the emitter on its stand, where the field is even
    cyl(b, (48, 9, 48), 14, 5, flat("charcoal", 1), cap=flat("charcoal", 1))
    cyl(b, (48, 14, 48), 6, 24, turned("ceramic", 0, 4), cap=flat("ceramic"))
    cyl(b, (48, 38, 48), 10, 3, brushed("stainless", 1, True), cap=flat("stainless", 1), down=flat("stainless", -1))
    e = m.part("emitter", anim=anim("spin", (48, 0, 48), (0, 1, 0), "work", scale=90))
    shell(e, (48, 53, 48), "y", [(4, -11), (10, -5), (11, 0), (10, 5), (4, 11)], 8, lambda k, i: emit(solid("beam", 2)) if i % 2 == 0 and k in (1, 2) else flat("stainless", 1))
    disc(e, (48, 48), 5, 0, 63, flat("stainless", 1))
    b.box((36, 9, 70), (60, 32, 88), flat("graphite", 1), south=at(0, 0, 12, 23, cabinet(seed=3)) + at(12, 0, 12, 23, cabinet(seed=7)), up=framed("graphite", 1, mesh(), 2))
    for x in (28, 60):
        b.box((x, 9, 76), (x + 8, 12, 80), flat("copper"))
    b.box((40, 9, 8), (56, 26, 22), flat("graphite", 1), up=framed("graphite", 1, mesh(), 2), north=flat("graphite", 1) + at(2, 2, 12, 12, louvre("graphite", 1)))
    return m


def arm(m, name, x, z, yaw, lift, bend, tool):
    """A floor-standing six-axis robot in white, reaching in to the table."""
    s = m.part(name, anim=anim("spin", (x, 0, z), (0, 1, 0), "work", scale=16, offset=yaw - 8, wave="tri"))
    cyl(s, (x, 17, z), 9, 6, flat("white", 1), cap=flat("white", 1))
    s.box((x - 6, 23, z - 6), (x + 6, 34, z + 6), flat("white"), south=flat("white") + lines("white", (3, 8)))
    cyl(s, (x - 7, 33, z), 6, 14, flat("graphite", 1), axis="x", cap=radial("graphite", 2, 6, -2, (4,)))
    u = math.radians(lift)
    with s.rotated("x", lift, (x, 33, z)):
        s.box((x - 4, 33, z - 4), (x + 4, 63, z + 4), flat("white", 1), side=flat("white", 1) + lines("white", (), (4, -5)))
        s.box((x + 4, 36, z - 1), (x + 6, 60, z + 1), flat("rubber"))
    ey, ez = 33 + 30 * math.cos(u), z + 30 * math.sin(u)
    cyl(s, (x - 6, round(ey), round(ez)), 5, 12, flat("graphite", 1), axis="x", cap=radial("graphite", 2, 6, -2, (3,)))
    w = lift + bend
    with s.rotated("x", w, (x, round(ey), round(ez))):
        Y, Z = round(ey), round(ez)
        s.box((x - 3, Y, Z - 3), (x + 3, Y + 22, Z + 3), flat("white", 1), side=flat("white", 1) + lines("white", (), (4,)))
        s.box((x - 2, Y + 22, Z - 2), (x + 2, Y + 27, Z + 2), flat("graphite", 1))
        if tool == "weld":
            s.box((x - 1, Y + 27, Z - 1), (x + 1, Y + 31, Z + 1), flat("copper", 1))
            s.box((x - 1, Y + 31, Z - 1), (x + 1, Y + 33, Z + 1), emit(solid("led", 2)), glow=True)
        else:
            s.box((x - 4, Y + 27, Z - 3), (x + 4, Y + 29, Z + 3), flat("steel"))
            for q in (-4, 2):
                s.box((x + q, Y + 29, Z - 1), (x + q + 2, Y + 33, Z + 1), flat("steel", 1))


def assembler():
    m = Model("assembling-machine-3-testcell", (3, 3), "none", res=32, pose={"work": .3})
    b = m.part("body")
    pad(b, d=-1)
    base = panels("charcoal", 22, 0, 1)
    b.box((3, 3, 3), (93, 14, 93), base, south=base + at(4, 2, 16, 8, hatch("charcoal", 1)) + at(70, 2, 16, 8, louvre("charcoal", 1)))
    b.box((3, 14, 3), (93, 17, 93), flat("blue"), up=flat("blue", 0) + at(6, 6, 78, 78, panels("stainless", 26, 26, -2)))
    # portal: four posts and a deep blue ring beam
    for x in (3, 80):
        for z in (3, 80):
            b.box((x, 17, z), (x + 13, 84, z + 13), panels("blue", 0, 34), **({"south": panels("blue", 0, 34) + lit(6, 8, "led", 0, 1, 50)} if z == 80 else {}))
    beam = panels("blue", 24, 0)
    b.box((2, 84, 2), (94, 100, 18), beam, up=flat("blue"))
    b.box((2, 84, 78), (94, 100, 94), beam, south=beam + bars(3, 4, 4) + lit(24, 13, "led", 0, 64, 1), up=flat("blue") + bars(3, 4, 4))
    b.box((2, 84, 18), (18, 100, 78), beam, up=flat("blue"))
    b.box((78, 84, 18), (94, 100, 78), beam, up=flat("blue"))
    for x in (30, 60):                                                                    # crane rails, trolley, spindle
        b.box((x, 92, 18), (x + 5, 98, 78), brushed("stainless", 1, True), up=brushed("stainless", 1))
    g = m.part("carriage", anim=anim("slide", (0, 0, 0), (0, 0, 1), "work", scale=20, offset=-10, wave="tri"))
    g.box((28, 98, 38), (67, 106, 58), flat("white", 1), south=flat("white", 1) + hazard(0, 6, 39, 2), up=panels("white", 19, 0, 1))
    g.box((41, 76, 42), (54, 98, 54), flat("white"), south=flat("white") + lines("white", (6,)))
    g.box((45, 66, 46), (50, 76, 50), flat("steel", 1))
    cyl(g, (47, 106, 48), 6, 9, turned("graphite", 1, 4), cap=radial("graphite", 2, 8, -2, (3,)))
    # turntable and the work on it
    tt = m.part("table", anim=anim("spin", (48, 0, 48), (0, 1, 0), "work", scale=40))
    cyl(tt, (48, 17, 48), 17, 6, brushed("stainless", 0, True), cap=radial("stainless", 1, 8, -2, (15, 5)))
    tt.box((38, 23, 40), (58, 33, 56), flat("steel", 0), up=flat("steel", 1) + at(4, 4, 12, 8, flat("steel", -1)), side=flat("steel", 0) + lines("steel", (5, 14)))
    tt.box((43, 33, 44), (53, 39, 52), flat("copper", 1))
    arm(m, "arm_a", 20, 50, 100, 22, 88, "weld")
    arm(m, "arm_b", 76, 46, -82, 14, 96, "grip")
    # clear guard screens, chest high, on the open sides
    glaze(b, (16, 17, 90), (34, 44, 91), mull=30, m="stainless"), glaze(b, (62, 17, 90), (80, 44, 91), mull=30, m="stainless")
    glaze(b, (90, 17, 16), (91, 44, 80), mull=22, m="stainless"), glaze(b, (5, 17, 16), (6, 44, 80), mull=22, m="stainless")
    # tables north and south through the gap
    for z0, z1 in ((82, 95), (1, 14)):
        b.box((35, 14, z0), (61, 22, z1), flat("charcoal", 2), up=rows("steel", (1, 0, -1)))
    b.box((82, 17, 93), (92, 46, 95), flat("graphite", 1), south=cabinet(seed=5))
    b.box((6, 100, 6), (28, 110, 16), flat("graphite", 1), south=flat("graphite", 1) + at(2, 2, 18, 6, louvre("graphite", 1)), up=mesh())
    b.box((66, 100, 6), (90, 113, 16), panels("white", 12, 0), up=framed("white", 1, louvre("galv"), 2))
    m.part("go").box((89, 100, 89), (91, 104, 91), flat("go"), glow=True)
    return m


def models():
    return [lab(), beacon(), assembler()]
