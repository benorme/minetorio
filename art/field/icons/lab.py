"""Science packs and modules. A pack is a case for carrying samples, with the sign of what is in it; a module is a card that is pushed into a machine."""
import math
import numpy as np
from .solid import Part, at, ball, box, both, cut, disc, facing, flat, gear, join, line, path, poly, rect, ring, rod, turn, lump
from .colours import C
from .stuff import P, hexa


def case(c, sign, on="paper", tone=.4):
    """A hard case for samples, held up: ribs, two latches, a handle."""
    body = cut(box(.88, .66, .2, .06), *[at(x, 0, .22, box(.03, .9, .04)) for x in (-.72, .72)])
    return facing([P(body, c, tone, shine=1.2, rough=.5), at(0, .02, .19, P(box(.56, .52, .025, .02), "blackboard", -.6)), at(0, .02, .235, sign), at(0, .79, 0, P(cut(box(.3, .15, .07, .04), box(.19, .09, .3)), "iron", 2)),
                   *[at(x, .64, .12, P(box(.08, .11, .12, .02), "steel", 1.5, shine=2)) for x in (-.52, .52)]], 20, -12)


S = lambda shape, c, tone=1, d=.05, **k: P(flat(shape, d), c, tone, **k)      # noqa: E731


def star(r, n=5, inner=.45):
    return poly(*[((r if i % 2 == 0 else r * inner) * math.sin(math.pi * i / n), (r if i % 2 == 0 else r * inner) * math.cos(math.pi * i / n)) for i in range(2 * n)])


LEAF = poly((-.32, -.38), (-.36, .05), (-.12, .36), (.36, .42), (.32, -.02), (.06, -.3), (-.22, -.3))
BOLT_ = poly((.12, .46), (-.3, -.06), (-.03, -.06), (-.14, -.46), (.3, .08), (.03, .08))
FLAKE = lambda x, y: np.min([np.maximum(np.abs(x * math.cos(a) + y * math.sin(a)) - .055, np.hypot(x, y) - .44) for a in (0, math.pi / 3, 2 * math.pi / 3)] + [np.abs(np.hypot(x, y) - .24) - .045], 0)      # noqa: E731
DROP = lambda x, y: np.where(y < -.08, np.hypot(x, y + .1) - .3, np.maximum(np.abs(x) - .3 * np.clip(1 - (y + .08) / .52, 0, 1) ** .8, y - .46)) * .7       # noqa: E731

PACKS = {
    "automation": ("brass", lambda: S(gear(.44, 8, .14, .15), "paper", 1)),
    "logistic": ("orange", lambda: S(join_2(poly((-.44, -.13), (-.44, .13), (.02, .13), (.02, .36), (.46, 0), (.02, -.36), (.02, -.13))), "paper", 1)),
    "chemical": ("teal", lambda: S(DROP, "clear", 1)),
    "military": ("olive", lambda: [S(poly((-.15, -.44), (-.15, .12), (0, .48), (.15, .12), (.15, -.44)), "brass", 1.5)]),
    "production": ("oxide", lambda: S(poly((-.44, -.38), (-.44, .1), (-.16, .32), (-.16, .1), (.12, .32), (.12, .1), (.24, .1), (.24, .44), (.42, .44), (.42, -.38)), "paper", 1)),
    "utility": ("enamel", lambda: S(lambda x, y: np.minimum(hexa(.43)(x, y) * 0 + np.maximum(hexa(.43)(x, y), .2 - np.hypot(x, y)), 9), "hazard", 1)),
    "space": ("navy", lambda: S(star(.48), "paper", 2)),
    "metallurgic": ("graphite", lambda: S(poly((-.42, .3), (-.28, -.34), (.28, -.34), (.42, .3), (.2, .3), (.2, .12), (-.2, .12), (-.2, .3)), "ember", 1, glow=1)),
    "agricultural": ("leaf", lambda: S(LEAF, "flux", 2)),
    "electromagnetic": ("violet", lambda: S(BOLT_, "lamp", 0)),
    "cryogenic": ("ammonia", lambda: S(FLAKE, "steam", 1)),
    "promethium": ("wine", lambda: at(0, 0, .02, P(lump(.42, 9, .3, 11), "promchunk", 1.2)))}


def join_2(f):
    return f


def chevrons(n):
    return [S(poly((-.3, -.12 + y), (-.3, .06 + y), (0, .3 + y), (.3, .06 + y), (.3, -.12 + y), (0, .12 + y)), "lamp", .5) for y in (-.18, .1)]


SIGNS = {"speed": lambda: chevrons(2), "efficiency": lambda: S(LEAF, "flux", 2), "productivity": lambda: S(lambda x, y: np.minimum(rect(.36, .11)(x, y), rect(.11, .36)(x, y)), "paper", 2), "quality": lambda: S(star(.42, 4, .38), "steam", 1)}
COATS = {"speed": "orange", "efficiency": "teal", "productivity": "rose", "quality": "navy"}


def module(kind, tier):
    """The higher ones are longer, and show it by their lamps."""
    h = .52 + .12 * tier
    lamps = [at((i - 1) * .3, h - .13, .17, P(box(.125, .085, .05), "lamp" if i < tier else "blackboard", 1.5 if i < tier else 0, glow=1 if i < tier else 0)) for i in range(3)]
    fins = [at(x, h + .06, 0, P(box(.045, .09, .13), "alu", 1.5)) for x in ((), (-.4, .4), (-.45, -.15, .15, .45))[tier - 1]]
    return facing([P(box(.6, h, .15, .03), COATS[kind], .6, shine=1.2), at(0, h - .13, .13, P(box(.52, .13, .05), "blackboard", 0)), at(0, -.12, .16, SIGNS[kind]()), at(0, -h - .09, 0, P(both(box(.46, .12, .04), lambda p: (np.abs((p[0] * 6) % 1 - .5) - .33) / 6), "gold", 1, shine=2)), *lamps, *fins], 20, -8)


THINGS = {**{k + "-science-pack": (lambda c=c, s=s: case(c, s())) for k, (c, s) in PACKS.items()},
          **{k + "-module" + ("-%d" % t if t > 1 else ""): (lambda k=k, t=t: module(k, t)) for k in COATS for t in (1, 2, 3)}}
