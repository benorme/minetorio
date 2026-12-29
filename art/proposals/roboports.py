"""The roboport anew (wishes 46 and 47): three designs to choose from. Proposals only; nothing of this is in the mod.

A round tower that bulges, thicker at the ground than at the top, with one large round opening at the top through which robots
go in and out; aerials near the top; and four spikes wound with wire, right under the places where robots charge.

    760  the riveted cask    a pressure hull of riveted courses, panel aerials round its neck
    761  the open bottle     the tallest: twelve bowed ribs round a drum of cells, so one sees who is at home, and a slender neck; two lattice masts
    762  the crown           low, dark and fat; eight blade aerials grow from its shoulder and lean out round the opening

The four spikes stand where the rules have the charging places: 1.5 tiles aside and 1 tile before and behind the middle."""
import math
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "field"), str(HERE.parent / "explore/_shared2")]
from kit import Model                               # noqa: E402
from kit.paint import Paint                         # noqa: E402
import roboport_smooth as S                         # noqa: E402
import cask as old_cask                         # noqa: E402
from cask import C, N, SPIKES, annulus, at, base, course, cr, grime, hatch, hull, lip, out, shaft, spike, whip, discone       # noqa: E402
from painters import T, add, box, bolts, fill, h01, hseam                         # noqa: E402
from shapes import bar, boom, cone, round_cap       # noqa: E402



# ==== 760 ====
def cask():
    m = old_cask.roboport()
    m.name = "roboport-760"
    return m


def straight():
    m = old_cask.roboport(old_cask.Straight)
    m.name = "roboport-760-straight"
    return m


# ==== 761 ====
def cells(b, r, y0, rows):
    """The drum inside: a ring of cells to a floor, some with a robot in them, nose out."""
    def gore(i):
        def fn(f):
            for j in range(f.h):
                for x in range(f.w):
                    f.set(x, j, T("graphite", -.6))
            for k in range(rows):
                y = 1 + 13 * k
                f.rect(0, y, f.w, 1, T("cream", 1.4)), f.rect(0, y + 1, f.w, 1, T("cream", -.8)), f.rect(0, y, 1, 13, T("cream", .4)), f.rect(f.w - 1, y, 1, 13, T("cream", -.4))
                f.rect(3, y + 2, f.w - 6, 1, ("room", 3, 1))
                if h01(i * 3 + 1, k * 5 + 2, 9) < .62:
                    f.rect(2, y + 5, f.w - 4, 1, T("cream", 2.6)), f.rect(1, y + 6, f.w - 2, 3, T("cream", 1.7)), f.rect(3, y + 7, f.w - 6, 1, T("ink"))
                    f.rect(f.w - 5, y + 7, 1, 1, ("go" if h01(i, k, 4) < .75 else "amber", 0, 1)), f.rect(2, y + 9, f.w - 4, 1, T("graphite", .4))
                    f.rect(1, y + 4, 3, 1, T("steel", 1.4)), f.rect(f.w - 4, y + 4, 3, 1, T("steel", 1.4))
        return Paint(fn)
    cone(b, C, r, r, y0, y0 + 13 * rows + 1, gore, n=N)
    b.box((C[0] - 20, y0, C[1] - 20), (C[0] + 20, y0 + 13 * rows, C[1] + 20), None)


