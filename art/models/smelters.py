"""Furnaces. Masonry beehive kiln, riveted steel converter, coil furnace."""
from tp_art import paint as P
from tp_art.kit import STEEL, SLATE, FIT, DECK, OCT, OCT6, OCT12, band, slot, stack, lamp
from tp_art.model import Model, anim

BRICK = P.brick("brick", ("coal", 1))


def stone():
    m = Model("stone-furnace", (2, 2), "none")
    b = m.part("kiln")
    b.box((1, 0, 1), (31, 4, 31), P.ashlar(), up=P.ashlar())
    b.round((2, 4, 2), (30, 17, 30), [(5, 0), (2, 2), (0, 5)], BRICK)
    b.round((1, 17, 1), (31, 20, 31), [(6, 0), (3, 2), (0, 6)], P.enamel(1), cap=P.ashlar())
    b.round((5, 20, 5), (27, 25, 27), OCT, BRICK)
    b.round((7, 25, 9), (25, 28, 25), OCT, BRICK, cap=P.brick("brick", ("coal", 1)) + P.ring(None, None, 10, "iron", ("glow", 1)))
    b.box((8, 4, 28), (24, 17, 31), P.ashlar(), south=P.ashlar() + P.arch(None, 1, 12, 12), up=P.solid("conc", 3))
    for x in (0, 29):                                   # charging doors
        b.box((x, 7, 10), (x + 3, 17, 22), P.ashlar(), **{"west" if x == 0 else "east": P.ashlar() + P.panel(None, 2, 8, 7, "rubber", 0)})
    b.box((12, 7, 1), (20, 17, 3), P.ashlar(), north=P.ashlar() + P.panel(None, 2, 4, 7, "rubber", 0))
    b.box((12, 20, 4), (20, 34, 11), P.brick("brick", ("coal", 1), bw=4))
    b.box((11, 34, 3), (21, 37, 12), P.ashlar(), up=P.plate("conc", seam=0) + P.panel(None, None, 6, 5, "coal", 0))
    return m


def steel():
    m = Model("steel-furnace", (2, 2), "none")
    b = m.part("shell")
    shell = P.plate("iron", seam=0) + P.rivets()
    b.box((1, 0, 1), (31, 4, 31), SLATE + P.rivets())
    b.round((2, 4, 2), (30, 17, 30), [(5, 0), (2, 2), (0, 5)], shell)
    b.round((1, 17, 1), (31, 20, 31), [(6, 0), (3, 2), (0, 6)], P.enamel(2), cap=DECK)
    b.round((4, 20, 4), (28, 29, 28), OCT6, shell, cap=DECK)
    b.box((8, 4, 28), (24, 17, 31), P.plate("gun", seam=0), south=P.plate("gun", seam=0) + P.arch(None, 1, 12, 12, "worn"))
    for x in (0, 29):
        b.box((x, 7, 9), (x + 3, 17, 23), P.plate("gun", seam=0), **{"west" if x == 0 else "east": P.plate("gun", seam=0) + P.panel(None, 2, 10, 7, "rubber", 0)})
    b.box((11, 7, 1), (21, 17, 3), P.plate("gun", seam=0), north=P.plate("gun", seam=0) + P.panel(None, 2, 6, 7, "rubber", 0))
    b.box((10, 29, 14), (22, 33, 25), P.plate("worn", seam=0), up=P.plate("worn", seam=0) + P.panel(None, None, 8, 7, "glow", 1))
    stack(b, 7, 6, 5, 29, 44)
    stack(b, 20, 6, 5, 29, 44)
    return m


def electric():
    m = Model("electric-furnace", (3, 3), "none")
    b = m.part("body")
    b.box((1, 0, 1), (47, 5, 47), SLATE + P.rivets(), up=DECK)
    b.box((3, 5, 3), (45, 8, 45), STEEL)
    slot(b, 3, 3, 45, 45)
    wall = STEEL + P.rivets()
    b.box((3, 16, 3), (45, 25, 45), wall, up=DECK, south=wall + P.panel(None, 5, 22, 3, "glow", 2))
    band(b, 3, 3, 45, 45, 17, 3)
    b.round((8, 25, 8), (40, 28, 40), [(9, 0), (4, 3), (0, 9)], SLATE)
    for y in (28, 33, 38):                              # induction coil round the crucible
        b.round((10, y, 10), (38, y + 3, 38), OCT6, P.solid("rust", 2) + P.hoop(0, "rust", 2, 3), cap=P.plate("rust", seam=0))
    b.round((14, 28, 14), (34, 42, 34), [(5, 0), (1, 1), (0, 5)], P.solid("conc", 1), cap=P.plate("conc", seam=0) + P.ring(None, None, 16, "gun", None))
    b.box((18, 42, 18), (30, 43, 30), P.solid("gun", 0), up=P.embers(), glow=True)
    for x, z in ((4, 4), (38, 4), (4, 38), (38, 38)):   # bus-bar posts
        b.box((x, 25, z), (x + 6, 36, z + 6), P.fins("iron", False), up=P.plate("t3", seam=0))
        b.box((x + 2, 36, z + 2), (x + 4, 40, z + 4), FIT)
    return m


def models():
    return [stone(), steel(), electric()]
