"""Shared fittings, so every family is built from the same hardware."""
from . import paint as P

STEEL = P.plate("iron")
SLATE = P.plate("gun")
FIT = P.plate("worn", 1, seam=0)      # bare handled steel: flanges, caps, clamps
DECK = P.deck("gun")
OCT = [(4, 0), (2, 2), (0, 4)]              # corner for boxes about 16 across
OCT6 = [(6, 0), (3, 2), (2, 3), (0, 6)]     # about 24 across
OCT12 = [(12, 0), (7, 2), (4, 4), (2, 7), (0, 12)]   # about 40 across

SLOT = (8, 16)      # every machine takes items through a flap slot at this height
PIPE = (3, 9)       # and fluids through a 6 px pipe at this height


def band(part, x0, z0, x1, z1, y, tier, h=3):
    """The enamel tier band: a hoop standing 1 px proud of the wall."""
    part.box((x0 - 1, y, z0 - 1), (x1 + 1, y + h, z1 + 1), P.enamel(tier),
             up=P.solid("t%d" % tier, 1))


def slot(part, x0, z0, x1, z1, post=4, m="iron", flap="rubber"):
    """Feed slot layer: flaps set back 2 px between corner posts."""
    a, b = SLOT
    part.box((x0 + 2, a, z0 + 2), (x1 - 2, b, z1 - 2), P.flaps(flap))
    for x in (x0, x1 - post):
        for z in (z0, z1 - post):
            part.box((x, a, z), (x + post, b, z + post), P.plate(m))


def stack(part, x, z, w, y0, y1, m="gun", trim="worn"):
    """Exhaust: flanged foot, rusted shaft, soot-black mouth."""
    part.box((x, y0, z), (x + w, y1 - 8, z + w), P.barrel("iron", 1))
    part.box((x, y1 - 8, z), (x + w, y1, z + w), P.barrel("coal", 1), up=P.solid("coal", 2) + P.panel(None, None, w - 2, w - 2, "coal", 0))
    part.box((x - 1, y0, z - 1), (x + w + 1, y0 + 2, z + w + 1), FIT)


def lamp(part, x, y, z, m="glow"):
    """Amber indicator, the only small light the plant has."""
    part.box((x, y, z), (x + 2, y + 2, z + 2), P.solid("glow", 2) + P.spot(0, 0, "glow", 3, 1, 1), glow=True)


def flange(part, face, c, edge, reach=3):
    """Pipe port on the footprint edge. `c` is the port's centre along the
    wall, `edge` the footprint edge, `reach` how far it runs inward."""
    y0, y1 = PIPE
    if face in ("north", "south"):
        z = (edge, edge + 1) if face == "north" else (edge - 1, edge)
        n = (edge + 1, edge + reach) if face == "north" else (edge - reach, edge - 1)
        part.box((c - 4, y0 - 1, z[0]), (c + 4, y1 + 1, z[1]), FIT + P.panel(None, None, 4, 4, "coal", 0))
        part.box((c - 3, y0, n[0]), (c + 3, y1, n[1]), P.barrel("rust", vertical=False))
    else:
        x = (edge, edge + 1) if face == "west" else (edge - 1, edge)
        n = (edge + 1, edge + reach) if face == "west" else (edge - reach, edge - 1)
        part.box((x[0], y0 - 1, c - 4), (x[1], y1 + 1, c + 4), FIT + P.panel(None, None, 4, 4, "coal", 0))
        part.box((n[0], y0, c - 3), (n[1], y1, c + 3), P.barrel("rust", vertical=False))


HULL = P.plate("iron", seam=0)
DARK = P.plate("gun", seam=0)
PIPEWORK = P.plate("rust", 1, seam=0)


def plinth(part, w, h, y=4, m="gun", inset=1):
    """Base slab for a w by h tile machine."""
    part.box((inset, 0, inset), (w * 16 - inset, y, h * 16 - inset), P.plate(m) + P.rivets(), up=P.deck(m) if m == "gun" else None)


def ports(part, w, h, spec, reach=6):
    """Pipe ports from a short spec: "N-1 N1 S0", side then tile offset from
    the centre."""
    for s in spec.split():
        side = {"N": "north", "S": "south", "E": "east", "W": "west"}[s[0]]
        along = (w if s[0] in "NS" else h) * 8 + int(float(s[1:]) * 16)
        edge = 0 if s[0] in "NW" else (h if s[0] == "S" else w) * 16
        flange(part, side, along, edge, reach)


def hot_ports(part, w, h, spec, reach=6):
    """Heat ports: a finned copper bar instead of a flange."""
    for s in spec.split():
        c = (w if s[0] in "NS" else h) * 8 + int(float(s[1:]) * 16)
        a, b = (0, reach) if s[0] in "NW" else ((h if s[0] == "S" else w) * 16 - reach, (h if s[0] == "S" else w) * 16)
        lo, hi = ((c - 3, 3, a), (c + 3, 8, b)) if s[0] in "NS" else ((a, 3, c - 3), (b, 8, c + 3))
        part.box(lo, hi, P.coil(vertical=True))


def painted(m):
    """Bolted plate in industrial paint; the weathering pass chips it."""
    return P.plate(m) + P.rivets(m)


def door(x, y, w=8, h=11, m="iron"):
    """Access hatch: recessed edge, two hinges, a bar handle."""
    def fn(f):
        P.panel(x, y, w, h, m, 1)(f)
        X, Y = P._pos(x, w, f.w), P._pos(y, h, f.h)
        for j in (2, h - 3):
            f.rect(X, Y + j, 2, 1, ("worn", 2))
        f.rect(X + w - 3, Y + h // 2 - 1, 1, 3, ("worn", 3))
    return P.Paint(fn)


def dial(x, y):
    """A small dark gauge with a needle."""
    def fn(f):
        X, Y = P._pos(x, 4, f.w), P._pos(y, 4, f.h)
        f.rect(X, Y, 4, 4, ("worn", 1))
        f.rect(X + 1, Y + 1, 2, 2, ("coal", 1))
        f.set(X + 2, Y + 1, ("dust", 3))
    return P.Paint(fn)


def loom(part, pts, w=1):
    """Black cable run through a list of points."""
    for a, b in zip(pts, pts[1:]):
        part.box([min(p, q) - w for p, q in zip(a, b)], [max(p, q) + w for p, q in zip(a, b)], P.solid("rubber", 1), up=P.solid("rubber", 2))


def beam(part, lo, hi, m="iron"):
    """I-beam: two flanges and a set-back web, along its longest axis."""
    n = [hi[k] - lo[k] for k in range(3)]
    k = n.index(max(n))
    if k == 1:                                          # column: flanges face north and south
        part.box(lo, (hi[0], hi[1], lo[2] + 1), P.plate(m, seam=0)), part.box((lo[0], lo[1], hi[2] - 1), hi, P.plate(m, seam=0))
        part.box((lo[0] + 1, lo[1], lo[2] + 1), (hi[0] - 1, hi[1], hi[2] - 1), P.plate("gun", seam=0))
        return
    part.box(lo, (hi[0], lo[1] + 1, hi[2]), P.plate(m, seam=0)), part.box((lo[0], hi[1] - 1, lo[2]), hi, P.plate(m, seam=0))
    s = 2 if k == 0 else 0
    a, b = list(lo), list(hi)
    a[1], b[1] = lo[1] + 1, hi[1] - 1
    a[s], b[s] = lo[s] + 1, hi[s] - 1
    part.box(a, b, P.plate("gun", seam=0))
