"""What grows, crawls or rots, seeds, and what is dug up; and the tools and plans that are held in the hand."""
import math
import numpy as np
from .solid import at, ball, blend, both, box, cut, disc, facing, flat, line, lump, path, poly, rect, ring, rod, spun, turn
from .stuff import P, heap, coil
from .lab import S, LEAF


def dish(c, what, tone=0):
    """A shallow steel dish with something in it."""
    return [P(cut(at(0, .25, 0, ball(.92, 1, .62, 1)), at(0, .34, 0, ball(.84, 1, .6, 1)), at(0, .85, 0, box(2, .6, 2))), "stainless", 0, shine=2), at(0, .24, 0, P(ring(.9, .045), "stainless", 1.5, shine=2)), at(0, -.33, 0, P(rod(.36, .06), "stainless", -1)), *what]


def fingers():
    """The hand of a banana that ripens copper-red and stands upright."""
    out = []
    for i, a in enumerate((-58, -29, 0, 29, 58)):
        x = math.sin(math.radians(a))
        out.append(P(path([(x * .28, -.62, .02 * i), (x * .72, -.1, .12 + .02 * i), (x * .86, .4, .05), (x * .74, .78, -.02)], .135), "banana", .2 + 1.0 * (i % 2), shine=1.5))
    return facing(out + [P(line((0, -.62, 0), (0, -1.0, 0), .16, .11), "leaf", 1), *[at(math.sin(math.radians(a)) * .74, .92, 0, P(ball(.07), "bark", 0)) for a in (-58, -29, 0, 29, 58)]], 10, -14)


def pears():
    """Fruit of the prickly pear, on a piece of its pad."""
    dots = lambda p: np.where((np.abs(p[0] * 5 % 1 - .5) < .14) & (np.abs(p[1] * 5 % 1 - .5) < .14), 3, .5)       # noqa: E731
    return facing([at(0, -.5, 0, P(ball(.62, 1.1, .66, .3), "padgreen", dots, shine=1)), *[turn(0, 0, r, at(0, .46, 0, [P(ball(.33, .86, 1.2, .86), "fig", dots, shine=1.5), at(0, .37, 0, P(rod(.17, .05), "fig", -2.5))])) for r in (-46, 0, 46)]], 14, -12)


def cone():
    s = lambda p: np.where((np.floor(p[1] * 6) + np.floor((np.arctan2(p[0], p[2]) / math.tau + .5) * 9 + .5 * (np.floor(p[1] * 6) % 2))) % 2 > 0, 1.8, -1)      # noqa: E731
    return [at(-.12, .1, 0, turn(0, 0, 10, P(spun(lambda r, y: np.maximum(r - .5 * np.sqrt(np.clip(1 - ((y + .15) / .85) ** 2, 0, 1)) * (1 - .25 * y), np.abs(y + .05) - .8) * .6), "cone", s))), at(.5, -.55, .45, turn(0, 60, 0, [P(ball(.15, 1.5, .8, 1), "bark", 1), at(.36, .04, 0, P(ball(.24, 1.6, .25, .9), "paper", 0))]))]


def bulbs(c, eye):
    """Suckers for planting, their roots still pale."""
    return [at(x, -.1, z, turn(0, 0, r, [P(blend(.1, ball(.34, 1, .9, 1), line((0, .1, 0), (0, .62, 0), .15, .06)), c, 0, rough=1.5, shine=1), P(line((0, .55, 0), (.04, .92, 0), .09, .02), eye, 1), *[P(line((.1 * k, -.26, .05), (.2 * k, -.52, .1), .04, .02), "paper", 0) for k in (-1, 0, 1)]])) for x, z, r in ((-.36, .2, 10), (.38, -.1, -12))]


def seeds(c, shell):
    """Black seeds spilt from a split fruit."""
    return [at(-.2, -.1, -.1, turn(0, 45, -20, P(cut(ball(.6, .85, 1.1, .85), at(.0, .0, .55, ball(.62))), shell, 1, shine=1))), *[at(x, y, z, turn(0, a, 0, P(ball(.17, 1.3, .7, 1), c, 1.5, shine=3))) for x, y, z, a in ((-.1, -.3, .5, 20), (.25, -.45, .55, 70), (.55, -.5, .2, 10), (.1, -.52, .85, 120), (.62, -.55, .62, 40), (-.22, .02, .38, 80))]]