def mast(b, deg, r, y0, y1, w=8):
    """A square lattice mast that stands on the rim."""
    x, _, z = at(deg, r, 0)
    x, z = round(x), round(z)

    def web(f):
        f.rect(0, 0, 1, f.h, T("steel", 1.2)), f.rect(f.w - 1, 0, 1, f.h, T("steel", .6))
        for j in range(f.h):
            k = j % (2 * f.w - 4)
            f.set(k + 1 if k < f.w - 2 else 2 * f.w - 4 - k, j, T("steel", .9))
            if j % (f.w - 2) == 0:
                f.rect(0, j, f.w, 1, T("steel", .3))
    b.box((x - w // 2, y0, z - w // 2), (x + w // 2, y1, z + w // 2), Paint(web), only=("north", "south", "east", "west"), solid=False)
    return x, z


def drum(b, x, y, z, deg, r=7, deep=6):
    """A covered dish that looks at one other port far away."""
    a = math.radians(deg)
    e = (math.sin(a), math.cos(a))
    from shapes import sheet
    for k in range(4):                              # its rim: four plates each way round the dish's axis
        q = math.pi / 4 * k
        t = (math.cos(a) * math.cos(q), math.sin(q), -math.sin(a) * math.cos(q))
        n = (-math.cos(a) * math.sin(q), math.cos(q), math.sin(a) * math.sin(q))
        for s in (1, -1):
            c = [v + s * nn * (r - .5) + d * deep / 2 for v, nn, d in zip((x, y, z), n, (e[0], 0, e[1]))]
            w = 2 * math.floor(r * math.tan(math.pi / 8)) + 1
            sheet(b, c, tuple(k2 * s for k2 in t), (e[0], 0, e[1]), w, deep, None if False else fill("cream", .7), fill("graphite", .4))
    disc = round_cap(fill("cream", 1.9) + Paint(lambda f: [add(f, i, j, -.9) for j in range(f.h) for i in range(f.w) if math.hypot(i + .5 - f.w / 2, j + .5 - f.h / 2) > r - 1.6] and None), r, 8)
    c = (x + e[0] * deep, y, z + e[1] * deep)
    sheet(b, c, (math.cos(a), 0, -math.sin(a)), (0, 1, 0), 2 * r, 2 * r, disc)


def cage():
    m = Model("roboport-761", (4, 4), "none", res=32, contact=0)
    b = m.part("body")
    base(b, 45, 43, 9)
    cells(b, 33, 9, 5)
    rows = [(9, 42), (23, 47), (42, 47), (58, 41), (73, 33.5), (90, 30.5), (114, 30)]
    # the drum draws in to a neck under the opening
    cone(b, C, 33, 26, 75, 88, course("graphite", 1.3, 3), n=N)
    cone(b, C, 26, 26, 88, 112, course("cream", .6, 4), n=N)
    # bowed ribs, open between
    for k in range(12):
        deg = 15 + 30 * k
        for (y0, r0), (y1, r1) in zip(rows, rows[1:]):
            boom(b, at(deg, r0 - 1, y0 - 1), at(deg, r1 - 1, y1 + 1), 4, 6, cr(1.1) + bolts(y=2, pitch=9), cr(-.1), up=out(deg))
    for y, r in ((22, 48), (57, 43), (89, 32.5)):  # hoops over them
        cone(b, C, r, r, y - 2, y + 3, lambda i: fill("graphite", 1.7) + bolts(y=2, pitch=4), n=N, inside=lambda i: fill("graphite", .2))
        annulus(b, C, r, r - 3, y + 2, up=fill("graphite", 2.2), down=fill("graphite", .3), n=N)
    shaft(b, 25, 23, 66, 120)
    lip(b, 33, 25, 112, 120)
    for x, z in SPIKES:
        spike(b, x, z, 10, 58)
    # hand things in here: a chute through the cage on two sides
    for deg in (0, 180):
        boom(b, at(deg, 30, 18), at(deg, 50, 15), 16, 12, cr(.4) + bolts(y=2, pitch=6), cr(0))
        x, _, z = (round(v) for v in at(deg, 50, 15))
        face = "south" if deg == 0 else "north"
        b.box((x - 7, 10, z - 1), (x + 7, 20, z + 1), None, solid=False, **{face: fill("steel", -.2) + hseam(1, 3, 5, 7) + box(5, 8, 4, 1, "go", 0)})
    # two masts on the rim, one tall, one short
    x, z = mast(b, 180, 37, 92, 166)
    for y, d in ((154, 150), (137, 215), (154, 270)):
        drum(b, x + 5 * math.sin(math.radians(d)), y, z + 5 * math.cos(math.radians(d)), d, 7 if y > 145 else 5)
    whip(b, x + 3, 166, z - 3, 22, 4)
    b.box((x - 1, 166, z - 1), (x + 1, 169, z + 1), fill("red", 0), glow=True)
    x, z = mast(b, 0, 37, 92, 134, 6)
    discone(b, x, 138, z)
    for k in (-1, 1):
        for deg in (90, 270):
            whip(b, *(at(deg + 12 * k, 32, 0)[i] if i != 1 else 114 for i in range(3)), 40)
    return m


# ==== 762 ====
def crown():
    m = Model("roboport-762", (4, 4), "none", res=32, contact=0)
    b = m.part("body")
    base(b, 50, 48, 9, arm=False)
    marks = {k: hatch for k in (0, 4, 8, 12)}
    hull(b, [(9, 47, course("graphite", 1.1, 1, mark=marks)), (27, 51, course("graphite", 1.5, 2)), (40, 48, course("cream", .7, 3)), (52, 41, course("graphite", 1.5, 4)), (63, 34, None)])
    cone(b, C, 52, 52, 25, 29, lambda i: fill("graphite", 2.0) + bolts(y=1, pitch=4), n=N)
    annulus(b, C, 52, 48, 28, up=fill("graphite", 2.4), down=fill("graphite", .3), n=N)
    shaft(b, 28, 25, 34, 71)
    lip(b, 37, 28, 62, 71, lamps=16, turn=11.25)
    # arms that hold the spikes clear of the hull
    for x, z in SPIKES:
        q = math.degrees(math.atan2(x - C[0], z - C[1]))
        boom(b, at(q, 44, 30), (x, 27, z), 9, 8, fill("graphite", 1.4) + bolts(y=2, pitch=4), fill("graphite", .7))
        bar(b, at(q, 49, 14), at(q, 57, 25), fill("steel", 0), 3)
        spike(b, x, z, 28, 70)
    # eight blades that grow from the shoulder and lean out
    for deg in (0, 27, 90, 153, 180, 207, 270, 333):
        p = [at(deg, 42, 48), at(deg, 45, 66), at(deg, 49.5, 96), at(deg, 55, 126)]
        inner = fill("graphite", .9) + Paint(lambda f: [f.rect(2, j, f.w - 4, 1, T("graphite", 2.0)) for j in range(3, f.h, 5)] and None)
        boom(b, p[0], p[1], 10, 6, fill("graphite", 1.8) + bolts(y=3, pitch=6), fill("graphite", 1), up=out(deg))

        def blade(f, deg=deg):
            fill("cream", 1.4)(f)
            for j in range(f.h):
                add(f, 0, j, -1.1), add(f, f.w - 1, j, -1.1)
            f.rect(0, f.h - 2, f.w, 2, T("graphite", 1))
            grime(f, int(deg) + 3, .5)
        for a, c, w in ((p[1], p[2], 9), (p[2], p[3], 7)):
            far = [k + 1.2 * (k - j) / math.dist(a, c) for j, k in zip(a, c)]
            boom(b, a, far, w, 3, Paint(blade), fill("graphite", 1.2), up=out(deg))
            u = [(k - j) / math.dist(a, c) for j, k in zip(a, c)]
            e = at(deg, 1, 0)
            boom(b, [v - 1.8 * o for v, o in zip(a, (e[0] - 64, 0, e[2] - 64))], [v - 1.8 * o for v, o in zip([k - 2 * h for k, h in zip(c, u)], (e[0] - 64, 0, e[2] - 64))], w - 3, 2, inner, inner, up=out(deg))
        x, y, z = p[3]
        b.box((round(x), round(y) - 2, round(z)), (round(x) + 1, round(y) + 16, round(z) + 1), fill("stainless", 1), only=("north", "south", "east", "west"), solid=False)
        if deg in (0, 90, 180, 270):
            b.box((round(x) - 1, round(y) - 1, round(z) - 1), (round(x) + 1, round(y) + 1, round(z) + 1), fill("red", 0), glow=True)
    return m


MODELS = {"roboport-760": cask, "roboport-760-straight": straight, "roboport-761": cage, "roboport-762": crown,
          "roboport-763": S.mast, "roboport-764": S.radar, "roboport-765": S.station}
SMOOTH = "roboport-763", "roboport-764", "roboport-765"
CHARGE = {"roboport-760": 58, "roboport-760-straight": 58, "roboport-761": 58, "roboport-762": 70, **dict.fromkeys(SMOOTH, 58)}       # the height of the points, in pixels of the model
MOUTH = {"roboport-760": 102, "roboport-760-straight": 102, "roboport-761": 120, "roboport-762": 71, **dict.fromkeys(SMOOTH, 102)}
SAID = {"roboport-760": "Riveted cask: panel aerials round its neck, whips and a discone on the rim",
        "roboport-760-straight": "Riveted cask, straighter, its plates flatter, its neck wider",
        "roboport-761": "Open bottle: the tallest; ribs round a drum of cells, one sees which robots are at home, and a slender neck; two lattice masts",
        "roboport-763": "Phone mast: cast staves, long slim aerials in threes, one more group on a pole",
        "roboport-764": "Radar station: smooth shells, a cooling collar, covered dishes and a ball",
        "roboport-765": "Substation: dark, cooling columns behind the coils, big doors, flat aerial walls",
        "roboport-762": "Crown: low, dark and fat; eight blade aerials lean out round the opening, robots drop in between them"}


def enter():
    """Lets field/build.py and scene.py know them, as if they were items."""
    import types
    from items import ITEMS
    mod = types.ModuleType("machines.roboport_proposals")
    mod.MODELS = MODELS
    sys.modules["machines.roboport_proposals"] = mod
    for k in MODELS:
        ITEMS[k] = {**ITEMS["roboport"], "module": "roboport_proposals", "moves": {}, "states": {}, "caption": SAID[k]}
