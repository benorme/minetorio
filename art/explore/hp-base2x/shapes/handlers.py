"""Handlers: a pedestal knuckle-boom material handler. Authored with the arm
over the pickup tile (north); the whole upper works slews with arm_rot."""
from .common import Model, anim


def handler(name, fast=False):
    m = Model(name, (1, 1), "none", pose={"arm_rot": .12})
    m.attach = {"rest_ext": 2, "hand": {"part": "arm", "pos": [16, 14, -16]}}
    base = m.part("base")
    base.box((4, 0, 4), (28, 4, 28), "foot")
    base.box((8, 4, 8), (24, 8, 24), "pedestal")
    if not fast:
        base.box((6, 8, 6), (26, 10, 26), "slew_ring")
    t = m.part("arm", anim=anim("swing", (16, 0, 16), (0, -1, 0), "arm_rot", scale=360))
    if fast:
        t.box((6, 8, 6), (26, 16, 26), "slew_drum")
        t.box((8, 16, 18), (24, 26, 26), "hydraulic_pack")
    else:
        t.box((8, 10, 10), (24, 18, 24), "deck")
        t.box((6, 10, 22), (26, 18, 28), "counterweight")
    t.box((12, 16 if fast else 18, 8), (20, 28, 18), "king_post")
    t.box((10, 22, 8), (12, 32, 18), "cheek")
    t.box((20, 22, 8), (22, 32, 18), "cheek")
    with t.rotated("x", 22.5, (16, 27, 13)):
        t.box((12, 24, -12), (20, 30, 14), "boom")
        t.box((14, 30, -10), (18, 32, 4), "stick_ram")
    with t.rotated("x", 22.5, (16, 36, -10)):
        t.box((14, 22, -14), (18, 40, -8), "stick")
    if fast:
        for x in (10, 20):
            with t.rotated("x", -16, (16, 14, 6)):
                t.box((x, 14, 4), (x + 2, 30, 8), "boom_ram")
    else:
        with t.rotated("x", -16, (16, 14, 6)):
            t.box((14, 12, 4), (18, 30, 8), "boom_ram")
    t.box((12, 20, -22), (20, 24, -10), "grab_head")
    t.box((12, 12, -22), (20, 20, -18), "jaw")
    t.box((12, 12, -14), (20, 20, -10), "jaw")
    return m


def models():
    return [handler("inserter"), handler("fast-inserter", True)]
