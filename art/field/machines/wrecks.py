"""What is left of the ship: a metal barrel on frames, torn open at the stern, and what it lost on the way.

It came in from the west and lies as it stopped, its nose in the ground and its broken end behind it. Skin of bare metal, sooty from
the fall, in sheets with a row of rivets along each seam; inside the green primer, the frames and the stringers. Sheets are flat and
have two sides, as in ruins.py; frames, tanks and boxes are solid."""
import math
from growth import jit, tone
from machines.ruins import block, length, model, panel, rib, shell, vault, way
from kit.paint import Paint
from painters import h01
from rock import Piece, cloud, lit, turned
from shapes import sheet


def hull(p, n, s, inner=False, a=None, edge=9, scar=9):
    """The ship's skin, for the drawers in ruins.py: sheets of 30 texels, rivets along the seams. Within: frames and stringers."""
    a = p[0] * n[2] - p[2] * n[0] if a is None else a
    b = p[1] if abs(n[1]) < .5 else p[0] * n[0] + p[2] * n[2] + p[1]
    t = lit(n, s) + 1.3 * (cloud(p, 14, s) - .5) + jit(math.floor(p[0] * 5 + p[2] * 3), math.floor(p[1] * 7), s, .7)
    r = a % 30
    if inner:
        t -= 1.2
        if r < 3:                                   # a frame, its flange lit
            t += 1.8 if r < 1 else -1.6
        elif b % 11 < 1.3:
            t += .9
        return "primer", t - 1.8 * max(0, cloud(p, 9, s + 2) - .5)
    t += 1.6 * (h01(math.floor(a / 30), math.floor(b / 26), s) - .5)
    if r < 1:
        t -= 2.2
    elif 2 < r < 3 and math.floor(b) % 4 == 0:
        t += 1.1
    if edge < 1.3:
        t += 2.0
    soot = cloud((p[0] / 3, p[1], p[2]), 12, s + 1) + (.30 if scar < 14 and scar != 9 else 0) + .25 * max(0, 1 - p[1] / 26)
    if scar < 6 or soot > .84:
        return "burnt", t * .8 - .1 + 3.4 * (cloud(p, 4, s + 7) - .5) - 4 * max(0, soot - .84)
    if p[1] < 4 * (.3 + 1.3 * cloud(p, 6, s + 5)):
        return "burnt", -.6 + 2 * (cloud(p, 2, s + 6) - .5)
    return "hullskin", t - 9.5 * max(0, soot - .50)


def frame(p, n, s, inner=False, a=None, edge=9, scar=9):
    """Bent frames and struts: bare metal, or primer where the skin was on them."""
    t = lit(n, s) + 1.8 * (cloud(p, 6, s) - .5) + jit(math.floor(p[0] * 5 + p[2] * 3), math.floor(p[1] * 7), s, 1.0)
    return "primer", t - 6 * max(0, cloud(p, 15, s + 1) - .42) + (1.6 if edge < 1.2 else 0)


def crate(p, n, s, inner=False, a=None, edge=9, scar=9):
    """A box of thin metal with ribs pressed into it."""
    a = p[0] * n[2] - p[2] * n[0] if abs(n[1]) < .8 else p[0] + .4 * p[2]
    t = lit(n, s) - .6 + 1.2 * (cloud(p, 9, s) - .5) + jit(math.floor(p[0] * 5 + p[2] * 3), math.floor(p[1] * 7), s, .8)
    r = a % 8
    t += 1.1 if r < 1.2 else -1.7 if r < 2.4 else 0
    return "hullskin", t - 7 * max(0, cloud(p, 16, s + 1) - .5) + (1.7 if edge < 1.3 else 0)


def round_(p, q, r, n, seed, stuff=hull, turn=.5):
    """A closed barrel with n flat sides from p to q."""
    d = [b - a for a, b in zip(p, q)]
    l = math.hypot(*d)
    u = [v / l for v in d]
    side = (-u[2], 0, u[0]) if abs(u[1]) < .9 else (1, 0, 0)
    k = math.hypot(*side)
    side = [v / k for v in side]
    up = [u[1] * side[2] - u[2] * side[1], u[2] * side[0] - u[0] * side[2], u[0] * side[1] - u[1] * side[0]]
    planes = [(tuple(u), l / 2), (tuple(-v for v in u), l / 2)]
    for i in range(n):
        a = math.tau * (i + turn) / n
        planes.append((tuple(math.cos(a) * x + math.sin(a) * y for x, y in zip(side, up)), r))
    return Piece(tuple((a + b) / 2 for a, b in zip(p, q)), planes, lambda p, n, e, up, s: tone(*stuff(p, n, s, edge=e if e < 1.3 else 9)), seed)


