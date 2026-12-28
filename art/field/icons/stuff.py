"""Plates, parts, fuels, eggs and all else that goes along a belt."""
import math
import numpy as np
from .solid import (Part, at, ball, blend, both, box, cut, disc, facing, flat, gear, join, line, lump, path, poly, rect, ring, rod, spun, turn)
from .colours import C

P = lambda f, c, tone=0, **k: Part(f, C[c], tone, **k)     # noqa: E731


def stripes(axis, every, width, tone, off=0):
    i = "xyz".index(axis)
    return lambda p: np.where(((p[i] + off) / every) % 1 < width, tone, 0)


def plate(c, shine=2.2, tone=0, n=3):
    """Rolled plate, stacked, each a little askew."""
    return [at(.03 * (-1) ** i, .17 * i, .04 * (i % 2), turn(0, 5 * (-1) ** i, 0, P(box(.95, .065, .62, .02), c, tone + .4 * i, shine=shine, rough=.8, scale=6))) for i in range(n)]


def rounds(c):
    """Cathode plate, with the two lugs it hung by."""
    return [at(0, .19 * i, 0, [P(box(.7, .07, .62, .03), c, .4 * i, shine=2, rough=1.2, scale=5), *[at(x, 0, -.68, P(box(.14, .07, .16, .02), c, .4 * i)) for x in (-.42, .42)]]) for i in range(3)]


def tread(c):
    """Thick plate, rolled with a pattern of ribs so that a boot holds on it."""
    ribs = lambda p: np.where((p[1] > .09) & (((np.floor(p[0] * 4.4) + np.floor(p[2] * 4.4)) % 2 > 0)) & (np.abs((p[0] * 4.4) % 1 - .5) < .33) & (np.abs((p[2] * 4.4) % 1 - .5) < .22), 2.4, 0)       # noqa: E731
    return [P(box(.95, .11, .66, .02), c, ribs, shine=2), at(.06, -.27, .05, P(box(.95, .11, .66, .02), c, -.6, shine=2))]


def comb(p):
    """The walls of a honeycomb, seen from above."""
    x, z = p[0] * 4.2, p[2] * 4.2
    d = []
    for ox, oz in ((0, 0), (.866, 1.5)):
        u, v = (x + ox) % 1.732 - .866, (z + oz) % 3 - 1.5
        d.append(np.maximum(np.abs(u), .5 * np.abs(u) + .866 * np.abs(v)))
    return (.64 - np.min(d, 0)) / 4.2


