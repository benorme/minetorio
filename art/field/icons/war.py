"""Ammunition, guns, armour, what is thrown, and what is worn inside armour."""
import math
import numpy as np
from .solid import at, ball, blend, both, box, cut, disc, facing, flat, line, lump, path, poly, rect, ring, rod, spun, turn
from .stuff import P
from .lab import BOLT_, S


# ---- ammunition ---------------------------------------------------------------------------
def _both2(f, g):
    return lambda x, y: np.maximum(f(x, y), g(x, y))


def magazine(tip, body="graphite", mark=None):
    """A curved box magazine, the top rounds showing."""
    bend = lambda x, y: np.maximum(np.maximum(np.hypot(x + 1.75, y) - 2.05, 1.45 - np.hypot(x + 1.75, y)), np.abs(y + .1) - .72)      # noqa: E731
    out = [P(flat(bend, .2, .02), body, lambda p: np.where((np.abs(p[1] * 3.3 % 1 - .5) < .14) & (p[1] < .3), -1.4, 1.2), shine=1.5)]
    for y in (.74, .92):
        out += [at(-.02, y, 0, P(rod(.095, .24, "x"), "brass", 1.5, shine=2.5)), P(line((.2, y, 0), (.36, y, 0), .09, .02), tip, 1.5, shine=2)]
    if mark:
        out.append(P(flat(_both2(bend, lambda x, y: np.abs(y + .28) - .14), .215), mark, 1, glow=.4 if mark == "glow" else 0))
    return facing(out, 18, -8, 12)


def shotshell(c, tip):
    one = [P(rod(.24, .42), c, 1, shine=1), at(0, -.5, 0, P(rod(.25, .16), "brass", 1.5, shine=3)), at(0, -.68, 0, P(rod(.28, .04), "brass", 1)), at(0, .42, 0, P(rod(.2, .04), tip, 1))]
    return [at(-.34, 0, .3, one), at(.34, 0, -.2, one), at(.12, -.44, .55, turn(0, 30, 90, one))]


def round_(c, ring_="copperplate", tip=None, fat=.26):
    """A cannon round standing beside another."""
    prof = lambda r, y: np.maximum(np.maximum(r - fat * np.clip((.95 - y) / .62, 0, 1) ** .55, y - .95), .16 - y) * .7       # noqa: E731
    one = [at(0, -.32, 0, P(rod(fat, .5, soft=.02), "brass", .8, shine=3)), at(0, -.84, 0, P(rod(fat + .035, .05), "brass", 1)), P(spun(prof), c, 1, shine=2), at(0, .24, 0, P(rod(fat + .012, .045), ring_, 1.5))]
    if tip:
        one.append(P(both(spun(lambda r, y: prof(r, y) - .012), lambda p: .52 - p[1]), tip, 1, shine=2))
    return [at(-.3, 0, .22, one), at(.34, 0, -.18, one)]


def missile(c, nose, fins="iron", fat=.2, mark="blackboard"):
    prof = lambda r, y: np.maximum(np.maximum(r - fat * np.clip((1.0 - y) / .5, 0, 1) ** .55, y - 1.0), .46 - y) * .7      # noqa: E731
    out = [at(0, -.12, 0, P(rod(fat, .6), c, 1, shine=1.5)), P(spun(prof), nose, 1, shine=2), at(0, -.76, 0, P(rod(fat * .75, .1, r2=fat * .5), "iron", 1)), at(0, .3, 0, P(rod(fat + .012, .05), mark, 1))]
    fin = poly((fat * .8, -.72), (fat * .8, -.2), (fat + .26, -.55), (fat + .26, -.8))
    out += [turn(0, a, 0, P(flat(fin, .035), fins, 1)) for a in (0, 90, 180, 270)]
    return turn(0, 45, 0, turn(0, 0, -34, out))


