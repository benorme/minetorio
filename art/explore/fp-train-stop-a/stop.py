"""The mark of a freight loading point: a steel mast with a lit sign box held out
toward the track, the control cabinet, a swinging stop board and two bollards,
all on one bolted ballast frame that arrives on a lorry.

The track is on the west and the train runs north, so its driver sees the south
faces. Shapes: 0 idle, 1 a train is expected. Only parts named `...@n` differ:
the sign's faces, the light bar, the floodlights, the screen and the stop board,
which hangs on its post like a gate: along the track when idle, out to the rail
and lit when a train is due."""
import painters
from kit import Model, anim
from kit.paint import Paint, emit
from painters import T, bolts, box, chequer, door, fan, fill, frame, grate, h01, hseam, light, louvre, noise, pocket, recess, run, shade, slots, smudge, text, vseam
from shapes import bar, pipe, vcyl

painters.PAINT.add("railred")                                    # it chips and weathers like the other paints

RED = lambda d=.1: fill("railred", d)                            # noqa: E731
CHAR = lambda d=.1: fill("char", d)                              # noqa: E731
MX, MZ = 55, 14                                                  # the mast
DECK = 6                                                         # top of the grating
SX = (2, 44)                                                     # the sign box, west to east; 40 by 12 of it is the name


def letters(s, x, y, t, k=1):
    """Printed letters, not stencilled: no wear. `k` is their size."""
    def fn(f):
        X = x
        for c in s:
            for j, r in enumerate(painters._G[c]):
                for i, q in enumerate(r):
                    if q == "#":
                        f.rect(X + k * i, y + k * j, k, k, t)
            X += 4 if c == " " and k > 1 else 4 * k
    return Paint(fn)


def flat(*t):
    return Paint(lambda f: f.rect(0, 0, f.w, f.h, t))


def tube(b, c, r, y0, y1, side, core, cap=None):
    """A small round post. The kit puts black behind the joints of its eight sides; this keeps the paint's own colour there."""
    n = len(b.boxes)
    vcyl(b, c, r, y0, y1, side, n=8)
    if cap:
        top = cap + Paint(lambda f: [f.set(i, j, None) for i in range(f.w) for j in range(f.h) if min(i, f.w - 1 - i) + min(j, f.h - 1 - j) < r - 1] and None)
        b.box((c[0] - r, y1 - 1, c[1] - r), (c[0] + r, y1, c[1] + r), None, up=top, solid=False).facet = "lrtb"
    for q in b.boxes[n:]:
        if getattr(q, "raw", False) and not q.rot:
            q.paint = {d: core for d in q.paint if q.paint[d]}


