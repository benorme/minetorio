"""Design B, Observatory. An optical instrument dome: a slit dome on a drum, the
instrument seen through the slit, a glazed control wing at its foot.
Beacon: a satellite ground station dish. Assembler: a rotary indexing machine."""
import math
from kit import Model, anim
from kit.paint import Paint, at, emit, solid
from painters import (T, bars, brushed, cabinet, cols, door, flat, framed, hatch, ladder, lines, lit, louvre, mesh, panels, px, radial, readout, ring, rotor, rows, turned)
from shapes import cyl, disc, glaze, hoop, pad, rail, shell, strut
from cleanroom import room


def lab():
    m = Model("lab-observatory", (3, 3), "none", res=32, pose={"work": .3})
    b = m.part("body")
    pad(b, drain=(78, 60))
    cx, cz, R = 42, 42, 38
    # drum
    cyl(b, (cx, 3, cz), 36, 5, flat("charcoal"), cap=flat("charcoal"))
    cyl(b, (cx, 8, cz), 36, 40, turned("white", 0, 20), cap=flat("graphite"))
    cyl(b, (cx, 48, cz), R, 3, brushed("stainless", 1, True), cap=flat("graphite", -1))
    cyl(b, (cx, 45, cz), R - 1, 3, flat("graphite", 0), cap=flat("graphite"))
    # the slit dome: sixteen gores, open from the springing to past the crown
    arc = [(R * math.cos(math.radians(a)), R * math.sin(math.radians(a))) for a in (0, 18, 36, 54, 72, 90)]
    slot = lambda p: not (abs(p[0] - cx) < 8 and p[2] > cz - 9)
    gore = lambda k, i: flat("white", 1) + Paint(lambda f: (f.rect(0, 0, f.w, 1, T("white", 0)),))
    shell(b, (cx, 51, cz), "y", arc, 16, gore, lambda k, i: flat("graphite", -1), slot, seam=True)
    # two shutter leaves run back on rails either side of the slit
    for x0, x1 in ((cx - 15, cx - 8), (cx + 8, cx + 15)):
        for a0 in range(4, 112, 18):
            with b.rotated("x", -(a0 + 9), (cx, 51, cz)):
                edge = brushed("stainless", 1)
                b.box((x0, 45, cz + R - 1), (x1, 57, cz + R + 2), flat("white", 2), west=edge, east=edge, north=flat("graphite")).raw = True
    # instrument
    t = m.part("tube", anim=anim("spin", (cx, 60, cz), (1, 0, 0), "work", scale=14, offset=38, wave="tri"))
    cyl(t, (cx, 52, cz), 6, 30, turned("white", 1, 10), cap=flat("graphite", -1))
    cyl(t, (cx, 82, cz), 7, 4, brushed("stainless", 1, True), cap=framed("stainless", 1, emit(solid("beam", 1)), 2))
    b.box((cx - 8, 51, cz - 6), (cx - 7, 68, cz + 6), flat("stainless")), b.box((cx + 7, 51, cz - 6), (cx + 8, 68, cz + 6), flat("stainless"))
    # control wing: a long lit window, consoles inside, the door at its east end
    wall = panels("white", 24, 0)
    b.box((4, 3, 66), (93, 8, 93), flat("charcoal"))
    b.box((4, 8, 60), (93, 44, 80), wall, south=emit(room()), up=panels("white", 23, 0, 1))
    b.box((4, 8, 80), (72, 18, 93), wall)
    b.box((4, 34, 80), (72, 44, 93), wall, down=emit(solid("room", 5)), south=wall + lit(3, 8, "led", 0, 62, 1), up=panels("white", 23, 0, 1))
    b.box((4, 18, 80), (7, 34, 93), flat("white"))
    b.box((72, 8, 80), (93, 44, 93), flat("white") + lines("white", (0,)), south=flat("white") + lines("white", (0,)) + at(3, 1, 16, 35, door()), west=emit(room()), up=panels("white", 23, 0, 1))
    glaze(b, (7, 18, 91), (72, 34, 92), mull=16)
    for x, w, k in ((10, 14, 0), (28, 18, 1), (50, 16, 2)):                               # consoles
        b.box((x, 18, 84), (x + w, 23, 89), flat("graphite", 1))
        b.box((x + 1, 23, 85), (x + w - 1, 31, 86), flat("graphite"), south=framed("graphite", 0, readout(k), 1))
    b.box((74, 3, 93), (90, 6, 95), flat("galv"), up=mesh("galv"))
    b.box((3, 44, 59), (94, 46, 94), flat("stainless", 1), up=panels("white", 23, 0, 1))
    rail(b, 4, 93, 92, 93, 46), rail(b, 92, 93, 60, 93, 46)
    b.box((68, 46, 66), (88, 58, 82), flat("white"), south=flat("white") + at(3, 3, 14, 7, louvre("galv")), east=flat("white") + at(3, 3, 10, 7, louvre("galv")), up=framed("white", 1, flat("graphite", -1), 2))
    r = m.part("fan", anim=anim("spin", (78, 0, 74), (0, 1, 0), "work", scale=300))
    r.box((71, 58, 67), (85, 59, 81), rotor("stainless", -2), only=("up",))
    # east yard: detector coolant dewar, compressor, a transfer line into the drum
    cyl(b, (86, 5, 46), 6, 30, brushed("stainless", 1), cap=flat("stainless", 1))
    cyl(b, (86, 35, 46), 3, 4, flat("stainless"), cap=flat("stainless"))
    b.box((74, 36, 45), (86, 38, 47), brushed("stainless", 0, True))
    b.box((81, 3, 8), (93, 26, 30), flat("graphite", 1), east=cabinet(seed=3), south=flat("graphite", 1) + at(2, 3, 8, 14, louvre("graphite", 1)), up=framed("graphite", 1, mesh(), 2))
    b.box((72, 12, 18), (81, 15, 21), flat("stainless", -1))
    b.box((93, 3, 64), (94, 63, 72), ladder(), only=("east", "west"), solid=False)
    return m


