"""Circuit logic: four field signal processors in one shock-proof instrument
case, set down on rubber feet and wired up by hand. Signals come in at the
broad dark south end, through a red and a green stud, and leave at the clipped
north end, where the lamp is. Between them lies a guarded screen with the
stencilled sign of its job beside it, and the unit that does the job:

    arithmetic   a cooling fan under a plus-shaped guard           sign: plus over a bar
    decider      a finned diamond with a gate lever                sign: greater, or equal
    selector     a round stepping switch with a wiper              sign: a pointer at one line of a list
    constant     one tile, clipped at four corners, no way round   sign: equals

The screen is a part of its own (`screen`), a plain 12 by 8 light-giving face
for the game to draw a symbol on. The lamp is a part too. `attach` names the
top of every stud, for the wires."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint, at
from painters import T, box, bolts, fan, fill, shade, slots, text
from shapes import sheet, vcyl

NAMES = ("arithmetic-combinator", "decider-combinator", "selector-combinator", "constant-combinator")
P = "signal"                                        # the circuits family's paint: pale instrument green
painters.ERA.update(dict.fromkeys(NAMES, painters.LATE))
painters.PAINT.update((P, "wirered", "wiregreen"))
TOP = 14                                            # the deck, waist high to a player
R2 = math.sqrt(.5)

SIGN = {"arithmetic-combinator": ("...##...", "...##...", "...##...", "########", "########", "...##...", "...##...", "...##...", "........", "########", "########"),
        "decider-combinator": ("##......", "#####...", "..#####.", ".....###", ".....###", "..#####.", "#####...", "##......", "........", "########", "########"),
        "selector-combinator": (".....####", ".....####", "#........", "##.......", "###..####", "###..####", "##.......", "#........", ".....####", ".....####"),
        "constant-combinator": ("##########", "##########", "..........", "..........", "##########", "##########")}
CODE = {"arithmetic-combinator": "AC", "decider-combinator": "DC", "selector-combinator": "SC", "constant-combinator": "CC"}


def sign(rows, x, y, m="ink", d=0):
    return Paint(lambda f: [f.set(x + i, y + j, T(m, d)) for j, r in enumerate(rows) for i, c in enumerate(r) if c == "#"] and None)


def disc(cx, cy, r, m, d=0, r0=0):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                if r0 <= math.hypot(x + .5 - cx, y + .5 - cy) < r:
                    f.set(x, y, T(m, d))
    return Paint(fn)


def clip(paint, c, corners, rim=2):
    """Cut 45 degree corners off a deck; what is left of the corner is rubber."""
    def fn(f):
        paint(f)
        for y in range(f.h):
            for x in range(f.w):
                for k, (a, b) in {"nw": (x, y), "ne": (f.w - 1 - x, y), "sw": (x, f.h - 1 - y), "se": (f.w - 1 - x, f.h - 1 - y)}.items():
                    if k in corners:
                        if a + b < c - 1:
                            f.set(x, y, None)
                        elif a + b < c - 1 + rim:
                            f.set(x, y, T("rubber", 1.6))
    return Paint(fn)


def wall(f):
    """The case's side: painted lid, gasket line, dark tray below."""
    fill(P, 0)(f)
    f.rect(0, f.h - 4, f.w, 4, T("graphite", .8))
    f.rect(0, f.h - 5, f.w, 1, T("ink", 0))
    for x in range(3, f.w - 1, 7):
        f.set(x, 1, T("steel", 1))


def bumper(f):
    """Ribbed rubber."""
    fill("rubber", .9)(f)
    for y in range(1, f.h - 1, 3):
        f.rect(0, y, f.w, 1, T("rubber", 2.3))
        f.rect(0, y + 1, f.w, 1, T("rubber", -.6))


def corner(b, cx, cz, sx, sz, w, y0=3):
    """One clipped corner of the case, a rubber bumper; sx, sz point outward."""
    n = (sx * R2, 0, sz * R2)
    sheet(b, (cx - n[0] / 2, (y0 + TOP) / 2, cz - n[2] / 2), (n[2], 0, -n[0]), (0, 1, 0), w, TOP - y0, Paint(bumper))


def feet(b, x0, x1, zs, w=6):
    """Rubber feet, a pair to each cross bearer; the bearer is cut away between them."""
    pads = fill("rubber", .8) + box(0, 0, 40, 1, "rubber", -.4) + Paint(lambda f: f.rect(w, 0, f.w - 2 * w, f.h, None))
    side = fill("rubber", .8) + box(0, 0, 40, 1, "rubber", -.4)
    for z in zs:
        b.box((x0, 0, z), (x1, 3, z + w), None, north=pads, south=pads, east=side, west=side)