def atom():
    prof = lambda r, y: np.maximum(r - .46 * np.sqrt(np.clip(1 - ((y - .1) / .82) ** 2, 0, 1)), np.abs(y - .1) - .82) * .6       # noqa: E731
    fins = [turn(0, a, 0, P(flat(poly((.1, -.5), (.46, -.6), (.46, -1.0), (.1, -1.0)), .04), "iron", 1.5)) for a in (0, 90, 180, 270)]
    return turn(0, 45, 0, turn(0, 0, -34, [P(spun(prof), "olive", 1, shine=2), at(0, -.84, 0, P(cut(rod(.42, .16), rod(.36, 1)), "iron", 2)), *fins, at(0, .28, 0, P(rod(.475, .09), "glow", 1, glow=.5)), at(0, .55, 0, P(rod(.405, .04), "hazard", 1))]))


def shell():
    nose = lambda r, y: np.maximum(np.maximum(r - .42 * np.clip((.62 - y) / .62, 0, 1) ** .6, y - .56), -y) * .7      # noqa: E731
    return [P(rod(.42, .5, soft=.02), "olive", .8, shine=1.5), at(0, .5, 0, P(spun(nose), "olive", 1.2, shine=2)), at(0, 1.05, 0, P(rod(.1, .1), "brass", 1.5, shine=2)), at(0, -.34, 0, P(rod(.435, .07), "copperplate", 1, shine=2)), at(0, .3, 0, P(rod(.435, .07), "hazard", 1))]


def dart():
    """A dart in the shoe that carries it down the rails."""
    return facing([P(line((-.8, 0, 0), (.62, 0, 0), .085), "tungsten", 1.5, shine=3), P(line((.62, 0, 0), (1.0, 0, 0), .085, .01), "steelplate", 1.5, shine=3), *[at(x, 0, 0, P(box(.2, .3, .3, .03), "blackboard", 2)) for x in (-.28, .24)],
                   at(-.02, 0, 0, P(box(.05, .31, .31), "copperplate", 1.5)), *[turn(a, 0, 0, P(flat(poly((-1, .06), (-.98, .34), (-.66, .06)), .03), "steelplate", 1)) for a in (45, 135, 225, 315)]], 16, -10, 34)


AMMO = {
    "firearm-magazine": lambda: magazine("copperplate"), "piercing-rounds-magazine": lambda: magazine("steelplate", "olive"), "uranium-rounds-magazine": lambda: magazine("glow", "graphite", "glow"),
    "shotgun-shell": lambda: shotshell("red", "cream"), "piercing-shotgun-shell": lambda: shotshell("navy", "steelplate"),
    "cannon-shell": lambda: round_("steelplate"), "explosive-cannon-shell": lambda: round_("red", "hazard"), "uranium-cannon-shell": lambda: round_("uranium", "glow"), "explosive-uranium-cannon-shell": lambda: round_("uranium", "glow", "red"),
    "artillery-shell": shell, "railgun-ammo": dart, "atomic-bomb": atom,
    "rocket": lambda: missile("white", "olive"), "explosive-rocket": lambda: missile("white", "red", mark="hazard"), "capture-robot-rocket": lambda: missile("teal", "clear", "teal", .24, "hazard"),
    "flamethrower-ammo": lambda: [P(rod(.44, .6, soft=.08), "wine", 1, shine=2), at(0, .1, 0, P(rod(.45, .12), "hazard", 1)), at(0, .68, 0, P(rod(.14, .14), "brass", 1, shine=2)), at(0, .86, 0, P(ring(.2, .055), "iron", 2)), at(0, -.62, 0, P(rod(.4, .06), "iron", 1))],
    "tesla-ammo": lambda: [P(rod(.4, .56, soft=.03), "clear", -1.2), at(0, 0, 0, P(rod(.405, .2), "bluelight", 1.5, glow=1)), *[at(0, y, 0, P(rod(.46, .13, soft=.03), "copperplate", .5, shine=2)) for y in (-.6, .6)], at(0, .8, 0, P(ball(.18), "steelplate", 1, shine=3)), *[at(.42 * a, 0, .42 * b, P(rod(.05, .6), "iron", 1.5)) for a, b in ((1, 0), (0, 1))]]}


# ---- guns: drawn from the side, the muzzle to the right ------------------------------------
def gun(parts, roll=28):
    return facing(parts, 14, -10, roll)


def slab(x0, y0, x1, y1, c, d=.07, tone=1, **k):
    return at((x0 + x1) / 2, (y0 + y1) / 2, 0, P(box((x1 - x0) / 2, (y1 - y0) / 2, d, .015), c, tone, **k))


