"""Wall: reinforced concrete cast in place, nearly three blocks high. One
panel to a tile. What marks it is what marks real ones: the lift line, tie
holes, a chamfer along the top, rain streaks, damp at the foot, one spall."""
from kit.paint import Paint, hash_
from painters import T, flat
from finish import vnoise
from parts import machine

H = 44


def pour(axis, base=0, height=H, y0=0):
    """Laid out by place in the tile, so every connection shape agrees."""
    return Paint(lambda f: f.rect(0, 0, f.w, f.h, T("concrete", base)))


def marks(f, d, pos):
    """Called from the build's finish, before the general pass."""
    side = d not in ("up", "down")
    for j in range(f.h):
        for i in range(f.w):
            t = f.px[j][i]
            if not t:
                continue
            x, y, z = pos(i, j)
            a = x if d in ("north", "south") else z
            q = t[1]
            if side:
                if y in (25, 26):
                    q += -1.3 if y == 26 else .5                       # lift line between two pours
                if a % 16 in (7, 8) and (y in (17, 18, 35, 36)):
                    q -= 2.2 if (a % 16 == 7 and y in (18, 36)) else 1.4                       # tie holes
                if (a - 8) % 16 == 8 and y > 9 and hash_(y // 3, 7) % 3:
                    q -= .6                                            # form joint, half rubbed away
                s = vnoise(a / 1.5, y / 40, 17)
                if s > .6 and y > 8:
                    q -= (s - .6) * 3.2 * min(1, max(0, (y - 8) / 26))  # rain from the coping
                if y >= H - 2:
                    q += .9
                elif y == H - 3:
                    q -= .8
                if 29 <= y <= 33 and 20 <= a <= 25 and hash_(a, y, 3) % 5 and d in ("south", "west"):
                    q -= 1.6 if y > 30 else .2                         # a spall
                if y < 8:
                    q -= .6
            else:
                q += .7 + (vnoise(x / 6, z / 6, 3) - .5) * .8
            f.px[j][i] = (t[0], q)


def wall():
    m = machine("stone-wall", (1, 1), "pipe")
    C = pour("x")
    hub = m.part("hub")
    hub.box((4, 0, 4), (28, 4, 28), C), hub.box((8, 4, 8), (24, H, 24), C)

    def arm(p, side):
        for (o, y0, y1) in ((4, 0, 4), (8, 4, H)):
            i = 32 - o
            lo, hi, f = {"north": ((o, y0, 0), (i, y1, o), ("east", "west", "up")), "south": ((o, y0, i), (i, y1, 32), ("east", "west", "up")),
                         "west": ((0, y0, o), (o, y1, i), ("north", "south", "up")), "east": ((i, y0, o), (32, y1, i), ("north", "south", "up"))}[side]
            p.box(lo, hi, C, only=f)
    m.connect(None, arm)
    return m


def models():
    return [wall()]
