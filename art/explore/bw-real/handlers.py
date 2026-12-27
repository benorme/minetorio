"""Handlers: a pedestal loader crane, the sort bolted down beside a scrap line.
A fabricated post on a slew ring, a box-section boom lifted by a ram under it,
a stick worked by a ram over it, hoses, and a clamp. Seven feet to the elbow."""
from kit import anim
from kit.paint import Paint
from painters import (T, bars, boltline, boltrow, disc, fins, flat, hazard, lamp, louvre, panel, px, recess, rubbed, seam, text, tone, weld)
from parts import drum, machine


def ram(split, w=2):
    """Barrel, gland, bright rod."""
    return Paint(lambda f: [f.set(x, y, T("steel", 2.4 if x == 0 else 1) if y < split else T("steel", 0) if y < split + 1 else T("charcoal", 1.2 if x == 0 else -.2)) for y in range(f.h) for x in range(f.w)] and None)


def handler(name, fast=False):
    m = machine(name, (1, 1), pose={"arm_rot": .12})
    m.attach = {"rest_ext": 1, "hand": {"part": "arm", "pos": [16, 14, -16]}}
    org, dark, iron = flat("orange"), flat("charcoal"), flat("cast")
    b = m.part("base")
    b.box((1, 0, 1), (31, 2, 31), flat("concrete", -.6), up=flat("concrete", -.6) + tone(5, 5, 22, 22, -1))
    b.box((4, 2, 4), (28, 4, 28), iron if not fast else dark, up=(iron if not fast else dark) + boltrow(1, 2, 4, 7, 0, 2.4) + boltrow(1, -3, 4, 7, 0, 2.4))
    b.box((9, 4, 9), (23, 9, 23), (iron if not fast else dark) + tone(0, 0, 14, 1, 1))
    drum(b, (16, 9, 16), 10, 2, Paint(lambda f: [f.set(x, y, T("steel", -.7 if x % 2 else -2.3)) for y in range(f.h) for x in range(f.w)] and None), sides=12, cap=flat("steel", -1.6), proxy=False)
    if fast:
        b.box((24, 4, 24), (30, 14, 30), dark, south=dark + louvre(1, 2, 4, 6), east=dark + lamp(1, 1, "go"))
    t = m.part("arm", anim=anim("swing", (16, 0, 16), (0, -1, 0), "arm_rot", scale=360))
    # slewing platform: post forward, counterweight and valve gear behind
    t.box((7, 11, 7), (25, 14, 27), dark, side=dark + boltline(1, 4, 1))
    cw = dark if fast else iron
    t.box((6, 14, 22), (26, 25, 29), cw, south=cw + (louvre(2, 3, 9, 6) + bars(2, 13, 3, 2, 6) if fast else recess(2, 3, 9, 5, -1) + bars(1, 14, 3, 2, 6)), up=cw + (bars(2, 8, 1, 2, 5) if fast else bars(1, 9, 1, 2, 5)))
    if not fast:
        t.box((7, 14, 16), (12, 21, 22), flat("charcoal", .5), west=flat("charcoal", .5) + louvre(1, 1, 4, 5), up=fins("charcoal", .6, False, 2))      # valve block
    if fast:
        t.box((20, 14, 15), (25, 23, 22), flat("charcoal", 1), east=flat("charcoal", 1) + louvre(1, 2, 5, 6))                        # power pack
    # king post: two cheek plates with the boom foot between them
    ck = org + weld(ys=(9,)) + px(5, 3, "steel", .4, 2, 2)
    for x0 in (11, 18):
        t.box((x0, 14, 9), (x0 + 3, 36, 20), org, east=ck, west=ck, south=org, north=org)
    t.box((14, 14, 12), (18, 30, 19), flat("orange", -1.4))
    band = Paint(lambda f: [f.rect(f.w - 9 - 4 * k, 0, 2, f.h, T("stencil", -1)) for k in range(2 if fast else 1)] and None)
    bandw = Paint(lambda f: [f.rect(7 + 4 * k, 0, 2, f.h, T("stencil", -1)) for k in range(2 if fast else 1)] and None)
    bandt = Paint(lambda f: [f.rect(0, 7 + 4 * k, f.w, 2, T("stencil", -1)) for k in range(2 if fast else 1)] and None)
    with t.rotated("x", 20, (16, 32, 14)):                                                                                            # boom, root deeper than the tip
        t.box((14, 29, -9), (18, 35, 17), org, east=org + weld(ys=(1, 4)) + band, west=org + weld(ys=(1, 4)) + bandw, up=org + bandt)
        t.box((14, 27, 0), (18, 29, 12), flat("orange", -.4))
        t.box((13, 29, -12), (19, 36, -8), flat("orange", .2), side=flat("orange", .2) + px(1, 2, "steel", .5, 2, 2))                     # elbow lug
        t.box((15, 36, -2), (17, 38, 12), ram(0), up=ram(6), side=Paint(lambda f: [f.set(x, y, T("charcoal", .8 if y == 0 else -.4) if (x < 8) == (f.w > 2) else T("steel", 1)) for y in range(f.h) for x in range(f.w)] and None))     # stick ram on its back
        t.box((13, 31, -8), (14, 32, 15), flat("rubber", 1)).nochip = True                                                         # hoses
        t.box((18, 32, -8), (19, 33, 15), flat("rubber", 1)).nochip = True
    # boom ram, from the platform to the belly of the boom
    if fast:
        for x in (12, 18):
            with t.rotated("x", -30, (16, 15, 8)):
                t.box((x, 15, 7), (x + 2, 34, 9), ram(9)).nochip = True
    else:
        with t.rotated("x", -30, (16, 15, 8)):
            t.box((15, 14, 6), (17, 34, 9), ram(9)).nochip = True
    t.box((13, 14, 6), (19, 17, 10), flat("charcoal", .4))
    # stick and clamp
    st = (flat("steel", .2) if fast else org) + weld(xs=(3,)) + (px(0, -1, "steel", -.4, 9, 7) if fast else px(0, -1, "steel", -1, 9, 2))
    with t.rotated("x", 14, (16, 41, -10)):
        t.box((14, 19, -14), (18, 43, -9), st)
        t.box((13, 38, -13), (19, 41, -10), rubbed("steel", -1))
        if not fast:
            t.box((18, 24, -12), (19, 40, -11), flat("rubber", 1)).nochip = True
    t.box((13, 19, -19), (19, 22, -13), dark, side=dark + boltline(1, 4, 1))                                                       # rotator
    t.box((10, 16, -21), (22, 19, -11), dark, side=flat("charcoal", .4))
    jaw = flat("steel", -1.4) + Paint(lambda f: [f.step(x, y, 1.6) for y in range(max(0, f.h - 3), f.h) for x in range(f.w)] and None)
    for z in (-21, -13):
        t.box((11, 8, z), (21, 16, z + 2), jaw)
    t.box((14, 13, -19), (18, 15, -13), rubbed("steel", 0))
    return m


def models():
    return [handler("inserter"), handler("fast-inserter", True)]
