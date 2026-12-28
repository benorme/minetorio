"""Two things out of the ship's hold that are still shut: a flight case and a pressure drum.

They are in the ship's own bare metal, so that they belong to it, but whole and with straight edges, so that among the wrecks one
sees at once what can be opened."""
import math
from growth import jit, tone
from kit.paint import Paint
from machines.ruins import block, length, model
from machines.wrecks import frame, round_
from rock import cloud, lit, turned
from shapes import sheet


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


MODELS = {"crash-site-chest-1": lambda: model("crash-site-chest-1", (1, 1), 1, locker), "crash-site-chest-2": lambda: model("crash-site-chest-2", (1, 1), 1, drum)}
