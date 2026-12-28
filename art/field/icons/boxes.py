"""The eight chests. Their models made small are eight boxes in eight colours, so here they are drawn for the size: the same
materials and marks as the approved models, and each with a build of its own that is left when only sixteen pixels are.
Wood is low and open between its boards, iron has a barrel lid, steel is tall under a flat one. The five that robots serve are one container,
and its hatch says what it is for: storage is shut; the passive provider has goods on offer level with its rim; the active provider
is heaped, for it wants to be rid of them; the requester is empty with its hatch thrown back, waiting; the buffer has two leaves
up and goods between. The sign on the side is the stencil's: arrows out, arrows in, both, a ring, a block."""
import numpy as np
from .solid import at, both, box, cut, flat, join, line, poly, rect, turn
from .stuff import P

RIM = {"storage-chest": "teal", "passive-provider-chest": "ice", "active-provider-chest": "rose", "requester-chest": "lime", "buffer-chest": "violet"}


def boards(axis, pitch, gap=.22, deep=3.4, seed=0):
    """Boards along a face, dark between them."""
    def f(p):
        a = p[axis] / pitch
        i = np.floor(a)
        return np.where(a - i < gap, -deep, .9 * np.sin(i * 12.9 + seed))
    return f


def wooden():
    out = [at(x, -.74, 0, P(box(.2, .08, .98), "timber", -1.5)) for x in (-.62, .62)]
    out.append(at(0, -.12, 0, P(box(.94, .56, .90), "crate", boards(1, .37, .2))))
    for x in (-.62, .62):                           # battens up the sides and over the lid
        out.append(at(x, -.12, 0, P(box(.15, .57, .97), "crate", 1.6)))
        out.append(at(x, .62, 0, P(box(.15, .10, 1.02), "crate", 2.4)))
    out.append(at(0, .48, 0, P(box(1.02, .09, 1.02), "crate", boards(2, .34, .2))))
    out.append(P(join(line((.98, .16, .40), (1.04, -.16, .26), .08), line((1.04, -.16, .26), (1.04, -.16, -.26), .08), line((1.04, -.16, -.26), (.98, .16, -.40), .08)), "canvas", 1.2))
    return out


def iron():
    lid = poly(*[(1.0 * np.cos(a), .10 + .72 * np.sin(a)) for a in np.linspace(0, np.pi, 13)])
    out = [at(0, -.86, z, P(box(.96, .12, .16), "graphite", -1)) for z in (-.72, .72)]
    out.append(at(0, -.34, 0, P(box(.98, .46, .94, .03), "oldiron", -.2)))
    out.append(turn(0, 90, 0, P(flat(lid, .98, .02), "oldiron", .8)))
    out.append(at(0, .12, 0, P(box(1.02, .09, 1.02, .02), "oldiron", -2.4)))
    for x in (-.52, .52):                           # straps right round
        s = both(lambda p, x=x: np.abs(p[0] - x) - .17, join(turn(0, 90, 0, flat(poly(*[(1.05 * np.cos(a), .10 + .77 * np.sin(a)) for a in np.linspace(0, np.pi, 13)]), 1.1)), at(0, -.36, 0, box(1.1, .52, 1.0))))
        out.append(P(s, "steel", .4))
    out.append(P(join(line((1.02, -.26, .40), (1.14, -.30, .36), .08), line((1.14, -.30, .36), (1.14, -.30, -.36), .08), line((1.14, -.30, -.36), (1.02, -.26, -.40), .08)), "steel", .6))
    return out


def steel():
    def ribs(axis):
        return lambda p: np.where((p[axis] * 2.35 + .5) % 1 < .42, -2.4, .7)
    out = [at(x, -1.12, 0, P(box(.24, .12, .92), "graphite", -1)) for x in (-.6, .6)]
    out.append(at(0, -.12, 0, P(cut(box(.86, .94, .86), at(0, 0, .9, box(.5, .5, .1))), "steel", ribs(2))))
    out.append(at(0, -.12, .80, P(box(.52, .62, .1), "steel", .6)))
    out.append(at(0, .10, .92, P(box(.2, .2, .06), "graphite", -1.5)))
    for x in (-.86, .86):
        for z in (-.86, .86):
            out.append(at(x, -.12, z, P(box(.17, 1.0, .17), "graphite", .6)))
    out.append(at(0, .98, 0, P(box(1.1, .16, 1.1, .02), "graphite", 1.0)))
    out.append(at(0, 1.12, 0, P(box(.86, .05, .86), "steelplate", lambda p: np.where((p[0] * 2.3 + .5) % 1 < .3, -2, 0))))
    return out


