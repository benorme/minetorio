"""Handlers: a dockside knuckle boom cut down to its heaviest parts. Black
foot, one thick box boom balanced by one counterweight, a short ram-driven
stick and a two-jaw grab."""
from kit import Model, anim
from kit.paint import Paint
from painters import T, bars, cyl, fins, flat, px, shift, studs, weld


HOSE = Paint(lambda f: [f.rect(f.w // 2 - 2, 0, 4, f.h, T("rubber", 1)), f.rect(f.w // 2 + 2, 0, 1, f.h, T("orange", -3))] and None)


def handler(name, fast=False):
    m = Model(name, (1, 1), "none", pose={"arm_rot": .12}, res=32, contact=0)
    m.attach = {"rest_ext": 1, "hand": {"part": "arm", "pos": [16, 13, -16]}}
    skin, dark = flat("orange"), flat("charcoal" if fast else "cast")
    base = m.part("base")
    base.box((2, 0, 2), (30, 4, 30), dark, up=dark + Paint(lambda f: [f.rect(x, y, 2, 2, ("steel", 3)) for x in (2, 24) for y in (2, 24)] and None))
    cyl(base, (16, 4, 16), 11, 5, flat("steel", -2) if not fast else flat("galv", -1))      # slew ring
    t = m.part("arm", anim=anim("swing", (16, 0, 16), (0, -1, 0), "arm_rot", scale=360))
    t.box((6, 9, 5), (26, 14, 23), dark)                                            # turntable
    if fast:
        t.box((5, 9, 20), (27, 25, 31), dark, south=dark + fins("charcoal", 3) + px(0, 0, "charcoal", 0, 99, 3), up=dark + bars(2, 4, 2, 4, 7))     # sealed power pack
    else:
        t.box((4, 9, 21), (28, 22, 31), dark, up=dark + bars(1, 4, 2, 4, 6))        # cast counterweight
    t.box((9, 14, 8), (23, 30, 20), skin)                                           # king post
    with t.rotated("x", 17, (16, 27, 14)):
        t.box((10, 21, -4), (22, 33, 19), skin, east=skin + px(2, 4, "steel", 0, 4, 4), west=skin + px(-6, 4, "steel", 0, 4, 4), up=skin + HOSE)     # boom: deep at the root,
        t.box((11, 24, -19), (21, 33, -4), skin, up=skin + HOSE)                                    # stepped down to the elbow
        cyl(t, (8, 27, 14), 4, 16, flat("steel", -1), axis="x")                     # the two joints, one pin through each
        cyl(t, (10, 29, -15), 3, 12, flat("steel", -1), axis="x")
    for x in ((9, 19) if fast else (14,)):
        with t.rotated("x", -42, (16, 15, 6)):
            t.box((x, 15, 4), (x + 4, 24, 8), flat("charcoal"))                     # lift ram: barrel and rod
            t.box((x + 1, 24, 5), (x + 3, 32, 7), flat("steel", 2))
    stick = flat("galv") if fast else skin
    with t.rotated("x", 6, (16, 36, -16)):
        t.box((12, 19, -21), (20, 41, -11), stick, up=skin)                         # stick
    t.box((9, 15, -23), (23, 20, -9), dark)                                         # grab head
    jaw = flat("steel", -1) + shift(0, -2, 99, 2, 2)
    for z in (-23, -13):
        t.box((9, 7, z), (23, 15, z + 4), jaw)
    return m


def models():
    return [handler("inserter"), handler("fast-inserter", True)]