def fish():
    """From the side: a carp."""
    side = lambda x, y: np.hypot(x / 1.0, (y - .02) / (.40 - .10 * x)) - .84        # noqa: E731
    body = lambda p: np.maximum(side(p[0], p[1]) * .3, np.abs(p[2]) - .24 * np.clip(1 - side(p[0], p[1]) - .84, 0, 1) ** .5 * 1.6 - .02) * .7      # noqa: E731
    return facing([P(body, "fish", lambda p: np.where(p[1] < -.12, 2.2, 0) + np.where((np.abs(p[0] * 5.5 % 1 - .5) < .16) & (p[0] < .35) & (p[1] > -.12), -.9, .6) + np.where(np.abs(p[0] - .46 + .5 * p[1] ** 2) < .03, -2.4, 0), shine=1.5),
                   P(flat(poly((-.72, .04), (-1.18, .42), (-1.06, .02), (-1.18, -.4), (-.72, -.08)), .035), "fish", -.6), P(flat(poly((.3, .30), (-.02, .56), (-.42, .42), (-.4, .24)), .03), "fish", -1), P(flat(poly((.1, -.3), (-.1, -.5), (-.24, -.27)), .03), "fish", -1),
                   at(.62, .09, .15, P(ball(.075), "ink", -3)), at(.62, .1, .16, P(ball(.03), "paper", 3))], 8, -14, 12)


def eggs(c, spots, n=3, tall=1.25):
    g = lambda p: np.where(np.sin(p[0] * 13 + 2) * np.sin(p[1] * 11) * np.sin(p[2] * 12 + 1) > .35, spots, .5)       # noqa: E731
    return [at(x, y, z, turn(0, 0, r, P(ball(.4, .9, tall, .9), c, g, shine=2))) for x, y, z, r in ((-.36, -.1, .22, 8), (.38, -.14, .08, -10), (.02, 0, -.42, 0))[:n]]


def colony(c, plate="paper"):
    """A culture in a glass dish."""
    r = np.random.default_rng(4)
    spots = [at(.55 * a * math.cos(t), .12, .55 * a * math.sin(t), P(ball(.10 + .12 * q, 1, .5, 1), c, .5, shine=1.5)) for a, t, q in zip(np.sqrt(r.random(11)), r.random(11) * 6.28, r.random(11))]
    return [P(rod(.86, .1), "clear", -.6), at(0, .06, 0, P(rod(.78, .06), plate, 0)), at(0, .12, 0, P(ring(.84, .055), "clear", 1.5, shine=2)), *spots]


def tin(c, sign):
    return [P(rod(.52, .56, soft=.03), "stainless", .5, shine=2), P(rod(.53, .4), c, .8), *[at(0, y, 0, P(ring(.52, .045), "stainless", 1, shine=2)) for y in (-.56, .56)], turn(0, 45, 0, at(0, 0, .52, sign))]


def sack(c, grain):
    """An open sack, its mouth rolled down, full to the brim."""
    return [at(0, -.2, 0, P(blend(.12, rod(.54, .5, soft=.14), at(0, -.3, 0, rod(.62, .2, soft=.14))), c, .6, rough=1.6)), at(0, .34, 0, P(ring(.5, .12), c, 1.6)), at(0, .3, 0, P(ball(.46, 1, .5, 1), grain, .5, rough=4, scale=9))]


def sheet(c, sign, fold=True):
    """A folded plan."""
    out = [P(box(.72, .86, .03), c, lambda p: np.where((np.abs(p[0] * 3 % 1 - .5) < .07) | (np.abs(p[1] * 3 % 1 - .5) < .07), 1.4, 0)), at(0, 0, .05, sign)]
    if fold:
        out += [at(.72, 0, .05, P(rod(.09, .86), c, 1)), at(-.72, 0, .05, P(rod(.09, .86), c, 1))]
    return facing(out, 16, -8, -6)


PLAN = lambda x, y: np.min([np.abs(rect(.42, .3)(x, y + .12)) - .035, np.maximum(np.abs(x) - .035, np.abs(y + .12) - .3), np.abs(rect(.16, .12)(x - .2, y - .38)) - .03], 0)      # noqa: E731
CROSS_ = lambda x, y: np.minimum(rect(.46, .085)((x + y) * .7071, (x - y) * .7071), rect(.085, .46)((x + y) * .7071, (x - y) * .7071))       # noqa: E731
ARROW_UP = poly((-.13, -.46), (-.13, .04), (-.36, .04), (0, .48), (.36, .04), (.13, .04), (.13, -.46))