def tube(x0, x1, y, r, c, tone=1):
    return P(line((x0, y, 0), (x1, y, 0), r), c, tone, shine=3)


def form(pts, c, d=.07, tone=1):
    return P(flat(poly(*pts), d, .01), c, tone)


GUNS = {
    "pistol": lambda: gun([slab(-.62, .12, .72, .42, "graphite", .11, 2, shine=3), slab(-.6, -.02, .5, .12, "graphite", .1, .6), form([(-.62, .05), (-.12, .05), (-.26, -.62), (-.72, -.56)], "timber", .12, 2), P(flat(lambda x, y: np.abs(np.hypot(x - .06, y + .12) - .15) - .035, .05), "graphite", 2), at(.74, .27, 0, P(rod(.06, .04, "x"), "blackboard", -2))], 14),
    "submachine-gun": lambda: gun([slab(-.45, 0, .42, .24, "graphite", .1, 1.5, shine=2), tube(.42, 1.05, .14, .055, "graphite", 2.5), slab(.36, .02, .74, .24, "timber", .1, 2), form([(-.1, 0), (.12, 0), (.24, -.62), (.0, -.64)], "iron", .07, 2), form([(-.42, 0), (-.2, 0), (-.32, -.42), (-.52, -.38)], "timber", .08, 2), form([(-.45, .2), (-.45, .04), (-1.05, -.14), (-1.1, .16)], "timber", .08, 2)]),
    "shotgun": lambda: gun([tube(-.1, 1.15, .14, .065, "graphite", 2.5), tube(-.1, .95, .0, .06, "graphite", 1), slab(.3, -.09, .68, .08, "timber", .11, 2.5), slab(-.42, -.06, .02, .2, "iron", .1, 2, shine=2), form([(-.4, .18), (-.4, -.06), (-1.1, -.34), (-1.16, .06)], "timber", .09, 2.5)]),
    "combat-shotgun": lambda: gun([tube(-.1, 1.1, .16, .075, "steel", 2), tube(-.1, .9, .02, .06, "steel", .5), slab(.24, -.1, .66, .09, "olive", .13, 1.5), slab(-.5, -.08, .1, .26, "olive", .12, 1), at(-.14, -.2, 0, P(rod(.26, .14, "z"), "graphite", 2, shine=2)), form([(-.46, -.02), (-.26, -.02), (-.4, -.46), (-.6, -.4)], "graphite", .08, 1.5), form([(-.5, .2), (-.5, 0), (-1.08, -.16), (-1.12, .14)], "olive", .09, .6)]),
    "flamethrower": lambda: gun([tube(-.1, .95, .16, .07, "steel", 1.5), at(1.0, .16, 0, P(rod(.13, .12, "x"), "iron", 1)), P(line((1.14, .16, 0), (1.34, .2, 0), .11, .04), "ember", 2, glow=1.5), slab(-.4, .02, .1, .3, "wine", .11, 1), form([(-.36, .02), (-.16, .02), (-.28, -.44), (-.48, -.4)], "blackboard", .08, 1.5), at(.32, -.24, 0, P(rod(.2, .36, "x", soft=.08), "red", 1, shine=2)), P(path([(-.4, .16, 0), (-.8, .1, 0), (-1.0, -.35, 0)], .07), "rubber", 2.5)]),
    "rocket-launcher": lambda: gun([P(cut(rod(.2, 1.0, "x"), rod(.14, 2, "x")), "olive", 1, shine=1.5), at(1.0, 0, 0, P(ring(.19, .055, "x"), "iron", 2)), at(-1.0, 0, 0, P(ring(.19, .055, "x"), "iron", 2)), slab(-.12, .18, .18, .4, "graphite", .09, 1.5), at(.2, .3, 0, P(rod(.08, .05, "x"), "lamp", 1)), form([(-.1, -.15), (.1, -.15), (.0, -.58), (-.2, -.54)], "blackboard", .08, 1.5), form([(.42, -.15), (.56, -.15), (.52, -.48), (.38, -.48)], "blackboard", .07, 1.5), at(-.5, 0, 0, P(rod(.215, .08, "x"), "hazard", 1))]),
    "railgun": lambda: gun([slab(-.3, .14, 1.2, .26, "steelplate", .07, 1, shine=3), slab(-.3, -.1, 1.2, .02, "steelplate", .07, .3, shine=3), *[slab(x, -.14, x + .09, .3, "copperplate", .12, 1) for x in (.0, .27, .54, .81)], slab(-.62, -.14, -.16, .32, "navy", .14, 1, shine=1), form([(-.55, -.12), (-.34, -.12), (-.46, -.56), (-.68, -.5)], "blackboard", .08, 1.5), form([(-.62, .24), (-.62, 0), (-1.12, -.14), (-1.12, .2)], "navy", .1, .3), slab(-.5, .34, -.2, .42, "bluelight", .06, 1, glow=1)]),
    "teslagun": lambda: gun([P(line((-.1, .08, 0), (.62, .08, 0), .13), "porcelain", 2), *[at(x, .08, 0, P(ring(.17, .055, "x"), "copperplate", 1.5, shine=2)) for x in (.02, .2, .38, .56)], at(.92, .08, 0, P(ball(.24), "steelplate", 1, shine=4)), slab(-.6, -.12, -.1, .28, "violet", .15, 1), form([(-.52, -.1), (-.3, -.1), (-.42, -.54), (-.64, -.48)], "blackboard", .08, 1.5), form([(-.6, .22), (-.6, 0), (-1.08, -.12), (-1.08, .18)], "blackboard", .1, 1), slab(-.45, .28, -.25, .46, "bluelight", .08, 1.5, glow=1)])}


