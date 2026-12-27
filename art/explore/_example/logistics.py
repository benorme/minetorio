from kit import Model, anim, belt
from kit.paint import bevel, emit, rect, solid
from painters import DARK, GREY


def conveyor(name, mark):
    m = Model(name, (1, 1), "belt")

    def texel(lat, s):
        arrow = abs(lat - 7) < 4 and (s + abs(lat - 7)) % 16 < 2
        return (mark, 0) if arrow else ("dark", 1 if s % 4 < 2 else 0)
    belt.strips(m, texel)
    belt.surface(m, y=4)
    p = m.part("rails", shapes=[0])
    for x in (0, 15):
        p.box((x, 0, 0), (x + 1, 5, 16), GREY)

    def bend(m, code):                                  # one function, two shape codes
        x = 0 if code == 1 else 15
        p = m.part("rails")
        p.box((x, 0, 0), (x + 1, 5, 1), GREY)
        far = 15 - x
        p.box((far, 0, 0), (far + 1, 5, 9), GREY)
        p.box((0 if code == 1 else 7, 0, 15), (9 if code == 1 else 16, 5, 16), GREY)
    m.by_shape((1, 2), bend)
    return m


def inserter(name, m0):
    m = Model(name, (1, 1), "none", pose={"arm_rot": .12})
    m.attach = {"rest_ext": 1}
    m.part("base").box((3, 0, 3), (13, 5, 13), DARK)
    t = m.part("arm", anim=anim("swing", (8, 0, 8), (0, -1, 0), "arm_rot", scale=360))
    t.box((6, 5, 6), (10, 9, 10), bevel(m0, 1))
    with t.rotated("x", 35, (8, 8, 8)):                 # lower arm leans to the pickup side
        t.box((7, 8, -10), (9, 10, 8), GREY)
    t.box((6, 10, -9), (10, 20, -5), bevel(m0, 1))
    return m


def pipe():
    m = Model("pipe", (1, 1), "pipe")
    m.part("hub").box((4, 2, 4), (12, 10, 12), bevel("green", 1))
    ends = {"north": ((5, 3, 0), (11, 9, 4)), "south": ((5, 3, 12), (11, 9, 16)), "west": ((0, 3, 5), (4, 9, 11)), "east": ((12, 3, 5), (16, 9, 11))}
    m.connect(None, lambda p, side: p.box(*ends[side], GREY))
    return m


def wall():
    m = Model("stone-wall", (1, 1), "pipe")
    m.part("post").box((3, 0, 3), (13, 20, 13), solid("grey", 2))
    ends = {"north": ((4, 0, 0), (12, 18, 3)), "south": ((4, 0, 13), (12, 18, 16)), "west": ((0, 0, 4), (3, 18, 12)), "east": ((13, 0, 4), (16, 18, 12))}
    m.connect(None, lambda p, side: p.box(*ends[side], solid("grey", 2)))
    return m


def pole():
    m = Model("small-electric-pole", (1, 1), "none")
    m.part("post").box((7, 0, 7), (9, 44, 9), GREY)
    m.part("arm").box((1, 38, 6), (15, 40, 10), GREY)
    m.part("lamp").box((7, 44, 7), (9, 46, 9), solid("lamp", 1), glow=True)
    return m


def models():
    return [conveyor("transport-belt", "yellow"), conveyor("express-transport-belt", "screen"),
            inserter("inserter", "yellow"), inserter("fast-inserter", "blue"), pipe(), wall(), pole()]