def spool(c):
    return [turn(0, 0, 90, [P(rod(.44, .42), c, lambda p: np.where((p[1] * 6.5) % 1 < .3, -1.6, .8), shine=1.5), *[at(0, y, 0, P(rod(.66, .06), "timber", 2)) for y in (-.48, .48)]]), P(path([(.1, -.42, .1), (.2, -.62, .45), (.6, -.62, .6)], .07), c, 1.5)]


def ore(c, n, size, seed, flatness=(1, 1, 1), planes=9, rough=.3, spread=.52, **k):
    g = np.random.default_rng(seed)
    out = []
    for i in range(n):
        a, d = i * 2.4 + 1, spread * math.sqrt((i + .4) / n)
        out.append(at(d * math.cos(a), .34 * (1 - (d / spread) ** 1.4), d * math.sin(a), turn(*(50 * (g.random(3) - .5) + (0, 360 * g.random(), 0)), P(lump(size * (.85 + .4 * g.random()), seed * 17 + i, rough, planes, *flatness), c if isinstance(c, str) else c[i % len(c)], .9 * (g.random() - .5), **k))))
    return out


def cubes(c, n, s, seed, skew=0, **k):
    g = np.random.default_rng(seed)
    lean = lambda f: (lambda p: f(np.array((p[0] - skew * p[1], p[1], p[2]))) * .85)      # noqa: E731
    return [at(d * math.cos(a), .3 * (1 - d / .55), d * math.sin(a), turn(30 * (g.random() - .5), 90 * g.random(), 30 * (g.random() - .5), P(lean(box(*(s * (.75 + .5 * g.random(3))), .015)), c, 1.4 * (g.random() - .5), **k)))
            for i in range(n) for a, d in ((i * 2.4, .56 * math.sqrt((i + .3) / n)),)]


def blades(c, bed):
    return [at(0, -.2, 0, P(lump(.62, 5, .3, 9, 1.1, .5, 1.1), bed, 0, rough=1.2, shine=1)), *[turn(0, a, 0, turn(0, 0, r, at(0, .35, 0, P(box(.13, .55, .045, .01), c, 1, shine=4)))) for a, r in ((20, 0), (70, 24), (140, 28), (215, 20), (290, 30), (330, -14))]]


def junk():
    return [at(0, -.32, 0, P(lump(.7, 6, .3, 9, 1.1, .35, 1.1), "rust", 0, rough=2)), at(-.25, .05, .3, turn(60, 20, 0, P(flat(lambda x, y: np.maximum(np.abs(np.hypot(x, y) - .3) - .1 - .04 * np.sign(np.cos(8 * np.arctan2(y, x))), -9), .07), "ironplate", 0))), at(.35, .1, 0, turn(20, 30, 40, P(box(.4, .04, .28), "steelplate", -.5, rough=1.5))),
            P(line((-.6, -.1, -.1), (.3, .55, -.35), .07), "rust", 1.5), P(path([(.1, .05, .5), (.4, .1, .6), (.65, -.15, .4), (.4, -.2, .7)], .045), "wire", 1.5), at(-.1, .3, -.25, turn(0, 10, 0, P(box(.24, .2, .2, .02), "olive", 0, rough=1.5)))]