# ---- armour --------------------------------------------------------------------------------
def armour(c, trim, lamp=None, bulk=0.0, plates=True, collar=False, pads=True, more=()):
    """The breastplate, on its own as it hangs in a rack."""
    edge = poly((-.52 - bulk, .52), (-.24, .66), (.24, .66), (.52 + bulk, .52), (.5, .1), (.42, -.7), (-.42, -.7), (-.5, .1))
    body = lambda x, y: np.maximum(edge(x, y), .19 - np.hypot(x, y - .74))      # noqa: E731
    out = [P(blend(.1, flat(body, .2, .08), at(-.22, .22, .14, ball(.27, 1, .9, .7)), at(.22, .22, .14, ball(.27, 1, .9, .7))), c, 1, shine=1.8, rough=.6), *more]
    if plates:
        out += [at(0, y, .17, P(box(.34 - .03 * i, .075, .08, .03), c, .2, shine=1.5)) for i, y in enumerate((-.2, -.4, -.6))]
    if pads:
        out += [at(s * (.66 + bulk), .46, 0, turn(0, 0, -s * 18, P(ball(.27 + bulk * .5, 1, .85, 1), trim, 1, shine=2))) for s in (-1, 1)]
    if collar:
        out += [at(0, .62, -.08, P(cut(rod(.32, .16), rod(.24, 1)), trim, 1.2, shine=1.5))]
    if lamp:
        out += [at(0, .12, .33, P(rod(.13, .06, "z"), lamp, 1.5, glow=1.2)), at(0, .12, .31, P(ring(.15, .045, "z"), "steel", 1.5))]
    return facing(out, 20, -10)


def mech():
    out = [at(0, .46, 0, P(box(.42, .3, .3, .08), "enamel", .6, shine=2)), at(0, .56, .28, P(box(.24, .1, .07, .03), "bluelight", 1.5, glow=1)), at(0, .02, 0, P(rod(.2, .16), "iron", 1)), at(0, -.14, 0, P(box(.32, .12, .22, .04), "enamel", 0))]
    for s in (-1, 1):
        out += [at(s * .64, .5, 0, P(ball(.24), "hazard", 1, shine=2)), P(line((s * .7, .4, 0), (s * .84, -.1, .2), .1), "iron", 1.5), at(s * .84, -.22, .22, P(box(.13, .18, .14, .03), "enamel", .4)),
                P(line((s * .24, -.2, 0), (s * .36, -.58, .12), .13), "iron", 1.5), P(line((s * .36, -.58, .12), (s * .36, -.95, 0), .12), "enamel", .4), at(s * .37, -1.05, .1, P(box(.17, .07, .28, .03), "graphite", 2))]
    return facing(out, 24, -8)


