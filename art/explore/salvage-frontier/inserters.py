"""Inserters: a counterweighted, cranked two-part arm on a turntable.

Authored reaching north (the pickup side). The turret swings with `arm_rot`.
Shoulder at (8, 11, 8); the boom rises 35 degrees to the elbow, the forearm
falls 45 degrees to the hand over the neighbouring tile's centre.
"""
from kit import Model, anim
import painters as P

SHOULDER = (8, 11, 8)
ELBOW = (8, 16.5, 0)


def _model(name):
    m = Model(name, (1, 1), "none", pose={"arm_rot": .12})
    m.attach = {"rest_ext": 1, "hand": {"part": "turret", "pos": [8, 8, -8]}}
    turret = m.part("turret", anim=anim("swing", (8, 0, 8), (0, -1, 0), "arm_rot", scale=360))
    return m, turret


# ---- Wreck: twin scaffold-tube boom, ballast block, scissor tongs ---------------------
def inserter():
    m, t = _model("inserter")
    m.part("base").box((2, 0, 2), (14, 2, 14), P.IRON, up=P.plain("iron", 2) + P.rect(None, None, 10, 10, "iron", 1))
    t.cyl((8, 2, 8), 4, 4, P.sheet("hull", 1), cap=P.plain("hull", 2))      # turntable drum
    t.box((6, 6, 6), (10, 12, 10), P.IRON)                          # king post
    orange = P.brushed("orange", P.sheet("hull", 1), fade=.3, seed=4)
    with t.rotated("x", 35, SHOULDER):
        for x in (5, 9):
            t.box((x, 10, -2), (x + 2, 12, 14), P.tube())           # twin-tube boom; the tail carries the ballast
        t.box((4, 9, 3), (12, 13, 5), P.coupler())
        t.box((4, 9, -3), (12, 13, -1), P.coupler())                # elbow clamp
        t.box((5, 8, 10), (11, 13, 14), orange + P.rect(0, 2, 99, 1, "iron", 1),
              up=P.brushed("orange", fade=.7, seed=2) + P.tier(1, "wreck", None, None, bar=(3, 1), vertical=False))
    with t.rotated("x", -45, ELBOW):
        t.box((7, 15, -11), (9, 18, 0), P.brushed("orange", P.sheet("hull", 1), bare=2, side="left", fade=0, seed=1),
              west=P.brushed("orange", P.sheet("hull", 1), bare=2, side="right", fade=0, seed=1),
              up=P.brushed("orange", P.plain("hull", 2), bare=2, side="bottom", fade=.7, seed=3))
    t.box((6, 7, -10), (10, 10, -6), P.IRON)                        # knuckle
    for x in (6, 9):
        t.box((x, 3, -9), (x + 1, 7, -7), P.plain("zinc", 2))       # tongs
    return m


# ---- Kit: plate boom, bolted elbow cheeks, exposed ram, cast counterweight -------------
def fast_inserter():
    m, t = _model("fast-inserter")
    corners = P.px(1, 1, "iron", 3) + P.px(-2, 1, "iron", 3) + P.px(1, -2, "iron", 3) + P.px(-2, -2, "iron", 3)
    m.part("base").box((2, 0, 2), (14, 2, 14), P.IRON, up=P.plain("iron", 1) + corners)
    orange = P.sheet("orange", 1)
    t.cyl((8, 2, 8), 5, 3, P.rows("iron", [3, 1, 0]), cap=P.plain("iron", 2))      # slew ring
    t.box((5, 5, 5), (11, 10, 11), P.pressed("orange", 6, rib=False),
          up=P.plain("orange", 1) + P.tier(2, "kit", None, None, bar=(1, 2), gap=1))   # motor cover
    with t.rotated("x", 35, SHOULDER):
        t.box((6, 9, -2), (10, 12, 12), orange, up=P.plain("orange", 2), down=P.plain("orange", 0))
        t.box((4, 8, 10), (12, 13, 14), P.sheet("iron", 1), up=P.plain("iron", 2))     # cast counterweight
        for x in (5, 10):
            t.box((x, 8, -4), (x + 1, 12, -1), P.plain("iron", 1) + P.px(None, None, "zinc", 3))    # elbow cheeks and pin
    with t.rotated("x", -18, (8, 5, 4)):
        t.box((7, 5, 3), (9, 14, 5), P.rows("zinc", [3, 3, 3, 3, 1]) + P.rect(0, 5, 2, 4, "iron", 2))   # lift ram
    with t.rotated("x", -45, ELBOW):
        t.box((7, 15, -11), (9, 18, 0), orange, up=P.plain("orange", 2))
    t.box((6, 7, -10), (10, 10, -6), P.IRON)
    for x in (6, 9):
        t.box((x, 4, -10), (x + 1, 7, -6), P.plain("zinc", 2))      # parallel jaws
    return m


def models():
    return [inserter(), fast_inserter()]