def beacon():
    m = Model("beacon-observatory", (3, 3), "none", res=32, pose={"work": .3})
    b = m.part("body")
    pad(b)
    b.box((4, 3, 4), (92, 9, 92), panels("charcoal", 22), up=panels("charcoal", 29, 29))
    # azimuth pedestal
    cyl(b, (48, 9, 48), 24, 4, flat("charcoal", 1), cap=flat("charcoal", 1))
    cyl(b, (48, 13, 48), 18, 24, turned("radome", 0, 12), cap=flat("radome", -1))
    cyl(b, (48, 37, 48), 20, 4, brushed("stainless", 0, True), cap=flat("stainless", -1))
    b.box((40, 9, 64), (56, 44 - 9 + 9, 68), flat("radome"), south=door("radome", 0))
    b.box((8, 9, 10), (30, 31, 24), flat("graphite", 1), south=flat("graphite", 1) + at(1, 1, 10, 20, cabinet(seed=1)) + at(11, 1, 10, 20, cabinet(seed=5)), up=framed("graphite", 1, mesh(), 2))
    b.box((72, 9, 74), (88, 29, 88), flat("graphite", 1), south=cabinet(seed=8), east=flat("graphite", 1) + at(2, 3, 10, 14, louvre("graphite", 1)), up=framed("graphite", 1, mesh(), 2))
    b.box((26, 9, 14), (46, 12, 18), flat("stainless", -1)), b.box((44, 9, 14), (47, 12, 32), flat("stainless", -1))
    # everything above turns slowly
    s = m.part("az", anim=anim("spin", (48, 0, 48), (0, 1, 0), "work", scale=12, offset=-6, wave="tri"))
    s.box((22, 41, 38), (74, 47, 58), panels("radome", 17), up=flat("radome"))
    for x in (22, 66):
        s.box((x, 47, 40), (x + 8, 74, 56), flat("radome"), east=flat("radome") + at(3, 8, 10, 10, hatch("radome")))
        cyl(s, (x - 2 if x < 48 else x, 68, 48), 6, 10, flat("stainless"), axis="x", cap=radial("stainless", 0, 8, -2, (4,)))
    s.box((40, 41, 20), (56, 60, 38), flat("graphite", 1), north=cabinet(screen=False, seed=2))
    cy = 74
    with s.rotated("x", 31, (48, 68, 48)):
        s.box((30, 63, 43), (66, 73, 53), flat("charcoal", 1))
        cyl(s, (48, 73, 48), 9, 7, flat("orange"), cap=flat("orange"))
        prof = [(r, r * r / 170) for r in (0, 14, 25, 35, 44)]
        rib = lambda k, i: flat("radome", -2) + Paint(lambda f: (f.rect(0, 0, 1, f.h, T("radome", 0)), f.rect(0, 0, f.w, 1, T("radome", -1))))
        skin = lambda k, i: flat("radome", 1) + Paint(lambda f: f.rect(0, 0, f.w, 1, T("radome", 0)))
        shell(s, (48, cy, 48), "y", prof, 24, rib, skin, narrow="out")
        hoop(s, (48, 48), 45, cy + 9, cy + 13, flat("obswhite", 1), flat("obswhite", 1))
        disc(s, (48, 48), 45, 43, cy + 12, flat("obswhite", 1))
        s.box((47, cy, 47), (49, cy + 26, 49), flat("stainless", 1))
        cyl(s, (48, cy + 26, 48), 5, 6, flat("obswhite"), cap=flat("orange"), down=emit(solid("led", 1)))
        s.box((46, cy + 32, 46), (50, cy + 34, 50), flat("graphite"))
        for a in (60, 180, 300):
            x, z = math.sin(math.radians(a)), math.cos(math.radians(a))
            strut(s, (48 + 38 * x, cy + 8, 48 + 38 * z), (48 + 4 * x, cy + 30, 48 + 4 * z), flat("stainless", 1), 2)
    m.part("lamp").box((86, 29, 86), (88, 32, 88), flat("red"), glow=True)
    return m


