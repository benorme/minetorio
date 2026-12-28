"""`jellynut-seed`. From the Indian fig (Opuntia ficus-indica), the prickly pear
grown in orchard rows on black volcanic gravel: no leaves, a corky trunk, and pad
upon pad set edge to edge. The fruit stands in a row along the rims of the top pads."""
import math
from kit import Model
from brush import ALLSIDES, bx, draw, h01, jit, noise, sheet

C = 32
UP = (0, 1, 0)


def norm(v):
    L = math.sqrt(sum(a * a for a in v)) or 1
    return tuple(a / L for a in v)


def cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def frame(u, roll):
    """The across direction of a pad that points along `u`, rolled about it."""
    t = norm(cross(u, UP)) if abs(u[1]) < .98 else (1, 0, 0)
    n = cross(t, u)
    a = math.radians(roll)
    return tuple(t[i] * math.cos(a) + n[i] * math.sin(a) for i in range(3))


def _half(W, H, s):
    """Half the pad's width a height `s` up it: egg-shaped, narrow end down."""
    b = (s - H * .56) / (H * (.44 if s > H * .56 else .56))
    return 0 if abs(b) >= 1 else W / 2 * math.sqrt(1 - b * b) * (1 + .2 * min(0, b))


def _fruit(dx, dy, ang, seed, ripe):
    """One pear standing on the rim, about its middle; `ang` is the way it leans."""
    q, r = dx * math.sin(ang) + dy * math.cos(ang), dx * math.cos(ang) - dy * math.sin(ang)
    L, R = (4.2, 2.7) if ripe else (2.4, 1.5)
    if abs(q) > L or abs(r) > R * (1 - .28 * (q / L) ** 2):
        return None
    if q > L - 1.3:
        return ("bract", -1.2 if abs(r) < R * .5 else 1.0) if ripe else ("rib", -.5)
    k = 1.5 - 1.5 * (r + .7) ** 2 / R + .16 * q - (1.6 if q < -L + 1.6 else 0)
    if ripe and (int(q + 9) + 2 * int(r + 9)) % 5 == 0:
        k += .9
    return ("skin" if ripe else "wax"), k + (h01(seed, 3) - .5) * 1.4 + (0 if ripe else 1.0)


def face(W, H, seed, age, fruits, ripe, flip):
    """Both sides of a pad with whatever stands on its rim, one drawing. `age` 0 to 1 corks it from the base."""
    M = 6                                                             # room round the pad for fruit

    def fn(x, y, f):
        dx = (x + .5 - f.w / 2) * (-1 if flip else 1)
        s = f.h - y - .5
        h = _half(W, H, s)
        if abs(dx) > h or h <= 0:
            for i, a in enumerate(fruits):
                cx = math.sin(a) * (W / 2 + 2.2)
                cy = H * .56 + math.cos(a) * (H * .44 + 2.6)
                c = _fruit(dx - cx, s - cy, a * .8, seed + i, ripe)
                if c:
                    return c
            return None
        rim = h - abs(dx) if s < H * .56 else min(h - abs(dx), (H - s) * 1.0)
        k = 1.0 * s / H - .4 - .05 * dx * (-1 if flip else 1) + 1.6 * (noise(dx + 40, s, 6, seed) - .5) + jit(x, y, seed, .5)
        old = age * 1.2 - s / H + .5 * (noise(dx + 40, s, 4, seed + 5) - .5)
        if rim < 1.1:                                                 # the pad's thickness, seen along its rim
            k += 1.5 if s > H * .45 else -1.8
        elif rim < 2.2:
            k -= .7
        if old > 0:
            return "cork", k * .8 + (.6 if (int(s) + int(dx / 3)) % 4 == 0 else -.4)
        iu, iv = round((dx + s * .5) / 5.4), round((s - dx * .5) / 5.4)   # areoles in a slanting net
        ax, ay = (iu - .5 * iv) * 5.4 / 1.25, (iv + .5 * iu) * 5.4 / 1.25
        if rim > 1.5 and -.5 <= dx - ax < .5:
            if -.5 <= s - ay < .5:
                return "spine", .2
            if -1.5 <= s - ay < -.5:
                return "wax", k - 2.2
        return "wax", k
    return draw(fn), W + 2 * M, H + 7