STRAPS = [*[at(s * .27, .56, .16, P(box(.07, .2, .07), "leather", -1)) for s in (-1, 1)], at(0, -.32, .2, P(box(.45, .07, .05), "leather", -1.5)), at(0, -.32, .26, P(box(.09, .09, .03), "brass", 1.5))]
ARMOUR = {
    "light-armor": lambda: armour("leather", "leather", pads=False, plates=False, more=STRAPS), "heavy-armor": lambda: armour("ironplate", "copperplate"),
    "modular-armor": lambda: armour("olive", "graphite", "lamp", .03), "power-armor": lambda: armour("navy", "steel", "bluelight", .08, True, True),
    "power-armor-mk2": lambda: armour("graphite", "hazard", "red", .12, True, True), "mech-armor": mech}


# ---- thrown and carried ---------------------------------------------------------------------
def canister(c):
    return [P(rod(.4, .5, soft=.05), "olive", .4, shine=1), at(0, 0, 0, P(rod(.41, .24), c, 1)), at(0, .56, 0, P(rod(.2, .1), "steel", 1, shine=2)), P(path([(.1, .68, .05), (.42, .62, .14), (.5, .1, .16)], .06), "steel", 2), at(-.24, .7, .1, P(ring(.13, .035, "z"), "steelplate", 2))]


def drone(c, eye):
    """A small fighting drone."""
    return [P(ball(.46, 1, .8, 1), c, 1, shine=2), P(rod(.49, .09), "graphite", 1.5), turn(0, 45, 0, [at(0, .02, .42, P(rod(.17, .1, "z"), "graphite", 1)), at(0, .02, .5, P(rod(.1, .06, "z"), eye, 1.5, glow=1))]),
            *[turn(0, a, 0, [P(line((.4, .1, 0), (.86, .28, 0), .06), "steel", 1.5), at(.86, .34, 0, P(ring(.2, .05), "steelplate", 1))]) for a in (0, 90, 180, 270)], at(0, -.42, 0, P(rod(.12, .12), "iron", 1))]


def remote(c, sign, lamp="red"):
    return facing([P(box(.46, .72, .14, .05), c, .6, shine=1), at(0, .3, .14, P(box(.34, .27, .03, .01), "screen", -1)), at(0, .3, .18, sign), *[at(x, y, .16, P(box(.08, .055, .04, .01), lamp if (x, y) == (-.24, -.16) else "paper", .6)) for x in (-.24, 0, .24) for y in (-.16, -.34, -.52)],
                   at(.32, .98, 0, P(rod(.045, .3), "steel", 2)), at(.32, 1.28, 0, P(ball(.07), lamp, 1))], 20, -10, -8)


