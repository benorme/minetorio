"""Liquids in a glass beaker, gases in a steel bottle, melts in a crucible; and the barrels. A fluid has one colour everywhere."""
import numpy as np
from .solid import Part, at, ball, box, cut, line, path, ring, rod, turn, both
from .colours import C
from .stuff import P, drum, heap


def beaker(c, high=.62, tone=0, glow=0, more=()):
    """A laboratory beaker, `high` full."""
    top = -.78 + 1.45 * high
    marks = lambda p: np.where((np.abs(p[1] * 4.2 % 1 - .5) < .13) & (p[0] - p[2] > -.25) & (p[0] - p[2] < .18), 2.2, 0) + np.where((p[0] - p[2] < -.62), 1.6, 0)     # noqa: E731
    return [at(0, (top - .78) / 2, 0, P(rod(.6, (top + .78) / 2, soft=.05), c, lambda p: tone + marks(p), glow=glow, shine=2)), at(0, top, 0, P(rod(.58, .02), c, 1.3 + tone, glow=glow)),
            at(0, (top + .72) / 2, 0, P(cut(rod(.6, (.72 - top) / 2), rod(.53, 1)), "clear", lambda p: np.where(p[0] - p[2] < -.6, 1.5, -.4))), at(0, .72, 0, P(ring(.6, .06), "clear", 1.5, shine=3)), at(0, -.8, 0, P(rod(.62, .05), "clear", .3)), *more]


def bottle(c, more=()):
    """A gas bottle, its shoulder painted for what is in it."""
    return [at(0, -.2, 0, P(rod(.4, .68, soft=.03), "steel", 0, shine=2, rough=.5)), at(0, .3, 0, P(rod(.412, .2), c, .8, shine=1)), at(0, .5, 0, P(ball(.405, 1, .85, 1), c, .8, shine=2)),
            at(0, .9, 0, P(rod(.11, .12), "brass", 1, shine=2)), at(0, 1.05, 0, P(ring(.17, .055), "iron", 2)), at(.18, .88, .0, P(rod(.07, .12, "x"), "brass", 1)), at(0, -.86, 0, P(rod(.43, .06), "iron", 1)), *more]


def crucible(c, pot="graphite", skin=None):
    body = lambda p: np.maximum(np.maximum(np.hypot(p[0], p[2]) - .62 - .16 * p[1], np.abs(p[1]) - .55), .45 - np.hypot(p[0], p[2]) + (p[1] < .25) * 9 * 0 - np.where(p[1] < .28, 1, 0)) * .8      # noqa: E731
    return [P(body, pot, 1.5, rough=1.2), at(0, .3, 0, P(rod(.56, .08), c, lambda p: np.where(np.sin(p[0] * 9 + 1) * np.sin(p[2] * 8) > (.35 if skin else .8), -3.5 if skin else 1.5, .8), glow=.6)),
            at(0, .56, 0, P(ring(.70, .055), pot, 2.5)), at(0, 0, 0, P(cut(rod(.70, .09), rod(.5, 1)), "steel", 0, shine=2)), *[at(s * .74, 0, -s * .0, P(rod(.09, .16, "x"), "steel", 1, shine=2)) for s in (-1, 1)],
            P(line((.36, .52, .5), (.44, .1, .62), .075), c, 1, glow=1), P(line((.44, .1, .62), (.44, -.2, .6), .06), c, .5, glow=.6)]


def ball_tank(c):
    return [P(ball(.7), c, .3, shine=3), turn(0, 0, 0, P(ring(.70, .07), "alu", 1.5, shine=2)), at(0, .74, 0, P(rod(.16, .1), "steel", 1, shine=2)), at(0, .9, 0, P(ring(.15, .05), "iron", 1.5)),
            *[P(line((.5 * a, -.3, .5 * b), (.62 * a, -.92, .62 * b), .07), "iron", 2) for a, b in ((1, 1), (1, -1), (-1, 1))], at(0, -.02, 0, P(cut(rod(.72, .02), rod(.3, 1)), "blackboard"))]


def puff():
    return [at(x, y, z, P(ball(r), "steam", -.3 + y, glow=0)) for x, y, z, r in ((-.42, -.1, .1, .36), (.42, -.05, -.05, .38), (0, .1, .1, .48), (-.2, .5, 0, .34), (.3, .58, .1, .27), (.0, .86, 0, .2))] + [at(0, -.62, 0, P(rod(.3, .2), "steel", 0, shine=2)), at(0, -.44, 0, P(ring(.3, .07), "steel", 1))]


def plasma():
    return [P(ring(.62, .23), "plasma", .8, glow=1), P(cut(ring(.62, .27), box(.52, 1, 2), box(2, 1, .52)) if False else both(ring(.62, .34), lambda p: np.abs((np.arctan2(p[2], p[0]) * 8 / 6.2832) % 1 - .5) - .17), "steel", .5, shine=2)]


FLUIDS = {
    "water": lambda: beaker("water", .72), "crude-oil": lambda: beaker("crude", .6, .6), "heavy-oil": lambda: beaker("heavy", .55), "light-oil": lambda: beaker("light", .62), "sulfuric-acid": lambda: beaker("acid", .5),
    "lubricant": lambda: beaker("lube", .5), "ammoniacal-solution": lambda: beaker("ammonsol", .66, 0, 0, [at(x, .24, z, turn(8, a, 6, P(box(.17, .13, .17, .02), "icechunk", 1, shine=3))) for x, z, a in ((-.2, .15, 20), (.22, .05, 50))]), "holmium-solution": lambda: beaker("holsol", .55),
    "electrolyte": lambda: beaker("electrolyte", .6, 0, .3, [at(x, .75, 0, P(rod(.07, .5), "copperplate", 1, shine=2)) for x in (-.2, .22)]), "lithium-brine": lambda: beaker("oxidizer", .55, .6, 0, [at(0, -.62, 0, P(rod(.61, .13), "lithium", 1))]),
    "fluoroketone-cold": lambda: flask("cold"), "fluoroketone-hot": lambda: flask("hot"),
    "steam": puff, "petroleum-gas": lambda: bottle("petgas"), "ammonia": lambda: bottle("ammonia"), "fluorine": lambda: bottle("fluorine"),
    "lava": lambda: crucible("lava", "stone", True), "molten-iron": lambda: crucible("moltiron", "graphite"), "molten-copper": lambda: crucible("moltcopper", "porcelain"),
    "thruster-fuel": lambda: ball_tank("fuel"), "thruster-oxidizer": lambda: ball_tank("oxidizer"), "fusion-plasma": plasma}


def flask(c):
    """A vacuum flask: steel, with the coolant at its brim."""
    return [at(0, -.1, 0, P(rod(.52, .7, soft=.06), "stainless", .5, shine=3)), at(0, .1, 0, P(rod(.535, .2), c, 1)), at(0, .62, 0, P(cut(rod(.46, .12), rod(.36, 1)), "stainless", 1.5, shine=3)), at(0, .66, 0, P(rod(.38, .06), c, 2, glow=.5)),
            P(path([(.5, .35, -.1), (.86, .3, -.14), (.86, -.35, -.14), (.5, -.4, -.1)], .07), "iron", 2)]


BARRELS = {"water": "water", "sulfuric-acid": "acid", "crude-oil": "crude", "heavy-oil": "heavy", "light-oil": "light", "petroleum-gas": "petgas", "lubricant": "lube", "fluoroketone-cold": "cold", "fluoroketone-hot": "hot"}
THINGS = {**FLUIDS, **{k + "-barrel": (lambda c=c: drum("iron", c)) for k, c in BARRELS.items()}}