def bell(p, c, r, high, seed, tip=(0, 0), n=8):
    """The nozzle of an engine, mouth down."""
    shell(p, c, [(-2, r), (high * .5, r * .80), (high, r * .36)], n, seed, None, None, .2, tip, (0,), None, lambda p, n, s, inner=False, a=None, edge=9, scar=9: burnt(p, n, s, inner, a))


def burnt(p, n, s, inner=False, a=None, edge=9, scar=9):
    """A nozzle: metal gone blue and brown with heat, in rings."""
    t = lit(n, s) - (2 if inner else 0) + 1.6 * (cloud(p, 8, s) - .5) + jit(math.floor(p[0] * 5 + p[2] * 3), math.floor(p[1] * 7), s, .8)
    if p[1] % 9 < 1.4:
        t += 1.5
    return ("burnt" if inner or p[1] < 12 + 10 * cloud(p, 9, s + 1) else "hullskin"), t - .8


# ---- the ship -----------------------------------------------------------------------------------
def ship(p, v):
    s, at, r, sink, n = 6000, way("x", 128), 98, 26, 7

    def torn(q):
        side = min(q[0] - 268, 312 - q[0], q[1] - 5, 43 - q[1]) if q[2] > 180 else -9          # the hatch, its door gone
        return max(118 - q[0] + 62 * (cloud((q[1], q[2], 0), 30, s) - .5) + 14 * (cloud(q, 6, s + 1) - .5) + .35 * q[1], side)

    def scorch(q):
        return max(0, (q[0] - 150) * .5 + 40 * (cloud(q, 16, s + 2) - .3)) if q[0] < 210 else 9
    vault(p, at, r, sink, 92, 392, n, s, torn, scorch, stuff=hull)
    vault(p, at, r, sink, 392, 462, n, s + 20, end=70, stuff=hull)
    vault(p, at, 70, sink, 462, 496, n, s + 40, end=36, stuff=hull)
    out = rib(at, r - 5, sink, 86, n, s + 100, 6, 6, (0, 1, 2, 4, 5, 6), frame) + rib(at, r - 5, sink, 48, n, s + 120, 6, 6, (0, 1, 5, 6), frame)
    out += [length((30, 8, 60), (120, 14, 54), (0, 1, 0), 5, 5, s + 140, 0, frame), length((22, 6, 196), (118, 22, 204), (0, 1, 0), 5, 5, s + 141, 0, frame)]
    fin = [(150, 58, 128), (262, 62, 128), (186, 138, 128), (136, 138, 128)]                    # what is left of the tail fin
    panel(p, fin, s + 150, lambda q: q[1] - 118 + 30 * (cloud(q, 14, s + 3) - .5), stuff=hull)
    out.append(block((290, 3, 236), (24, 3, 17), s + 160, 12, 5, 80, stuff=hull))                 # the hatch's door
    out += [round_((22, 21, 98), (34, 19, 146), 23, 8, s + 161), round_((34, 19, 146), (36, 19, 153), 12, 8, s + 162, frame)]       # a tank
    return out


# ---- what it lost ---------------------------------------------------------------------------------
def skin(tiles, r, turn, only, lean=0.0):
    """A torn piece of the barrel, on its edge."""
    def build(p, v):
        w, d = 32 * tiles[0], 32 * tiles[1]
        s = 6300 + 7 * w + d + round(r)
        long = turn == "x"
        at, l = way(turn, (d if long else w) / 2), w if long else d

        def gone(q):
            k = q[0] if long else q[2]
            return max(8 - k, k - l + 8) + 22 * (cloud(q, 14, s) - .5) + 8 * (cloud(q, 5, s + 1) - .5)
        vault(p, at, r, r * .18, 0, l, 6, s, gone, None, only, stuff=hull)
        return rib(at, r - 4, r * .18, l * .36, 6, s + 9, 5, 5, only, frame)
    return build


def engine(p, v):
    bell(p, (50, 48), 38, 46, 6500, (.10, .06))
    return [round_((54, 42, 50), (58, 62, 52), 15, 8, 6510, frame), length((66, 52, 50), (88, 20, 66), (0, 1, 0), 6, 6, 6511, 0, frame), block((16, 6, 80), (11, 6, 7), 6512, 30, 14, 60, stuff=frame)]


def fin(p, v):
    s = 6600
    panel(p, [(10, -2, 40), (84, -2, 26), (74, 60, 40), (40, 66, 48)], s, lambda q: q[1] - 56 + 26 * (cloud(q, 12, s) - .5), stuff=hull)
    return [length((14, 2, 36), (52, 58, 46), (.98, 0, -.2), 5, 5, s + 4, 0, frame), block((70, 3, 50), (15, 3, 8), s + 5, 25, 9, 70, stuff=hull)]