CROSS = lambda x, y: np.minimum(np.abs(np.hypot(x, y) - .16) - .035, np.minimum(np.maximum(np.abs(x) - .03, np.abs(y) - .25), np.maximum(np.abs(y) - .03, np.abs(x) - .25)))      # noqa: E731
GRID = lambda p: np.where((np.abs(p[1] * 3.6 % 1 - .5) < .1) | (np.abs((np.arctan2(p[0], p[2]) * 1.6) % 1 - .5) < .1), -2.4, .8)       # noqa: E731
THROWN = {
    "grenade": lambda: [at(0, -.12, 0, P(ball(.5, .88, 1.05, .88), "olive", GRID, shine=1.5)), at(0, .46, 0, P(rod(.17, .12), "steel", 1, shine=2)), P(path([(.02, .62, .05), (.4, .52, .16), (.52, .0, .22)], .065), "steel", 2, shine=2), at(-.27, .56, .1, P(ring(.16, .04, "z"), "steelplate", 2))],
    "cluster-grenade": lambda: [*[at(.36 * math.cos(a), -.3, .36 * math.sin(a), P(ball(.32), "olive", .6, shine=1.5)) for a in (.3, 1.87, 3.44, 5.0)], at(0, .12, 0, P(ball(.33), "red", 1, shine=1.5)), at(0, -.3, 0, P(rod(.62, .06), "iron", 1.5)), at(0, .5, 0, P(rod(.13, .12), "steel", 1)), P(path([(.02, .62, .05), (.4, .5, .16), (.56, .1, .22)], .06), "steel", 2)],
    "poison-capsule": lambda: canister("acid"), "slowdown-capsule": lambda: canister("cold"),
    "defender-capsule": lambda: drone("olive", "lamp"), "distractor-capsule": lambda: drone("hazard", "red"), "destroyer-capsule": lambda: drone("wine", "bluelight"),
    "cliff-explosives": lambda: [P(lump(.72, 4, .3, 9, 1.1, .6, 1), "stone", 1, rough=1.5), at(0, .42, 0, turn(0, 45, 0, [at(x, .02, 0, P(rod(.13, .5, "z"), "red", 1, shine=1)) for x in (-.28, 0, .28)] + [at(0, .02, 0, P(box(.43, .155, .09, .02), "blackboard", 1.5))])), P(path([(.1, .5, .2), (.3, .9, 0), (.7, .8, -.2)], .045), "hazard", 1)],
    "discharge-defense-remote": lambda: remote("violet", S(BOLT_, "lamp", 1)), "artillery-targeting-remote": lambda: remote("olive", S(CROSS, "red", 3)),
    "spidertron-remote": lambda: remote("graphite", [S(disc(.1), "lamp", 1), *[P(path([(0, 0, 0), (s * .16, .13 * t, 0), (s * .27, -.02 + .1 * t, 0)], .025), "lamp", 0) for s in (-1, 1) for t in (-1, .2, 1.4)]], "lamp")}


# ---- what is worn inside armour: a cassette with the thing itself on it -----------------------
def cassette(c, things, tone=0):
    return facing([P(box(.8, .8, .1, .05), c, tone, shine=1), at(0, 0, .09, P(cut(box(.8, .8, .05, .05), box(.66, .66, 1, .03)), c, tone + 1.6, shine=1.5)), *[at(x, y, .14, P(rod(.05, .03, "z"), "steelplate", 1)) for x in (-.73, .73) for y in (-.73, .73)], *things], 18, -10)


def cells(n, c):
    return [at((i - (n - 1) / 2) * .4, -.02, .22, [P(rod(.155, .42, soft=.03), c, 1, shine=2.5), at(0, .46, 0, P(rod(.07, .05), "brass", 2)), at(0, .2, 0, P(rod(.16, .06), "blackboard", 1))]) for i in range(n)]


def pad(c):
    return [at(0, 0, .14, P(cut(rod(.5, .08, "z"), rod(.38, 1, "z")), c, 1)), at(0, 0, .12, P(rod(.38, .04, "z"), "blackboard", -.5)), at(0, 0, .22, [P(box(.13, .1, .06, .02), "paper", .6), *[P(line((0, 0, 0), (.22 * a, .2 * b, 0), .03), "steel", 2) for a in (-1, 1) for b in (-1, 1)]])]