def worn_hatch(f, s=5):
    """Yellow keep-clear hatching on tread plate, rubbed through where people and forks cross it."""
    for y in range(f.h):
        for x in range(f.w):
            edge = x < 2 or y < 1 or y >= f.h - 1 or x >= f.w - 1
            if (edge or (x + y) // s % 2) and noise(x, y, 7, 12) * .75 + .3 * h01(x, y, 21) < .68:
                f.set(x, y, T("safety", .5 if edge else .1))


def base(b):
    """A flat-rack frame: four channels between corner castings, open grating between."""
    web = CHAR(.2) + shade(0, 0, 64, 1, .9) + shade(0, 1, 64, 1, -1.2) + shade(0, -1, 64, 1, .5)
    slot = Paint(lambda f: f.rect(3, 3, f.w - 6, max(1, f.h - 6), T("ink", 0)))
    b.box((6, 0, 6), (58, DECK, 58), None, up=CHAR(-.3) + grate())
    for x, d in ((2, "west"), (57, "east")):
        b.box((x, 1, 9), (x + 5, 8, 55), web, **{d: web + pocket(8, 27, y=2, w=10, h=4, c="railred")}, up=CHAR(.3) + bolts(x=2, pitch=6)).clean = True
    for z, d in ((2, "north"), (57, "south")):
        b.box((9, 1, z), (55, 8, z + 5), web, **{d: web + text("2.1T", 27, 1) + vseam(22) + bolts(x=20, pitch=3) + bolts(x=25, pitch=3)}, up=CHAR(.3) + bolts(y=2, pitch=6)).clean = True
    for x in (1, 55):
        for z in (1, 55):
            b.box((x, 0, z), (x + 8, 9, z + 8), CHAR(.9) + slot, up=CHAR(1.1) + slot)
    b.box((7, DECK, 16), (23, DECK + 1, 57), CHAR(.2), up=CHAR(.2) + chequer() + Paint(worn_hatch))
    b.box((35, DECK, 40), (57, DECK + 1, 57), CHAR(.2), up=CHAR(.3) + chequer())
    # two iron-bound concrete weights pinned behind the mast's foot: nothing here is poured
    s = fill("concrete", -.7) + vseam(11)
    eye = box(4, 4, 4, 2, "ink", 0) + box(15, 4, 4, 2, "ink", 0)
    b.box((25, DECK, 3), (47, 15, 13), s + text("1.2T", 3, 2), up=fill("concrete", -.3) + vseam(11) + eye)


def mast(m, b):
    galv = fill("galv", -.9)
    b.box((MX - 7, DECK, MZ - 7), (MX + 6, 10, MZ + 7), CHAR(.5), up=CHAR(.7) + bolts(y=1, pitch=5, start=1) + bolts(y=-2, pitch=5, start=1))
    tube(b, (MX, MZ), 3, 10, 82, galv + hseam(32) + run(9, 36, 20), fill("galv", -1.4))
    tube(b, (MX, MZ), 2, 82, 114, galv, fill("galv", -1.4), cap=CHAR(.5))
    for y in (64, 80):                                           # two bolted clamps carry the sign
        b.box((MX - 4, y, MZ - 4), (MX + 4, y + 4, MZ + 4), CHAR(.5) + bolts(y=1, pitch=5, start=1))
        b.box((SX[1], y, MZ - 1), (MX - 4, y + 3, MZ + 1), CHAR(.6))
    bar(b, (MX - 2, 106, MZ), (SX[0] + 3, 85, MZ), fill("steel", -.3), w=1)   # the tie that holds its outer end
    b.box((SX[0] + 1, 84, MZ - 1), (SX[0] + 5, 87, MZ + 1), CHAR(.6))
    # a camera on a short arm watches the couplings
    b.box((MX - 9, 55, MZ), (MX - 2, 56, MZ + 1), CHAR(.6), only=("up", "down", "north", "south"))
    b.box((MX - 15, 51, MZ - 1), (MX - 7, 55, MZ + 2), fill("white", -1), west=flat("glass", 1), up=fill("white", -.6)).clean = True


def sign(m, b):
    """The sign box: a board clear for the name, a line of display under it, a warning bar on its roof."""
    (x0, x1), y0, y1, z0, z1 = SX, 61, 85, MZ - 3, MZ + 3
    lip = CHAR(0) + box(0, -2, 99, 2, "railred", .4)
    b.box((x0, y0, z0), (x1, y1, z1), lip, west=RED(.3) + bolts(x=1, pitch=17, start=2) + bolts(x=-2, pitch=17, start=2) + box(2, 5, 2, 14, "cream", .4),
          east=CHAR(.2) + louvre(1, 6, 4, 9), up=CHAR(.3) + vseam(21) + box(0, 0, 2, 6, "railred", .5), down=CHAR(-1)).clean = True
    for k in (0, 1):
        f = m.part("face@%d" % k, shapes=[k])
        board = emit(flat("room", 4) if k else flat("white", 2))

        def matrix(f):
            f.rect(0, 0, f.w, f.h, T("ink", 0))
            for y in range(1, f.h, 2):
                for x in range(1, f.w, 2):
                    f.set(x, y, ("safety", 0))
        led = flat(*T("ink", 0)) + emit(letters("TRAIN DUE", 3, 1, ("amber", 0))) if k else Paint(matrix)
        for d, z in (("south", z1), ("north", z0 - 1)):
            f.box((x0 + 1, y0 + 11, z), (x1 - 1, y0 + 23, z + 1), CHAR(.6), **{d: board}, up=board, solid=False).raw = True      # its lit top edge shows from above
            f.box((x0 + 1, y0 + 3, z), (x1 - 1, y0 + 10, z + 1), CHAR(.6), **{d: led}, solid=False).raw = True
    n = m.part("sample_name")                                    # only a sample: the game writes the station's name here
    for d, z in (("south", z1 + 1), ("north", z0 - 2)):
        n.box((x0 + 1, y0 + 11, z), (x1 - 1, y0 + 23, z + 1), None, **{d: letters("ORE 4", 3, 1, ("ink", 0), 2)}, solid=False).raw = True
    # the warning bar: two lamps behind amber
    y = y1
    b.box((15, y, MZ - 3), (43, y + 1, MZ + 3), CHAR(.4))

    def lamps(f):
        f.rect(0, 0, f.w, f.h, ("sodium", 0))
        for x in (4, f.w - 10):
            f.rect(x - 1, 0, 8, f.h, ("sodium", 1)), f.rect(x, 1, 6, f.h - 2, ("sodium", 2))
    for k in (0, 1):
        q = m.part("bar@%d" % k, shapes=[k])
        q.box((16, y + 1, MZ - 2), (42, y + 5, MZ + 2), None, up=Paint(lamps) if k else fill("safety", -1.6), north=Paint(lamps) if k else fill("safety", -1.6), south=Paint(lamps) if k else fill("safety", -1.6),
              east=flat("sodium", 1) if k else fill("safety", -1.8), west=flat("sodium", 1) if k else fill("safety", -1.8), glow=bool(k))


def floodlight(m, b, name, lo, hi, rot, arm):
    """A flat finned lamp head on an arm; the lens is its underside."""
    fins = CHAR(.2) + slots((.6, -1.4), "h" if name == "west" else "v") + frame("char", .6, 1)
    b.box(*arm, CHAR(.5))
    with b.rotated(*rot):
        b.box(lo, hi, CHAR(.4), up=fins, down=CHAR(-.5))
    for k in (0, 1):
        def lens(f, k=k):
            for y in range(f.h):
                for x in range(f.w):
                    on = x % 4 and y % 4
                    f.set(x, y, ("room", 4 if on else 2, 1) if k else ("glass", 2 if on else 0))
        with m.part("flood_%s@%d" % (name, k), shapes=[k]).rotated(*rot) as p:
            p.box((lo[0] + 1, lo[1] - 1, lo[2] + 1), (hi[0] - 1, lo[1], hi[2] - 1), None, down=Paint(lens), solid=False).raw = True


def cabinet(m, b):
    """A sealed steel panel on a plinth: hood, screen, buttons, stop button, louvres."""
    x0, x1, z0, z1, y0, y1 = 38, 57, 27, 39, 9, 45
    b.box((x0 + 1, DECK, z0 + 1), (x1 - 1, y0, z1 - 1), fill("graphite", .2))
    band = box(0, 0, 30, 3, "railred", .4)
    front = CHAR(.5) + band + door(1, 4, 17, 31, handle=False) + box(-3, 20, 1, 5, "steel", .8) + recess(3, 6, 13, 10, "ink", 0) \
        + box(3, 18, 8, 5, "steel", -.6) + light(4, 19, 1, 1, "go", 0) + light(6, 19, 1, 1, "amber", 0) + box(8, 19, 1, 1, "cream", 0) + box(4, 21, 6, 1, "ink", 0) \
        + louvre(3, 26, 9, 6)
    side = CHAR(.4) + band + text("LP", 2, 5)
    b.box((x0, y0, z0), (x1, y1, z1), CHAR(.4), south=front, east=side + frame_at(1, 12, 10, 10) + hseam(24),
          west=side + louvre(2, 13, 8, 9) + hseam(24), north=CHAR(.4) + band + door(1, 4, 17, 31, vent=9), up=None)
    b.box((x0 - 1, y1, z0 - 1), (x1 + 1, y1 + 2, z1 + 4), CHAR(.3), up=CHAR(.6) + frame("railred", .4, 1) + smudge(9, 6, 7, 4, -.8), south=RED(.6), down=CHAR(-1.4))
    b.box((x1 - 6, y0 + 14, z1), (x1 - 3, y0 + 17, z1 + 1), fill("safety", 1), south=fill("safety", 1) + box(1, 1, 1, 1, "valve", 1))
    q = m.part("fan", anim=anim("spin", (x1, y1 - 17, (z0 + z1) // 2), (1, 0, 0), "work", scale=720))   # it keeps the cabinet cool
    q.box((x1, y1 - 21, (z0 + z1) // 2 - 4), (x1 + 1, y1 - 13, (z0 + z1) // 2 + 4), None, east=fan("char", .4, 3), solid=False)
    pipe(b, [(49, 46, 31), (49, 50, 31), (49, 50, MZ), (MX - 2, 50, MZ)], 2, "galv", -.7)
    for k in (0, 1):
        def scr(f, k=k):
            f.rect(0, 0, f.w, f.h, ("cold", 1 if k else 0, 1))
            if k:                                                # a wagon coming down the line, and how far it is
                f.rect(1, 5, f.w - 2, 1, ("cold", 3, 1)), f.rect(2, 2, 5, 3, ("cold", 5, 1)), f.rect(7, 3, 2, 2, ("cold", 5, 1))
                f.rect(1, 7, 7, 1, ("amber", 0, 1))
            else:
                f.rect(1, 1, 4, 1, ("cold", 2, 1)), f.rect(1, 3, 7, 1, ("cold", 2, 1)), f.rect(1, 7, 1, 1, ("cold", 4, 1))
        m.part("screen@%d" % k, shapes=[k]).box((x0 + 4, y1 - 15, z1), (x0 + 15, y1 - 7, z1 + 1), CHAR(-.5), south=Paint(scr), solid=False).raw = True


def frame_at(x, y, w, h):
    return box(x, y, w, h, "steel", -1.2) + box(x + 1, y + 1, w - 2, h - 2, "ink", 0)


def cord(m, b):
    """The release: a pull switch under the sign, its cord and handle in reach of a driver's hand."""
    x, z = 29, MZ
    b.box((x - 3, 57, z - 2), (x + 3, 61, z + 2), fill("safety", .4))
    p = m.part("cord", anim=anim("spin", (x, 57, z), (0, 0, 1), "work", scale=10, offset=-5, wave="tri"))
    p.box((x, 45, z), (x + 1, 57, z + 1), fill("steel", .6), only=("north", "south", "east", "west")).raw = True
    p.box((x - 2, 42, z - 1), (x + 3, 45, z + 2), fill("valve", 1)).raw = True


def stop_board(m, b):
    """The mark the driver stops at, hinged on its post."""
    x, z = 19, 10
    b.box((x - 4, DECK, z - 4), (x + 4, 13, z + 4), CHAR(.3) + bolts(y=1, pitch=5), up=CHAR(.6) + frame("railred", .3, 1))
    b.box((x - 1, 13, z - 1), (x + 1, 48, z + 1), fill("galv", -.7) + box(0, 5, 2, 3, "char", .6) + box(0, 24, 2, 3, "char", .6), up=fill("galv", 0))

    def art(f):
        f.rect(0, 0, f.w, f.h, T("ink", 0)), f.rect(1, 1, f.w - 2, f.h - 2, T("safety", 1.6))
        f.rect(1, 10, f.w - 2, 3, T("ink", 0))
        for j in range(8):
            f.rect(2 + j, 15 + j, f.w - 4 - 2 * j, 1, T("ink", 0))
    face = Paint(art) + letters("STOP", 2, 3, ("ink", 0))
    rim = fill("safety", .6)
    for k in (0, 1):
        p = m.part("board@%d" % k, shapes=[k])
        if k:
            q = p.box((x - 19, 20, z - 1), (x - 1, 45, z + 1), rim, south=emit(face), north=emit(face))
        else:
            q = p.box((x - 1, 20, z + 1), (x + 1, 45, z + 19), rim, east=face, west=face)
        q.clean = True


def bollard(b, x, z):
    band = Paint(lambda f: [f.rect(0, y, f.w, 1, T("ink", 1) if 4 <= y < 7 or 10 <= y < 13 else T("safety", .9 - y * .06)) for y in range(f.h)] and None)
    tube(b, (x, z), 3, DECK + 1, 26, band, band, cap=fill("safety", 1.2))
    b.box((x - 5, DECK, z - 5), (x + 5, DECK + 2, z + 5), CHAR(.3), up=CHAR(.6) + bolts(y=1, pitch=7, start=1) + bolts(y=-2, pitch=7, start=1))


def stop():
    m = Model("train-stop", (2, 2), "expected", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    base(b)
    mast(m, b)
    sign(m, b)
    floodlight(m, b, "west", (39, 106, MZ - 6), (51, 109, MZ + 6), ("z", -40, (51, 109, MZ)), ((46, 112, MZ - 1), (MX, 114, MZ + 1)))
    floodlight(m, b, "south", (MX - 5, 97, MZ + 4), (MX + 7, 100, MZ + 16), ("x", -58, (MX, 100, MZ + 4)), ((MX - 1, 101, MZ), (MX + 1, 103, MZ + 7)))
    cabinet(m, b)
    cord(m, b)
    stop_board(m, b)
    bollard(b, 55, 50), bollard(b, 35, 55)
    return m


def models():
    return [stop()]
