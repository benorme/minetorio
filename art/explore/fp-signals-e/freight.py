"""The heavy freight-line colour light: a flat black head with three big lamps,
each at the back of a long square-cut visor, hung on the track side of a stout
galvanised post. The chain signal hangs two of the same head on one post, the
second a step lower on the far side.

The track is on the west and the train runs north, so its driver sees the south
faces. 0 green, 1 amber, 2 red; only the parts lamp@0, lamp@1, lamp@2 differ."""
import math
from kit import Model
from kit.paint import Paint
from painters import T, add, door, fill, hseam, text
from shapes import bar

LAMPS = ("red", "amber", "go")                  # top to bottom
STATE = ("go", "amber", "red")                  # by shape code


def glass(f, cx, cy, r, kind, on):
    """One lamp: a black seat, then either cold coloured glass or a burning lens."""
    if on:                                                  # the plate inside its own visor catches the light
        f.rect(int(cx - r), int(cy - r) - 1, int(2 * r), int(r) + 1, ("lamp" + kind, 1, 1))
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - cx, y + .5 - cy
            d = math.hypot(dx, dy)
            if d >= r + 1.6:
                continue
            if on:
                k = r - d
                if k <= 0:                      # its light on the black plate round it
                    if d < r + 1.2:
                        f.set(x, y, ("lamp" + kind, 0, 1))
                elif d < 1.6:
                    f.set(x, y, ("hot" + kind, 3, 1))
                elif d < r * .45:
                    f.set(x, y, ("lamp" + kind, 6, 1))
                else:
                    f.set(x, y, ("lamp" + kind, 5 if d < r * .56 else 4 if d < r * .72 else 3 if d < r * .87 else 2, 1))
            elif d >= r:
                f.set(x, y, T("ink", 0))
            else:                               # a dull bowl: dark above under the visor, a little sky low down
                low = r * .5 < d < r * .82 and dy > abs(dx) * .8
                f.set(x, y, T("cold" + kind, 1.4 if low else 0 if d < r * .82 else -1))


