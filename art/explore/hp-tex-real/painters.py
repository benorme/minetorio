"""What every named surface looks like. shapes/ says where the boxes are; this
says what they are made of. SKINS[model][surface] is a function of the face;
`f.dir` is the side it is on ("cap" for the end of a round bar)."""
import math
from kit.paint import Paint
from light import cell, finish, noise                                  # noqa: F401
from marks import *                                                    # noqa: F401,F403

SKINS = {}
SHARED = {}
FRONT = ("north", "south")


def skin(models, *names):
    def reg(fn):
        for m in ([models] if isinstance(models, str) else models):
            for n in names:
                (SHARED if m == "*" else SKINS.setdefault(m, {}))[n] = fn
        return fn
    return reg


def skin_of(model, name, d):
    fn = SKINS.get(model, {}).get(name) or SHARED[name]
    return Paint(fn)


def side(f):
    return f.dir in ("north", "south", "east", "west")


# ---- round bars: where each one's axis is -------------------------------------------------
_AX = {}


def curved(f, axis):
    """Mark the face as part of a round bar, so light.finish shades the curve."""
    if f.box is None or f.dir == "cap":
        return
    key = f.model.name, f.box.name
    if key not in _AX or _AX[key][0] is not f.model:
        k = "xyz".index(axis)
        groups = []
        for p in f.model.parts:                 # boxes of one bar follow each other and share its length
            last = None
            for b in p.boxes:
                if getattr(b, "name", None) != f.box.name:
                    last = None
                    continue
                span = b.lo[k], b.hi[k]
                if last is None or last[0] != span:
                    last = [span, list(b.lo), list(b.hi), []]
                    groups.append(last)
                last[1] = [min(a, c) for a, c in zip(last[1], b.lo)]
                last[2] = [max(a, c) for a, c in zip(last[2], b.hi)]
                last[3].append(b)
        _AX[key] = f.model, [(g[3], [(a + b) / 2 for a, b in zip(g[1], g[2])]) for g in groups]
    for bs, c in _AX[key][1]:
        if any(b is f.box for b in bs):
            n = {"up": 1, "down": 1, "north": 2, "south": 2, "east": 0, "west": 0}[f.dir]
            if n != "xyz".index(axis):
                f.curve = axis, c


# ---- plain stuffs ---------------------------------------------------------------------------
def concrete(f, form=16):
    """A cast slab. Its sides keep the print of the boards; its top is floated."""
    fill(f, "concrete")
    for y in range(f.h):
        for x in range(f.w):
            if cell(x, y, f.w, f.h) > .994:
                add(f, x, y, 1, 1, -1.3)                               # blow holes
    if side(f):
        for x in range(form, f.w - 3, form):
            add(f, x, 0, 1, f.h, -.7)
    add(f, 0, 0, f.w, f.h, .1)


def iron(f, t=3):
    fill(f, "cast", t)


def steel(f, t=3, along="x"):
    """Machined steel: faint lines the way the tool ran."""
    fill(f, "steel", t)
    for y in range(f.h):
        for x in range(f.w):
            a, b = (y, x) if along == "x" else (x, y)
            add(f, x, y, 1, 1, (noise(a * 1.7, b / 9, 4) - .5) * 1.3)


def brushed(f, t=3, along="y"):
    fill(f, "stainless", t)
    for y in range(f.h):
        for x in range(f.w):
            a, b = (y, x) if along == "x" else (x, y)
            add(f, x, y, 1, 1, (noise(a / 1.3, b / 200, 4) - .5) * .7 + (noise(a / 9, 0, 8) - .5) * 1)


def galvan(f, t=3):
    fill(f, "galv", t)