SHIELD = poly((-.42, .42), (0, .54), (.42, .42), (.38, -.1), (0, -.54), (-.38, -.1))
SUN = lambda p: np.where((np.abs(p[0] * 2.3 % 1 - .5) > .42) | (np.abs(p[1] * 2.3 % 1 - .5) > .42), 3, -1)      # noqa: E731
HELD = {
    "solar-panel-equipment": lambda: cassette("alu", [at(0, 0, .08, P(box(.64, .64, .05), "blueboard", SUN, shine=2))]),
    "battery-equipment": lambda: cassette("graphite", cells(2, "copperplate")), "battery-mk2-equipment": lambda: cassette("graphite", cells(3, "steelplate")),
    "battery-mk3-equipment": lambda: cassette("navy", cells(3, "holmium") + [at(0, -.56, .16, P(box(.5, .05, .05), "bluelight", 1, glow=1))]),
    "fission-reactor-equipment": lambda: cassette("olive", [at(0, 0, .14, P(rod(.46, .12, "z"), "lead", 1.5, shine=2)), at(0, 0, .28, P(rod(.3, .04, "z"), "glow", .5, glow=.8)), *[turn(0, 0, a, at(.38, 0, .27, P(box(.1, .06, .05), "steel", 1.5))) for a in range(0, 360, 60)]]),
    "fusion-reactor-equipment": lambda: cassette("enamel", [at(0, 0, .2, P(ring(.36, .14, "z"), "plasma", .5, glow=1)), *[turn(0, 0, a, at(.36, 0, .2, P(box(.18, .06, .17, .02), "graphite", 1.5))) for a in range(0, 360, 60)], at(0, 0, .16, P(rod(.13, .1, "z"), "steelplate", 1, shine=2))], -.6),
    "belt-immunity-equipment": lambda: cassette("graphite", [at(0, -.2, .16, P(box(.56, .18, .09, .08), "rubber", 2.5)), at(0, -.2, .26, S(poly((-.4, -.06), (-.4, .06), (.1, .06), (.1, .15), (.4, 0), (.1, -.15), (.1, -.06)), "lamp", .5)), at(-.02, .26, .2, P(flat(poly((-.3, -.24), (-.3, .3), (-.04, .3), (.0, .0), (.32, -.08), (.32, -.24)), .1), "leather", 2))]),
    "exoskeleton-equipment": lambda: cassette("graphite", [P(line((-.1, .5, .2), (-.32, .02, .2), .1), "alu", 1.5, shine=2), P(line((-.32, .02, .2), (.02, -.44, .2), .09), "alu", 1, shine=2), at(-.32, .02, .28, P(rod(.13, .08, "z"), "orange", 1)), P(line((.02, .36, .2), (.12, -.2, .2), .055), "steelplate", 2, shine=3), at(.14, -.5, .2, P(box(.26, .07, .1, .02), "orange", 1))]),
    "personal-roboport-equipment": lambda: cassette("graphite", pad("hazard")), "personal-roboport-mk2-equipment": lambda: cassette("graphite", pad("bluelight") + [at(x, y, .2, P(ball(.1), "bluelight", 1, glow=1)) for x in (-.48, .48) for y in (-.48, .48)]),
    "night-vision-equipment": lambda: cassette("graphite", [*[at(x, 0, .3, [P(rod(.23, .2, "z"), "olive", 1, shine=1), at(0, 0, .19, P(rod(.17, .03, "z"), "glow", 0, glow=.6))]) for x in (-.27, .27)], at(0, .1, .2, P(box(.3, .09, .1), "olive", 0))]),
    "toolbelt-equipment": lambda: cassette("graphite", [at(0, .2, .14, P(box(.66, .11, .05), "leather", 1)), at(0, .2, .2, P(cut(box(.14, .15, .04), box(.07, .08, 1)), "brass", 2)), *[at(x, -.16, .2, P(box(.17, .24, .1, .03), "leather", 2)) for x in (-.4, .4)], at(0, -.2, .18, P(box(.05, .3, .04), "steelplate", 1))]),
    "energy-shield-equipment": lambda: cassette("graphite", [at(0, 0, .16, S(SHIELD, "teal", 1, .07, shine=2))]), "energy-shield-mk2-equipment": lambda: cassette("graphite", [at(0, 0, .16, S(SHIELD, "violet", 1.5, .07, shine=2)), at(0, 0, .26, S(lambda x, y: SHIELD(x / .55, y / .55) * .55, "plasma", 1, .03, glow=.6))]),
    "personal-laser-defense-equipment": lambda: cassette("graphite", [at(-.12, -.12, .2, P(ball(.28), "enamel", .6, shine=2)), P(line((-.1, -.1, .3), (.36, .34, .5), .1), "steel", 1, shine=2), at(.4, .38, .52, P(ball(.13), "red", 2.5, glow=1))]),
    "discharge-defense-equipment": lambda: cassette("graphite", [at(0, 0, .15, P(rod(.5, .06, "z"), "copperplate", 0, shine=2)), at(0, 0, .22, P(rod(.4, .04, "z"), "blackboard", 0)), at(0, 0, .28, S(BOLT_, "lamp", 1, .04, glow=.5))])}

THINGS = {**AMMO, **GUNS, **ARMOUR, **THROWN, **HELD}