def stud(m, b, name, x, z, y, colour):
    """A wire terminal: a ribbed black insulator with a coloured collar, a bright stud through it."""
    def side(f):
        fill("graphite", 1.6)(f)
        f.rect(0, 0, f.w, 2, T(colour, .8))
        f.rect(0, 0, f.w, 1, T(colour, 1.8))
        f.rect(0, 3, f.w, 1, T("graphite", -.4))
    b.box((x, y, z), (x + 4, y + 5, z + 4), None, side=Paint(side), up=fill(colour, 1.6) + box(1, 1, 2, 2, "steel", 2)).raw = True
    m.attach[name] = [x + 2, y + 5, z + 2]


def screen(m, b, x, z):
    """A bezel, and on it the plain light-giving face the game draws on."""
    b.box((x - 1, TOP, z - 1), (x + 13, TOP + 2, z + 9), fill("graphite", .6), up=fill("graphite", 1.4))
    m.part("screen").box((x, TOP + 2, z), (x + 12, TOP + 3, z + 8), fill("cold", -1), only=("up",), glow=True)


def lamp(m, x, z, w=4, d=2):
    m.part("lamp").box((x, TOP, z), (x + w, TOP + 2, z + d), Paint(lambda f: f.rect(0, 0, f.w, f.h, ("go", 0))), glow=True, only=("up", "north", "south", "east", "west"))


def handle(b, x0, x1, z, h=5):
    """A drop handle across the deck, which is also the screen's guard."""
    def bail(f):
        for y in range(f.h):
            for x in range(f.w):
                on = y < 1 or x < 2 or x >= f.w - 2
                f.set(x, y, T("steel", .6 if y < 1 else -.6) if on else None)
    b.box((x0, TOP, z), (x1, TOP + h, z + 1), None, north=Paint(bail), south=Paint(bail), up=fill("steel", 1.4), solid=False).facet = "lrtb"