SIGNS = {                                           # two pixels a cell, on the side that is to the left
    "storage-chest": rect(.42, .42),
    "passive-provider-chest": lambda x, y: np.maximum(np.maximum(np.abs(x), np.abs(y)) - .46, .2 - np.maximum(np.abs(x), np.abs(y))),
    "active-provider-chest": poly((0, .62), (.56, .04), (.2, .04), (.2, -.56), (-.2, -.56), (-.2, .04), (-.56, .04)),
    "requester-chest": poly((0, -.62), (.56, -.04), (.2, -.04), (.2, .56), (-.2, .56), (-.2, -.04), (-.56, -.04)),
    "buffer-chest": lambda x, y: np.maximum(np.abs(x) + np.abs(np.abs(y) - .34) * 1.6 - .52, -np.abs(y) + .02)}


def container(name):
    c = RIM[name]
    pressed = lambda p: np.where((p[2] * 2.4 + .5) % 1 < .34, -2.2, .6)     # noqa: E731
    out = [at(0, -.98, 0, P(box(.92, .14, .92), "graphite", -.6))]
    out.append(at(0, -.14, 0, P(cut(box(.86, .82, .86), at(0, .6, 0, box(.70, .8, .70))), "cream", pressed)))
    out.append(at(0, .70, 0, P(cut(box(.98, .20, .98), box(.70, .5, .70)), c, .6)))
    out += [at(x, -.12, z, P(box(.13, 1.0, .13), "stainless", .2)) for x in (-.92, .92) for z in (-.92, .92)]
    out.append(at(0, -.24, .88, P(flat(SIGNS[name], .03), "ink", -1.5)))
    out.append(at(0, -.2, 0, P(box(.70, .03, .70), "ink", -2)))                # the bottom of the hold
    leaf = P(box(.70, .055, .74), "cream", 1)
    if name == "storage-chest":
        out += [at(0, .92, 0, leaf), at(0, .98, 0, P(box(.13, .05, .74), c, .8))]
    if name == "passive-provider-chest":
        out += [at(-.40, .92, 0, P(box(.34, .055, .74), "cream", .8)), at(.32, .24, 0, P(box(.38, .5, .66), "timber", boards(2, .33, .24, 2.6)))]
    if name == "active-provider-chest":
        out += [at(-.32, .72, -.30, P(box(.34, .62, .34), "crate", boards(1, .4, .2, 2.4))), at(.36, .62, -.28, P(box(.30, .40, .34), "steelplate", .4)), at(-.02, .62, .38, P(box(.42, .40, .28), "timber", boards(0, .34, .2, 2.4)))]
    if name == "requester-chest":
        out += [at(0, 1.36, -.80, P(box(.74, .52, .06), "cream", 1.6)), at(0, 1.36, -.88, P(box(.80, .60, .04), c, .4))]
    if name == "buffer-chest":
        out += [at(-.86, 1.16, 0, turn(0, 0, 24, P(box(.055, .40, .74), "cream", 1.6))), at(.86, 1.16, 0, turn(0, 0, -24, P(box(.055, .40, .74), "cream", 1.6))), at(0, .36, 0, P(box(.42, .52, .6), "crate", boards(2, .4, .2, 2.4)))]
    return out


THINGS = {"wooden-chest": wooden, "iron-chest": iron, "steel-chest": steel, **{k: (lambda k=k: container(k)) for k in RIM}}

TELLS = {
    "wooden-chest": "Low, of boards with gaps between them, two battens over a flat lid",
    "iron-chest": "A barrel lid, two straps round it",
    "steel-chest": "Tall and square, a door in it, a flat lid",
    "storage-chest": "Shut: it keeps what is brought",
    "passive-provider-chest": "Half open, goods level with the rim: take what you need",
    "active-provider-chest": "Heaped over the rim: all of it has to go",
    "requester-chest": "Empty, its hatch thrown back: waiting for goods",
    "buffer-chest": "Two leaves up, goods between them: it takes and it gives",
}
NOTE = ("Decided for you, as you asked: nothing waits for an answer, but any number can still be changed. The designs you approved are as they were; only their small pictures are new. Made small, the old ones were eight boxes "
        "in eight colours. Now each has a build of its own, so that you know it even in grey. All five for robots are the container you approved, and its hatch says what it is for.")