class Head:
    """A head with its plate's lower west corner at (x, y) and its face at z."""

    def __init__(s, x, y, z, w, r, pitch, deep):
        s.x, s.y, s.z, s.w, s.r, s.pitch, s.deep = x, y, z, w, r, pitch, deep
        s.h = 2 * pitch + int(2 * r) + 4
        s.top = y + s.h
        s.cy = [r + 2 + k * pitch for k in range(3)]        # lamp centres, from the top
        s.drop = int(r) + 1                                      # how far a visor's cheeks hang
        s.lid = [s.top - 1 - k * pitch for k in range(3)]
        s.a, s.b = int(x + w / 2 - r - 1), int(x + w / 2 + r + 1)     # the visor's outer sides
        s.back = z - 7

    def body(s, p):
        x, y, z, w, h, a, b, d = s.x, s.y, s.z, s.w, s.h, s.a, s.b, s.deep
        edge = fill("char", .9)
        p.box((x, y, z - 1), (x + w, y + h, z), None, north=fill("black", .6), up=edge, down=fill("black", 0), east=edge, west=edge)
        side = fill("graphite", .5) + hseam(s.pitch, 2 * s.pitch)
        p.box((a, y + 2, s.back), (b, y + h - 2, z - 1), None, east=side, west=side, down=fill("graphite", -1))
        # visors: lids, then all three cheeks of a side as one sheet with gaps
        bot = s.lid[2] - s.drop

        def gaps(paint):
            def fn(f):
                paint(f)
                for j in range(f.h):
                    if j % s.pitch >= s.drop:
                        f.rect(0, j, f.w, 1, None)
                    elif j % s.pitch == 0:
                        for i in range(f.w):
                            add(f, i, j, .7)
            return Paint(fn)

        def lip(f):
            gaps(fill("char", .8))(f)
            for j in range(f.h):
                if 0 < j % s.pitch < s.drop:
                    f.rect(1, j, f.w - 2, 1, None)
        cheek = gaps(fill("black", .9))
        for lo, hi, o in ((a, a + 1, "west"), (b - 1, b, "east")):
            p.box((lo, bot, z), (hi, s.lid[0], z + d), None, solid=False, **{o: cheek}).clean = True
        p.box((a, bot, z + d - 1), (b, s.lid[0], z + d), None, solid=False, south=Paint(lip)).clean = True
        for Y in s.lid:
            hem = Paint(lambda f: (f.rect(0, 0, f.w, f.h, T("black", 0)), f.rect(1, 0, f.w - 2, f.h, None)))
            p.box((a, Y - s.drop, z), (b, Y - s.drop + 1, z + d), None, solid=False, down=hem).clean = True

    def lamp(s, p, state, tag):
        """Everything that changes: the face, the insides of the visors, the back."""
        x, y, z, w, h, a, b, d, r = s.x, s.y, s.z, s.w, s.h, s.a, s.b, s.deep, s.r

        def face(f):
            fill("black", .5)(f)
            for j in range(f.h):                            # a folded edge
                for i in range(f.w):
                    if min(i, j, f.w - 1 - i, f.h - 1 - j) == 0:
                        f.set(i, j, T("char", .5))
            for cy, k in zip(s.cy, LAMPS):
                glass(f, w / 2, cy, r, k, k == state)
        p.box((x, y, z - 1), (x + w, y + h, z), None, south=Paint(face), solid=False).clean = True
        lit = LAMPS.index(state)

        def glow(dist):                                     # light on the inside of a visor, by the distance from the lens
            return 3 if dist < 2 else 2 if dist < 3.6 else 1 if dist < 5.6 else 0 if dist < 7.8 else None

        def inner(f, west):
            f.rect(0, 0, f.w, f.h, None)
            for j in range(f.h):
                if j % s.pitch < s.drop:
                    for i in range(f.w):
                        out = f.w - 1 - i if west else i    # from the plate
                        f.set(i, j, T("black", 0))
                        if j // s.pitch == lit:
                            t = glow(out + .5 + max(0, r - 3 - (j % s.pitch)) * .45)
                            if t is not None:
                                f.set(i, j, ("lamp" + state, t, 1))
        bot = s.lid[2] - s.drop
        p.box((a, bot, z), (a + 1, s.lid[0], z + d), None, solid=False, east=Paint(lambda f: inner(f, True))).raw = True
        p.box((b - 1, bot, z), (b, s.lid[0], z + d), None, solid=False, west=Paint(lambda f: inner(f, False))).raw = True
        for k, Y in enumerate(s.lid):
            def under(f, k=k):
                for j in range(f.h):
                    for i in range(f.w):
                        f.set(i, j, T("black", 0))
                        if k == lit and 0 < i < f.w - 1:
                            out = f.h - 1 - j               # north is at the bottom of a down face
                            t = glow(out + .5 + max(0, abs(i + .5 - f.w / 2) - r * .55) * .8)
                            if t is not None:
                                f.set(i, j, ("lamp" + state, t, 1))
            p.box((a, Y - 1, z), (b, Y, z + d), None, solid=False, down=Paint(under)).raw = True

            def lid(f, k=k):
                fill("black", 2.2)(f)
                for i in range(f.w):
                    add(f, i, f.h - 1, .7)
                    if k == lit + 1:                        # the lens above shines on it
                        for j in range(f.h - 1):
                            q = math.hypot((i + .5 - f.w / 2) * .8, j + .5)
                            if q < 4.2:
                                f.set(i, j, ("lamp" + state, 1 if q < 2.2 else 0, 1))
            p.box((a, Y - 1, z), (b, Y, z + d), None, solid=False, up=Paint(lid)).clean = True

        def back(f):
            fill("graphite", .6)(f)
            door(1, 1, f.w - 2, f.h - 3)(f)
            cx, cy = f.w / 2, 9
            for j in range(f.h):
                for i in range(f.w):
                    q = math.hypot(i + .5 - cx, j + .5 - cy)
                    if q < 3.2:
                        f.set(i, j, ("lamp" + state, 5 if q < 1.7 else 3, 1))
                    elif q < 4.6:
                        f.set(i, j, T("ink", 0))
            text(tag, (f.w - 4 * len(tag)) // 2 + 1, f.h - 13, d=-.9)(f)

        def roof(f):
            fill("graphite", 1.4)(f)
            n = 6 + f.w % 2
            f.rect((f.w - n) // 2 - 1, 1, n + 2, 4, T("ink", 0))
            f.rect((f.w - n) // 2, 2, n, 2, ("lamp" + state, 3, 1))
        p.box((a, y + 2, s.back), (b, y + h - 2, z - 1), None, north=Paint(back), up=Paint(roof), solid=False)


def tube(p, x, z, y0, y1, clamps, deep=4):
    """A stout galvanised tube of eight flats, 7 px across, that closes exactly:
    x and z are half pixels. Painted: a clamp at each arm, the cable up its back."""
    H = y1 - y0

    def skin(turn):
        def fn(f):
            fill("galv", .3 + (.35 if turn == 45 else -.2 if turn in (135, 225) else 0))(f)
            if turn == 180:                                 # the cable, clipped every so often
                for j in range(H - clamps[-1] + y0, f.h):
                    f.set(1, j, T("steel", -.5) if j % 13 == 5 else T("ink", 0))
            for c in clamps:
                for j in range(deep):
                    f.rect(0, H - (c + deep - y0) + j, f.w, 1, T("char", .9 if j == 0 else 0))
            f.rect(0, f.h - 17, f.w, 2, T("railred", .4))
        return Paint(fn)
    cap = fill("galv", 1)
    for a in (0, 45):
        rot = ("y", a, (x, y0, z))
        for lo, hi, one, two in (((x - 1.5, y0, z - 3.5), (x + 1.5, y1, z + 3.5), ("south", a), ("north", a + 180)),
                                 ((x - 3.5, y0, z - 1.5), (x + 3.5, y1, z + 1.5), ("east", a + 90), ("west", a + 270))):
            q = p.box([int(v) for v in lo], [int(v) for v in hi], None, solid=False, rot=rot, up=cap, **{one[0]: skin(one[1]), two[0]: skin(two[1])})
            q.facet, q.clean = "lr", True


def foot(p, lo, hi, runs):
    """A base plate bolted across two short pressed steel sleepers."""
    for a, b in runs:
        p.box((a[0], 0, a[1]), (b[0], 4, b[1]), fill("char", -.2), up=fill("char", .3))
    nuts = Paint(lambda f: [(f.set(i, j, T("steel", 1)), f.set(i, j + 1, T("char", -1))) for i in (1, f.w - 2) for j in (1, f.h - 3)] and None)
    p.box((lo[0], 4, lo[1]), (hi[0], 6, hi[1]), fill("galv", -.7), up=fill("galv", -.4) + nuts).clean = True


def signal():
    m = Model("rail-signal", (1, 1), "aspect", res=32, contact=0)
    b = m.part("body")
    hd = Head(0, 44, 18, 18, 6, 15, 8)
    x, z = 23.5, 14.5
    foot(b, (17, 8), (30, 21), (((9, 8), (31, 13)), ((9, 16), (31, 21))))
    arms = (hd.top - 14, hd.y + 8)
    tube(b, x, z, 6, hd.top - 6, arms)
    hd.body(b)
    for y in arms:
        b.box((hd.b, y, 12), (21, y + 4, 16), fill("char", .6), only=("up", "down", "north", "south"))
    bar(b, (13, hd.y + 2, 12.5), (21, hd.y - 6, 13.5), fill("ink", 0))
    for k, a in enumerate(STATE):
        hd.lamp(m.part("lamp@%d" % k, shapes=[k]), a, "S14")
    return m


def chain():
    m = Model("rail-chain-signal", (1, 1), "aspect", res=32, contact=0)
    b = m.part("body")
    x, z = 15.5, 8.5
    hi, lo = Head(0, 49, 21, 15, 5.5, 14, 8), Head(17, 22, 21, 15, 5.5, 14, 8)
    foot(b, (9, 2), (22, 15), (((8, 2), (13, 27)), ((18, 2), (23, 27))))
    arms = (hi.top - 28, lo.top - 28)                       # one stout arm each, clear of the back's window and number
    tube(b, x, z, 6, hi.top - 6, arms, 6)
    hi.body(b), lo.body(b)
    for y, x0, x1, end in ((arms[0], 3, 14, "west"), (arms[1], 18, 29, "east")):
        b.box((x0, y, 9), (x1, y + 6, 14), fill("char", .6), only=("up", "down", "north", end))
    for k, a in enumerate(STATE):
        p = m.part("lamp@%d" % k, shapes=[k])
        hi.lamp(p, a, "C7"), lo.lamp(p, a, "C8")
    return m


def models():
    return [signal(), chain()]
