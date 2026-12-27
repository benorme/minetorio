"""Long-handed inserter: the approved inserter's crane with a lattice jib let
into its boom, hung on stays from a mast and balanced by a deeper stack of
weights. Outriggers, post, slew ring, stick, grab, pivot and driver are the
inserter's own; the grab hangs one tile further out. Local axes on the jib:
y runs out along it, +z is its top."""
import math
from handlers import SIDES4, bare, bands, bolts, handler, pin, ram
from kit.paint import Paint
from painters import EARLY, ERA, T, add, bars, box, fill, riveted, shade, slots, text
from shapes import strut, vcyl

NAME = "long-handed-inserter"
ERA[NAME] = EARLY                                   # wears like the inserter, not like a middle-tier machine
FOOT, ELBOW, WRIST = (24, 16), (54, -32), (23, -48)  # (y, z) of the three pins


def lacing(d=0, bays=3, chord=2):
    """One side of a lattice: two chords and a zigzag, the rest cut away."""
    def fn(f):
        q, p = f.w - 2 * chord, f.h / bays / 2
        for j in range(f.h):
            for i in range(f.w):
                if i < chord or i >= f.w - chord:
                    f.set(i, j, T("orange", d + (.6 if i in (0, f.w - 1) else -.5)))
                else:
                    k = (j + .5) % (2 * p)
                    at = (k if k < p else 2 * p - k) / p * (q - 1) + .5
                    f.set(i, j, T("orange", d) if abs(i - chord + .5 - at) < .9 else None)
    return Paint(fn)


def models():
    m = handler(NAME)                               # its base, attach part and swing, untouched
    m.attach["hand"]["pos"] = [16, 14, -48]
    a = next(p for p in m.parts if p.name == "arm")
    a.boxes.clear()
    o = lambda d=0: fill("orange", d)               # noqa: E731

    vcyl(a, (16, 16), 11, 9, 12, fill("steel", -.8) + slots((.8, -1.6), "v"), fill("iron", .1) + bolts(y=2, pitch=4), n=8, rim=False)
    w = fill("iron", .4)                            # three cast slabs on a tie bolt, deeper and taller than the inserter's one block
    slabs = w + Paint(lambda f: [add(f, i, j + k, d) for j in (5, 11) for k, d in ((0, -1.5), (1, .7)) for i in range(f.w)] and None) + bolts(y=2, pitch=6)
    a.box((5, 12, 21), (27, 29, 32), slabs, south=slabs + bars(1, 4, 2, 3, 7) + text("14", 13, 6), up=w + bolts(y=8, pitch=6) + bars(1, 4, 2, 3, 5))
    ck = o(.1) + riveted(4) + pin((5.5, 5, 3.4))
    for x in (9, 20):
        a.box((x, 12, 10), (x + 3, 28, 21), ck, up=o(.3))
    a.box((12, 12, 11), (20, 17, 20), fill("iron", -.6), only=("up", "north"))

    dy, dz = ELBOW[0] - FOOT[0], ELBOW[1] - FOOT[1]
    L, ang = round(math.hypot(dy, dz)), math.degrees(math.atan2(dz, dy))
    y, z = FOOT
    skin = o(.15) + Paint(lambda f: [add(f, i, j, 1.2) for i in (1, f.w - 2) for j in range(3, f.h, 5)] and None)
    r, h = y + 13, y + L - 11                       # root box, lattice, head box
    with a.rotated("x", ang, (16, y, z)):
        bare(a.box((13, y, z - 3), (19, r, z + 4), skin), *SIDES4)
        bare(a.box((13, h, z - 3), (19, y + L, z + 4), skin + bands(1, 3)), *SIDES4)
        a.box((11, r, z - 5), (21, r + 2, z + 6), fill("iron", .5) + bolts(y=0, pitch=4, start=1))
        a.box((9, h - 2, z - 5), (23, h, z + 6), fill("iron", .5) + bolts(y=0, pitch=4, start=1))      # the stays pin to its ears
        bare(a.box((12, r + 2, z - 4), (20, h - 2, z + 5), lacing(.2), solid=False), *SIDES4)

    top = (50, 25)                                  # mast head: (y, z)
    for x in (9, 21):
        bare(strut(a, "x", (x, x + 2), (26, 18), top, o(.1), 3), *SIDES4)
    a.box((8, 48, 23), (24, 52, 27), fill("iron", .4) + bolts(y=1, pitch=3))
    rope = fill("steel", .4)
    q = h - 1 - y                                   # the ears, turned with the jib
    c, d = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    ear = (y + q * c - 4 * d, z + q * d + 4 * c)
    for x in (10, 21):
        bare(strut(a, "x", (x, x + 1), top, ear, rope, 1), *SIDES4)
    bare(strut(a, "x", (14, 18), (28, 30), top, fill("steel", -.3) + shade(1, 0, 2, 40, -1.2), 2), *SIDES4).solid = False      # back-stay

    bare(strut(a, "x", (14, 18), WRIST, (57, -30), o(0) + bolts(x=1, pitch=5), 5), *SIDES4)
    a.box((11, 50, -36), (21, 58, -28), fill("iron", .5) + pin((4, 4, 3), "steel", -.2), solid=False, rot=("x", 40, (16, 54, -32)))
    ram(a, 14, 18, (49, -16), (60, -30), .6, 3)
    for b in a.boxes[-2:]:                          # its underside lies on the jib
        b.paint.pop("north")
    a.box((12, 19, -52), (20, 23, -44), fill("iron", .2) + bolts(y=1, pitch=3), up=fill("iron", .5))
    jaw = fill("steel", -.6) + shade(0, -1, 8, 2, 1.4) + shade(3, 0, 2, 6, -1)
    a.box((12, 12, -54), (20, 21, -51), jaw), a.box((12, 12, -45), (20, 21, -42), jaw)
    return [m]