def timber(f, t=3):
    fill(f, "timber", t)
    for x in range(f.w):
        for y in range(f.h):
            a, b = (y, x) if f.w > f.h else (x, y)
            add(f, x, y, 1, 1, (cell(a, b // 13, f.w) - .5) * 2)
            if cell(a, b // 7, 5, f.h) > .93:
                add(f, x, y, 1, 1, -1.4)


def porcelain(f):
    fill(f, "porcelain")
    if side(f):
        for y in range(f.h):
            add(f, 0, y, f.w, 1, (.8, -.3, -1.8)[y % 3])
        add(f, 1, 0, 1, f.h, .8), add(f, f.w - 1, 0, 1, f.h, -.6)
    elif f.w >= 3:
        put(f, 1, 1, f.w - 2, f.h - 2, "copper", 3)


def glass(f, x=0, y=0, w=None, h=None):
    w, h = w or f.w, h or f.h
    for j in range(h):
        for i in range(w):
            k = (i + (h - j) * .8) % 26
            f.set(x + i, y + j, ("glass", 2.2 + 1.3 * (1 - j / h) + (1.1 if 5 < k < 11 else .5 if 13 < k < 15 else 0)))
    add(f, x, y, w, 1, -1.4)


def firebrick(f, t=3, x0=0, y0=0, w=None, h=None):
    """Bricks four long and two high with their joints."""
    w, h = w or f.w, h or f.h
    for y in range(h):
        c = y // 3
        for x in range(w):
            k = x + (3 if c % 2 else 0)
            f.set(x0 + x, y0 + y, ("firebrick", 1) if y % 3 == 2 or k % 6 == 5 else ("firebrick", t + (cell(k // 6, c, 5) - .5) * 1.6 + (.4 if y % 3 == 0 else 0)))


def beam(f):
    """A rolled channel seen from the side: flanges catch light, the web is in shade."""
    fill(f, "charcoal", 2.6)
    if side(f) and f.h >= 6:
        add(f, 0, 0, f.w, 1, 1.2), add(f, 0, 1, f.w, 1, -1.3), add(f, 0, 2, f.w, f.h - 3, -.5), add(f, 0, f.h - 1, f.w, 1, .5)
        for x in range(10, f.w - 4, 20):
            add(f, x, 1, 1, f.h - 2, .8)                               # web stiffeners
    elif side(f):
        add(f, 0, 0, f.w, 1, .8)


def fins(f, m="cast", pitch=3, vertical=True, t=3):
    fill(f, m, t)
    for k in range(f.w if vertical else f.h):
        d = (.9, -.2, -1.8)[k % 3] if pitch == 3 else (.5, -1.3)[k % 2]
        add(f, k if vertical else 0, 0 if vertical else k, 1 if vertical else f.w, f.h if vertical else 1, d)


def rollers(f, m="steel", t=3):
    """Rollers four pixels across, lying across the feed."""
    fill(f, m, t)
    for y in range(f.h):
        add(f, 0, y, f.w, 1, (.3, 1.2, .1, -2.2)[y % 4])
    for x in (0, f.w - 1):
        add(f, x, 0, 1, f.h, -1.6)
    for y in range(1, f.h, 4):
        put(f, 1, y, 1, 1, "steel", 5), put(f, f.w - 2, y, 1, 1, "steel", 5)


def tslots(f, t=3):
    steel(f, t)
    for y in range(4, f.h - 2, 8):
        add(f, 0, y, f.w, 1, -2), add(f, 0, y + 1, f.w, 1, .7)


def slab_top(f):
    concrete(f)
    for x in range(32, f.w - 8, 32):
        add(f, x, 0, 1, f.h, -.6)
    for (x, y) in ((4, 4), (f.w - 6, 4), (4, f.h - 6), (f.w - 6, f.h - 6)):       # anchor bolts on their washers
        put(f, x, y, 3, 3, "steel", 1.6), put(f, x + 1, y + 1, 1, 1, "steel", 4.4)
        grime(f, x - 3, y - 2, 9, 10, .7, x)


@skin("*", "foundation")
def foundation(f):
    if f.dir == "up":
        slab_top(f)
    else:
        concrete(f, 24)


@skin("*", "skid")
def skid(f):
    beam(f)
    if f.dir == "up" and min(f.w, f.h) > 40:
        chequer(f)


@skin("*", "bolster")
def bolster(f):
    tslots(f, 2.6) if f.dir == "up" else steel(f, 2.4)
    if f.dir == "up":
        oil(f, 6, 4, f.w - 12, f.h - 8, 1)


@skin("*", "die", "upper_die")
def die(f):
    steel(f, 3.2)
    if f.dir == "up":
        sunk(f, 5, 4, f.w - 10, f.h - 8, .8)
    corner_bolts(f, 1, .8) if min(f.w, f.h) > 8 else None


@skin("*", "nut", "lug")
def nut(f):
    fill(f, "steel", 2)
    if f.dir == "up":
        add(f, 1, 1, f.w - 2, f.h - 2, 1.2)


@skin("*", "ladder")
def ladder(f):
    if f.dir == "up" or min(f.w, f.h) <= 2 and f.dir in ("east", "west", "north", "south") and f.w <= 2:
        return fill(f, "safety", 2.4)
    for y in range(f.h):
        for x in range(f.w):
            rail, rung = x in (0, f.w - 1), y % 5 == 2
            f.set(x, y, ("safety", 2.6) if rail else ("galv", 3.4 if x != f.w // 2 else 4.4) if rung else None)


@skin("*", "railing")
def railing(f):
    if f.dir == "up" or f.w <= 2:
        return fill(f, "safety", 3)
    for y in range(f.h):
        for x in range(f.w):
            post = x % 13 == 0 or x == f.w - 1
            on = y == 0 or y == f.h // 2 or post
            f.set(x, y, ("safety", 3.2 if y == 0 else 2.2) if on else None)
        

# ==== conveyors ==================================================================================
def belt_texel(name, lat, s, width):
    """Rubber: a scuffed middle where goods ride, moulded cleats, a dusty edge."""
    late = name.startswith("express")
    pitch = 8 if late else 16
    x, k = int(lat), int(s) % 32
    mid = 1 - abs(lat - width / 2) / (width / 2)
    v = 2.6 + (.5 if .3 < mid else 0) + (cell(x, k // 3, 7) - .5) * .5
    if mid < .12:
        v += .8
    c = (s + abs(lat - width / 2) * .7) % pitch
    if 2 < lat < width - 2:
        if c < 1:
            v += 1.3
        elif c >= pitch - 1:
            v -= 1.4
    return "rubber", max(0, min(5, round(v)))


@skin("transport-belt", "rail", "rail_bend")
def rail(f):
    fill(f, "charcoal", 3.1)
    if f.dir == "up":
        if min(f.w, f.h) == 4:                                          # the channel's top flange
            v = f.h >= f.w
            put(f, *((1, 15, 2, 2) if v and f.h == 32 else (0, 0, 0, 0)), "stencil", 1)
            for k in range(3, max(f.w, f.h), 10):
                bolt(f, *((2, k) if v else (k, 1)), .8)
        return
    if f.h == 8 and f.w > 6:
        add(f, 0, 0, f.w, 1, .9), add(f, 0, 1, f.w, 1, -.9), add(f, 0, 2, f.w, 5, -.35), add(f, 0, 7, f.w, 1, .4)
        for x in range(8, f.w, 16):                                     # roller ends on their brackets
            add(f, x - 2, 2, 5, 5, .7), add(f, x - 2, 6, 5, 1, -.9)
            put(f, x - 1, 3, 3, 3, "steel", 2.2), put(f, x, 4, 1, 1, "steel", 4.6)
            drip(f, x, 6, 2, .8)


@skin("*", "underbelt")
def underbelt(f):
    fill(f, "rubber", 2)


@skin("transport-belt", "foot")
def belt_foot(f):
    fill(f, "charcoal", 2.2)
    if side(f) and f.w >= 6:
        add(f, 0, f.h - 1, f.w, 1, .6)


@skin("express-transport-belt", "rail", "rail_bend")
def rail_late(f):
    brushed(f, 3, "x" if f.w >= f.h or side(f) else "y")
    if f.dir == "up":
        if f.w == 4 and f.h == 32:
            for k in range(3):
                put(f, 1, 9 + 5 * k, 2, 3, "ink", 0)
        return
    if f.h == 14 and f.w > 6:
        add(f, 0, 2, f.w, 1, -1.4), add(f, 0, 3, f.w, 1, .5)            # cover strip joint
        add(f, 0, f.h - 2, f.w, 2, -1.8)
        for x in range(4, f.w, 8):
            put(f, x, 7, 1, 1, "graphite", 2), add(f, x, 6, 1, 1, .8)
        if f.w >= 32:
            gap_v(f, 0, 3, 9, 1)


# ==== handlers =======================================================================================
HAND = ("inserter", "fast-inserter")


def boom_paint(f, t=3):
    fill(f, "orange", t)


@skin(HAND, "foot")
def hand_foot(f):
    iron(f, 2.8) if f.model.name == "inserter" else fill(f, "charcoal", 2.8)
    if f.dir == "up":
        for x in (2, f.w - 4):
            for y in (2, f.h - 4):
                put(f, x, y, 2, 2, "steel", 3.6), add(f, x, y + 2, 2, 1, -1.5)
        oil(f, 4, 4, 16, 16, 1.2)


@skin(HAND, "pedestal")
def pedestal(f):
    iron(f, 2.4) if f.model.name == "inserter" else fill(f, "charcoal", 2.4)


@skin(HAND, "slew_ring")
def slew_ring(f):
    if f.dir == "up":
        iron(f, 2.6)
        return oil(f, 2, 2, 16, 16, 1)
    fill(f, "steel", 1.4)
    for x in range(0, f.w, 2):
        add(f, x, 0, 1, f.h, 1.5)


@skin(HAND, "slew_drum")
def slew_drum(f):
    boom_paint(f)
    if side(f):
        gap_h(f, 5), bolts_h(f, 2, 2, 5)


@skin(HAND, "deck")
def hand_deck(f):
    iron(f, 3)
    if side(f):
        louvre(f, 2, 2, f.w - 5, 5, False)
    elif f.dir == "up":
        gap_v(f, f.w // 2), corner_bolts(f, 1)


@skin(HAND, "counterweight")
def counterweight(f):
    iron(f, 2.9)
    if f.dir == "up":
        bars(f, 1, 2, 0, w=2, h=5)
    elif f.dir == "south":
        tag(f, 7, 2, 7, 4, "cast"), bolts_v(f, 1, 1, 4), bolts_v(f, f.w - 2, 1, 4)


@skin(HAND, "hydraulic_pack")
def pack(f):
    fill(f, "charcoal", 3.1)
    if f.dir == "south":
        louvre(f, 2, 3, 9, 6, False), lit(f, 13, 2, 1, 1, "go")
    elif side(f):
        gap_h(f, 3), put(f, 2, 5, 2, 3, "steel", 3)
    elif f.dir == "up":
        bars(f, 2, 2, 2, w=2, h=5), put(f, 11, 3, 3, 3, "steel", 2.4), add(f, 12, 4, 1, 1, 1.5)


@skin(HAND, "king_post")
def king_post(f):
    boom_paint(f)
    if side(f) and f.w > 6:
        weld_v(f, 1), grime(f, 1, 0, f.w - 2, 5, 1)


@skin(HAND, "cheek")
def cheek(f):
    boom_paint(f, 2.8)
    if f.dir in ("east", "west"):
        put(f, 3, 2, 4, 4, "steel", 1.8), put(f, 4, 3, 2, 2, "steel", 4)      # main pivot pin, greased
        grime(f, 1, 4, 8, 6, 1.4)


@skin(HAND, "boom")
def boom(f):
    boom_paint(f)
    n = 2 if f.model.name == "fast-inserter" else 1
    L = f.h if f.dir in ("up", "down") else f.w
    for k in range(n):                                                    # reach marks near the elbow
        a = 5 + 4 * k
        if f.dir in ("up", "down"):
            put(f, 0, a if f.dir == "up" else L - a - 2, f.w, 2, "stencil", 1)
        elif f.dir in ("east", "west"):
            put(f, a if f.dir == "west" else L - a - 2, 0, 2, f.h, "stencil", 1)
    if f.dir in ("east", "west"):
        add(f, 0, 0, f.w, 1, .5), add(f, 0, f.h - 1, f.w, 1, -.9)
        put(f, 0, 1, f.w, 1, "rubber", 2.4)                               # hose clipped along the boom
        x = 1 if f.dir == "west" else f.w - 3
        put(f, x, 3, 2, 2, "steel", 3.6)
        grime(f, x - 3, 1, 8, 6, 1)


@skin(HAND, "stick_ram")
def stick_ram(f):
    fill(f, "charcoal", 3)
    if f.dir in ("up", "down"):
        put(f, 1, 0, 2, 6, "steel", 5)
    elif f.dir in ("east", "west"):
        put(f, 0 if f.dir == "west" else f.w - 6, 0, 6, f.h, "steel", 4.4)


@skin(HAND, "boom_ram")
def boom_ram(f):
    fill(f, "charcoal", 3)
    if side(f):
        put(f, 0, 0, f.w, 8, "steel", 4), put(f, 0, 8, f.w, 1, "charcoal", 4.5), add(f, 0, 9, f.w, 1, -1.5)
        put(f, f.w // 2 - 1, 0, 1, 8, "steel", 5.4)


@skin(HAND, "stick")
def stick(f):
    boom_paint(f)
    if side(f):
        add(f, 0, 11, f.w, 7, -.5)
        put(f, 0, f.h - (6 if f.model.name == "fast-inserter" else 2), f.w, 6, "steel", 2.8)
        if f.dir in ("east", "west"):
            put(f, 2, 2, 2, 2, "steel", 3.8), grime(f, 0, 2, f.w, 6, 1.2)


@skin(HAND, "grab_head")
def grab_head(f):
    iron(f, 2.8) if f.model.name == "inserter" else fill(f, "charcoal", 2.8)
    if side(f):
        bolts_h(f, 1, 1, 5, None, 1.1)


@skin(HAND, "jaw")
def jaw(f):
    steel(f, 2.6)
    if side(f):
        add(f, 0, f.h - 3, f.w, 3, 1.1), add(f, 0, 0, f.w, 2, -.8)          # polished where it grips


# ==== assemblers =======================================================================================
A1, A2, A3 = "assembling-machine-1", "assembling-machine-2", "assembling-machine-3"


@skin(A1, "foot_flange")
def foot_flange(f):
    iron(f, 2.7)
    if f.dir == "up":
        for x in range(3, f.w - 3, 11):
            for y in (1, f.h - 3):
                put(f, x, y, 2, 2, "steel", 3), add(f, x, y + 2, 2, 1, -1.2)
        for y in range(8, f.h - 6, 10):
            for x in (1, f.w - 3):
                put(f, x, y, 2, 2, "steel", 3), add(f, x, y + 2, 2, 1, -1.2)


@skin(A1, "bed")
def am1_bed(f):
    """One big casting: webs left standing between cored pockets."""
    iron(f, 3)
    if side(f):
        n = 3 if f.w > 50 else 2
        w = (f.w - 4) // n
        for k in range(n):
            sunk(f, 4 + k * w, 4, w - 4, 12, .8)
        if f.dir == "south":
            put(f, 24, 6, 15, 8, "cast", 3.6), tag(f, 26, 7, 11, 6, "copper")
            drip(f, 25, 14, 5)
    else:
        oil(f, 8, 4, f.w - 16, f.h - 8, .8)


@skin(A1, "table")
def am1_table(f):
    if f.dir == "up":
        tslots(f, 3)
        return grime(f, 6, 2, 20, 12, .8)
    iron(f, 3)
    if side(f) and f.w > 20:
        gap_v(f, f.w // 2, 2), sunk(f, 3, 5, 10, 13), sunk(f, f.w // 2 + 3, 5, 10, 13)


@skin(A1, "upright")
def am1_upright(f):
    fill(f, "blue")
    if side(f):
        bolts_v(f, 1, 3, 5), bolts_v(f, f.w - 2, 3, 5)
        add(f, 0, f.h - 6, f.w, 1, -.9), add(f, 0, f.h - 5, f.w, 1, .5)
        if f.dir in ("east", "west") and f.w > 20:
            gap_v(f, 16, 2, f.h - 9), bolts_v(f, 14, 4, 5, f.h - 14, .6), bolts_v(f, 19, 4, 5, f.h - 14, .6)
            for x in (6, 9, 23):
                drip(f, x, 0, 14 + x // 2, .9)


@skin(A1, "crown")
def am1_crown(f):
    fill(f, "blue")
    if side(f):
        for x in ((24, 48) if f.w > 60 else (22,)):
            gap_v(f, x), bolts_v(f, x - 2, 2, 5), bolts_v(f, x + 3, 2, 5)
        gap_h(f, 12, 0, None, .8)
        bolts_h(f, 14, 3, 6, None, .7)
        if f.dir == "south":
            bars(f, 1, 5, 1)
            put(f, 32, 9, 12, 5, "cast", 2.2), lit(f, 34, 11, 8, 2, "lamp"), add(f, 32, 14, 12, 1, .8)
        elif f.dir == "east":
            grime(f, 12, 0, 20, 16, 1.6)                                     # grease thrown by the crank
    elif f.dir == "up":
        gap_v(f, 24), gap_v(f, 48)
        for x in (22, 27, 46, 51):
            bolts_v(f, x, 3, 5, None, .6)
        sunk(f, 31, 14, 10, 14, .3), corner_bolts(f, 9)
        bars(f, 1, 9, -4)
        oil(f, 54, 12, 18, 22, 1.2)


@skin(A1, "crankshaft", "pulley", "connecting_rod")
def shaft(f):
    steel(f, 2.4)
    if min(f.w, f.h) >= 4:
        oil(f, 0, 0, f.w, f.h, .8)


@skin(A1, "motor")
def am1_motor(f):
    if f.dir == "up":
        iron(f, 3.1)
        return put(f, 3, 3, 5, 5, "cast", 2), corner_bolts(f, 1)
    fins(f, "cast", 3, False, 3.1)
    if f.dir == "south":
        put(f, 3, 2, 8, 6, "cast", 3.4), tag(f, 4, 3, 6, 4)


@skin(A1, "drive_belt")
def drive_belt(f):
    fill(f, "rubber", 3)
    if f.w == 4:
        add(f, 1, 0, 2, f.h, .7)


@skin(A1, "ram")
def am1_ram(f):
    iron(f, 3.1)
    if side(f):
        for x in (0, f.w - 2):
            put(f, x, 0, 2, f.h, "steel", 3.6)                               # slide faces, always rubbed
        oil(f, 0, 0, 5, f.h, .8)
        if f.w > 24:
            sunk(f, 8, 3, f.w - 16, 6, .5)


@skin(A1, "flywheel")
def flywheel(f):
    if f.dir != "cap":
        iron(f, 3)
        return curved(f, "x")
    c, R = (f.w - 1) / 2, f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x - c, y - c
            r = math.hypot(dx, dy)
            if r > R + .3:
                continue
            a = (math.atan2(dy, dx) * 6 / math.tau) % 1                       # six tapered spokes
            w = (1.3 + 1.2 * (1 - r / R))
            near = min(a, 1 - a) * math.tau / 6 * r
            if r >= R - 4:
                v = 4 if r >= R - 1.2 else 3.3 if r > R - 3 else 2
                f.set(x, y, ("steel", v - .8) if r >= R - 1.2 else ("cast", v))
            elif r <= 4.5:
                f.set(x, y, ("steel", 3.4) if r < 2 else ("cast", 3.8))
            elif near < w:
                f.set(x, y, ("cast", 3.4 if near < w - 1 else 2.4))


@skin(A2, "bed")
def am2_bed(f):
    fill(f, "charcoal", 3)
    if f.dir == "south":
        hazard(f, 22, 0, 32, 3)
        door(f, 5, 6, 15, 16), tag(f, 60, 7)
        gap_v(f, 22, 3), gap_v(f, 55, 3), jbox(f, 63, 15, 6, 6), conduit_h(f, 21, 56, 7)
    elif side(f):
        gap_v(f, f.w // 2)
        if f.dir == "north":
            louvre(f, 6, 7, 12, 12), hazard(f, 22, 0, 32, 3)
        else:
            door(f, 6, 5, 15, 17, "r"), louvre(f, 29, 7, 13, 9)
    else:
        oil(f, 12, 6, f.w - 24, f.h - 12, 1)


@skin(A2, "roller_table")
def am2_table(f):
    if f.dir == "up":
        return rollers(f)
    fill(f, "charcoal", 3)
    add(f, 0, 3, f.w, 1, -1.2), add(f, 0, 4, f.w, 1, .5)
    if f.w > 30:
        for x in (16, 32):
            gap_v(f, x, 4)
        bolts_h(f, 7, 3, 14, None, .8), louvre(f, 19, 10, 10, 9)
    else:
        put(f, 5, 8, 4, 4, "steel", 2.6), put(f, 6, 9, 2, 2, "steel", 4.4)    # drive shaft end
        grime(f, 2, 7, 10, 12, 1.4)


@skin(A2, "upright")
def am2_upright(f):
    fill(f, "blue")
    if side(f):
        weld_h(f, 5), weld_h(f, f.h - 7)
        if f.w < 20:
            conduit_v(f, 3 if f.dir == "south" else 10, 6, f.h - 13)
        else:
            sunk(f, 8, 9, 16, 16, .4), drip(f, 5, 7, 18, .9), drip(f, 6, 7, 10, .8), drip(f, 26, 7, 14, .8)


@skin(A2, "crown")
def am2_crown(f):
    fill(f, "blue")
    if f.dir == "south":
        weld_v(f, 27), weld_v(f, 60)
        bars(f, 2, 13, 4)
        louvre(f, 31, 5, 24, 9)
        put(f, 33, 18, 18, 4, "charcoal", 2), lit(f, 35, 20, 14, 1, "lamp"), add(f, 33, 22, 18, 1, .8)
        tag(f, 65, 5, 10, 6), jbox(f, 72, 14, 6, 7), conduit_v(f, 75, 0, 14)
    elif f.dir == "north":
        weld_v(f, 24), weld_v(f, 60), door(f, 30, 4, 24, 16), louvre(f, 66, 7, 12, 9)
    elif side(f):
        weld_v(f, 16)
        door(f, 30, 3, 14, 18, "r"), bolts_h(f, 20, 2, 6, 14, .7)
    elif f.dir == "up":
        weld_v(f, 28), weld_v(f, 58), weld_h(f, 26, 58)
        bars(f, 2, 6, -4), oil(f, 26, 10, 34, 34, 1.5), chequer(f, 61, 4, 20, 20)
        grime(f, 58, 36, 22, 14, .8)


@skin(A2, "main_cylinder")
def main_cylinder(f):
    fill(f, "charcoal", 3.4)
    if f.dir == "cap":
        c = f.w / 2 - .5
        for k in range(12):
            x, y = round(c + 9 * math.cos(k * math.tau / 12)), round(c + 9 * math.sin(k * math.tau / 12))
            bolt(f, x, y, 1.3)
        add(f, 7, 7, 10, 10, .5), put(f, 9, 9, 6, 6, "steel", 3), oil(f, 5, 5, 14, 14, 1.3)
        return
    curved(f, "y")
    add(f, 0, 2, f.w, 1, -1.8), add(f, 0, 3, f.w, 1, .7), add(f, 0, 14, f.w, 1, -1.4), add(f, 0, 15, f.w, 1, .5)
    for x in range(1, f.w, 4):
        bolt(f, x, 16, .8)


@skin(A2, "oil_tank")
def oil_tank(f):
    fill(f, "blue", 2.8)
    if f.dir == "south":
        put(f, 9, 2, 2, 6, "glass", 3), put(f, 9, 5, 2, 3, "copper", 2.5), add(f, 8, 1, 4, 1, -.9), tag(f, 2, 3, 5, 4)
    elif f.dir == "up":
        put(f, 6, 6, 5, 5, "steel", 2.6), put(f, 7, 7, 3, 3, "steel", 4), oil(f, 3, 4, 12, 14, 1.4), weld_h(f, 20)
    elif side(f):
        weld_v(f, f.w // 2)


@skin(A2, "pump_motor")
def pump_motor(f):
    if f.dir in ("east", "west", "up"):
        fins(f, "charcoal", 3, f.dir != "up" and False, 3.2) if f.dir == "up" else fins(f, "charcoal", 3, True, 3)
    else:
        fill(f, "charcoal", 3)
    if f.dir == "south":
        put(f, 5, 2, 6, 6, "steel", 2), put(f, 7, 4, 2, 2, "steel", 4.5)
    elif f.dir == "up":
        jbox(f, 4, 8, 6, 6, "charcoal")


@skin(A2, "oil_line")
def oil_line(f):
    galvan(f, 3)
    if side(f) and f.h > 20:
        for y in range(8, f.h - 4, 18):
            put(f, 0, y, f.w, 2, "steel", 1.8)
        add(f, 1, 0, 1, f.h, .8), add(f, f.w - 1, 0, 1, f.h, -1)
    elif f.dir == "up":
        add(f, 0, 1, f.w, 1, .7)


@skin(A2, "coolant_tank")
def coolant_tank(f):
    fill(f, "charcoal", 3)
    if f.dir == "south":
        put(f, 3, 4, 2, 11, "glass", 2), put(f, 3, 9, 2, 6, "glass", 4), add(f, 2, 3, 4, 1, -1)
        door(f, 7, 4, 9, 12), drip(f, 3, 15, 4)
    elif side(f):
        weld_v(f, 8)
    elif f.dir == "up":
        put(f, 10, 5, 4, 4, "steel", 3), add(f, 11, 6, 2, 2, 1), grime(f, 7, 3, 10, 11, 1.2)


@skin(A2, "desk")
def desk(f):
    fill(f, "charcoal", 3.3)
    if f.dir == "south" and f.h > 10:
        door(f, 1, 3, 10, 14)
    elif side(f) and f.h > 10:
        louvre(f, 3, 8, 6, 6, False)


@skin(A2, "desk_panel")
def desk_panel(f):
    fill(f, "alu", 2.4)
    if f.dir == "up" and f.h > 6:
        put(f, 1, 1, 10, 4, "charcoal", 1.5)
        lit(f, 2, 2, 5, 2, "screen", 0), lit(f, 3, 3, 3, 1, "screen", 1)
        lit(f, 2, 7, 1, 1, "amber"), put(f, 5, 7, 1, 1, "charcoal", 1), put(f, 7, 7, 1, 1, "charcoal", 1), put(f, 9, 7, 1, 1, "rust", 4)


@skin(A2, "ram")
def am2_ram(f):
    fill(f, "charcoal", 3.2)
    if side(f):
        for x in (0, f.w - 3):
            put(f, x, 0, 3, f.h, "steel", 3.8)
        if f.w > 28:
            gap_h(f, 11), warning(f, f.w // 2 - 2, 3)


@skin(A3, "plinth")
def plinth(f):
    fill(f, "charcoal", 2.6)
    if side(f):
        add(f, 0, f.h - 2, f.w, 2, -2.4), add(f, 0, 0, f.w, 1, .8)


@skin(A3, "bed")
def am3_bed(f):
    fill(f, "charcoal", 3)
    if side(f):
        put(f, 0, 0, f.w, 3, "stainless", 3.2), put(f, 0, 3, f.w, 1, "stainless", .8)
        for x in range(14, f.w - 6, 14):
            gap_v(f, x, 4, None, 1.6)
        if f.dir in ("east", "west"):
            add(f, 18, 9, 1, 3, 1.5), add(f, 40, 9, 1, 3, 1.5)
    else:
        brushed(f, 2.7, "x")


@skin(A3, "roller_table")
def am3_table(f):
    if f.dir == "up":
        return rollers(f, "stainless", 3)
    brushed(f, 2.9)
    add(f, 0, 3, f.w, 1, -1.8)
    if f.w > 30:
        gap_v(f, 18, 4), gap_v(f, 37, 4), corner_bolts(f, 5, .7)


def am3_upright(f, inner):
    fill(f, "blue", 3.1)
    if f.dir == inner:
        add(f, 0, 0, f.w, f.h, -.4)
        put(f, f.w // 2 - 2, 6, 4, 22, "graphite", 2), lit(f, f.w // 2 - 1, 8, 2, 18, "led")
    elif side(f):
        gap_h(f, 18, 0, None, 1.7)


skin(A3, "upright_west")(lambda f: am3_upright(f, "east"))
skin(A3, "upright_east")(lambda f: am3_upright(f, "west"))


@skin(A3, "crown")
def am3_crown(f):
    if f.dir == "up":
        return brushed(f, 3)
    fill(f, "blue", 3.1)
    if side(f):
        for x in ((22, 44, 66) if f.w > 70 else (20, 40)):
            gap_v(f, x, 0, None, 1.8)
        put(f, 0, f.h - 2, f.w, 2, "stainless", 2)
        if f.dir == "south":
            bars(f, 3, 3, 4), tag(f, 72, 5, 10, 5, "stainless")
        elif f.dir == "north":
            louvre(f, 47, 5, 16, 9, False)


@skin(A3, "crown_cap")
def am3_cap(f):
    fill(f, "blue", 3.1)
    if f.dir == "south":
        put(f, 9, 1, 62, 2, "graphite", 2), lit(f, 10, 2, 60, 1, "led")
    elif f.dir == "up":
        gap_v(f, 26, 0, None, 1.6), gap_v(f, 54, 0, None, 1.6), bars(f, 3, 4, -4)
        sunk(f, 60, 6, 14, 10, .3), grime(f, 14, 10, 52, 32, .5)


def curtain_post(f, inner):
    brushed(f, 3)
    if f.dir == inner:
        put(f, 1, 0, 2, f.h, "graphite", 2), lit(f, 1, 4, 2, 1, "amber")
    elif side(f):
        put(f, 0, 3, f.w, 5, "safety", 3), add(f, 0, f.h - 4, f.w, 1, -1.5)


skin(A3, "curtain_post_west")(lambda f: curtain_post(f, "east"))
skin(A3, "curtain_post_east")(lambda f: curtain_post(f, "west"))


@skin(A3, "servo_drive")
def servo(f):
    fill(f, "graphite", 3.3)
    if f.dir == "cap":
        c = f.w / 2 - .5
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x - c, y - c)
                add(f, x, y, 1, 1, .7 if 6.5 < r < 7.5 else -1 if 5.5 < r < 6.5 else 0)
        return bolt(f, 9, 9, 1.4)
    curved(f, "y")
    put(f, 0, 2, f.w, 1, "stainless", 3.4), put(f, 0, f.h - 3, f.w, 2, "stainless", 2.4)
    for y in range(6, 14, 2):
        add(f, 0, y, f.w, 1, -1.2), add(f, 0, y + 1, f.w, 1, .5)


@skin(A3, "status_post")
def status_post(f):
    brushed(f, 2.8)


@skin("*", "status_lamp", "door_lamp")
def lamp_go(f):
    fill(f, "go", 0)


@skin(A3, "control_station")
def control_station(f):
    fill(f, "graphite", 3.2)
    if f.dir == "south":
        put(f, 1, 2, 8, 8, "graphite", 1), lit(f, 2, 3, 6, 6, "screen", 0), lit(f, 2, 3, 6, 1, "screen", 1)
        for x, y, w in ((3, 5, 3), (3, 7, 4)):
            lit(f, x, y, w, 1, "screen", 2)
        add(f, 1, 12, 8, 1, -1.4), add(f, 1, 13, 8, 1, .8), put(f, 7, 13, 1, 1, "rust", 4), gap_h(f, 17)
    elif side(f):
        gap_h(f, 17)


@skin(A3, "ram")
def am3_ram(f):
    brushed(f, 2.9)
    if side(f):
        add(f, 0, f.h - 3, f.w, 1, -1.3)


# ==== furnaces ============================================================================================
SF, EF = "stone-furnace", "electric-furnace"


def world(f, i, j):
    return f.box.texel_pos(f.dir, i, j)


def masonry(f, t=3):
    """Dressed blocks, a metre by half a metre, laid by place on the furnace so
    the bond runs on from box to box. The arris of each block is chipped."""
    for j in range(f.h):
        for i in range(f.w):
            x, y, z = world(f, i, j)
            if side(f):
                a = x if f.dir in FRONT else z
                c, k = y // 7, y % 7
            else:
                a, c, k = x, z // 11, z % 11
            top = 6 if side(f) else 10
            u = a + (8 if c % 2 else 0) + int(3 * cell(c, 3))
            n, q = u // 16, u % 16
            v = t + (cell(n, c, 41) - .5) * 1.5
            if k == 0 or q == 0:
                f.set(i, j, ("stone", 1.1))
                continue
            if k == top:
                v += .6
            elif k == 1 or q == 15:
                v -= .5
            v += (noise(a / 3, y / 3, z / 3, 13) - .5) * 1.4
            f.set(i, j, ("stone", v))


@skin(SF, "hearth", "hearth_core")
def hearth(f):
    masonry(f)
    if f.box.name == "hearth_core" and f.dir == "south":                    # the back of the mouth
        firebrick(f, 2)
        cx, y1 = 28, 19
        for i in range(17, 39):                                              # a banked bed of coals; the bricks above it glow
            crest = 11 + int(abs(i - cx) * .2 + 3 * noise(i / 4, 0, 0, 30))
            for j in range(4, 20):
                if j >= crest:
                    lump = noise(i / 2.2, j / 1.8, 0, 32)
                    v = lump * 1.5 + (.35 if j < crest + 3 else 0) - abs(i - cx) * .02
                    f.set(i, j, ("fire", 3, 1) if v > 1.25 else ("fire", 2, 1) if v > 1 else ("fire", 1, 1) if v > .75 else ("fire", 0, 1) if v > .5
                          else ("ember", 1, 1) if v > .3 else ("ember", 0, 1))
                elif f.px[j][i][1] > 1.5 and j > crest - 6:
                    f.set(i, j, ("ember", 2 if j > crest - 2 else 1 if j > crest - 4 else 0, 1))
        del y1
    elif f.dir == "up":
        grime(f, 0, 0, f.w, f.h, .8)
    if f.dir == "south" and f.box.lo[1] >= 20:
        add(f, 0, 0, f.w, f.h, -1.3)                                         # smoked lintel
    elif f.dir == "south" and f.box.name == "hearth":
        for j in range(f.h):
            for i in range(f.w):
                x, y, _ = world(f, i, j)
                k = 1 - abs(x - 31.5) / 20 - max(0, 14 - y) / 18
                if k > 0:
                    add(f, i, j, 1, 1, -1.8 * k)


@skin(SF, "arch")
def arch(f):
    firebrick(f, 2)


@skin(SF, "lip")
def lip(f):
    fill(f, "stone", 2.5)
    if f.dir == "up":
        for i in range(f.w):
            if cell(i, 2) > .5:
                put(f, i, int(4 * cell(i, 7)), 1, 1, "graphite", 1)


@skin(SF, "door")
def fire_door(f):
    iron(f, 3.1)
    if f.dir == "south":
        for y in (3, 11):
            put(f, 0, y, f.w, 2, "cast", 4), add(f, 0, y + 2, f.w, 1, -1.4), bolt(f, 2, y, .8), bolt(f, 8, y, .8)
        put(f, f.w - 3, 7, 2, 3, "steel", 4), grime(f, 5, 0, 7, 16, .9)


def soot_up(f, cx, w, s=2.2):
    for y in range(f.h):
        for x in range(f.w):
            k = (y + 1) / f.h - abs(x + .5 - cx) / w - (noise(x / 4, y / 5, 0, 17) - .5) * .7
            if k > 0:
                add(f, x, y, 1, 1, -s * min(1, k * 1.4))


@skin(SF, "casing")
def casing(f):
    fill(f, "oxide", 2.9)
    if f.dir == "up":
        return grime(f, 0, 0, f.w, f.h, 1)
    if side(f):
        for y in (4, 17):                                                     # two iron straps, bolted at the lap
            put(f, 0, y, f.w, 3, "cast", 3.7), add(f, 0, y, f.w, 1, .7), add(f, 0, y + 3, f.w, 1, -1.3)
            for x in range(3, f.w, 8):
                bolt(f, x, y + 1, .9)
        gap_v(f, 30, 7, 10), bolts_v(f, 28, 8, 4, 9, .6), bolts_v(f, 33, 8, 4, 9, .6)
        if f.dir == "south":
            soot_up(f, 22, 15), bars(f, 1, 3, 8, h=8)
        else:
            sunk(f, 8, 9, 9, 6, .7) if f.dir == "west" else None


@skin(SF, "hood")
def hood(f):
    fill(f, "oxide", 2.8)
    if side(f):
        bolts_h(f, 5, 2, 5, None, .7), add(f, 0, 0, f.w, 1, .5)
    else:
        for (x, y) in ((2, 2), (24, 2), (2, 24), (24, 24)):
            bolt(f, x, y, 1)
        bars(f, 1, 3, -3, h=8), grime(f, 3, 3, 22, 22, 1.5)


@skin(SF, "stack")
def kiln_stack(f):
    fill(f, "oxide", 2.8)
    if side(f):
        for y in (9, 19):
            gap_h(f, y), bolts_h(f, y - 2, 2, 4, None, .5)
        for y in range(12):
            for x in range(f.w):
                k = 1 - y / 12 + (noise(x / 3, y / 5, 0, 19) - .5) * .9
                if k > .5:
                    f.set(x, y, ("cast", 2.2 + (1 - k)))
                elif k > 0:
                    add(f, x, y, 1, 1, -1.6 * k * 2)
    elif f.dir == "up":
        iron(f, 1.6), lit(f, 2, 2, 8, 8, "ember", 0), lit(f, 3, 3, 6, 6, "ember", 1), lit(f, 5, 4, 3, 4, "ember", 2)


@skin(SF, "cap_ring")
def cap_ring(f):
    iron(f, 3)


@skin(SF, "chute")
def chute(f):
    steel(f, 3.3, "x")
    if f.dir == "up":
        grime(f, 0, 2, f.w, f.h - 4, .8)


@skin(SF, "chute_side")
def chute_side(f):
    iron(f, 3)


@skin(EF, "foundation")
def ef_foundation(f):
    foundation(f)
    if f.dir == "up":
        hazard(f, 34, f.h - 5, 26, 5, 4), grime(f, 28, f.h - 22, 38, 22, 1.4)
        grime(f, 60, 2, 34, 24, .9)
    elif f.dir == "south":
        hazard(f, 34, 0, 26, 3)


@skin(EF, "platform")
def platform(f):
    fill(f, "charcoal", 3)
    if side(f):
        add(f, 0, 0, f.w, 1, .6), add(f, 0, 2, f.w, 1, -1.3)
        for x in (22, 45):
            gap_v(f, x, 3)
        if f.dir == "south":
            for x in range(26, 42):                                             # metal splashed down from the spout
                if cell(x, 3) > .5:
                    put(f, x, 0, 1, 1 + int(6 * cell(x, 5)), "cast", 3.8)
    else:
        chequer(f)


@skin(EF, "rocker")
def rocker(f):
    fill(f, "charcoal", 2.3)


def ring_bolts(f, r, n, k=1):
    c = f.w / 2 - .5
    for i in range(n):
        bolt(f, round(c + r * math.cos((i + .5) * math.tau / n)), round(c + r * math.sin((i + .5) * math.tau / n)), k)


@skin(EF, "shell")
def ef_shell(f):
    if f.dir == "cap":
        fill(f, "oxide", 2.5)
        return ring_bolts(f, 30, 28, .8)
    fill(f, "oxide", 3)
    curved(f, "y")
    for y in range(9):                                                          # water-cooled pipe coil round the top
        put(f, 0, y, f.w, 1, "charcoal", (3.6, 4.4, 1.6)[y % 3])
    add(f, 0, 9, f.w, 1, -1.8), add(f, 0, 10, f.w, 1, .6)
    weld_h(f, 18)
    if f.w > 16:
        c = f.w // 2
        if f.dir != "south":
            weld_v(f, c, 10, 8), door(f, c - 7, 11, 13, 12)
        else:
            grime(f, c - 11, 9, 22, 19, 2)
        for x in (c - 9, c + 9):
            add(f, x, 10, 1, 15, .7), add(f, x + 1, 10, 1, 15, -1.2)             # buckstays
    elif f.w >= 6:
        c = f.w // 2
        add(f, c - 1, 10, 1, 15, .7), add(f, c, 10, 1, 15, -1.2)
    for x in range(f.w):
        k = cell(x, f.w, 6)
        if k > .7:
            drip(f, x, 9, int(16 * k), .9)


@skin(EF, "roof_ring")
def roof_ring(f):
    fill(f, "oxide", 2.7)
    if f.dir == "cap":
        c = f.w / 2 - .5
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x - c, y - c)
                a = math.atan2(y - c, x - c) * 12 / math.tau % 1
                if a < .035 * 28 / max(r, 1):
                    add(f, x, y, 1, 1, -1.1)                                      # radial joints between the roof panels
                add(f, x, y, 1, 1, -1.6 * max(0, 1 - abs(r - 16) / 7))
        return ring_bolts(f, 25, 24, .7)
    curved(f, "y")
    bolts_h(f, 1, 1, 4, None, .6)


@skin(EF, "roof_centre")
def roof_centre(f):
    if f.dir != "cap":
        firebrick(f, 2.8)
        return curved(f, "y")
    c = f.w / 2 - .5
    for y in range(f.h):
        for x in range(f.w):
            r, a = math.hypot(x - c, y - c), math.atan2(y - c, x - c)
            c1 = int(r // 3)
            q = a * max(1, c1 * 3 + 1.5) / 5 % 1
            joint = r % 3 < 1 or q * 5 < 1
            f.set(x, y, ("firebrick", 1 if joint else 3 + (cell(c1, int(a * max(1, c1 * 3 + 1.5) / 5), 6) - .5) * 1.8))
            hot = 1 - r / 9 + (noise(x / 3, y / 3, 0, 14) - .5) * .5
            if hot > .55 or joint and hot > .15:
                f.set(x, y, ("ember", 2 if hot > .8 else 1 if hot > .5 else 0, 1))
            elif hot > -.3:
                add(f, x, y, 1, 1, -1)


@skin(EF, "gantry", "gantry_beam")
def gantry(f):
    fill(f, "oxide", 3)
    if f.box.name == "gantry_beam":
        if f.dir == "south":
            put(f, 4, 3, 32, 2, "steel", 2.2), add(f, 4, 5, 32, 1, -1.4), bolts_h(f, 6, 3, 7, None, .6)
        elif f.dir == "up":
            weld_v(f, 8), weld_v(f, 30), grime(f, 8, 0, 24, 12, .9)
        return
    if side(f):
        weld_h(f, 8), weld_h(f, f.h - 12)
        for x in (2, f.w - 3):
            bolt(f, x, f.h - 4, 1.2), bolt(f, x, f.h - 9, 1)
        if f.dir == "south":
            conduit_v(f, 4, 9, f.h - 22)
        elif f.w > 9:
            add(f, 3, 12, 1, f.h - 26, -.9), add(f, 4, 12, f.w - 8, f.h - 26, -.3), add(f, f.w - 4, 12, 1, f.h - 26, .6)


@skin(EF, "transformer")
def ef_transformer(f):
    fill(f, "oxide", 3)
    if f.dir == "south":
        bars(f, 3, 3, 3, w=3, h=9), warning(f, 17, 4)
        gap_v(f, 12, 15), louvre(f, 2, 18, 9, 12), louvre(f, 14, 18, 8, 12)
        add(f, 10, 32, 1, 3, 1.4), add(f, 14, 32, 1, 3, 1.4), bolts_h(f, 37, 3, 6, None, .6)
    elif side(f):
        door(f, 2, 6, 12, 30, "r" if f.dir == "east" else "l") if f.w < 20 else (louvre(f, 3, 8, 8, 12), louvre(f, 13, 8, 8, 12))
    elif f.dir == "up":
        weld_v(f, 12), bars(f, 3, 2, -1, w=2, h=4)


@skin("*", "bushing", "insulator")
def bushing(f):
    porcelain(f)


@skin(EF, "cable")
def cable(f):
    fill(f, "rubber", 3)
    if side(f):
        add(f, 1, 0, 1, f.h, 1.1), add(f, 2, 0, 1, f.h, -.6)


@skin(EF, "tap_spout")
def tap_spout(f):
    fill(f, "oxide", 2.2)
    if f.dir == "up":
        firebrick(f, 1.6), lit(f, 3, 0, 5, f.h, "fire", 1), lit(f, 4, 0, 3, f.h, "fire", 2)
    elif f.dir == "south":
        put(f, 2, 0, 8, 3, "firebrick", 1.6), lit(f, 4, 0, 4, 2, "fire", 1), put(f, 3, 3, 5, 3, "cast", 3.6)
        add(f, 0, 0, f.w, f.h, -.4)


@skin(EF, "electrode")
def electrode(f):
    fill(f, "graphite", 3)
    if side(f):
        for y in range(6, f.h, 11):
            add(f, 0, y, f.w, 1, -1.2), add(f, 0, y + 1, f.w, 1, .7)
        add(f, 1, 0, 2, f.h, .5), add(f, f.w - 1, 0, 1, f.h, -.7)
        lit(f, 0, f.h - 3, f.w, 3, "fire", 1), lit(f, 0, f.h - 5, f.w, 2, "ember", 2), lit(f, 0, f.h - 7, f.w, 2, "ember", 0)
        lit(f, 1, f.h - 2, 4, 2, "fire", 3), lit(f, 2, f.h - 1, 2, 1, "arc", 0)


@skin(EF, "electrode_arm")
def electrode_arm(f):
    fill(f, "oxide", 3)
    if f.dir == "up":
        put(f, 2, 0, 2, f.h, "copper", 3.6), add(f, 4, 0, 1, f.h, -1.3)
        for y in range(5, f.h, 12):
            put(f, 1, y, 4, 1, "steel", 2.4)


@skin(EF, "clamp")
def clamp(f):
    fill(f, "charcoal", 3.2)
    if side(f):
        gap_v(f, f.w // 2 - 1, 1, 6), bolt(f, 1, 2, 1.3), bolt(f, f.w - 2, 2, 1.3), add(f, 0, 6, f.w, 2, -.7)
    elif f.dir == "up":
        put(f, 2, 2, 6, 6, "graphite", 3.4), add(f, 3, 3, 4, 4, .9), put(f, 0, 0, f.w, 1, "copper", 3)


# ==== mining =====================================================================================================
DR = "electric-mining-drill"


@skin(DR, "deck")
def dr_deck(f):
    fill(f, "charcoal", 2.7)
    if f.dir == "up":
        chequer(f)
        gap_h(f, 46), gap_v(f, 32, 46)
        for y in range(f.h):                                                        # cuttings and mud round the hole
            for x in range(f.w):
                r = math.hypot(x - 48, (y - 24) * .8) / 27 + (noise(x / 5, y / 5, 0, 23) - .5) * .7
                if .4 < r < .95 and noise(x / 3, y / 3, 2, 24) > .42:
                    f.set(x, y, ("stone", 2 + (noise(x / 2, y / 2, 4) - .5) * 1.6))


def yellow(f, t=3):
    fill(f, "yellow", t)


@skin(DR, "house")
def house(f):
    yellow(f)
    if f.dir == "east":
        weld_v(f, 25)
        door(f, 28, 5, 14, 30, "l"), louvre(f, 5, 11, 17, 12)
        bars(f, 2, 5, 26, h=8), tag(f, 14, 4, 8, 5)
    elif f.dir == "west":
        weld_v(f, 18), louvre(f, 3, 7, 12, 15), louvre(f, 22, 7, 18, 15), door(f, 22, 25, 18, 9)
    elif f.dir == "up":
        weld_h(f, 15), weld_h(f, 30)
        sunk(f, 9, 18, 18, 9, .3), louvre(f, 11, 20, 14, 6, False)
        bars(f, 2, 6, -3), grime(f, 22, 0, 14, 14, 1.4)
        put(f, 26, 4, 5, 5, "cast", 1.6), put(f, 27, 5, 3, 3, "graphite", 0)          # exhaust
    elif side(f):
        weld_v(f, 12), louvre(f, 16, 8, 14, 12)


@skin(DR, "cab")
def dr_cab(f):
    yellow(f)
    if f.dir == "south":
        put(f, 4, 6, 24, 9, "charcoal", 2.2), louvre(f, 6, 7, 20, 7, False)
        gap_h(f, 17)
    elif side(f):
        door(f, 2, 1, 13, 18, "l" if f.dir == "east" else "r"), warning(f, 6, 9)
    else:
        grime(f, 0, 0, f.w, f.h, .5)


@skin(DR, "cab_glazed")
def cab_glazed(f):
    yellow(f)
    if f.dir in ("east", "west"):
        glass(f, 1 if f.w < 8 else 2, 1, f.w - (2 if f.w < 8 else 4), f.h - 1)
        if f.w < 8:
            add(f, 0, 0, f.w, 1, .5)
    elif f.dir == "up":
        gap_h(f, 1, 0, None, .6)


@skin(DR, "windscreen")
def windscreen(f):
    yellow(f, 2.5)
    if f.dir == "south":
        glass(f, 2, 2, f.w - 4, f.h - 4)
        put(f, f.w // 2, 2, 1, f.h - 4, "rubber", 2)
        for k in range(9):                                                              # wiper, and the arc it keeps clean
            put(f, 6 + k // 2, 15 - k, 1, 1, "rubber", 3)
        for y in (13, 14, 15):
            add(f, 2, y, f.w - 4, 1, .5 * (y - 12))


@skin(DR, "collar")
def collar(f):
    steel(f, 2.2)
    if side(f):
        hazard(f, 0, 0, f.w, 6, 4)
    elif f.dir == "up":
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x - 13.5, y - 13.5)
                if r < 9:
                    f.set(x, y, ("graphite", .5 if r < 7.5 else 3))
                elif r > 10 and noise(x / 3, y / 3, 1, 24) > .5:
                    f.set(x, y, ("stone", 2.2 + (noise(x / 2, y / 2, 5) - .5) * 1.6))
        corner_bolts(f, 2, 1.4)


@skin(DR, "mast_leg")
def mast_leg(f):
    yellow(f)
    if side(f):
        inner = f.dir in ("east", "west")
        for y in range(6, f.h - 4, 14):                                                  # lacing holes cut in the web
            sunk(f, 2, y, 4, 8, 1.6) if not inner else None
        for y in (36, 76):
            gap_h(f, y), bolt(f, 1, y - 3, 1), bolt(f, 6, y - 3, 1), bolt(f, 1, y + 3, 1), bolt(f, 6, y + 3, 1)
        if inner:
            put(f, 2, 0, 1, f.h, "steel", 3.6), add(f, 3, 0, 1, f.h, -1.1)                 # guide rail
        for y in range(f.h - 26, f.h):
            if noise(y / 4, 2, 0, 26) > .4:
                add(f, 0, y, f.w, 1, -.6 * (y - f.h + 26) / 26)


@skin(DR, "crown_block")
def crown_block(f):
    yellow(f)
    if f.dir == "south":
        put(f, 13, 3, 14, 4, "charcoal", 2), lit(f, 15, 5, 10, 1, "lamp"), bolts_v(f, 3, 1, 4), bolts_v(f, 36, 1, 4)
    elif f.dir == "up":
        gap_v(f, 12), gap_v(f, 27), oil(f, 12, 2, 16, 12, 1.6), corner_bolts(f, 2)
    elif side(f):
        bolts_v(f, 3, 1, 4), bolts_v(f, 12, 1, 4)


@skin(DR, "backstay")
def backstay(f):
    yellow(f, 2.6)
    if side(f):
        for y in range(18, f.h - 4, 30):
            add(f, 0, y, f.w, 1, -1.2), bolt(f, 1, y + 3, .9), bolt(f, 1, y - 4, .9)


@skin(DR, "spoil_lip", "spoil_side")
def spoil(f):
    steel(f, 2.8, "y")
    if f.dir == "up" and f.w > 8:
        grime(f, 2, 0, f.w - 4, f.h, .7)


@skin(DR, "cable_reel")
def cable_reel(f):
    if f.dir == "cap":
        fill(f, "charcoal", 3)
        put(f, 5, 5, 6, 6, "steel", 2.2), put(f, 7, 7, 2, 2, "steel", 4.4)
        return ring_bolts(f, 6, 8, .7)
    fill(f, "rubber", 3.4)
    along = f.dir in ("up", "down") or side(f)
    for x in range(f.w):
        add(f, x, 0, 1, f.h, (.7, -.9)[x % 2] if along else 0)                                # turns of cable
    curved(f, "x")


@skin(DR, "reel_bracket")
def reel_bracket(f):
    fill(f, "charcoal", 3)
    if f.w > 4 and side(f):
        put(f, 5, 4, 2, 2, "steel", 4)


@skin(DR, "sheave")
def sheave(f):
    fill(f, "charcoal", 3.2)
    if f.dir == "cap":
        c = f.w / 2 - .5
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x - c, y - c)
                add(f, x, y, 1, 1, .8 if r > 4.6 else -1.2 if 2 < r < 4 else .6)
        return
    if f.w >= 4:
        add(f, 1, 0, 2, f.h, -1.4)
    curved(f, "x")


@skin(DR, "drill_head")
def drill_head(f):
    fill(f, "charcoal", 3.2)
    if side(f):
        put(f, 0, 0, f.w, 5, "yellow", 3), add(f, 0, 5, f.w, 1, -1.4)
        bolts_h(f, 7, 2, 5, None, .8), sunk(f, 5, 9, 10, 4, .5), oil(f, 4, 7, 12, 9, 1.3)


@skin(DR, "head_motor")
def head_motor(f):
    fins(f, "charcoal", 3, True, 3.2) if side(f) else fill(f, "charcoal", 3.2)


@skin(DR, "auger")
def auger(f):
    """Flights of a screw round a shaft: polished edge, muddy throat."""
    steel(f, 2.6)
    if f.dir == "cap":
        return
    for y in range(f.h):
        for x in range(f.w):
            p = world(f, x, y)
            a = math.atan2(p[2] + .5 - 28, p[0] + .5 - 64) / math.tau
            k = (p[1] / 9 + a) % 1
            if k < .22:
                f.set(x, y, ("steel", 4.4))
            elif k < .34:
                f.set(x, y, ("steel", 2.4))
            else:
                f.set(x, y, ("stone", (1.2 if k < .6 else 2) + (noise(x / 3, y / 3, 6) - .5) * 1.4))


# ==== science: the clean one ==========================================================================================
LB = "lab"


def interior(f, x, y, w, h):
    """Lit room behind glass: ceiling light, benches, instruments, two screens."""
    for j in range(h):
        for i in range(w):
            f.set(x + i, y + j, ("litglass", 2 if j < 2 else 1 if j < h - 4 else 0, 1))
    for k, i in enumerate(range(2, w - 5, 11)):
        c = cell(k, w)
        hh = 4 + int(3 * c)
        lit(f, x + i, y + h - hh, 6, hh, "screen", 0)
        lit(f, x + i + 1, y + h - hh + 1, 4, 2, "screen", 2 if k % 2 else 1)
    for i in range(0, w):
        if (i + 3) % 9 < 5:
            lit(f, x + i, y, 1, 1, "litglass", 3)
    for k in range(h):                                                                                 # one soft reflection
        i = w - 9 + (h - k) // 2
        if 0 <= i < w:
            lit(f, x + i, y + k, 2, 1, "litglass", 2)


def panel_white(f, t=3.4):
    fill(f, "white", t)


@skin(LB, "jack_leg")
def jack_leg(f):
    fill(f, "charcoal", 2.6)
    if side(f):
        put(f, 2, 0, 2, 4, "steel", 4)


@skin(LB, "skid")
def lab_skid(f):
    fill(f, "charcoal", 3)
    if side(f):
        add(f, 0, 1, f.w, 2, -.9)


@skin(LB, "cabin")
def cabin(f):
    panel_white(f)
    if f.dir == "south":                                                                                # behind the window
        put(f, 0, 0, f.w, f.h, "stainless", 2.4)
        interior(f, 8, 13, 60, 12)
        for x in range(8, 68, 15):
            put(f, x, 13, 1, 12, "stainless", 1.6)
    elif f.dir == "up":
        for x in range(20, f.w, 21):
            add(f, x, 0, 1, f.h, -1), add(f, x + 1, 0, 1, f.h, .3)
        grime(f, 60, 4, 24, 24, .8), grime(f, 2, 20, 40, 20, .5)
        for x in (0, f.w - 1):
            add(f, x, 0, 1, f.h, .5)
    elif side(f):
        for x in range(15, f.w - 4, 15):
            gap_v(f, x, 0, None, 1.1)
        add(f, 0, 3, f.w, 1, -1), add(f, 0, f.h - 4, f.w, 1, -1.1)
        if f.dir == "east":
            put(f, 5, 13, 32, 15, "stainless", 3.6), put(f, 5, 28, 32, 1, "stainless", 1.5), interior(f, 6, 14, 30, 13)
            put(f, 20, 14, 1, 13, "stainless", 1.6)
        elif f.dir == "west":
            louvre(f, 6, 12, 18, 12), door(f, 36, 6, 15, 32, "r", True)
    if f.dir == "north":
        jbox(f, 8, 14, 9, 13), conduit_v(f, 12, 4, 10), louvre(f, 36, 12, 20, 9), tag(f, 66, 12)


@skin(LB, "wall_below", "wall_above", "wall_west", "wall_door")
def lab_wall(f):
    panel_white(f)
    if f.dir == "up":
        return fill(f, "stainless", 3.6)
    if not side(f) or f.dir != "south":
        return
    n = f.box.name
    if n == "wall_below":
        for x in (20, 41):
            gap_v(f, x, 0, None, 1.1)
        put(f, 0, 0, 70, 1, "stainless", 4), add(f, 0, 1, 70, 1, -1)
        add(f, 0, 11, f.w, 1, -1.1)
        tag(f, 5, 4, 9, 5, "stainless")
        door_lines(f, 72, 0, 12, 14)
        for x in (6, 40, 66):
            drip(f, x, 1, 7, .6)
    elif n == "wall_above":
        add(f, 0, 3, f.w, 1, -1), add(f, 0, 4, f.w, 1, .3)
        for x in (20, 41, 62):
            gap_v(f, x, 4, None, 1)
        add(f, 6, 11, 64, 1, -.9)
    elif n == "wall_door":
        door_lines(f, 2, 0, 12, 14)
        put(f, 4, 2, 7, 8, "stainless", 2), glass(f, 5, 3, 5, 6), put(f, 11, 11, 1, 3, "stainless", 5)


def door_lines(f, x, y, w, h):
    add(f, x, y, 1, h, -1.5), add(f, x + w - 1, y, 1, h, -1.5)


@skin(LB, "door_canopy", "stay", "gas_line")
def lab_steel(f):
    brushed(f, 2.8)


@skin(LB, "step_upper", "step_lower")
def step(f):
    galvan(f, 3)
    if f.dir == "up":
        for y in range(f.h):
            for x in range(f.w):
                if x % 2 and y % 2:
                    add(f, x, y, 1, 1, -2)


@skin(LB, "air_handler")
def air_handler(f):
    galvan(f, 3.4)
    if f.dir == "south":
        gap_v(f, 16), louvre(f, 2, 3, 12, 9, False), door(f, 18, 2, 11, 10)
    elif f.dir == "up":
        gap_v(f, 16)
        for y in range(f.h):
            for x in range(16):
                r = math.hypot(x - 7.5, y - 11.5)
                if r < 6.5:
                    f.set(x, y, ("graphite", 1.5 if r > 1.5 else 4) if int(r) % 2 or r < 1.5 else ("galv", 2))
        corner_bolts(f, 1, .6)
    elif side(f):
        gap_v(f, 12), corner_bolts(f, 2, .8)


@skin(LB, "duct")
def duct(f):
    galvan(f, 3.3)
    if f.dir in ("north", "south", "up"):
        for x in range(10, f.w - 3, 11):
            add(f, x, 0, 1, f.h, 1), add(f, x + 1, 0, 1, f.h, -1.3)


@skin(LB, "fan_unit")
def fan_unit(f):
    galvan(f, 3.2)
    if f.dir == "up":
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x - 11.5, y - 11.5)
                if r < 10.5:
                    f.set(x, y, ("graphite", 1 if r < 9.5 else 3))
        corner_bolts(f, 1, 1)
    elif side(f):
        gap_h(f, 2, 0, None, .8)


@skin(LB, "rooflight")
def rooflight(f):
    fill(f, "stainless", 3)
    if f.dir == "up":
        for y in range(2, f.h - 2):
            for x in range(2, f.w - 2):
                pane = (x - 2) % 11
                if pane != 10:
                    lit(f, x, y, 1, 1, "litglass", 1 + (pane + y * .6) % 14 // 9 if y > 3 else 0)
                else:
                    f.set(x, y, ("stainless", 2.4))


@skin(LB, "stack")
def fume_stack(f):
    brushed(f, 3.1)
    if side(f):
        for y in range(14, f.h - 4, 15):
            add(f, 0, y, f.w, 1, -1.2), add(f, 0, y + 1, f.w, 1, .5)
        add(f, 0, 0, 1, f.h, -.6), add(f, f.w - 1, 0, 1, f.h, -.8), add(f, 2, 0, 1, f.h, .7)
        add(f, 0, 0, f.w, 3, -.8)
    elif f.dir == "up":
        put(f, 1, 1, 4, 4, "graphite", .5)


@skin(LB, "stack_collar")
def stack_collar(f):
    brushed(f, 2.6)


@skin(LB, "gas_cylinder")
def gas_cylinder(f):
    t = "steel" if f.box is None or f.box.lo[2] // 8 % 2 else "kiosk"
    fill(f, t, 3.2)
    if side(f):
        put(f, 0, 0, f.w, 3, "charcoal", 3), put(f, 2, 0, 2, 2, "copper", 3.4)
        add(f, 0, 3, f.w, 1, -.8), add(f, 0, 4, 1, f.h, -.9), add(f, f.w - 1, 4, 1, f.h, -.9), add(f, 2, 4, 1, f.h, .8)
        put(f, 0, 13, f.w, 1, "safety", 2.6), add(f, 0, 14, f.w, 1, -1), put(f, 1, 8, 4, 3, "alu", 4.4)
    else:
        put(f, 1, 1, 4, 4, "charcoal", 3), put(f, 2, 2, 2, 2, "copper", 3.4)


@skin(LB, "cylinder_rack")
def cylinder_rack(f):
    fill(f, "charcoal", 2.8)


@skin(LB, "rotor")
def rotor(f):
    blades(f, "galv", 7)


def blades(f, m, n):
    c = f.w / 2 - .5
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x - c, y - c
            r = math.hypot(dx, dy)
            if r > f.w / 2:
                f.set(x, y, None)
                continue
            a = (math.atan2(dy, dx) * n / math.tau + r * .06) % 1
            f.set(x, y, (m, 3.6) if r < f.w * .13 else (m, 4 - 3 * a) if a < .62 else None)


# ==== chemical ==========================================================================================================
CP = "chemical-plant"


@skin(CP, "skid")
def cp_skid(f):
    if f.dir != "up":
        return beam(f)
    fill(f, "green", 1.7)
    chequer(f)
    for y in range(f.h):
        for x in range(42, 52):
            f.set(x, y, ("galv", 2.8) if x % 3 == 0 or y % 3 == 0 else ("graphite", .4))         # grating over the drain
    for x in (41, 52):
        put(f, x, 0, 1, f.h, "galv", 2.2)
    oil(f, 44, 44, 40, 40, 1.4), grime(f, 0, 58, 36, 30, 1), grime(f, 56, 2, 30, 20, 1)


def clad(f, lap=16):
    """Aluminium cladding over lagging: laps, a strap at each, screws down the joint."""
    for y in range(lap - 1, f.h, lap):
        add(f, 0, y, f.w, 1, -1.3), add(f, 0, y + 1, f.w, 1, .6), put(f, 0, y - 2, f.w, 1, "stainless", 4)


@skin(CP, "column")
def column(f):
    fill(f, "alu", 3)
    if f.dir == "cap":
        ring_bolts(f, 9, 12, 1)
        return raised(f, 8, 8, 8, 8)
    curved(f, "y"), clad(f)
    if f.w >= 10:
        for y in range(3, f.h, 5):
            add(f, f.w // 2, y, 1, 1, -1)
        if f.dir == "south":
            put(f, 3, 60, 7, 7, "steel", 2.2), put(f, 4, 61, 5, 5, "alu", 3.6), ring(f, 6, 63), drip(f, 5, 68, 14, 1), drip(f, 7, 68, 9, .8)
        else:
            drip(f, 5, 40, 20, .9)
    add(f, 0, f.h - 6, f.w, 6, -.6)


def ring(f, x, y):
    for dx, dy in ((-2, -2), (2, -2), (-2, 2), (2, 2)):
        put(f, x + dx, y + dy, 1, 1, "steel", 4.4)


@skin(CP, "column_cap", "port_stub")
def alu_round(f):
    fill(f, "alu", 2.8)
    if f.dir != "cap" and f.box is not None:
        curved(f, "y" if f.box.name == "column_cap" else "z")


@skin("*", "obstruction_lamp", "lamp")
def lamp_red(f):
    fill(f, "red", 0)


@skin(CP, "platform_lamp")
def platform_lamp(f):
    fill(f, "lamp", 0)


@skin(CP, "platform")
def cp_platform(f):
    if side(f):
        return fill(f, "galv", 2.6)
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, ("galv", 3.6 if x % 3 == 0 else 2.8) if x % 3 == 0 or y % 6 == 0 else ("graphite", 2 if f.dir == "up" else 1))
    for x in (0, f.w - 1):
        put(f, x, 0, 1, f.h, "galv", 3)


@skin(CP, "reactor_leg", "saddle")
def cp_leg(f):
    fill(f, "charcoal", 3)


@skin(CP, "reactor")
def reactor(f):
    fill(f, "green", 3)
    if f.dir == "cap":
        ring_bolts(f, 17, 20, 1)
        return grime(f, 5, 5, 30, 30, .9)
    curved(f, "y")
    add(f, 0, 0, f.w, 1, .5), add(f, 0, 3, f.w, 1, -1.5), add(f, 0, 4, f.w, 1, .5)
    weld_h(f, 20), add(f, 0, 33, f.w, 1, -1), add(f, 0, 34, f.w, 1, .5)
    for x in range(2, f.w, 5):
        bolt(f, x, 1, .8)
    if f.w >= 12:
        c = f.w // 2
        if f.dir == "south":                                                                          # manway, gauge and plate
            for y in range(9):
                for x in range(9):
                    r = math.hypot(x - 4, y - 4)
                    if r < 4.7:
                        f.set(c - 5 + x, 8 + y, ("green", 1.6 if r > 3.7 else 3.7 - .15 * y))
            for a, b in ((-5, 4), (3, 4), (-1, 0), (-1, 8)):
                put(f, c + a, 8 + b, 1, 1, "steel", 4.4)
            drip(f, c - 2, 17, 14, 1.1), drip(f, c, 17, 9, .9), drip(f, c + 2, 17, 12, .8)
            tag(f, c - 4, 25, 8, 5)
        else:
            weld_v(f, c, 5, 15)
    if f.w < 6 and f.dir == "south":
        conduit_v(f, f.w // 2, 4, 30)


@skin(CP, "reactor_flange")
def reactor_flange(f):
    fill(f, "green", 2.8)
    if f.dir == "cap":
        ring_bolts(f, 12, 16, 1.2)
        return oil(f, 6, 6, 16, 16, 1.4)
    curved(f, "y"), add(f, 0, 1, f.w, 1, -1.5), bolts_h(f, 0, 1, 4, None, .8)


@skin(CP, "gearbox")
def gearbox(f):
    fill(f, "green", 3.2)
    if side(f):
        gap_h(f, 2, 0, None, 1), oil(f, 1, 2, 6, 4, 1.2)


@skin(CP, "agitator_motor")
def agitator_motor(f):
    if side(f):
        fins(f, "charcoal", 3, True, 3.2), add(f, 0, 0, f.w, 2, .4)
        if f.dir == "south":
            put(f, 3, 3, 6, 5, "charcoal", 3.4), tag(f, 3, 3, 6, 4)
    else:
        fill(f, "charcoal", 3.4), ring_bolts(f, 5, 8, .8), add(f, 4, 4, 4, 4, -1.2)


@skin(CP, "drum")
def drum(f):
    if f.dir == "cap":
        steel(f, 2.4)
        ring_bolts(f, 6, 10, 1.2)
        return raised(f, 5, 5, 6, 6)
    fill(f, "green", 3)
    curved(f, "x")
    for x in (2, 17, 33):
        weld_v(f, x)
    if f.dir == "south" and f.h > 5:
        tag(f, 22, 1, 7, 4)
    elif f.dir == "up" and f.h >= 6:
        put(f, 8, 1, 4, 4, "steel", 2.6), put(f, 9, 2, 2, 2, "steel", 4), grime(f, 5, 0, 10, 7, .8)


@skin(CP, "line", "downcomer")
def cp_line(f):
    fill(f, "alu", 3)
    L = max(f.w, f.h)
    v = f.h >= f.w
    for k in range(7, L - 2, 16):
        x, y, w, h = (0, k, f.w, 2) if v else (k, 0, 2, f.h)
        put(f, x, y, w, h, "steel", 2.2)
    if side(f) and v and f.w == 4:
        add(f, 1, 0, 1, f.h, .7), add(f, 3, 0, 1, f.h, -.9)


@skin(CP, "cabinet")
def cp_cabinet(f):
    fill(f, "green", 3.2)
    if f.dir == "south":
        door(f, 1, 3, 12, 18), put(f, 3, 5, 3, 3, "alu", 5), lit(f, 8, 6, 1, 1, "amber"), warning(f, 4, 14)
    elif side(f):
        louvre(f, 2, 8, f.w - 4, 9)


@skin(CP, "pump")
def cp_pump(f):
    if f.dir == "up" or side(f):
        fins(f, "charcoal", 3, True, 3.2)
    else:
        fill(f, "charcoal", 3)


@skin([CP, "storage-tank"], "port_flange")
def port_flange(f):
    fill(f, "steel", 2.2)
    if max(f.w, f.h) == 16 and min(f.w, f.h) == 16:
        c = 7.5
        for y in range(16):
            for x in range(16):
                r = math.hypot(x - c, y - c)
                if r < 5:
                    f.set(x, y, ("alu", 3.2 if r < 4 else 1.4))
        ring_bolts(f, 6.6, 8, 1.6)
    elif side(f) or f.dir == "up":
        bolts_h(f, 0, 2, 4, None, .8) if f.w > f.h else bolts_v(f, 0, 2, 4, None, .8)


@skin(CP, "coupling")
def coupling(f):
    steel(f, 3.4)


# ==== power ================================================================================================================
PO, SU = "small-electric-pole", "substation"


@skin(PO, "footing")
def footing(f):
    concrete(f, 99)


@skin(PO, "post")
def post(f):
    timber(f, 3)
    if side(f):
        add(f, 0, 0, 1, f.h, -.5), add(f, f.w - 1, 0, 1, f.h, -.6)
        add(f, 0, f.h - 14, f.w, 14, -1)                                                              # tarred butt
        if f.dir == "south":
            put(f, 0, 50, 4, 2, "galv", 3), put(f, 1, 58, 2, 6, "stencil", 1)
        put(f, 0, 6, f.w, 2, "galv", 2.6)


@skin(PO, "crossarm")
def crossarm(f):
    timber(f, 3.3)
    if f.dir == "south":
        for x in (2, 11, 21):
            put(f, x, 1, 1, 1, "steel", 4), add(f, x, 2, 1, 1, -1.2)


@skin(PO, "brace")
def brace(f):
    galvan(f, 2.4)


@skin(SU, "tank")
def su_tank(f):
    fill(f, "kiosk", 3.1)
    if side(f):
        weld_h(f, 5), add(f, 0, 33, f.w, 1, -.9)
        if f.dir == "south":
            tag(f, 2, 9, 9, 7), put(f, 28, 9, 4, 4, "alu", 5), put(f, 29, 10, 1, 1, "ink", 0), put(f, 30, 11, 1, 1, "rust", 4)
            drip(f, 30, 13, 16, 1.2), drip(f, 29, 13, 9, .9), conduit_v(f, 24, 6, 18)
        elif f.dir == "north":
            weld_v(f, 18), put(f, 6, 30, 5, 4, "steel", 2.4), oil(f, 3, 30, 11, 10, 1.8)


@skin(SU, "lid")
def su_lid(f):
    fill(f, "kiosk", 3.3)
    if f.dir == "up":
        for x in range(2, f.w - 1, 5):
            bolt(f, x, 1, .7), bolt(f, x, f.h - 3, .7)
        oil(f, 2, 16, 36, 16, 1.4)


@skin(SU, "fin", "fin_header")
def su_fin(f):
    fill(f, "kiosk", 2.9)
    if side(f) and f.w > 4 and f.h > 10:
        for x in range(2, f.w, 4):
            add(f, x, 1, 1, f.h - 2, -.8), add(f, x + 1, 1, 1, f.h - 2, .5)


@skin(SU, "conservator")
def conservator(f):
    fill(f, "kiosk", 3.1)
    if f.dir == "cap":
        put(f, 2, 2, 4, 4, "alu", 4.4), put(f, 3, 4, 2, 1, "ink", 0)
        return
    curved(f, "x"), weld_v(f, 3), weld_v(f, 23)


@skin(SU, "conservator_leg")
def conservator_leg(f):
    fill(f, "kiosk", 2.4)


@skin(SU, "takeoff_post")
def takeoff_post(f):
    galvan(f, 3)
    if side(f) and f.h > 20:
        add(f, 1, 0, 2, f.h, -.9), bolts_v(f, 0, 5, 9, None, .8)


@skin(SU, "cabinet")
def su_cabinet(f):
    fill(f, "kiosk", 3.4)
    if f.dir == "south":
        door(f, 1, 1, 10, 14), warning(f, 3, 3), lit(f, 9, 3, 1, 1, "go")


# ==== storage ================================================================================================================
CH = "steel-chest"


@skin(CH, "runner")
def runner(f):
    fill(f, "charcoal", 2.6)


@skin(CH, "body")
def chest_body(f):
    steel(f, 2.7, "y")
    if side(f):
        for x in (7, 16):                                                                           # pressed stiffening ribs
            add(f, x - 1, 2, 1, f.h - 4, .9), add(f, x + 1, 2, 1, f.h - 4, -1.3)
        add(f, 0, f.h - 2, f.w, 1, -.8)
        if f.dir == "south":
            put(f, 10, 0, 4, 5, "charcoal", 2.2), put(f, 11, 3, 2, 3, "copper", 3)
            for k in range(3):
                put(f, 18 + 2 * k, 8, 1, 6, "ink", 0)
        for x in (2, 13, 20):
            drip(f, x, 0, 8, .8)


@skin(CH, "lid")
def chest_lid(f):
    fill(f, "charcoal", 3.3)
    if f.dir == "up":
        for y in range(4, f.h - 4):
            for x in range(4, f.w - 4):
                f.set(x, y, ("steel", 2.8 + (noise(x / 9, y * 1.5, 0, 4) - .5) * 1.2))
        add(f, 4, 4, f.w - 8, 1, -1.2), add(f, 4, 4, 1, f.h - 8, -.8)
        for k in range(3):
            put(f, 7 + 4 * k, 15, 2, 6, "ink", 0)
    elif f.dir == "south":
        add(f, 11, 2, 6, 2, -1)


@skin(CH, "stacking_cup")
def stacking_cup(f):
    fill(f, "steel", 2.8)
    if f.dir == "up":
        add(f, 1, 1, 2, 2, -1.4)


# ==== wall ======================================================================================================================
@skin("stone-wall", "foot", "stem")
def wall(f):
    """One pour against big plywood sheets. Everything is placed by the tile, so
    the sixteen joins line up; marks repeat every two blocks, so they stay faint."""
    fill(f, "concrete", 3.1)
    if not side(f):
        return
    for j in range(f.h):
        for i in range(f.w):
            x, y, z = world(f, i, j)
            a = (x if f.dir in FRONT else z) % 32
            if y == 22:
                add(f, i, j, 1, 1, -.75 if cell(a // 3, 2) > .2 else 0)                          # the lift line
            elif y == 21:
                add(f, i, j, 1, 1, .3)
            if a == 0 and y > 6:
                add(f, i, j, 1, 1, -.7)                                                              # sheet joint
            if a in (8, 24) and y in (14, 32):
                add(f, i, j, 1, 1, -2.6)                                                             # tie holes
            elif a in (8, 24) and y in (13, 31, 12, 30, 29):
                add(f, i, j, 1, 1, -.5)
            if y < 5 + 3 * noise(a / 5, 0, 0, 31) * (1 if 0 < a < 31 else 0):
                add(f, i, j, 1, 1, -.7)                                                              # rising damp
            top = 39 - y
            r = cell(a, 5, 77)
            if r > .72 and top < 26 * r - 8:
                add(f, i, j, 1, 1, -.7 * (1 - top / (26 * r - 8)))                                    # streaks from the top


# ==== fluids =====================================================================================================================
PI, TA = "pipe", "storage-tank"


@skin(PI, "tube", "tube_top")
def tube(f):
    fill(f, "alu", 3)
    p = f.box.lo
    ns = f.box.hi[0] - f.box.lo[0] in (12, 8) and f.box.lo[0] in (10, 12)
    f.curve = "z" if ns else "x", (16, 12, 16)
    for i in range(f.w if (f.dir in ("east", "west", "north", "south") or not ns) else f.h):
        up_ns = f.dir == "up" and ns
        a = world(f, 0 if up_ns else i, i if up_ns else 0)[2 if ns else 0]
        if a in (11, 21):                                                                              # cladding straps
            add(f, *((0, i, f.w, 1) if up_ns else (i, 0, 1, f.h)), .9)
        elif a in (12, 22):
            add(f, *((0, i, f.w, 1) if up_ns else (i, 0, 1, f.h)), -1)
    del p


@skin(PI, "flange")
def pipe_flange(f):
    fill(f, "steel", 2.4)
    if min(f.w, f.h) == 16:
        ring_bolts(f, 6.6, 8, 1.4)
    elif f.w > f.h:
        bolts_h(f, 0, 2, 5, None, .8)


@skin(PI, "sleeper")
def sleeper(f):
    concrete(f, 99), add(f, 0, 0, f.w, f.h, -.2)


@skin(PI, "hub")
def hub(f):
    fill(f, "alu", 2.9)
    if side(f):
        add(f, 0, 3, f.w, 1, .5), add(f, 0, 4, f.w, 1, -.8)


@skin(TA, "shell")
def ta_shell(f):
    if f.dir == "cap":
        return fill(f, "alu", 2.6)
    fill(f, "alu", 3)
    curved(f, "y")
    y0 = f.h - 14
    for y in (0, 1):
        put(f, 0, y, f.w, 1, "charcoal", 3.4 - y)
    add(f, 0, 2, f.w, 1, -1.5)
    for y in (14, 28, y0):
        weld_h(f, y)
    put(f, 0, y0 + 2, f.w, 12, "charcoal", 3.1), add(f, 0, y0 + 2, f.w, 1, .7)                          # bitumen coat on the bottom course
    if f.w > 20:
        for k, y in enumerate((2, 16, 30)):
            for x in ((14, 40) if k % 2 else (2, 28)):
                weld_v(f, x, y, 12)
    for x in range(f.w):
        k = cell(x, f.w, 66)
        if k > .72:
            drip(f, x, 2, int(34 * k), 1)


def roof_plates(f, c):
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x - c, y - c
            r = math.hypot(dx, dy)
            a = math.atan2(dy, dx) * 8 / math.tau % 1
            if a * r < 1.3:
                add(f, x, y, 1, 1, -.9)
            if 21 < r < 22.4:
                add(f, x, y, 1, 1, -.8)


@skin(TA, "roof")
def ta_roof(f):
    fill(f, "alu", 2.9)
    if f.dir == "cap":
        roof_plates(f, f.w / 2 - .5), grime(f, 30, 40, 30, 26, .7)
        return
    curved(f, "y")


@skin(TA, "roof_centre")
def ta_roof_centre(f):
    fill(f, "alu", 3)
    if f.dir != "cap":
        return curved(f, "y")
    roof_plates(f, f.w / 2 - .5)
    put(f, 6, 25, 9, 9, "charcoal", 2.4), put(f, 7, 26, 7, 7, "charcoal", 3.6), put(f, 13, 28, 1, 3, "steel", 4.4)     # hatch
    ring_bolts(f, 20, 20, .8)


@skin(TA, "vent")
def vent(f):
    fill(f, "charcoal", 3.3)
    if side(f):
        add(f, 0, 2, f.w, 1, -1.8)


@skin(TA, "gauge_board")
def gauge_board(f):
    fill(f, "white", 3)
    if f.dir == "south":
        for y in range(2, f.h, 4):
            put(f, 0, y, 4 if (y - 2) % 20 == 0 else 2, 1, "ink", 0)
        add(f, 5, 0, 1, f.h, -1.2)


@skin(TA, "port_stub")
def ta_stub(f):
    fill(f, "alu", 2.7)
    if f.dir != "cap":
        ax = "z" if f.box.hi[2] - f.box.lo[2] == 20 else "x"
        curved(f, ax)


@skin(TA, "valve_stem")
def valve_stem(f):
    fill(f, "steel", 2.6)


@skin(TA, "handwheel")
def handwheel(f):
    fill(f, "oxide", 3.4)
    if f.dir == "up":
        for x, y in ((2, 2), (4, 2), (2, 4), (4, 4), (2, 5), (5, 2), (5, 5)):
            add(f, x, y, 1, 1, -2)


@skin(TA, "gauge_pointer")
def gauge_pointer(f):
    fill(f, "orange", 3.6)


# ==== beacon ========================================================================================================================
BE = "beacon"


@skin(BE, "plinth")
def be_plinth(f):
    fill(f, "charcoal", 2.7)
    if side(f):
        add(f, 0, f.h - 2, f.w, 2, -2.2), add(f, 0, 0, f.w, 1, .7)
    elif f.dir == "up":
        for x in range(24, f.w, 23):
            gap_v(f, x, 0, None, .8)


@skin(BE, "shelter")
def shelter(f):
    fill(f, "radome", 3.2)
    if side(f):
        put(f, 0, 0, f.w, 2, "stainless", 3.4), add(f, 0, 2, f.w, 1, -1.4)
        for x in range(20, f.w - 6, 20):
            gap_v(f, x, 2, None, 1.4)
        add(f, 0, f.h - 5, f.w, 1, -1)
    if f.dir in ("south", "east"):
        w = 38 if f.dir == "south" else 22
        put(f, 5, 6, w, 5, "graphite", 1.6), add(f, 5, 11, w, 1, .7)
        for k, x in enumerate(range(7, 5 + w - 1, 4)):
            m, t = (("go", 0), ("go", 0), ("screen", 2), ("amber", 0), ("go", 0))[k % 5]
            lit(f, x, 8, 1, 1, m, t)
    if f.dir == "south":
        door_box(f, 55, 5, 14, 22), louvre(f, 8, 15, 14, 9, False), tag(f, 28, 15, 9, 5, "stainless")
    elif f.dir == "north":
        louvre(f, 6, 8, 12, 12, False), louvre(f, 62, 8, 12, 12, False), jbox(f, 30, 9, 8, 11), conduit_v(f, 34, 3, 6)
    elif f.dir == "west":
        louvre(f, 24, 9, 14, 12, False)
    elif f.dir == "up":
        for x in (20, 40, 60):
            gap_v(f, x, 0, None, 1.2)
        gap_h(f, 32, 0, None, 1), grime(f, 24, 16, 34, 34, .6)


def door_box(f, x, y, w, h):
    door(f, x, y, w, h, "l", True)


@skin(BE, "condenser")
def condenser(f):
    fill(f, "graphite", 3.4)
    if side(f):
        louvre(f, 2, 2, f.w - 4, 6, False)
    elif f.dir == "up":
        for y in range(f.h):
            for x in range(f.w):
                if math.hypot(x - 7.5, y - 7.5) < 7:
                    f.set(x, y, ("graphite", .5))


@skin(BE, "neck")
def neck(f):
    brushed(f, 3)
    if f.dir != "cap":
        curved(f, "y")
        for y in (9, 19):
            add(f, 0, y, f.w, 1, -1.4), add(f, 0, y + 1, f.w, 1, .6)
        if f.w >= 10 and f.dir == "south":
            sunk(f, 2, 12, 6, 5, .6)


@skin(BE, "bearing")
def bearing(f):
    steel(f, 2.4)
    if f.dir != "cap":
        curved(f, "y")


@skin(BE, "fan")
def be_fan(f):
    blades(f, "stainless", 5)


@skin(BE, "scanner")
def scanner(f):
    brushed(f, 2.4)
    if f.dir in ("south", "up"):                                                                     # obstruction bands, twelve pixels each
        for x in range(f.w):
            put(f, x, 0, 1, f.h, *(("orange", 3.2) if x // 12 % 2 == 0 else ("white", 3)))
        if f.dir == "south":
            for y in range(1, f.h, 2):
                add(f, 0, y, f.w, 1, -.45)                                                             # slotted face
            add(f, 0, 0, f.w, 1, .6), add(f, 0, f.h - 1, f.w, 1, -1), add(f, 0, 0, 1, f.h, -.8), add(f, f.w - 1, 0, 1, f.h, -.8)
    elif f.dir == "north":
        for x in range(2, f.w, 7):
            add(f, x, 0, 1, f.h, 1), add(f, x + 1, 0, 1, f.h, -1.3)
        for y in (6, 17):
            add(f, 0, y, f.w, 1, 1), add(f, 0, y + 1, f.w, 1, -1.3)


@skin(BE, "feed_boom", "back_frame", "lamp_post", "aerial")
def be_steel(f):
    fill(f, "stainless", 2.6)


@skin(BE, "horn")
def horn(f):
    fill(f, "graphite", 3.4)
    if f.dir == "north":
        sunk(f, 1, 1, f.w - 2, f.h - 2, 1.4)


@skin(BE, "cable_trunk")
def cable_trunk(f):
    fill(f, "graphite", 3.3)
    if f.dir == "up":
        for y in range(5, f.h, 8):
            add(f, 0, y, f.w, 1, -1.2)
