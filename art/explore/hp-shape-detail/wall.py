"""Wall: one plain pour, 2.6 m high, on a splayed foot. Everything on it is
what a real pour leaves: panel joints from the forms, tie cones, a lift line,
water marks. Laid on by position, so all sixteen shapes line up."""
from kit import Model
from kit.paint import hash_
from kit.model import SIDES
from painters import concrete, noise

H = 42


def surface(f, d, pos):
    for j in range(f.h):
        for i in range(f.w):
            x, y, z = pos(i, j)
            a = x if d in ("north", "south") else z
            v = 0
            if d in SIDES:
                if y >= 9:
                    if a % 32 == 0:
                        v = -2                                              # form panel joint, one a tile
                    elif a % 32 == 1:
                        v = 1
                    elif a % 16 == 8 and y in (17, 33):
                        v = -3                                              # tie cone, grouted
                    elif a % 16 == 8 and y in (16, 32):
                        v = 1
                    elif y == 25 and hash_(a // 3, 2) % 5:
                        v = -1                                              # lift line
                    elif a % 16 == 8 and y < 16 and noise(a, y, 9, 4) > .45 or a % 32 == 21 and 12 < y < 40 and noise(y, 3, 8, 6) > .4:
                        v = -1                                              # run-down
                elif y < 6 and noise(a % 32, 3, 5, 1) * 7 > y:
                    v = -2                                                  # damp
            elif d == "up" and y > 30 and hash_(x, z, 3) % 23 == 0:
                v = -1
            if v:
                f.step(i, j, v)


def wall():
    m = Model("stone-wall", (1, 1), "pipe", res=32, contact=0)
    hub = m.part("hub")
    C, top = concrete(-1), concrete(1)
    secs = ((4, 0, 6), (6, 6, 9), (8, 9, H))                                # inset, from, to: foot, haunch, stem
    for i, y0, y1 in secs:
        hub.box((i, y0, i), (32 - i, y1, 32 - i), C, up=top)

    def arm(p, side):
        for i, y0, y1 in secs:
            lo, hi, fc = {"north": ((i, y0, 0), (32 - i, y1, i), ("east", "west")), "south": ((i, y0, 32 - i), (32 - i, y1, 32), ("east", "west")),
                          "west": ((0, y0, i), (i, y1, 32 - i), ("north", "south")), "east": ((32 - i, y0, i), (32, y1, 32 - i), ("north", "south"))}[side]
            p.box(lo, hi, C, up=top, only=fc + ("up",))
    m.connect(None, arm)
    return m


def models():
    return [wall()]