def pad(p, at, u, roll, W, H, seed, age=0.0, fruits=(), ripe=False):
    """One pad rising from the point `at` along `u`. Returns a function giving points on its rim."""
    u = norm(u)
    t = frame(u, roll)
    a, w, h = face(W, H, seed, age, fruits, ripe, False)
    b, _, _ = face(W, H, seed + 50, age, fruits, ripe, True)
    sheet(p, [at[i] + u[i] * h / 2 for i in range(3)], t, u, w, h, a, b).raw = True

    def rim(deg):
        """Where a child pad sits on this one's rim, and the way out from it there."""
        q = math.radians(deg)
        x, s = math.sin(q) * W / 2 * .86, H * .56 + math.cos(q) * H * .44 * .88
        way = norm(tuple(u[i] * math.cos(q) + t[i] * math.sin(q) + (.45 if i == 1 else 0) for i in range(3)))
        return tuple(at[i] + u[i] * s + t[i] * x for i in range(3)), way
    return rim


def rads(*deg):
    return tuple(math.radians(d) for d in deg)


ROW = rads(-62, -31, 0, 31, 62)


def trunk(p, w, h, seed=1):
    """Old pads thickened into a stem: cork with the joints still showing."""
    def fn(x, y, f):
        up = f.h - 1 - y
        k = 1.1 * math.sin((x + .5) / f.w * math.pi) - .8 + jit(x, y, seed, 1.0) + (-2.0 if up % 13 == 12 else .7 if up % 13 == 11 else 0)
        if noise(x, up, 4, seed) + .35 * up / f.h > .86:
            return "wax", k - .6
        return "cork", k + (1.0 if (x * 2 + up // 3) % 5 == 0 else 0)
    bx(p, (C - w // 2, 0, C - w // 2), (C - w // 2 + w, h, C - w // 2 + w), draw(fn), 24, only=ALLSIDES + ("up",), up=draw(lambda x, y, f: ("cork", -1.6 + jit(x, y, 2))))


def bush(p, g, stem, first, ripe=False, buds=False, third=True):
    """Trunk; a ring of pads on it and one standing in the middle; two pads on
    each of those; one more on most of those. `g` scales the pads."""
    s = lambda v: max(6, round(v * g))                                # noqa: E731
    row = ROW if ripe or buds else ()
    trunk(p, *stem)
    for i, (az, pitch, roll) in enumerate(first):
        a, b = math.radians(az), math.radians(pitch)
        u = (math.sin(a) * math.cos(b), math.sin(b), -math.cos(a) * math.cos(b))
        mid = pitch > 80
        at = (C + math.sin(a) * stem[0] * .3, stem[1] - 4 - 3 * (i % 2), C - math.cos(a) * stem[0] * .3)
        rim = pad(p, at, u, roll, s(20), s(29 if mid else 26), 10 + i, .3)
        for j, deg in enumerate((-38, 40)):
            at2, u2 = rim(deg + 8 * (i % 2))
            up = third and ((i + j) % 2 == 0 or i % 2 == 0)
            r2 = pad(p, at2, u2, roll + (62 if j else -48) + 9 * i, s(17 + (i + j) % 2), s(23 - i % 3), 30 + 3 * i + j, 0, rads(-66, 40, 66) if up and row else row, ripe)
            if up:
                at3, u3 = r2(-14 if j else 16)
                pad(p, at3, (u3[0] * .7, u3[1] + .25, u3[2] * .7), roll + (110 if j else 20) + 25 * i, s(16), s(20), 60 + 3 * i + j, 0, row, ripe)


#       azimuth, pitch, roll of the pads the trunk bears
RING = ((10, 60, 35), (100, 52, -40), (190, 58, 30), (280, 54, -30), (55, 86, 80))


def plant():
    m = Model("jellynut-seed", (2, 2), "stage", overhang=True, res=32, contact=0)
    # 0: a cutting, one pad stood in the ground with the first bud on it
    p = m.part("stage0", shapes=[0])
    r = pad(p, (C, -3, C), (.1, 1, .05), 20, 10, 14, 1)
    pad(p, r(30)[0], (.3, 1, -.2), 70, 5, 6, 2)
    # 1
    p = m.part("stage1", shapes=[1])
    r = pad(p, (C, -3, C), (0, 1, 0), 15, 15, 21, 1, .2)
    for d, roll in ((-40, 60), (36, -50)):
        at, u = r(d)
        q = pad(p, at, u, roll, 12, 15, 5 + d)
    at, u = q(-10)
    pad(p, at, (u[0] * .5, 1, u[2] * .5), 20, 8, 9, 9)
    # 2
    p = m.part("stage2", shapes=[2])
    bush(p, .74, (8, 12), ((15, 60, 35), (135, 56, -40), (255, 62, 60)), third=False)
    # 3: full spread, green buds along the rims
    p = m.part("stage3", shapes=[3])
    bush(p, .88, (11, 20), RING, buds=True)
    # 4: laden
    p = m.part("stage4", shapes=[4])
    bush(p, 1.1, (13, 28), RING, ripe=True)
    return m


def models():
    return [plant()]