def hexa(r):
    return poly(*[(r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for a in range(0, 360, 60)])


def ingot(c, **k):
    """A cast bar: what is rare is cast and not rolled."""
    def f(p):
        lean = (p[1] + .2) * .35
        return np.maximum(np.maximum(np.abs(p[0]) - .8 + lean, np.abs(p[2]) - .34 + lean), np.abs(p[1]) - .2) * .85
    return [P(f, c, **k)]


def coil(c, turns=5, r=.52, t=.085, tail=True):
    """Wire wound up."""
    out = [at(0, (i - turns / 2 + .5) * t * 1.85, 0, P(ring(r + .02 * (i % 2), t), c, shine=2)) for i in range(turns)]
    return out + ([P(path([(r, .1, 0), (r + .25, .0, .25), (r + .1, -.35, .62)], t * .8), c, shine=2)] if tail else [])


def chips(at_, c="blackboard"):
    return [at(x, y, .13, P(box(w, h, .07, .01), c, 1)) for x, y, w, h in at_]


def board(c, things, w=.9, h=.66, pins=True, tracks=True):
    """A circuit board, held up."""
    def lines(p):
        if not tracks:
            return np.where((np.abs(np.sin(p[0] * 5 + 1) * .3 - p[1] - .05) < .05) & (p[2] > .04), 2.5, 0)
        return np.where((np.abs((p[0] * 5.5) % 1 - .5) < .14) & (p[2] > .04), 1.6, 0) + np.where((np.abs((p[1] * 5 + .3) % 1 - .5) < .12) & (p[2] > .04) & (np.sin(p[0] * 9) > .2), 1.6, 0)
    return facing([P(box(w, h, .055, .01), c, lines)] + ([P(both(at(0, -h, 0, box(w * .7, .12, .035)), lambda p: (np.abs((p[0] * 6) % 1 - .5) - .33) / 6), "gold", 1)] if pins else []) + things)


def drum(c, band, top=None, k=1.0):
    """A steel barrel."""
    ribs = [at(0, y, 0, P(ring(.56, .05), c, .5, shine=1)) for y in (-.27, .27)]
    out = [P(rod(.56, .78, soft=.03), c, shine=1.5, rough=.6), *ribs, at(0, .78, 0, P(ring(.55, .055), "steel", 1.5, shine=2)), at(0, -.78, 0, P(ring(.55, .055), "steel", shine=2))]
    if band:
        out.append(P(rod(.575, .21), band, 1))
        out.append(at(0, .775, 0, P(rod(.46, .02), band, .5)))
    else:
        out.append(at(.2, .8, .2, P(rod(.12, .05), "steel", 1)))
    return out


BOLT = lambda r=.1, h=.1: P(rod(r, h, soft=.02), "steel", 1, shine=2)       # noqa: E731


def heap(c, n, r, seed, size=.3, up=.5, **k):
    g = np.random.default_rng(seed)
    out = []
    for i in range(n):
        a, d = i * 2.4, r * math.sqrt((i + .5) / n)
        s = size * (.8 + .5 * g.random())
        out.append(at(d * math.cos(a), up * (1 - (d / r) ** 1.5) * .8, d * math.sin(a), turn(*(360 * g.random(3)), P(lump(s, seed * 31 + i, .3), c, .8 * (g.random() - .5), **k))))
    return out


def item_iron_gear_wheel():
    return facing([P(flat(gear(.95, 9, .27, .30), .17, .02), "ironplate", .5, shine=2.4), P(cut(rod(.46, .235, "z"), rod(.27, .5, "z")), "ironplate", -.8, shine=2)], 24, -6)


THINGS = {
    "iron-plate": lambda: plate("ironplate", 1.5), "copper-plate": lambda: rounds("copperplate"), "steel-plate": lambda: tread("steelplate"),
    "tungsten-plate": lambda: [at(x, y, z, turn(0, 90, 0, ingot("tungsten", shine=2.5, rough=.8))) for x, y, z in ((-.42, 0, 0), (.42, 0, 0), (0, .42, 0))],
    "lithium-plate": lambda: [at(0, .2 * i, 0, P(box(.8, .08, .55, .03), "lithium", .3 * i, shine=1, rough=1)) for i in range(3)] + [at(.1, .2, 0, P(box(.2, .3, .575, .02), "ammonia", 0))],
    "holmium-plate": lambda: [at(.05 * (i % 2), .17 * i, 0, turn(0, 8 * i, 0, turn(-90, 0, 0, P(flat(hexa(.85), .07, .02), "holmium", .4 * i, shine=3)))) for i in range(3)],
    "iron-gear-wheel": item_iron_gear_wheel,
    "iron-stick": lambda: [at(0, y, x, turn(0, 0, 90, P(rod(.09, .98, soft=.02), "ironplate", .8, shine=3))) for x, y in ((-.24, 0), (0, 0), (.24, 0), (-.12, .17), (.12, .17))],
    "copper-cable": lambda: coil("wire"),
    # one-sided board with loose parts; a board of many layers with chips; a ceramic case with a gold lid
    "electronic-circuit": lambda: board("pertinax", [at(-.4, .28, .12, P(rod(.1, .24, "x"), "sand", 2)), at(-.4, .28, .12, P(rod(.107, .05, "x"), "red", 1)), at(-.42, -.18, .16, P(rod(.17, .14, "z"), "bluelight", -1, shine=2)), at(.36, .22, .14, P(box(.22, .22, .09, .02), "blackboard", 1)), at(.3, -.26, .12, P(ring(.15, .075, "z"), "wire", 1, shine=2))], tracks=False),
    "advanced-circuit": lambda: board("board", [*chips([(0, .06, .36, .32)]), at(0, .06, .22, P(box(.2, .17, .02), "blackboard", 3)), *[at(x, y, .16, P(rod(.1, .13, "z"), "alu", 2, shine=2)) for x, y in ((-.66, .42), (-.66, .1), (.66, .42), (.66, .1), (.66, -.22))], at(-.62, -.3, .1, P(rod(.09, .18, "x"), "hazard"))]),
    "processing-unit": lambda: facing([P(box(.84, .84, .09, .02), "ceramic", 1.2, shine=1), *[at(0, y, -.02, P(both(box(.78, .06, .2), lambda p: (np.abs((p[0] * 5) % 1 - .5) - .27) / 5), "gold", 1)) for y in (-.88, .88)], *[at(x, 0, -.02, P(both(box(.06, .78, .2), lambda p: (np.abs((p[1] * 5) % 1 - .5) - .27) / 5), "gold", 1)) for x in (-.88, .88)], at(0, 0, .12, P(box(.5, .5, .05, .02), "gold", 1.6, shine=3)), at(-.66, .66, .1, P(box(.07, .07, .03), "paper", 2))], 20, -6),
    "quantum-processor": lambda: [P(box(.8, .08, .8, .02), "blackboard", 1), at(0, .14, 0, P(box(.62, .07, .62, .02), "gold", 1, shine=3)), at(0, .33, 0, P(rod(.38, .14), "gold", .5, shine=3)), at(0, .62, 0, P(rod(.24, .2), "copperplate", 1, shine=3)), at(0, .92, 0, P(ball(.2), "bluelight", glow=1.5))],
    "battery": lambda: [P(box(.46, .6, .34, .04), "blackboard", 1), at(0, .28, 0, P(box(.475, .14, .355, .03), "red", 1)), *[at(x, .68, 0, P(rod(.1, .1), "lead", 2.5, shine=2)) for x in (-.24, .24)], at(0, -.2, 0, P(box(.47, .1, .35), "hazard", .5))],
    "supercapacitor": lambda: turn(0, 20, -28, [P(rod(.42, .72, soft=.05), "navy", 1, shine=2.5), at(0, .5, 0, P(rod(.435, .1), "alu", 2, shine=2)), at(0, .74, 0, P(rod(.34, .03), "blackboard")), *[at(x, .85, 0, P(rod(.07, .14), "alu", 2, shine=2)) for x in (-.17, .17)]]),
    "superconductor": lambda: [at(0, .13 * i, 0, P(ring(.6, .1), "holmium" if i % 2 else "blackboard", 1, shine=2)) for i in range(-2, 3)] + [P(rod(.34, .5), "alu", 1.5, shine=2), P(path([(.6, .1, 0), (.95, .1, .2), (.95, -.4, .5)], .09), "holmium", 1)],
    "engine-unit": lambda: [P(box(.7, .3, .42, .04), "iron", 2, shine=1), *[at(x, .42, 0, P(box(.18, .2, .3, .03), "ironplate", .5, shine=1.5)) for x in (-.46, 0, .46)], *[at(x, .68, 0, P(rod(.09, .1), "copperplate", 1)) for x in (-.46, 0, .46)], at(.1, -.05, .5, P(flat(gear(.3, 8, .1, .09), .07), "steelplate", shine=2)), at(-.55, -.05, .48, P(rod(.16, .1, "z"), "rust", 2))],
    "electric-engine-unit": lambda: [turn(0, 0, 90, P(rod(.5, .62, soft=.04), "teal", 1.2, shine=1.5)), *[turn(a, 0, 0, at(0, .52, 0, P(box(.5, .05, .04), "teal", 2))) for a in range(-60, 121, 30)], at(.68, 0, 0, P(rod(.42, .09, "x"), "ironplate", shine=2)), at(.92, 0, 0, P(rod(.1, .25, "x"), "steelplate", 1, shine=3)), at(0, -.52, 0, P(box(.5, .08, .4), "iron", 1)), at(-.1, .56, .1, P(box(.2, .12, .18, .02), "iron", 2))],
    "flying-robot-frame": lambda: [P(rod(.36, .13, soft=.04), "alu", 1.5, shine=2), at(0, .16, 0, P(ball(.24, 1, .6, 1), "blackboard", 1)), *[P(line((0, 0, 0), (.72 * a, .05, .72 * b), .07), "iron", 2) for a, b in ((1, 1), (1, -1), (-1, 1), (-1, -1))], *[at(.72 * a, .1, .72 * b, P(ring(.3, .055), "steelplate", 1, shine=2)) for a, b in ((1, 1), (1, -1), (-1, 1), (-1, -1))], *[at(.72 * a, .1, .72 * b, P(rod(.09, .08), "copperplate", 1)) for a, b in ((1, 1), (1, -1), (-1, 1), (-1, -1))]],
    "low-density-structure": lambda: [at(0, -.3, 0, P(box(.9, .045, .66), "foil", 1, shine=2)), at(0, -.02, 0, P(both(box(.86, .24, .62), comb), "alu", .5)), at(-.42, .27, 0, P(box(.48, .045, .66), "foil", .6, shine=2))],
    "plastic-bar": lambda: [at(x, y, 0, turn(0, 0, 0, P(box(.24, .11, .85, .05), "plastic", .8 + y, shine=2))) for x, y in ((-.56, 0), (0, 0), (.56, 0), (-.28, .24), (.28, .24))],
    "sulfur": lambda: heap("sulphur", 9, .62, 5, .34, rough=1),
    "carbon": lambda: [at(x, y, z, turn(-90, 0, 0, P(cut(flat(hexa(.42), .3, .02), rod(.13, 1, "z")), "carbon", t, shine=4))) for x, y, z, t in ((-.42, 0, .3, 0), (.42, 0, .22, .4), (0, 0, -.46, .2), (.02, .6, .0, .8))],
    "explosives": lambda: [*[at(x, y, 0, P(rod(.2, .72, "z"), "red", .8, shine=1)) for x, y in ((-.42, 0), (0, 0), (.42, 0), (-.21, .35), (.21, .35))], at(0, .12, .1, P(cut(box(.67, .44, .1, .15), box(.6, .4, .3, .1)), "paper")), P(path([(-.21, .35, .7), (-.1, .7, .85), (.25, .75, .8)], .05), "paper", -1)],
    "solid-fuel": lambda: [at(x, y, z, turn(0, a, 0, P(box(.42, .2, .3, .14), "tarcoke", lambda p: np.where(np.abs(p[0]) < .07, -1.8, .4), shine=2))) for x, y, z, a in ((-.44, 0, .22, 8), (.46, 0, .12, -6), (0, 0, -.5, 4), (.02, .38, .02, 24))],
    "rocket-fuel": lambda: [P(rod(.44, .62, soft=.04), "white", .5, shine=1.5), at(0, .2, 0, P(rod(.45, .12), "red", 1)), at(0, .66, 0, P(rod(.3, .12, soft=.03), "steel", 1, shine=2)), at(0, .84, 0, P(ring(.2, .05, "z"), "steel", 1)), at(0, -.62, 0, P(rod(.46, .05), "steel", shine=2))],
    "nuclear-fuel": lambda: [P(rod(.44, .62, soft=.04), "white", .5, shine=1.5), at(0, .2, 0, P(rod(.45, .16), "glow", 0, glow=.6)), at(0, .66, 0, P(rod(.3, .12, soft=.03), "steel", 1, shine=2)), at(0, .84, 0, P(ring(.2, .05, "z"), "steel", 1)), at(0, -.62, 0, P(rod(.46, .05), "uranium", 1))],
    "wood": lambda: [at(0, y, x, turn(0, 0, 90, [P(rod(.24, .8), "bark", 1, rough=2.5), P(rod(.205, .815), "wood", lambda p: np.where(np.abs(np.hypot(p[0], p[2]) * 9 % 1 - .5) < .25, -1.6, 1))])) for x, y in ((-.26, 0), (.26, 0), (0, .42))],
    "ice": lambda: [at(-.25, 0, .1, turn(0, 20, 0, P(box(.5, .42, .45, .03), "icechunk", 1, shine=4, rough=1))), at(.5, -.15, .3, turn(0, 50, 8, P(box(.28, .28, .28, .03), "icechunk", .5, shine=4))), at(.35, -.05, -.4, P(box(.36, .36, .3, .03), "icechunk", shine=3))],
    "rocket-part": lambda: [P(cut(rod(.62, .5), rod(.52, 2)), "white", .4, shine=2), *[at(0, y, 0, P(cut(rod(.67, .07), rod(.52, 2)), "alu", 1, shine=2)) for y in (-.45, .45)], *[at(.6 * math.cos(a), .45, .6 * math.sin(a), P(rod(.05, .1), "steelplate", 1)) for a in np.arange(0, 6.2, .7)], at(0, -.05, 0, P(both(cut(rod(.63, .14), rod(.52, 2)), lambda p: -p[2] - .1), "red", 1)), P(rod(.5, .3), "blackboard", -1)],
    "missing": lambda: [P(box(.7, .5, .55, .03), "crate", .6, rough=1), *[at(0, y, 0, P(box(.74, .06, .59, .02), "timber", 1.5)) for y in (-.42, .42)], at(0, 0, .56, P(box(.34, .2, .03), "paper", 0))],
    "barrel": lambda: drum("steel", None),
    "uranium-235": lambda: [at(0, 0, 0, P(rod(.5, .16, soft=.03), "glow", 0, glow=.7)), at(-.1, .3, .05, P(rod(.36, .12, soft=.03), "glow", 1, glow=1.2)), at(0, -.24, 0, P(rod(.72, .08), "lead", 1.5, shine=1.5)), at(0, -.12, 0, P(cut(rod(.72, .1), rod(.6, .3)), "lead", 2, shine=1.5))],
    "uranium-238": lambda: [at(0, 0, 0, P(rod(.5, .16, soft=.03), "uranium", 1.5, shine=2)), at(-.1, .3, .05, P(rod(.36, .12, soft=.03), "uranium", 2, shine=2)), at(0, -.24, 0, P(rod(.72, .08), "lead", 1.5, shine=1.5)), at(0, -.12, 0, P(cut(rod(.72, .1), rod(.6, .3)), "lead", 2, shine=1.5))],
    "uranium-fuel-cell": lambda: cell("glow", .8), "depleted-uranium-fuel-cell": lambda: cell("graphite", 0),
    "fusion-power-cell": lambda: [turn(0, 0, 90, P(rod(.4, .62, soft=.04), "enamel", 1, shine=2)), turn(0, 0, 90, P(rod(.41, .2), "plasma", 1, glow=1)), *[at(x, 0, 0, P(rod(.47, .1, "x"), "copperplate", 1, shine=2)) for x in (-.62, .62, -.24, .24)], at(.85, 0, 0, P(rod(.16, .14, "x"), "steel", 1))],
    "metallic-asteroid-chunk": lambda: [P(lump(.85, 3, .3, 12), "metalchunk", rough=1.5, scale=7, shine=2), at(.35, .45, .4, P(lump(.3, 8), "ironplate", 1, shine=3))],
    "carbonic-asteroid-chunk": lambda: [P(cut(lump(.85, 14, .3, 12), at(.32, .5, .42, ball(.26)), at(-.35, .1, .72, ball(.2)), at(.72, -.15, .2, ball(.2))), "carbchunk", rough=2.2, scale=6, shine=2.5)],
    "oxide-asteroid-chunk": lambda: [P(lump(.85, 21, .3, 9), "icechunk", rough=1.2, scale=5, shine=3)],
    "promethium-asteroid-chunk": lambda: [P(lump(.85, 9, .34, 11), "promchunk", lambda p: np.where(np.sin(p[0] * 7 + p[1] * 4) + np.sin(p[2] * 8) > 1.1, 2.5, 0), rough=1.2, shine=2)],
    "holmium-ore": lambda: heap("holmore", 6, .5, 23, .42, shine=2, rough=1.5),
    "tungsten-carbide": lambda: facing([at(x, y, z, turn(0, 0, a, P(cut(flat(poly((0, .62), (-.54, -.31), (.54, -.31)), .14, .02), rod(.14, 1, "z")), t, 1, shine=3.5))) for x, y, z, a, t in ((-.3, .2, 0, 0, "carbide"), (.42, -.2, .2, 24, "gold"))], 20, -8),
    "lithium": lambda: heap("lithium", 6, .5, 31, .4, shine=2, rough=1),
    "carbon-fiber": lambda: [at(0, 0, 0, turn(0, 0, 90, P(rod(.46, .62), "blackboard", lambda p: np.where((np.floor(p[1] * 9) + np.floor(np.arctan2(p[0], p[2]) * 5)) % 2 > 0, 2.6, .4), shine=2))), *[at(x, 0, 0, P(rod(.56, .05, "x"), "paper", -1)) for x in (-.66, .66)], at(.1, -.38, .5, turn(0, 0, 0, P(box(.5, .03, .4), "blackboard", lambda p: np.where((np.floor(p[0] * 9) + np.floor(p[2] * 9)) % 2 > 0, 2.6, .4))))],
}


def cell(c, glow):
    """A fuel assembly: rods in a square frame."""
    rods = [at(.24 * i, 0, .24 * j, P(rod(.095, .72), c, .5, glow=glow, shine=1.5)) for i in (-1, 0, 1) for j in (-1, 0, 1)]
    return rods + [at(0, y, 0, P(box(.42, .07, .42, .02), "steelplate", .5, shine=2)) for y in (-.74, 0, .74)] + [at(0, .92, 0, P(ring(.16, .05, "z"), "steelplate", 1))]