def tank(p, v):
    s = 6700
    return [round_((14, 17, 34), (66, 15, 28), 19, 8, s), round_((8, 17, 35), (14, 17, 34), 11, 8, s + 1, frame), length((70, 14, 28), (90, 4, 40), (0, 1, 0), 5, 5, s + 2, 0, frame), block((40, 3, 56), (12, 3, 5), s + 3, 20, 8, 0, stuff=frame)]


def cargo(p, v):
    s = 6800
    return [block((26, 11, 28), (14, 12, 18), s, 8, 4, 40, stuff=crate), block((42, 8, 70), (12, 9, 13), s + 1, 36, 9, 100, stuff=crate), length((10, 2, 58), (54, 26, 50), (0, 0, 1), 5, 5, s + 2, 0, frame), length((12, 3, 84), (30, 3, 50), (0, 1, 0), 5, 5, s + 3, 0, frame)]


def hoop(p, v):
    """A frame that rolled away."""
    return rib(way("x", 32), 27, 4, 30, 7, 6900, 5, 6, None, frame) + [block((46, 2, 40), (9, 2, 12), 6901, 30, 6, 0, stuff=hull)]


def scraps(tiles, seed, n=3):
    """Bent plates and a strut where they fell."""
    def build(p, v):
        w, d, out = 32 * tiles[0], 32 * tiles[1], []
        for i in range(n):
            x, z = w * (.24 + .52 * h01(seed, i, 1)) if n > 1 else w / 2, d * (.3 + .4 * h01(seed, i, 2))
            out.append(block((x, 3 + 3 * i, z), (10 + 5 * h01(seed, i, 3), 2.5 + 2 * i, 7 + 3 * h01(seed, i, 4)), seed + i, 180 * h01(seed, i, 5), 10 + 16 * h01(seed, i, 6), 360 * h01(seed, i, 7), stuff=(hull, frame, hull)[i]))
        out.append(length((w * .15, 2, d * .7), (w * .8, 14, d * .35), (0, 1, 0), 4, 4, seed + 9, 0, frame))
        return out
    return build


def small_bell(p, v):
    bell(p, (30, 34), 21, 27, 7100, (-.16, .1))
    return [round_((26, 24, 38), (24, 34, 40), 9, 8, 7101, frame), block((50, 3, 16), (8, 3, 6), 7102, 50, 12, 0, stuff=hull)]


# ---- what still shuts -------------------------------------------------------------------------------
def closed(part, at, half, seed, yaw, tip, about, face):
    """A box that has kept its shape, a face a quad, its drawing square to its edges however it lies. `face(x, y, side)` is what is
    on each side, as (material, step), or None for bare metal."""
    axes = [n for n, _ in turned([((1, 0, 0), 0), ((0, 1, 0), 0), ((0, 0, 1), 0)], yaw, tip, about)]
    for t, u, n, side in ((2, 1, 0, "end"), (0, 1, 2, "front"), (0, 2, 1, "top")):
        for sign in (1, -1) if side != "top" else (1,):
            out, w, h = [sign * v for v in axes[n]], round(2 * half[t]), round(2 * half[u])
            right = [v * (-sign if side == "end" else sign if side == "front" else 1) for v in axes[t]]
            up = [v * (-1 if side == "top" else 1) for v in axes[u]]
            name = "back" if side == "front" and sign < 0 else side

            def draw(f, out=out, right=right, up=up, w=w, h=h, name=name, d=half[n]):
                for j in range(h):
                    for i in range(w):
                        x, y = i + .5 - w / 2, h / 2 - j - .5
                        p = [at[k] + right[k] * x + up[k] * y + out[k] * d for k in range(3)]
                        m, k = face(x, y, name) or ("hullskin", 1.2 if min(i, j, w - 1 - i, h - 1 - j) < 1 else 0)
                        soot = max(0, cloud(p, 9, seed + 1) + .2 * max(0, 1 - p[1] / 12) - .5)
                        f.set(i, j, tone(m, lit(out, seed) - .5 + 1.0 * (cloud(p, 6, seed) - .5) + jit(i, j, seed, .8) + k - 7 * soot * (m == "hullskin")))
            sheet(part, [at[k] + out[k] * (half[n] - .5) for k in range(3)], right, up, w, h, Paint(draw), raw=True)
    part.places = [(x, y, z) for x in (8, 24) for z in (8, 24) for y in [at[1] + half[1]] * 6]


