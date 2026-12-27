"""Shared fittings, so every family is built from the same hardware."""
from . import paint as P

STEEL = P.plate("steel")
SLATE = P.plate("slate")
BRASS = P.plate("brass", seam=0)
DECK = P.deck("slate")
OCT = [(4, 0), (2, 2), (0, 4)]              # corner for boxes about 16 across
OCT6 = [(6, 0), (3, 2), (2, 3), (0, 6)]     # about 24 across
OCT12 = [(12, 0), (7, 2), (4, 4), (2, 7), (0, 12)]   # about 40 across

SLOT = (8, 16)      # every machine takes items through a flap slot at this height
PIPE = (3, 9)       # and fluids through a 6 px pipe at this height


def band(part, x0, z0, x1, z1, y, tier, h=3):
    """The enamel tier band: a hoop standing 1 px proud of the wall."""
    part.box((x0 - 1, y, z0 - 1), (x1 + 1, y + h, z1 + 1), P.enamel(tier),
             up=P.solid("t%d" % tier, 3))


def slot(part, x0, z0, x1, z1, post=4, m="steel", flap="rubber"):
    """Feed slot layer: flaps set back 2 px between corner posts."""
    a, b = SLOT
    part.box((x0 + 2, a, z0 + 2), (x1 - 2, b, z1 - 2), P.flaps(flap))
    for x in (x0, x1 - post):
        for z in (z0, z1 - post):
            part.box((x, a, z), (x + post, b, z + post), P.plate(m))


def stack(part, x, z, w, y0, y1, m="slate", trim="brass"):
    """Chimney: shaft, collar, sooty bore."""
    part.box((x, y0, z), (x + w, y1 - 3, z + w), P.barrel(m))
    part.box((x - 1, y1 - 3, z - 1), (x + w + 1, y1, z + w + 1), P.plate(trim),
             up=P.plate(trim, seam=0) + P.panel(None, None, w - 2, w - 2, "coal", 0))


def lamp(part, x, y, z, m="glow"):
    part.box((x, y, z), (x + 2, y + 2, z + 2), P.solid(m, 3), glow=True)


def flange(part, face, c, edge, reach=3):
    """Pipe port on the footprint edge. `c` is the port's centre along the
    wall, `edge` the footprint edge, `reach` how far it runs inward."""
    y0, y1 = PIPE
    if face in ("north", "south"):
        z = (edge, edge + 1) if face == "north" else (edge - 1, edge)
        n = (edge + 1, edge + reach) if face == "north" else (edge - reach, edge - 1)
        part.box((c - 4, y0 - 1, z[0]), (c + 4, y1 + 1, z[1]), BRASS + P.panel(None, None, 4, 4, "coal", 0))
        part.box((c - 3, y0, n[0]), (c + 3, y1, n[1]), P.barrel("copper", vertical=False))
    else:
        x = (edge, edge + 1) if face == "west" else (edge - 1, edge)
        n = (edge + 1, edge + reach) if face == "west" else (edge - reach, edge - 1)
        part.box((x[0], y0 - 1, c - 4), (x[1], y1 + 1, c + 4), BRASS + P.panel(None, None, 4, 4, "coal", 0))
        part.box((n[0], y0, c - 3), (n[1], y1, c + 3), P.barrel("copper", vertical=False))