def teeth(n, m="graphite"):
    """The top of a row of fins: notched at the outer edge, dark between them;
    the middle lies hidden in the case."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k, e = (y, min(x, f.w - 1 - x)) if n == "z" else (x, min(y, f.h - 1 - y))
                f.set(x, y, T(m, 1.8) if k % 3 < 2 or e > 1 else T("ink") if e else None)
    return Paint(fn)


FINS = fill("graphite", 1.6) + slots((1, -.1, -1.8), "v") + shade(0, -1, 40, 1, -.8)

FIN_END = fill("graphite", 1)


# ---- the unit that does the job ------------------------------------------------------
def arithmetic(m, b, c):
    x, z = c
    plate = fill("char", .6) + disc(11, 11, 10.2, "ink", 0) + disc(11, 11, 10.8, "steel", -.4, 10) + bolts(y=1, pitch=17, start=2) + bolts(y=-3, pitch=17, start=2)
    b.box((x - 11, TOP, z - 11), (x + 11, 18, z + 11), fill("char", .3) + slots((.3, -.9), "h"), up=plate)
    g = fill(P, .7)
    b.box((x - 2, 18, z - 11), (x + 2, 21, z + 11), g)
    b.box((x - 11, 18, z - 2), (x + 11, 20, z + 2), g)
    m.part("fan", anim=anim("spin", (x, 0, z), (0, 1, 0), "work", scale=360)).box(
        (x - 9, 18, z - 9), (x + 9, 19, z + 9), None, up=fan("steel", -1.8, 5), solid=False)


def decider(m, b, c):
    x, z = c
    r = ("y", 45, (x, TOP, z))
    face = fill("graphite", 1.4) + slots((.7, -.9), "h")
    b.box((x - 8, TOP, z - 8), (x + 8, 22, z + 8), face, rot=r, up=fill("char", 1) + box(1, 1, 14, 14, "graphite", 0) + box(2, 2, 12, 12, "char", .3))
    lever = m.part("gate", anim=anim("spin", (x, 0, z), (0, 1, 0), "work", scale=90, wave="tri"))
    lever.box((x - 2, 22, z - 9), (x + 2, 24, z + 9), fill(P, .7), up=fill(P, .9) + box(1, 8, 2, 2, "ink"), only=("up", "north", "south", "east", "west"))


def selector(m, b, c):
    x, z = c

    def cap(f):
        fill("graphite", 1)(f)
        c = f.w / 2
        disc(c, c, 11, "graphite", .1)(f)
        disc(c, c, 11.9, "char", 1.6, 11)(f)
        for k in range(8):
            a = math.tau * (k + .5) / 8
            f.rect(round(c + 8.6 * math.sin(a)) - 1, round(c - 8.6 * math.cos(a)) - 1, 2, 2, T("copper", 1.6))
    vcyl(b, (x, z), 12, TOP, 20, fill("char", .6) + slots((.4, .4, -1), "v"), cap=Paint(cap), n=8, rim=False)
    w = m.part("wiper", anim=anim("spin", (x, 0, z), (0, 1, 0), "work", scale=360, offset=22.5))
    w.box((x - 2, 20, z - 10), (x + 2, 22, z + 3), fill(P, .7), up=fill(P, .9) + box(1, 9, 2, 2, "ink"), only=("up", "north", "south", "east", "west"))


JOB = {"arithmetic-combinator": arithmetic, "decider-combinator": decider, "selector-combinator": selector}


# ---- the cases ---------------------------------------------------------------------------
def processor(name):
    m = Model(name, (1, 2), "none", res=32, contact=0, pose={"work": 0})
    b = m.part("body")
    feet(b, 5, 27, (11, 53), 7)
    # case: pale lid on a dark tray, clipped at the output end
    s = SIGN[name]
    deck = fill(P, .3) + box(5, 2, 16, 6, "graphite", .8) + sign(s, 25 - len(s[0]), 40 - len(s) // 2)
    for x in (1, 24):
        deck += bolts(x=x, pitch=9, start=11)
    b.box((3, TOP - 1, 3), (29, TOP, 53), None, up=clip(deck, 8, ("nw", "ne")))
    b.box((3, 3, 11), (29, TOP, 53), None, east=Paint(wall), west=Paint(wall))
    b.box((11, 3, 3), (21, TOP, 11), None, north=Paint(wall))
    corner(b, 7, 7, -1, -1, 12), corner(b, 25, 7, 1, -1, 12)
    b.box((1, 6, 17), (31, 12, 47), None, up=teeth("z"), east=FINS, west=FINS, north=FIN_END, south=FIN_END)
    # the input end: a broad rubber-cornered block
    ends = Paint(lambda f: [at(x, 0, 4, f.h, Paint(bumper))(f) for x in (0, f.w - 4)] and None)
    end = fill("char", .7) + box(0, 0, 30, 1, "char", 1.6) + box(0, -1, 30, 1, "graphite", 0) + ends
    glands = Paint(lambda f: [(disc(x, 6, 3.1, "steel", .4)(f), disc(x, 6, 2.2, "ink", 0)(f), disc(x, 6, 1.5, c, 1)(f)) for x, c in ((7, "wirered"), (23, "wiregreen"))] and None)
    roof = fill("graphite", 1.7) + box(0, 0, 4, 10, "rubber", 2.6) + box(-1, 0, 4, 10, "rubber", 2.6) + box(3, 0, 1, 10, "rubber", 0) + box(-4, 0, 1, 10, "rubber", 0) + sign(("....##....", "...####...", "..##..##..", ".##....##.", "....##....", "...####...", "..##..##..", ".##....##."), 10, 1, "stencil", 1)
    b.box((1, 3, 52), (31, 15, 62), end, south=end + glands + text(CODE[name], 12, 4), up=roof)
    for k, (z, y, xs) in {"in": (55, 15, (6, 22)), "out": (6, TOP, (9, 19))}.items():
        stud(m, b, k + "_red", xs[0], z, y, "wirered"), stud(m, b, k + "_green", xs[1], z, y, "wiregreen")
    screen(m, b, 5, 39)
    handle(b, 4, 28, 36), handle(b, 4, 28, 50)
    JOB[name](m, b, (16, 23))
    lamp(m, 14, 5)
    return m


def constant():
    name = "constant-combinator"
    m = Model(name, (1, 1), "none", res=32, contact=0, pose={"work": 0})
    b = m.part("body")
    feet(b, 6, 26, (6, 21), 5)
    deck = fill(P, .3) + sign(SIGN[name], 8, 1)
    b.box((3, TOP - 1, 3), (29, TOP, 29), None, up=clip(deck, 6, ("nw", "ne", "sw", "se")))
    b.box((3, 3, 9), (29, TOP, 23), None, east=Paint(wall), west=Paint(wall))
    b.box((9, 3, 3), (23, TOP, 29), None, north=Paint(wall), south=Paint(wall))
    for sx in (-1, 1):
        for sz in (-1, 1):
            corner(b, 16 + 10 * sx, 16 + 10 * sz, sx, sz, 9)
    b.box((1, 6, 10), (31, 12, 22), None, up=teeth("z"), east=FINS, west=FINS, north=FIN_END, south=FIN_END)
    b.box((10, 6, 1), (22, 12, 31), None, up=teeth("x"), north=FINS, south=FINS, east=FIN_END, west=FIN_END)
    for i, (x, z, c) in enumerate(((6, 6, "red"), (22, 6, "green"), (22, 22, "red"), (6, 22, "green"))):
        stud(m, b, "%s_%d" % (c, i // 2 + 1), x, z, TOP, "wire" + c)
    screen(m, b, 10, 12)
    lamp(m, 11, 25, 3, 2)
    t = m.part("switch", anim=anim("spin", (19, TOP, 26), (1, 0, 0), "work", scale=60, offset=-30, wave="tri"))
    t.box((18, TOP, 25), (20, TOP + 4, 27), fill("steel", 1), only=("up", "north", "south", "east", "west"))
    return m


def models():
    return [*(processor(n) for n in NAMES[:3]), constant()]