def assembler():
    m = Model("assembling-machine-3-observatory", (3, 3), "none", res=32, pose={"work": .3})
    b = m.part("body")
    pad(b, d=-1)
    c = (48, 48)
    cyl(b, (48, 3, 48), 42, 4, flat("charcoal", -1), cap=flat("charcoal", -1))
    cyl(b, (48, 7, 48), 44, 20, turned("blue", 0, 0), cap=flat("graphite", 1))
    b.box((30, 3, 88), (66, 26, 95), flat("charcoal", 1), south=flat("charcoal", 1) + at(3, 4, 14, 14, hatch("charcoal", 1)) + at(20, 5, 13, 12, louvre("charcoal", 1)), up=rows("steel", (1, 0, -1)))
    b.box((30, 3, 1), (66, 26, 8), flat("charcoal", 1), up=rows("steel", (1, 0, -1)))
    cyl(b, (48, 27, 48), 43, 2, brushed("stainless", 1, True), cap=flat("graphite", 0))
    # dial plate with six nests
    d = m.part("dial", anim=anim("spin", (48, 0, 48), (0, 1, 0), "work", scale=60))
    disc(d, c, 40, 12, 30, radial("stainless", 0, 6, -2, (39, 14)), flat("graphite"))
    hoop(d, c, 40, 29, 31, flat("stainless", -1))
    for i in range(6):
        a = math.radians(60 * i)
        x, z = round(48 + 29 * math.sin(a)), round(48 + 29 * math.cos(a))
        with d.rotated("y", 60 * i, (x, 0, z)):
            d.box((x - 7, 31, z - 6), (x + 7, 35, z + 6), flat("graphite", 1), up=framed("graphite", 2, flat("steel", 1), 1))
            d.box((x - 4, 35, z - 3), (x + 4, 40, z + 3), flat("steel", 2 if i % 2 else 0), up=flat("steel", 1) + px(2, 2, "steel", -2, 4, 2))
    cyl(b, (48, 29, 48), 13, 42, turned("blue", -1, 14), cap=flat("blue"))
    # two rear columns carry the fixed tooling plate
    for x in (6, 78):
        b.box((x, 3, 6), (x + 12, 88, 22), panels("blue", 0, 28), south=panels("blue", 0, 28) + lit(5, 20, "led", 0, 1, 40))
    b.box((6, 70, 8), (90, 82, 20), flat("blue"))
    crown = turned("blue", 0, 0)
    cyl(b, (48, 68, 48), 38, 3, brushed("stainless", 0, True), cap=flat("stainless"), down=flat("graphite"))
    cyl(b, (48, 71, 48), 40, 15, crown, cap=radial("blue", 0, 6, -1, (36, 14)) + bars(3, 64, 36))
    b.box((34, 72, 87), (62, 83, 89), flat("blue", 1), south=flat("blue", 1) + bars(3, 7, 1) + lit(0, 10, "led", 0, 28, 1))
    for i in range(6):
        a = math.radians(60 * i)
        x, z = round(48 + 29 * math.sin(a)), round(48 + 29 * math.cos(a))
        h = m.part("head%d" % i, anim=anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=7, rate=2, offset=i % 2 * 3, wave="tri"))
        with h.rotated("y", 60 * i, (x, 0, z)):
            h.box((x - 5, 54, z - 5), (x + 5, 68, z + 5), flat("white"), south=flat("white") + lit(3, 10, "led", 1, 4, 1))
            h.box((x - 2, 48, z - 2), (x + 2, 54, z + 2), flat("steel", 1))
        cyl(b, (x, 86, z), 6, 9, turned("white", 1, 5), cap=framed("white", 1, flat("graphite"), 3))            # servo drives
    cyl(b, (48, 86, 48), 10, 6, brushed("stainless", 0, True), cap=radial("stainless", 1, 8, -2, (6,)))
    b.box((44, 88, 12), (52, 92, 40), mesh("galv")), b.box((46, 88, 8), (50, 92, 12), mesh("galv"))
    # operator station
    b.box((80, 3, 80), (92, 22, 90), flat("graphite", 1), south=cabinet(screen=False, seed=6))
    b.box((79, 22, 84), (93, 36, 87), flat("graphite", 1), south=framed("graphite", 1, readout(3), 1), rot=("x", -14, (86, 22, 86)))
    m.part("go").box((90, 22, 80), (92, 26, 82), flat("go"), glow=True)
    return m


def models():
    return [lab(), beacon(), assembler()]