def locker(p, v):
    """A flight case: a lid with a gasket under it, two latches, a grip at each end, corners shod."""
    w, h, d = 13, 10, 9

    def face(x, y, side):
        wide = d if side == "end" else w
        if side == "top":
            if abs(x) > w - 3 and abs(y) > d - 3:
                return "burnt", 1.8
            k = (x + w) % 5
            return ("hullskin", 1.4 if k < 1 else -1.6) if k < 2 and abs(y) < d - 2 and abs(x) < w - 2 else None
        if abs(x) > wide - 3 and abs(y) > h - 3:
            return "burnt", 1.8                     # shod corners
        for c in (-6.5, 6.5) if side == "front" else ():
            if abs(x - c) < 2 and -1 < y < 6:       # a latch over the seam
                return ("burnt", -1.5) if abs(x - c) > 1 or y < 0 else ("hullskin", 2.6 if y > 3 else 1.2)
        if side == "end" and abs(x) < 4 and -3 < y < 1:
            return ("hullskin", 2.0) if y > -1 and abs(x) < 3 else ("burnt", -2)       # a grip in its recess
        if 3 < y < 4:
            return "burnt", -3
        if 4 < y < 5:
            return "hullskin", 1.8                  # the lid's rim
        if side == "front" and abs(x) < 4 and -6 < y < -2:
            return "stencil", (.6 if abs(x) < 3 and (y + 6) % 2 > 1 else -1.4)       # its label, no longer legible
        k = (x + wide) % 5
        return ("hullskin", 1.2 if k < 1 else -1.6) if k < 2 and y < 2 and abs(x) < wide - 2 else None
    closed(p, (16, 9, 15), (w, h, d), 7500, 0, 7, 180, face)
    return [length((1, 1, 3), (27, 4, 5), (0, 1, 0), 3, 3, 7502, 0, frame)]


def drum(p, v):
    """A pressure drum on its side: a lid clamped to one end, a band round it, wedged where it stopped."""
    s = 7600

    def skin(p, n, s, inner=False, a=None, edge=9, scar=9):
        t = lit(n, s) - .3 + 1.0 * (cloud(p, 6, s) - .5) + jit(math.floor(p[0]), math.floor(p[1] * 3 + p[2] * 5), s, .8)
        t += 1.3 if 6 < (p[0] - 2) % 9 < 7 else -1.6 if 7 <= (p[0] - 2) % 9 < 8 else 0
        return "hullskin", t - 7 * max(0, cloud(p, 9, s + 1) + .2 * max(0, 1 - p[1] / 9) - .5)

    def lid(p, n, s, inner=False, a=None, edge=9, scar=9):
        t = lit(n, s) + 1.0 * (cloud(p, 5, s) - .5)
        if abs(n[0]) > .5:                          # its face: a dished plate, a bar across it and a wheel to draw it tight
            y, z = p[1] - 12, p[2] - 16
            r = math.hypot(y, z)
            if r < 1.6 or 4.5 < r < 6:
                return "hullskin", t + 2.2
            if abs(z) < 1 or r < 6 and abs(y) < .6:
                return "burnt", .8
            return "hullskin", t - (2.2 if 6 < r < 7.2 else 0) + (1.2 if r > 10.4 else 0)
        return "burnt", t + 1.2 + (1.4 if (p[1] + p[2]) % 5 < 1.5 else 0)
    p.places = [(x, 22, z) for x in (8, 24) for z in (8, 24) for _ in range(6)]
    return [round_((3, 12, 16), (25, 12, 16), 11, 8, s, skin, 0), round_((25, 12, 16), (29, 12, 16), 12, 8, s + 1, lid, 0),
            block((14, 2, 28), (9, 2, 2.5), s + 2, stuff=frame), block((14, 2, 4), (9, 2, 2.5), s + 3, stuff=frame)]


CHESTS = {"crash-site-chest-1": locker, "crash-site-chest-2": drum}
WRECKS = {"": (ship, (16, 8)), "-wreck-big-1": (skin((3, 2), 32, "x", (0, 1, 2, 3)), (3, 2)), "-wreck-big-2": (engine, (3, 3)), "-wreck-medium-1": (fin, (3, 2)), "-wreck-medium-2": (tank, (3, 2)),
          "-wreck-medium-3": (cargo, (2, 3)), "-wreck-small-1": (hoop, (2, 2)), "-wreck-small-2": (scraps((2, 1), 7200, 2), (2, 1)), "-wreck-small-3": (small_bell, (2, 2)),
          "-wreck-small-4": (skin((2, 2), 26, "z", (0, 1, 2)), (2, 2)), "-wreck-small-5": (scraps((2, 1), 7300, 3), (2, 1)), "-wreck-small-6": (scraps((2, 1), 7400, 1), (2, 1))}
MODELS = {"crash-site-spaceship" + k: (lambda k=k, f=f, t=t: model("crash-site-spaceship" + k, t, 1, f)) for k, (f, t) in WRECKS.items()}
MODELS.update({k: (lambda k=k, f=f: model(k, (1, 1), 1, f)) for k, f in CHESTS.items()})