THINGS = {
    # Nauvis and Gleba
    "raw-fish": fish, "yumako": fingers, "jellynut": pears, "yumako-mash": lambda: dish("stainless", [at(0, .2, 0, P(blend(.1, ball(.7, 1, .3, 1), at(.2, .1, .1, ball(.35, 1, .6, 1)), at(-.25, .08, -.1, ball(.3, 1, .6, 1))), "pulp", 0, rough=2, shine=2))]),
    "jelly": lambda: dish("stainless", [at(0, .28, 0, turn(0, 20, 0, P(box(.44, .24, .38, .1), "fig", 1, shine=5)))]), "bioflux": lambda: tin("leather", S(LEAF, "flux", 2)), "nutrients": lambda: sack("canvas", "nutrient"),
    "spoilage": lambda: heap("rot", 9, .62, 8, .36, rough=3), "biter-egg": lambda: eggs("egg", -2.5), "pentapod-egg": lambda: [at(0, 0, 0, P(ball(.62, 1, 1.05, 1), "pentegg", lambda p: np.where(np.abs(np.sin(np.arctan2(p[0], p[2]) * 2.5)) < .22, -2.2, .5), shine=4)), *[turn(0, a, 0, P(path([(.3, -.62, 0), (.75, -.5, 0), (.95, -.78, 0)], .08), "vein", 0)) for a in range(10, 360, 72)]],
    "iron-bacteria": lambda: colony("rust"), "copper-bacteria": lambda: colony("teal"),
    "tree-seed": cone, "yumako-seed": lambda: bulbs("bark", "leaf"), "jellynut-seed": lambda: seeds("blackboard", "fig"),
    # dug up
    "iron-ore": lambda: [at(x, y, z, turn(r, a, 0, P(both(box(.6, .3, .5), lump(.72, k, .28, 10, 1, .62, .9)), "ironstone", lambda p: np.where(np.abs(p[1] * 5.5 % 1 - .5) < .26, 0, 3.5), rough=1.2, shine=1.5))) for x, y, z, a, r, k in ((-.36, -.1, .26, 30, 6, 3), (.42, -.14, -.08, 80, -8, 7), (.02, .3, -.1, 10, 14, 11))], "copper-ore": lambda: [at(x, y, z, P(ball(r), "copperplate" if i % 3 else "teal", -.6 + .3 * (i % 2), rough=2.5, scale=7, shine=1.5)) for i, (x, y, z, r) in enumerate(((-.4, -.1, .2, .36), (.36, -.12, .3, .34), (.1, -.08, -.4, .36), (-.05, .32, .05, .34), (.62, -.24, -.2, .22), (-.1, -.26, .66, .22)))],
    "coal": lambda: cubes("coal", 9, .27, 5, shine=6), "stone": lambda: [at(x, y, z, P(ball(r, 1.1, .8, 1), "concrete", .5 * (i % 2), rough=1.6, scale=5)) for i, (x, y, z, r) in enumerate(((-.4, -.1, .2, .46), (.45, -.14, .15, .42), (.1, -.1, -.42, .4), (.0, .36, .05, .34)))],
    "uranium-ore": lambda: [P(lump(.8, 41, .3, 11, 1, .85, 1), "graphite", 1, rough=1.5, shine=2), P(both(lump(.812, 41, .3, 11, 1, .85, 1), lambda p: np.minimum(np.abs(p[0] * .3 + p[1] + p[2] * .2 - .12 + .1 * np.sin(p[0] * 6)), np.abs(p[0] - .8 * p[2] - .1 + .1 * np.sin(p[1] * 7))) - .05), "glow", 0, glow=.3)],
    "tungsten-ore": lambda: blades("wolfram", "limestone"), "calcite": lambda: cubes("calcite", 7, .3, 9, .45, shine=2), "scrap": junk,
    # tools and plans
    "repair-pack": lambda: [P(box(.72, .34, .4, .04), "oxide", .8, shine=1), at(0, .36, 0, P(box(.74, .07, .42, .03), "oxide", 0)), at(0, .5, 0, P(cut(box(.3, .16, .06, .03), box(.21, .1, 1)), "steel", 1.5)), turn(0, 0, 0, at(0, .02, .42, P(box(.16, .1, .04), "steelplate", 1))), at(.05, .5, .3, turn(0, 0, 62, [P(rod(.07, .55), "steelplate", 1, shine=3), at(0, .62, 0, P(cut(flat(disc(.19), .06), at(0, .14, 0, box(.08, .16, 1))), "steelplate", 1, shine=3))]))],
    "blueprint": lambda: sheet("ammonia", S(PLAN, "steam", 3, .02)), "deconstruction-planner": lambda: sheet("hazard", S(CROSS_, "ink", 0, .02)), "upgrade-planner": lambda: sheet("paper", S(ARROW_UP, "teal", 1, .02)),
    "blueprint-book": lambda: facing([P(box(.64, .84, .17, .03), "ammonia", -.5, shine=1), at(.06, 0, 0, P(box(.64, .78, .12), "paper", lambda p: np.where((p[2] * 26) % 1 < .4, -1.8, .5))), at(0, 0, .18, S(PLAN, "steam", 2, .02)), at(-.56, 0, .02, P(box(.09, .85, .19, .02), "ink", 1))], 26, -10, -6),
    "red-wire": lambda: spool("redwire"), "green-wire": lambda: spool("greenwire"), "copper-wire": lambda: spool("wire"),
    "space-platform-starter-pack": lambda: [P(box(.8, .42, .62, .04), "foil", .6, shine=2), *[at(x, 0, 0, P(box(.07, .45, .65, .02), "graphite", 1.5)) for x in (-.5, .5)], at(0, .5, 0, P(box(.42, .08, .34, .02), "alu", 1.5, shine=2)), at(0, .62, 0, P(rod(.12, .08), "steel", 1)), *[at(x, 0, z, P(rod(.08, .5), "steel", .5)) for x in (-.8, .8) for z in (-.6, .6)], at(0, -.02, .64, P(box(.24, .2, .03), "blueboard", 1.5, shine=2))],
}
